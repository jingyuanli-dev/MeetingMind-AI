import { reactive } from 'vue'
import { uploadMeeting, ApiError } from '../services/meetingApi'
import type { MeetingMinutes, MeetingStreamState, SceneOption } from '../types/meeting'

const initialState = (): MeetingStreamState => ({
  status: 'idle',
  meetingId: null,
  currentStage: null,
  classifiedScene: null,
  partials: {
    participants: [],
    key_points: [],
    todo_list: [],
    decisions: [],
  },
  minutes: null,
  error: null,
  streamText: '',
})

export function useMeetingStream() {
  const state = reactive<MeetingStreamState>(initialState())
  let ws: WebSocket | null = null
  let currentLlmSegment: string | null = null

  function appendStreamLine(line: string) {
    state.streamText = state.streamText ? `${state.streamText}\n${line}` : line
  }

  function appendLlmDelta(label: string, kind: string, delta: string) {
    const segment = `${kind}:${label}`
    if (segment !== currentLlmSegment) {
      const tag = kind === 'reasoning' ? `[推理:${label}] ` : `[输出:${label}] `
      const prefix = state.streamText ? `${state.streamText}\n${tag}` : tag
      state.streamText = delta ? prefix + delta : prefix
      currentLlmSegment = segment
      return
    }
    if (delta) {
      state.streamText = `${state.streamText}${delta}`
    }
  }

  function resetPartials() {
    state.partials.participants = []
    state.partials.key_points = []
    state.partials.todo_list = []
    state.partials.decisions = []
    state.minutes = null
    state.error = null
    state.currentStage = null
    state.classifiedScene = null
    state.streamText = ''
    currentLlmSegment = null
  }

  function closeWs() {
    if (ws) {
      ws.onclose = null
      ws.close()
      ws = null
    }
  }

  function dispatchEvent(event: string, payload: Record<string, unknown>) {
    switch (event) {
      case 'stage': {
        const stage = payload as { name: string; progress: number }
        state.currentStage = stage
        appendStreamLine(`[${stage.name}] ${stage.progress}%`)
        if (state.status === 'connecting') state.status = 'streaming'
        break
      }
      case 'classified_scene': {
        const scene = payload as { scene_id: string; confidence?: number }
        state.classifiedScene = scene
        const confidence = scene.confidence != null ? ` (${scene.confidence})` : ''
        appendStreamLine(`[场景] ${scene.scene_id}${confidence}`)
        break
      }
      case 'partial_participants': {
        const items = (payload.participants as typeof state.partials.participants) ?? []
        state.partials.participants = items
        appendStreamLine(`[partial] participants: ${items.length} 条`)
        break
      }
      case 'partial_key_points': {
        const items = (payload.key_points as typeof state.partials.key_points) ?? []
        state.partials.key_points = items
        appendStreamLine(`[partial] key_points: ${items.length} 条`)
        break
      }
      case 'partial_todo_list': {
        const items = (payload.todo_list as typeof state.partials.todo_list) ?? []
        state.partials.todo_list = items
        appendStreamLine(`[partial] todo_list: ${items.length} 条`)
        break
      }
      case 'partial_decisions': {
        const items = (payload.decisions as typeof state.partials.decisions) ?? []
        state.partials.decisions = items
        appendStreamLine(`[partial] decisions: ${items.length} 条`)
        break
      }
      case 'llm_delta': {
        const label = (payload.label as string) ?? 'unknown'
        const kind = (payload.kind as string) ?? 'output'
        const delta = (payload.delta as string) ?? ''
        appendLlmDelta(label, kind, delta)
        if (state.status === 'connecting') state.status = 'streaming'
        break
      }
      case 'complete':
        state.minutes = payload.minutes as MeetingMinutes
        state.meetingId = (payload.meeting_id as string) ?? state.meetingId
        state.status = 'complete'
        appendStreamLine('[完成] 纪要已生成')
        break
      case 'error': {
        const err = payload as { code: string; message: string }
        state.error = err
        state.status = 'error'
        if (err.code !== 'pipeline_failed') {
          appendStreamLine(`[错误] ${err.message} (${err.code})`)
        }
        break
      }
    }
  }

  function connectWs(meetingId: string) {
    state.status = 'connecting'
    const protocol = location.protocol === 'https:' ? 'wss' : 'ws'
    ws = new WebSocket(`${protocol}://${location.host}/ws/meetings/${meetingId}`)

    ws.onopen = () => {
      if (state.status === 'connecting') state.status = 'streaming'
    }

    ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(String(ev.data)) as {
          event?: string
          payload?: Record<string, unknown>
        }
        if (!msg.event || !msg.payload) return
        dispatchEvent(msg.event, msg.payload)
      } catch {
        state.error = { code: 'ws_parse_error', message: 'WS 消息解析失败' }
      }
    }

    ws.onerror = () => {
      if (state.status !== 'complete') {
        state.status = 'error'
        state.error = { code: 'ws_error', message: 'WebSocket 连接异常' }
      }
    }

    ws.onclose = () => {
      if (state.status !== 'complete' && state.status !== 'error') {
        state.status = 'disconnected'
      }
    }
  }

  async function submit(file: File, scene?: SceneOption) {
    closeWs()
    resetPartials()
    state.status = 'uploading'
    state.meetingId = null

    try {
      const result = await uploadMeeting(file, scene)
      state.meetingId = result.meeting_id
      connectWs(result.meeting_id)
    } catch (e) {
      state.status = 'error'
      if (e instanceof ApiError) {
        state.error = { code: e.code, message: e.message }
      } else {
        state.error = { code: 'upload_failed', message: '上传失败' }
      }
    }
  }

  return { state, submit }
}

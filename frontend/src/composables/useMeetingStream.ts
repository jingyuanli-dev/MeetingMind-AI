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
    action_items: [],
    decisions: [],
  },
  minutes: null,
  error: null,
})

export function useMeetingStream() {
  const state = reactive<MeetingStreamState>(initialState())
  let ws: WebSocket | null = null

  function resetPartials() {
    state.partials.participants = []
    state.partials.key_points = []
    state.partials.action_items = []
    state.partials.decisions = []
    state.minutes = null
    state.error = null
    state.currentStage = null
    state.classifiedScene = null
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
      case 'stage':
        state.currentStage = payload as { name: string; progress: number }
        if (state.status === 'connecting') state.status = 'streaming'
        break
      case 'classified_scene':
        state.classifiedScene = payload as { scene_id: string; confidence?: number }
        break
      case 'partial_participants':
        state.partials.participants = (payload.participants as typeof state.partials.participants) ?? []
        break
      case 'partial_key_points':
        state.partials.key_points = (payload.key_points as typeof state.partials.key_points) ?? []
        break
      case 'partial_action_items':
        state.partials.action_items = (payload.action_items as typeof state.partials.action_items) ?? []
        break
      case 'partial_decisions':
        state.partials.decisions = (payload.decisions as typeof state.partials.decisions) ?? []
        break
      case 'complete':
        state.minutes = payload.minutes as MeetingMinutes
        state.meetingId = (payload.meeting_id as string) ?? state.meetingId
        state.status = 'complete'
        break
      case 'error':
        state.error = payload as { code: string; message: string }
        state.status = 'error'
        break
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
      const msg = JSON.parse(ev.data)
      dispatchEvent(msg.event, msg.payload)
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

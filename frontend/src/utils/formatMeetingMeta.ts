import type { MeetingMinutes, Participant } from '../types/meeting'

const SCENE_LABELS: Record<string, string> = {
  progress_sync: '进度同步会',
  tech_review: '技术评审会',
  general: '通用会议',
}

const EMPTY = '—'

export function formatSceneType(sceneId: string | null | undefined): string {
  if (!sceneId) return EMPTY
  return SCENE_LABELS[sceneId] ?? sceneId
}

export function formatMeetingTitle(minutes: MeetingMinutes): string {
  if (minutes.title?.trim()) return minutes.title.trim()
  const label = formatSceneType(minutes.scene_id)
  return label === EMPTY ? '会议纪要' : `${label}纪要`
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value?.trim()) return EMPTY
  const parsed = Date.parse(value)
  if (Number.isNaN(parsed)) return value
  return new Date(parsed).toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export function inferHostName(participants: Participant[]): string {
  const host = participants.find((p) => p.role?.includes('主持'))
  return host?.name ?? EMPTY
}

export function formatParticipantDisplay(p: Participant): string {
  const segments: string[] = []
  if (p.role?.trim()) segments.push(p.role.trim())
  const deptName = [p.department, p.name].filter((s) => s?.trim()).join('-')
  if (deptName) segments.push(deptName)
  else if (p.name?.trim()) segments.push(p.name.trim())
  return segments.join('/') || p.name || EMPTY
}

export function formatTodoStatus(
  index: number,
  apiStatus: 'confirmed' | 'tentative' | null | undefined,
  extraInfo?: Record<string, unknown>,
): string {
  const uiStatus = extraInfo?.todo_ui_status as Record<number, string> | undefined
  if (uiStatus?.[index] === '已完成') return '已完成'
  if (apiStatus === 'confirmed') return '已确认'
  if (apiStatus === 'tentative') return '待定'
  return '未开始'
}

export function isTodoCompleted(index: number, extraInfo?: Record<string, unknown>): boolean {
  const uiStatus = extraInfo?.todo_ui_status as Record<number, string> | undefined
  return uiStatus?.[index] === '已完成'
}

export type TodoStatusKind = 'completed' | 'in-progress' | 'pending'

export function getTodoStatusKind(
  index: number,
  apiStatus: 'confirmed' | 'tentative' | null | undefined,
  extraInfo?: Record<string, unknown>,
): TodoStatusKind {
  const uiStatus = extraInfo?.todo_ui_status as Record<number, string> | undefined
  if (uiStatus?.[index] === '已完成') return 'completed'
  if (apiStatus === 'confirmed' || apiStatus === 'tentative') return 'in-progress'
  return 'pending'
}

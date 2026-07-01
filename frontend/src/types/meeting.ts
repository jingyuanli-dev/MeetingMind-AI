export interface Participant {
  name: string
  role?: string | null
  confidence?: number
  original_content?: string | null
}

export interface DiscussionPoint {
  topic?: string | null
  point: string
  speaker?: string | null
  original_content?: string | null
}

export interface ActionItem {
  description: string
  owner?: string | null
  due_date?: string | null
  status?: 'confirmed' | 'tentative'
  original_content?: string | null
}

export interface Decision {
  decision: string
  status?: 'proposed' | 'confirmed'
  proposer?: string | null
  original_content?: string | null
}

export interface MeetingMinutes {
  title?: string | null
  scene_id: string
  industry?: string
  participants: Participant[]
  key_points: DiscussionPoint[]
  action_items: ActionItem[]
  decisions: Decision[]
  metadata?: Record<string, unknown>
}

export type SceneOption = '' | 'progress_sync' | 'tech_review' | 'general'

export interface MeetingStreamState {
  status: 'idle' | 'uploading' | 'connecting' | 'streaming' | 'complete' | 'error' | 'disconnected'
  meetingId: string | null
  currentStage: { name: string; progress: number } | null
  classifiedScene: { scene_id: string; confidence?: number } | null
  partials: {
    participants: Participant[]
    key_points: DiscussionPoint[]
    action_items: ActionItem[]
    decisions: Decision[]
  }
  minutes: MeetingMinutes | null
  error: { code: string; message: string } | null
}

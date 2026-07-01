export interface Participant {
  name: string
  role?: string | null
  department?: string | null
  confidence?: number
}

export interface KeyPoint {
  topic?: string | null
  point: string
  speaker?: string | null
  original_content?: string | null
}

export interface TodoList {
  task: string
  owner?: string | null
  deadline?: string | null
  status?: 'confirmed' | 'tentative' | null
  original_content?: string | null
}

export interface Decision {
  decision_content: string
  status?: 'proposed' | 'confirmed'
  proposer?: string | null
  original_content?: string | null
}

export interface MeetingMinutes {
  type?: string | null
  started?: string | null
  time?: string | null
  title?: string | null
  scene_id: string
  industry?: string
  participants: Participant[]
  key_points: KeyPoint[]
  todo_list: TodoList[]
  decisions: Decision[]
  extra_info?: Record<string, unknown>
}

export type SceneOption = '' | 'progress_sync' | 'tech_review' | 'general'

export interface MeetingStreamState {
  status: 'idle' | 'uploading' | 'connecting' | 'streaming' | 'complete' | 'error' | 'disconnected'
  meetingId: string | null
  currentStage: { name: string; progress: number } | null
  classifiedScene: { scene_id: string; confidence?: number } | null
  partials: {
    participants: Participant[]
    key_points: KeyPoint[]
    todo_list: TodoList[]
    decisions: Decision[]
  }
  minutes: MeetingMinutes | null
  error: { code: string; message: string } | null
}

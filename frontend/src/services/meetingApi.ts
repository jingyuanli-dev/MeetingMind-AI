import type { SceneOption } from '../types/meeting'

export interface UploadResult {
  meeting_id: string
}

export class ApiError extends Error {
  code: string
  constructor(code: string, message: string) {
    super(message)
    this.code = code
  }
}

export async function uploadMeeting(file: File, scene?: SceneOption): Promise<UploadResult> {
  const form = new FormData()
  form.append('file', file)
  if (scene) form.append('scene', scene)

  const resp = await fetch('/api/meetings/upload', { method: 'POST', body: form })
  const body = await resp.json()
  if (!resp.ok) {
    const detail = body.detail ?? body
    throw new ApiError(detail.code ?? 'upload_failed', detail.message ?? '上传失败')
  }
  return body
}

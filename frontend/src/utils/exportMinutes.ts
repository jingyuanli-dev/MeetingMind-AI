import type { MeetingMinutes } from '../types/meeting'
import { minutesToMarkdown } from './minutesToMarkdown'

function downloadBlob(content: string, filename: string, mime: string) {
  const blob = new Blob([content], { type: mime })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}

export function exportMinutesJson(minutes: MeetingMinutes, meetingId: string | null) {
  downloadBlob(JSON.stringify(minutes, null, 2), `${meetingId ?? 'minutes'}.json`, 'application/json')
}

export function exportMinutesMarkdown(minutes: MeetingMinutes, meetingId: string | null) {
  downloadBlob(minutesToMarkdown(minutes), `${meetingId ?? 'minutes'}.md`, 'text/markdown')
}

export function printMinutesPdf() {
  window.print()
}

import type { MeetingMinutes } from '../types/meeting'
import {
  formatDateTime,
  formatDuration,
  formatMeetingTitle,
  formatParticipantDisplay,
  formatSceneType,
  inferHostName,
} from './formatMeetingMeta'

export function minutesToMarkdown(minutes: MeetingMinutes): string {
  const lines: string[] = []

  lines.push(`# ${formatMeetingTitle(minutes)}`)
  lines.push('')
  lines.push(`- **会议时间**：${formatDateTime(minutes.started)}`)
  lines.push(`- **会议时长**：${formatDuration(minutes.time)}`)
  lines.push(`- **主持人**：${inferHostName(minutes.participants)}`)
  lines.push(`- **会议类型**：${minutes.type?.trim() || formatSceneType(minutes.scene_id)}`)
  lines.push('')

  if (minutes.participants.length) {
    lines.push('## 参会人')
    for (const p of minutes.participants) {
      lines.push(`- ${formatParticipantDisplay(p)}`)
    }
    lines.push('')
  }

  if (minutes.key_points.length) {
    lines.push('## 讨论要点')
    for (const kp of minutes.key_points) {
      if (kp.topic?.trim()) {
        lines.push(`### ${kp.topic}`)
      }
      lines.push(`- ${kp.point}`)
      if (kp.speaker?.trim()) lines.push(`  - 发言人：${kp.speaker}`)
    }
    lines.push('')
  }

  if (minutes.todo_list.length) {
    lines.push('## 待办任务')
    for (const todo of minutes.todo_list) {
      const meta = [todo.owner, todo.deadline].filter(Boolean).join(' · ')
      lines.push(`- [ ] ${todo.task}${meta ? ` (${meta})` : ''}`)
    }
    lines.push('')
  }

  if (minutes.decisions.length) {
    lines.push('## 关键决策')
    for (const d of minutes.decisions) {
      lines.push(`- ${d.decision_content}`)
      if (d.proposer?.trim()) lines.push(`  - 提议人：${d.proposer}`)
    }
    lines.push('')
  }

  return lines.join('\n')
}

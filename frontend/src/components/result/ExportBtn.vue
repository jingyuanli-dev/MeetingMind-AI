<script setup lang="ts">
import type { MeetingMinutes } from '../../types/meeting'

const props = defineProps<{
  minutes: MeetingMinutes
  meetingId: string | null
}>()

function exportJson() {
  const blob = new Blob([JSON.stringify(props.minutes, null, 2)], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${props.meetingId ?? 'minutes'}.json`
  a.click()
  URL.revokeObjectURL(url)
}
</script>

<template>
  <el-button type="success" @click="exportJson" class="export-btn">导出 JSON</el-button>
</template>

<style scoped>
.export-btn {
  margin-top: 16px;
}
</style>

<script setup lang="ts">
import { computed } from 'vue'
import type { MeetingMinutes } from '../../types/meeting'
import { minutesToMarkdown } from '../../utils/minutesToMarkdown'

const props = defineProps<{
  minutes: MeetingMinutes
}>()

const markdown = computed(() => minutesToMarkdown(props.minutes))
</script>

<template>
  <div class="markdown-view">
    <pre class="markdown-content">{{ markdown }}</pre>
  </div>
</template>

<style scoped>
.markdown-view {
  border: 1px solid var(--mm-border);
  border-radius: 8px;
  background: #fff;
  padding: 16px 20px;
  min-height: 200px;
}

.markdown-content {
  margin: 0;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  font-size: 13px;
  line-height: 1.7;
  white-space: pre-wrap;
  word-break: break-word;
  color: #333;
}
</style>

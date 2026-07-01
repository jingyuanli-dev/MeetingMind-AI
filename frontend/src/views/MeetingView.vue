<script setup lang="ts">
import UploadPanel from '../components/upload/UploadPanel.vue'
import ResultPanel from '../components/result/ResultPanel.vue'
import { useMeetingStream } from '../composables/useMeetingStream'

const { state, submit } = useMeetingStream()
</script>

<template>
  <div class="meeting-view">
    <header class="header">
      <h1>MeetingMind-AI</h1>
      <p>上传会议转写文档（.txt / .srt），实时生成结构化纪要</p>
    </header>
    <div class="layout">
      <UploadPanel class="left" @submit="submit" />
      <ResultPanel class="right" :state="state" />
    </div>
  </div>
</template>

<style scoped>
.meeting-view {
  min-height: 100vh;
  padding: 24px 32px;
  box-sizing: border-box;
  max-width: 1440px;
  margin: 0 auto;
}

.header h1 {
  margin: 0 0 8px;
  font-size: 24px;
  font-weight: 600;
  color: var(--mm-title);
  letter-spacing: -0.02em;
}

.header p {
  margin: 0 0 24px;
  color: var(--mm-text-secondary);
  font-size: 14px;
}

.layout {
  display: flex;
  gap: 20px;
  min-height: calc(100vh - 120px);
  align-items: stretch;
}

.left {
  flex: 0 0 33.333%;
  min-width: 0;
}

.right {
  flex: 0 0 66.667%;
  min-width: 0;
}
</style>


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
      <p>上传会议录音或转写文档，实时生成结构化纪要</p>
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
  padding: 24px;
  box-sizing: border-box;
}
.header h1 {
  margin: 0 0 8px;
}
.header p {
  margin: 0 0 24px;
  color: #666;
}
.layout {
  display: flex;
  gap: 24px;
  min-height: calc(100vh - 120px);
}
.left {
  flex: 0 0 40%;
}
.right {
  flex: 1;
}
</style>

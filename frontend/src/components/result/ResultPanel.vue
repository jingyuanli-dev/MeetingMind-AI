<script setup lang="ts">
import StageProgress from './StageProgress.vue'
import MinutesCards from './MinutesCards.vue'
import ExportBtn from './ExportBtn.vue'
import type { MeetingStreamState } from '../../types/meeting'

defineProps<{ state: MeetingStreamState }>()
</script>

<template>
  <el-card shadow="never" class="result-panel">
    <template #header>生成结果</template>

    <div v-if="state.status === 'idle'" class="empty">
      上传文件后在此查看进度与纪要
    </div>

    <template v-else>
      <StageProgress :stage="state.currentStage" :classified-scene="state.classifiedScene" />

      <el-alert
        v-if="state.error"
        type="error"
        :title="state.error.message"
        :description="state.error.code"
        show-icon
        class="alert"
      />

      <el-alert
        v-if="state.status === 'disconnected'"
        type="warning"
        title="连接已断开，请重新上传"
        show-icon
        class="alert"
      />

      <MinutesCards :partials="state.partials" :is-extracting="state.currentStage?.name === 'extracting'" />

      <ExportBtn
        v-if="state.status === 'complete' && state.minutes"
        :minutes="state.minutes"
        :meeting-id="state.meetingId"
      />
    </template>
  </el-card>
</template>

<style scoped>
.result-panel {
  height: 100%;
}
.empty {
  color: #999;
  text-align: center;
  padding: 48px 0;
}
.alert {
  margin-bottom: 16px;
}
</style>

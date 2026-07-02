<script setup lang="ts">
import { computed, ref } from 'vue'
import SummaryStateBar, { type ExportFormat, type SummaryView } from './SummaryStateBar.vue'
import SummaryCardView from './SummaryCardView.vue'
import SummaryMarkdownView from './SummaryMarkdownView.vue'
import SummaryRawView from './SummaryRawView.vue'
import type { MeetingStreamState } from '../../types/meeting'
import { useWorkingMinutes } from '../../composables/useWorkingMinutes'
import { exportMinutesJson, exportMinutesMarkdown, printMinutesPdf } from '../../utils/exportMinutes'

const props = defineProps<{ state: MeetingStreamState }>()

const { workingMinutes, updateMinutes } = useWorkingMinutes(props.state)
const activeView = ref<SummaryView>('card')

const isExtracting = computed(() => props.state.currentStage?.name === 'extracting')
const isGenerating = computed(() =>
  ['uploading', 'connecting', 'streaming'].includes(props.state.status),
)

function exportSummary(format: ExportFormat) {
  if (!workingMinutes.value) return
  switch (format) {
    case 'pdf':
      activeView.value = 'card'
      requestAnimationFrame(() => printMinutesPdf())
      break
    case 'markdown':
      exportMinutesMarkdown(workingMinutes.value, props.state.meetingId)
      break
    case 'json':
      exportMinutesJson(workingMinutes.value, props.state.meetingId)
      break
  }
}
</script>

<template>
  <el-card shadow="never" class="result-panel">
    <template #header>
      <span class="panel-title">会议摘要</span>
    </template>

    <div v-if="state.status === 'idle'" class="empty">
      上传文件后在此查看进度与纪要
    </div>

    <template v-else>
      <SummaryStateBar
        :stream-text="state.streamText"
        :is-generating="isGenerating"
        :active-view="activeView"
        @update:active-view="activeView = $event"
        @export="exportSummary"
      />

      <el-alert
        v-if="state.error && state.error.code !== 'pipeline_failed'"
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

      <div v-if="workingMinutes" class="view-content">
        <SummaryCardView
          v-show="activeView === 'card'"
          :minutes="workingMinutes"
          :is-extracting="isExtracting"
          @update-minutes="updateMinutes"
        />
        <SummaryMarkdownView
          v-show="activeView === 'markdown'"
          :minutes="workingMinutes"
        />
        <SummaryRawView
          v-show="activeView === 'raw'"
          :minutes="workingMinutes"
          @update-minutes="updateMinutes"
        />
      </div>
    </template>
  </el-card>
</template>

<style scoped>
.result-panel {
  height: 100%;
  border: 1px solid var(--mm-border);
  border-radius: var(--mm-card-radius);
  background: var(--mm-card-bg);
}

.result-panel :deep(.el-card__header) {
  padding: 14px 20px;
  border-bottom: 1px solid var(--mm-border);
  background: var(--mm-primary);
}

.result-panel :deep(.el-card__body) {
  padding: 0 20px 20px;
}

.panel-title {
  font-size: 18px;
  font-weight: 600;
  color: #fff;
}

.empty {
  color: var(--mm-text-secondary);
  text-align: center;
  padding: 48px 0;
}

.alert {
  margin-bottom: 16px;
}

.view-content {
  min-height: 300px;
}
</style>

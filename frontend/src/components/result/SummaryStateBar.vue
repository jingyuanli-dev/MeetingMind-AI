<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'

export type SummaryView = 'card' | 'markdown' | 'raw'
export type ExportFormat = 'pdf' | 'markdown' | 'json'

const props = defineProps<{
  streamText: string
  activeView: SummaryView
  isGenerating: boolean
}>()

const emit = defineEmits<{
  'update:activeView': [view: SummaryView]
  export: [format: ExportFormat]
}>()

const streamExpanded = ref(false)
const streamRef = ref<HTMLElement | null>(null)

const viewOptions = [
  { label: '卡片视图', value: 'card' as const },
  { label: 'MD视图', value: 'markdown' as const },
  { label: '原始数据', value: 'raw' as const },
]

const latestLine = computed(() => {
  const text = props.streamText.trimEnd()
  if (!text) return ''
  const lines = text.split('\n')
  return lines[lines.length - 1] ?? ''
})

watch(
  () => props.streamText,
  async () => {
    if (!streamExpanded.value) return
    await nextTick()
    const el = streamRef.value
    if (el) el.scrollTop = el.scrollHeight
  },
)

function selectView(view: SummaryView) {
  emit('update:activeView', view)
}

function selectExport(format: ExportFormat) {
  emit('export', format)
}

function openStreamPanel() {
  streamExpanded.value = true
}

async function scrollStreamToBottom() {
  await nextTick()
  const el = streamRef.value
  if (el) el.scrollTop = el.scrollHeight
}

watch(streamExpanded, (open) => {
  if (open) scrollStreamToBottom()
})
</script>

<template>
  <div class="summary-state-bar">
    <div class="ws-preview">
      <span class="progress-prefix">
        <span v-if="isGenerating" class="loading-spinner" aria-hidden="true" />
        生成进度：
      </span>
      <p class="ws-preview-line" :title="latestLine">{{ latestLine || '等待 WS 事件…' }}</p>
      <el-button
        class="ws-expand-btn"
        size="small"
        text
        :disabled="!streamText"
        aria-label="展开 WS 流"
        @click="openStreamPanel"
      >
        &gt;
      </el-button>
    </div>

    <el-drawer
      v-model="streamExpanded"
      title="实时 WS 流"
      direction="rtl"
      size="min(480px, 92vw)"
      append-to-body
      class="ws-stream-drawer"
    >
      <blockquote ref="streamRef" class="ws-stream">{{ streamText }}</blockquote>
    </el-drawer>

    <div class="toolbar">
      <el-segmented
        :model-value="activeView"
        :options="viewOptions"
        size="small"
        @change="selectView"
      />
      <el-dropdown trigger="click" @command="selectExport">
        <el-button size="small" type="primary" plain>
          导出
          <span class="caret">▾</span>
        </el-button>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="pdf">PDF</el-dropdown-item>
            <el-dropdown-item command="markdown">Markdown</el-dropdown-item>
            <el-dropdown-item command="json">JSON</el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>
  </div>
</template>

<style scoped>
.summary-state-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 10px 0 14px;
  border-bottom: 1px solid var(--mm-border);
  margin-bottom: 16px;
}

.ws-preview {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border-left: 3px solid var(--mm-primary);
  background: var(--mm-bg-muted);
}

.progress-prefix {
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--mm-text-secondary);
  font-size: 12px;
  white-space: nowrap;
}

.loading-spinner {
  width: 12px;
  height: 12px;
  border: 2px solid var(--mm-border);
  border-top-color: var(--mm-primary);
  border-radius: 50%;
  animation: ws-spin 0.8s linear infinite;
}

@keyframes ws-spin {
  to {
    transform: rotate(360deg);
  }
}

.ws-preview-line {
  flex: 1;
  min-width: 0;
  margin: 0;
  color: var(--mm-text-secondary);
  font-size: 12px;
  line-height: 1.5;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.ws-expand-btn {
  flex-shrink: 0;
  min-width: 28px;
  padding: 0 6px;
  font-size: 14px;
  font-weight: 600;
  color: var(--mm-text-secondary);
}

.ws-stream {
  margin: 0;
  padding: 12px 14px;
  max-height: calc(100vh - 160px);
  overflow-y: auto;
  border-left: 3px solid var(--mm-primary);
  background: var(--mm-bg-muted);
  color: var(--mm-text-secondary);
  font-size: 12px;
  line-height: 1.5;
  white-space: pre-wrap;
  word-break: break-word;
}

.toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}

.caret {
  margin-left: 4px;
  font-size: 10px;
}
</style>

<style>
.ws-stream-drawer .el-drawer__body {
  padding-top: 0;
}
</style>

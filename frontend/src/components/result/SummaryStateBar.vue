<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'

export type SummaryView = 'card' | 'markdown' | 'raw'
export type ExportFormat = 'pdf' | 'markdown' | 'json'

const props = defineProps<{
  streamText: string
  activeView: SummaryView
}>()

const emit = defineEmits<{
  'update:activeView': [view: SummaryView]
  export: [format: ExportFormat]
}>()

const streamRef = ref<HTMLElement | null>(null)

const viewOptions = [
  { label: '卡片视图', value: 'card' as const },
  { label: 'MD视图', value: 'markdown' as const },
  { label: '原始数据', value: 'raw' as const },
]

watch(
  () => props.streamText,
  async () => {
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
</script>

<template>
  <div class="summary-state-bar">
    <blockquote ref="streamRef" class="ws-stream">{{ streamText }}</blockquote>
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

.ws-stream {
  flex: 1;
  min-width: 0;
  margin: 0;
  padding: 8px 12px;
  max-height: 120px;
  overflow-y: auto;
  border-left: 3px solid var(--mm-border);
  background: var(--mm-bg-muted, #f5f7fa);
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

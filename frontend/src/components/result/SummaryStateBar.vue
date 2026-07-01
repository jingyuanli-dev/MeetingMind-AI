<script setup lang="ts">
import { computed } from 'vue'

export type SummaryView = 'card' | 'markdown' | 'raw'
export type ExportFormat = 'pdf' | 'markdown' | 'json'

const props = defineProps<{
  progress: number | null
  activeView: SummaryView
}>()

const emit = defineEmits<{
  'update:activeView': [view: SummaryView]
  export: [format: ExportFormat]
}>()

const viewOptions = [
  { label: '卡片视图', value: 'card' as const },
  { label: 'MD视图', value: 'markdown' as const },
  { label: '原始数据', value: 'raw' as const },
]

const progressLabel = computed(() => {
  const pct = props.progress ?? 0
  return `摘要生成 ${Math.round(pct)}%`
})

function selectView(view: SummaryView) {
  emit('update:activeView', view)
}

function selectExport(format: ExportFormat) {
  emit('export', format)
}
</script>

<template>
  <div class="summary-state-bar">
    <div class="progress-side">
      <span class="progress-label">{{ progressLabel }}</span>
      <el-progress
        v-if="progress != null"
        :percentage="progress"
        :stroke-width="4"
        :show-text="false"
        class="progress-bar"
      />
    </div>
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

.progress-side {
  flex: 1;
  min-width: 0;
}

.progress-label {
  display: block;
  font-size: 13px;
  color: var(--mm-text-secondary);
  margin-bottom: 6px;
}

.progress-bar {
  max-width: 280px;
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

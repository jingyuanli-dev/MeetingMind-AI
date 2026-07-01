<script setup lang="ts">
import { ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import type { MeetingMinutes } from '../../types/meeting'

const props = defineProps<{
  minutes: MeetingMinutes
}>()

const emit = defineEmits<{
  updateMinutes: [minutes: MeetingMinutes]
}>()

const rawText = ref('')

watch(
  () => props.minutes,
  (minutes) => {
    rawText.value = JSON.stringify(minutes, null, 2)
  },
  { immediate: true, deep: true },
)

function syncFromEditor() {
  try {
    const parsed = JSON.parse(rawText.value) as MeetingMinutes
    emit('updateMinutes', parsed)
  } catch {
    ElMessage.error('JSON 格式无效，请检查语法')
  }
}
</script>

<template>
  <div class="raw-view">
    <el-input
      v-model="rawText"
      type="textarea"
      :rows="24"
      class="raw-editor"
      @blur="syncFromEditor"
    />
    <p class="hint">失焦时自动校验并同步到各视图</p>
  </div>
</template>

<style scoped>
.raw-view {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.raw-editor :deep(textarea) {
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  font-size: 13px;
  line-height: 1.6;
}

.hint {
  margin: 0;
  font-size: 12px;
  color: var(--mm-text-secondary);
}
</style>

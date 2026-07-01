<script setup lang="ts">
import { ref } from 'vue'
import type { MeetingMinutes } from '../../types/meeting'
import {
  formatTodoStatus,
  isTodoCompleted,
} from '../../utils/formatMeetingMeta'

const props = defineProps<{
  minutes: MeetingMinutes
  isExtracting: boolean
}>()

const emit = defineEmits<{
  updateMinutes: [minutes: MeetingMinutes]
}>()

const activeNames = ref(['key_points', 'todo_list', 'decisions'])

function toggleTodo(index: number, checked: boolean) {
  const extra = { ...(props.minutes.extra_info ?? {}) }
  const todoStatus = { ...(extra.todo_ui_status as Record<number, string> | undefined) }
  if (checked) {
    todoStatus[index] = '已完成'
  } else {
    delete todoStatus[index]
  }
  extra.todo_ui_status = todoStatus
  emit('updateMinutes', { ...props.minutes, extra_info: extra })
}
</script>

<template>
  <el-collapse v-model="activeNames" class="summary-modules">
    <el-collapse-item title="讨论要点" name="key_points">
      <el-skeleton
        v-if="isExtracting && !minutes.key_points.length"
        :rows="3"
        animated
      />
      <p v-else-if="!minutes.key_points.length" class="placeholder">等待提取…</p>
      <ul v-else class="point-list">
        <li v-for="(kp, i) in minutes.key_points" :key="i">
          <div v-if="kp.topic" class="topic">{{ kp.topic }}</div>
          <div class="point">{{ kp.point }}</div>
          <div v-if="kp.speaker" class="speaker">{{ kp.speaker }}</div>
        </li>
      </ul>
    </el-collapse-item>

    <el-collapse-item title="待办任务" name="todo_list">
      <el-skeleton
        v-if="isExtracting && !minutes.todo_list.length"
        :rows="3"
        animated
      />
      <p v-else-if="!minutes.todo_list.length" class="placeholder">等待提取…</p>
      <div v-else class="todo-table">
        <div class="todo-header">
          <span class="col-check" />
          <span class="col-task">任务</span>
          <span class="col-owner">负责人</span>
          <span class="col-deadline">截止日期</span>
          <span class="col-status">状态</span>
        </div>
        <div v-for="(todo, i) in minutes.todo_list" :key="i" class="todo-row">
          <span class="col-check">
            <el-checkbox
              :model-value="isTodoCompleted(i, minutes.extra_info)"
              @change="(v: boolean) => toggleTodo(i, v)"
            />
          </span>
          <span class="col-task">{{ todo.task }}</span>
          <span class="col-owner">{{ todo.owner || '—' }}</span>
          <span class="col-deadline">{{ todo.deadline || '—' }}</span>
          <span class="col-status">
            <el-tag
              size="small"
              :type="isTodoCompleted(i, minutes.extra_info) ? 'success' : 'info'"
            >
              {{ formatTodoStatus(i, todo.status, minutes.extra_info) }}
            </el-tag>
          </span>
        </div>
      </div>
    </el-collapse-item>

    <el-collapse-item title="关键决策" name="decisions">
      <el-skeleton
        v-if="isExtracting && !minutes.decisions.length"
        :rows="3"
        animated
      />
      <p v-else-if="!minutes.decisions.length" class="placeholder">等待提取…</p>
      <ul v-else class="decision-list">
        <li v-for="(d, i) in minutes.decisions" :key="i">
          <div class="decision-content">{{ d.decision_content }}</div>
          <div v-if="d.proposer" class="proposer">提议人：{{ d.proposer }}</div>
        </li>
      </ul>
    </el-collapse-item>
  </el-collapse>
</template>

<style scoped>
.summary-modules {
  border: 1px solid var(--mm-border);
  border-radius: 8px;
  overflow: hidden;
}

.summary-modules :deep(.el-collapse-item__header) {
  font-size: 16px;
  font-weight: 600;
  color: var(--mm-title);
  padding: 0 16px;
  background: #fff;
  border-bottom: 1px solid var(--mm-border);
}

.summary-modules :deep(.el-collapse-item__wrap) {
  border-bottom: none;
}

.summary-modules :deep(.el-collapse-item__content) {
  padding: 12px 16px 16px;
}

.placeholder {
  color: #aaa;
  margin: 0;
}

.point-list,
.decision-list {
  margin: 0;
  padding: 0;
  list-style: none;
}

.point-list li,
.decision-list li {
  padding: 8px 0;
  border-bottom: 1px solid var(--mm-border);
}

.point-list li:last-child,
.decision-list li:last-child {
  border-bottom: none;
}

.topic {
  font-weight: 600;
  color: var(--mm-title);
  margin-bottom: 4px;
}

.point,
.decision-content {
  line-height: 1.6;
}

.speaker,
.proposer {
  font-size: 13px;
  color: var(--mm-text-secondary);
  margin-top: 4px;
}

.todo-table {
  font-size: 14px;
}

.todo-header,
.todo-row {
  display: grid;
  grid-template-columns: 36px 1fr 80px 100px 80px;
  gap: 8px;
  align-items: center;
  padding: 8px 0;
}

.todo-header {
  font-weight: 600;
  color: var(--mm-text-secondary);
  border-bottom: 1px solid var(--mm-border);
  padding-bottom: 10px;
}

.todo-row {
  border-bottom: 1px solid var(--mm-border);
}

.todo-row:last-child {
  border-bottom: none;
}

.col-task {
  word-break: break-word;
}
</style>

<script setup lang="ts">
import type { MeetingMinutes } from '../../types/meeting'
import {
  formatTodoStatus,
  getTodoStatusKind,
  isTodoCompleted,
} from '../../utils/formatMeetingMeta'

const props = defineProps<{
  minutes: MeetingMinutes
  isExtracting: boolean
}>()

const emit = defineEmits<{
  updateMinutes: [minutes: MeetingMinutes]
}>()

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
  <div class="summary-modules">
    <section class="module-card">
      <header class="module-card__header">
        <span class="module-card__accent module-card__accent--content" />
        <h3 class="module-card__title">纪要内容</h3>
      </header>
      <div class="module-card__body">
        <div class="content-section">
          <h4 class="subsection-title">讨论要点</h4>
          <el-skeleton
            v-if="isExtracting && !minutes.key_points.length"
            :rows="3"
            animated
          />
          <p v-else-if="!minutes.key_points.length" class="placeholder">等待提取…</p>
          <ul v-else class="point-list">
            <li v-for="(kp, i) in minutes.key_points" :key="i">
              <div v-if="kp.topic" class="topic">
                <span class="text-highlight">{{ kp.topic }}</span>
              </div>
              <div class="point">{{ kp.point }}</div>
              <div v-if="kp.speaker" class="speaker">{{ kp.speaker }}</div>
            </li>
          </ul>
        </div>

        <div class="content-section content-section--decisions">
          <h4 class="subsection-title">关键决策</h4>
          <el-skeleton
            v-if="isExtracting && !minutes.decisions.length"
            :rows="2"
            animated
          />
          <p v-else-if="!minutes.decisions.length" class="placeholder">无</p>
          <ul v-else class="decision-list">
            <li v-for="(d, i) in minutes.decisions" :key="i">
              <div class="decision-content">
                <span class="text-highlight">{{ d.decision_content }}</span>
              </div>
              <div v-if="d.proposer" class="proposer">提议人：{{ d.proposer }}</div>
            </li>
          </ul>
        </div>
      </div>
    </section>

    <section class="module-card">
      <header class="module-card__header">
        <span class="module-card__accent module-card__accent--todo" />
        <h3 class="module-card__title">待办事项</h3>
      </header>
      <div class="module-card__body">
        <el-skeleton
          v-if="isExtracting && !minutes.todo_list.length"
          :rows="3"
          animated
        />
        <p v-else-if="!minutes.todo_list.length" class="placeholder">无</p>
        <div v-else class="todo-table">
          <div class="todo-header">
            <span class="col-check" />
            <span class="col-task">任务</span>
            <span class="col-owner">负责人</span>
            <span class="col-deadline">截止日期</span>
            <span class="col-status">状态</span>
          </div>
          <div
            v-for="(todo, i) in minutes.todo_list"
            :key="i"
            class="todo-row"
            :class="`todo-row--${getTodoStatusKind(i, todo.status, minutes.extra_info)}`"
          >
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
              <span
                class="status-badge"
                :class="`status-badge--${getTodoStatusKind(i, todo.status, minutes.extra_info)}`"
              >
                {{ formatTodoStatus(i, todo.status, minutes.extra_info) }}
              </span>
            </span>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.summary-modules {
  display: flex;
  flex-direction: column;
}

.content-section + .content-section {
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid var(--mm-border);
}

.subsection-title {
  margin: 0 0 10px;
  font-size: 13px;
  font-weight: 600;
  color: var(--mm-text-secondary);
  text-transform: uppercase;
  letter-spacing: 0.04em;
}

.placeholder {
  color: var(--mm-text-tertiary);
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
  padding: 10px 0;
  border-bottom: 1px solid var(--mm-border);
}

.point-list li:last-child,
.decision-list li:last-child {
  border-bottom: none;
}

.topic {
  font-weight: 600;
  color: var(--mm-text-primary);
  margin-bottom: 4px;
}

.point,
.decision-content {
  line-height: 1.6;
  color: var(--mm-text-primary);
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
  padding: 8px 10px;
}

.todo-header {
  font-weight: 600;
  font-size: 13px;
  color: var(--mm-text-secondary);
  border-bottom: 1px solid var(--mm-border);
  padding-bottom: 10px;
  margin-bottom: 4px;
}

.todo-row {
  margin-bottom: 4px;
  border-left: 3px solid transparent;
}

.todo-row--completed {
  background: var(--mm-success-soft);
  border-left-color: var(--mm-success);
}

.todo-row--in-progress {
  background: var(--mm-warning-soft);
  border-left-color: var(--mm-warning);
}

.todo-row--pending {
  background: var(--mm-neutral-soft);
  border-left-color: var(--mm-text-tertiary);
}

.col-task {
  word-break: break-word;
}

.status-badge {
  display: inline-block;
  padding: 1px 8px;
  border-radius: var(--mm-card-radius);
  font-size: 12px;
  font-weight: 600;
  line-height: 1.6;
}

.status-badge--completed {
  background: var(--mm-success);
  color: #fff;
}

.status-badge--in-progress {
  background: var(--mm-warning);
  color: #fff;
}

.status-badge--pending {
  background: var(--mm-text-tertiary);
  color: #fff;
}
</style>

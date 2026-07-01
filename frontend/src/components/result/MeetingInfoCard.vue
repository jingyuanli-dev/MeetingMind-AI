<script setup lang="ts">
import { computed } from 'vue'
import type { MeetingMinutes } from '../../types/meeting'
import {
  formatDateTime,
  formatDuration,
  formatMeetingTitle,
  formatParticipantDisplay,
  formatSceneType,
  inferHostName,
} from '../../utils/formatMeetingMeta'

const props = defineProps<{
  minutes: MeetingMinutes
}>()

const title = computed(() => formatMeetingTitle(props.minutes))
const host = computed(() => inferHostName(props.minutes.participants))
const meetingType = computed(
  () => props.minutes.type?.trim() || formatSceneType(props.minutes.scene_id),
)
</script>

<template>
  <el-card shadow="never" class="info-card">
    <h3 class="card-title">{{ title }}</h3>
    <dl class="meta-grid">
      <div class="meta-row">
        <dt>会议时间</dt>
        <dd>{{ formatDateTime(minutes.started) }}</dd>
      </div>
      <div class="meta-row">
        <dt>主持人</dt>
        <dd>{{ host }}</dd>
      </div>
      <div class="meta-row meta-row--full">
        <dt>参会人</dt>
        <dd>
          <template v-if="minutes.participants.length">
            <span
              v-for="(p, i) in minutes.participants"
              :key="i"
              class="participant"
            >
              {{ formatParticipantDisplay(p) }}
            </span>
          </template>
          <span v-else>—</span>
        </dd>
      </div>
      <div class="meta-row">
        <dt>会议时长</dt>
        <dd>{{ formatDuration(minutes.time) }}</dd>
      </div>
      <div class="meta-row">
        <dt>会议类型</dt>
        <dd>{{ meetingType }}</dd>
      </div>
    </dl>
  </el-card>
</template>

<style scoped>
.info-card {
  border: 1px solid var(--mm-border);
  border-radius: 8px;
  margin-bottom: 12px;
}

.info-card :deep(.el-card__body) {
  padding: 16px 20px;
}

.card-title {
  margin: 0 0 14px;
  font-size: 16px;
  font-weight: 600;
  color: var(--mm-title);
}

.meta-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px 24px;
  margin: 0;
}

.meta-row {
  display: flex;
  gap: 8px;
  font-size: 14px;
  line-height: 1.5;
}

.meta-row--full {
  grid-column: 1 / -1;
  flex-direction: column;
  gap: 4px;
}

.meta-row dt {
  flex-shrink: 0;
  min-width: 64px;
  margin: 0;
  color: var(--mm-text-secondary);
  font-weight: normal;
}

.meta-row dd {
  margin: 0;
  color: #333;
}

.participant {
  display: inline-block;
  margin-right: 12px;
  margin-bottom: 4px;
}

.participant::after {
  content: '；';
}

.participant:last-child::after {
  content: '';
}
</style>

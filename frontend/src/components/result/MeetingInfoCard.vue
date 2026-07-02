<script setup lang="ts">
import { computed } from 'vue'
import type { MeetingMinutes } from '../../types/meeting'
import {
  formatDateTime,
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
  <div class="info-modules">
    <section class="module-card">
      <header class="module-card__header">
        <span class="module-card__accent module-card__accent--info" />
        <h3 class="module-card__title">基础信息</h3>
      </header>
      <div class="module-card__body">
        <h4 class="meeting-title">{{ title }}</h4>
        <dl class="meta-grid">
          <div class="meta-row">
            <dt>会议时间</dt>
            <dd>{{ formatDateTime(minutes.started) }}</dd>
          </div>
          <div class="meta-row">
            <dt>主持人</dt>
            <dd>{{ host }}</dd>
          </div>
          <div class="meta-row">
            <dt>会议类型</dt>
            <dd>{{ meetingType }}</dd>
          </div>
        </dl>
      </div>
    </section>

    <section class="module-card">
      <header class="module-card__header">
        <span class="module-card__accent module-card__accent--participants" />
        <h3 class="module-card__title">参会人</h3>
      </header>
      <div class="module-card__body">
        <div v-if="minutes.participants.length" class="participant-list">
          <span
            v-for="(p, i) in minutes.participants"
            :key="i"
            class="participant-chip"
          >
            {{ formatParticipantDisplay(p) }}
          </span>
        </div>
        <p v-else class="empty-hint">—</p>
      </div>
    </section>
  </div>
</template>

<style scoped>
.info-modules {
  display: flex;
  flex-direction: column;
}

.meeting-title {
  margin: 0 0 14px;
  font-size: 17px;
  font-weight: 600;
  color: var(--mm-text-primary);
  line-height: 1.4;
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

.meta-row dt {
  flex-shrink: 0;
  min-width: 64px;
  margin: 0;
  color: var(--mm-text-secondary);
  font-weight: normal;
}

.meta-row dd {
  margin: 0;
  color: var(--mm-text-primary);
}

.participant-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.participant-chip {
  display: inline-block;
  padding: 3px 10px;
  background: var(--mm-card-bg);
  color: var(--mm-accent-participants);
  border: 1px solid var(--mm-accent-participants);
  border-radius: var(--mm-card-radius);
  font-size: 13px;
  line-height: 1.4;
}

.empty-hint {
  margin: 0;
  color: var(--mm-text-tertiary);
}
</style>

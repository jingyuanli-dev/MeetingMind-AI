<script setup lang="ts">
import type { MeetingMinutes } from '../../types/meeting'
import MeetingInfoCard from './MeetingInfoCard.vue'
import SummaryModules from './SummaryModules.vue'

defineProps<{
  minutes: MeetingMinutes
  isExtracting: boolean
}>()

const emit = defineEmits<{
  updateMinutes: [minutes: MeetingMinutes]
}>()
</script>

<template>
  <div class="summary-card-view summary-print-root">
    <MeetingInfoCard :minutes="minutes" />
    <SummaryModules
      :minutes="minutes"
      :is-extracting="isExtracting"
      @update-minutes="emit('updateMinutes', $event)"
    />
  </div>
</template>

<style scoped>
.summary-card-view {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding-top: 4px;
}
</style>

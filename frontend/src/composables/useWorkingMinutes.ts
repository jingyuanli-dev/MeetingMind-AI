import { ref, toRaw, watch } from 'vue'
import type { MeetingMinutes, MeetingStreamState } from '../types/meeting'

function clonePlain<T>(value: T): T {
  return JSON.parse(JSON.stringify(value))
}

function buildMinutesFromPartials(
  partials: MeetingStreamState['partials'],
  classifiedScene: MeetingStreamState['classifiedScene'],
): MeetingMinutes {
  return {
    scene_id: classifiedScene?.scene_id ?? 'general',
    participants: clonePlain(toRaw(partials.participants)),
    key_points: clonePlain(toRaw(partials.key_points)),
    todo_list: clonePlain(toRaw(partials.todo_list)),
    decisions: clonePlain(toRaw(partials.decisions)),
  }
}

export function useWorkingMinutes(state: MeetingStreamState) {
  const workingMinutes = ref<MeetingMinutes | null>(null)

  watch(
    () => [state.partials, state.minutes, state.status, state.classifiedScene] as const,
    () => {
      if (state.minutes) {
        workingMinutes.value = clonePlain(toRaw(state.minutes))
      } else if (state.status !== 'idle') {
        workingMinutes.value = buildMinutesFromPartials(state.partials, state.classifiedScene)
      } else {
        workingMinutes.value = null
      }
    },
    { deep: true, immediate: true },
  )

  function updateMinutes(minutes: MeetingMinutes) {
    workingMinutes.value = minutes
  }

  return { workingMinutes, updateMinutes }
}

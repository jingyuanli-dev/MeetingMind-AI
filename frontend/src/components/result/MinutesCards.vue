<script setup lang="ts">
import type { MeetingStreamState } from '../../types/meeting'

defineProps<{
  partials: MeetingStreamState['partials']
  isExtracting: boolean
}>()
</script>

<template>
  <div class="cards">
    <el-card shadow="hover" class="card">
      <template #header>参会人</template>
      <el-skeleton v-if="isExtracting && !partials.participants.length" :rows="2" animated />
      <p v-else-if="!partials.participants.length" class="placeholder">等待提取...</p>
      <ul v-else>
        <li v-for="(p, i) in partials.participants" :key="i">
          {{ p.name }}<span v-if="p.role"> · {{ p.role }}</span>
        </li>
      </ul>
    </el-card>

    <el-card shadow="hover" class="card">
      <template #header>讨论要点</template>
      <el-skeleton v-if="isExtracting && !partials.key_points.length" :rows="2" animated />
      <p v-else-if="!partials.key_points.length" class="placeholder">等待提取...</p>
      <ul v-else>
        <li v-for="(k, i) in partials.key_points" :key="i">
          <strong v-if="k.topic">{{ k.topic }}：</strong>{{ k.point }}
        </li>
      </ul>
    </el-card>

    <el-card shadow="hover" class="card">
      <template #header>待办事项</template>
      <el-skeleton v-if="isExtracting && !partials.action_items.length" :rows="2" animated />
      <p v-else-if="!partials.action_items.length" class="placeholder">等待提取...</p>
      <ul v-else>
        <li v-for="(a, i) in partials.action_items" :key="i">
          {{ a.description }}
          <span v-if="a.owner"> · {{ a.owner }}</span>
          <span v-if="a.due_date"> · {{ a.due_date }}</span>
        </li>
      </ul>
    </el-card>

    <el-card shadow="hover" class="card">
      <template #header>决策</template>
      <el-skeleton v-if="isExtracting && !partials.decisions.length" :rows="2" animated />
      <p v-else-if="!partials.decisions.length" class="placeholder">等待提取...</p>
      <ul v-else>
        <li v-for="(d, i) in partials.decisions" :key="i">
          {{ d.decision }}
          <el-tag size="small" class="tag">{{ d.status }}</el-tag>
        </li>
      </ul>
    </el-card>
  </div>
</template>

<style scoped>
.cards {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}
.card ul {
  margin: 0;
  padding-left: 18px;
}
.placeholder {
  color: #aaa;
  margin: 0;
}
.tag {
  margin-left: 8px;
}
</style>

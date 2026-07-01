<script setup lang="ts">
const props = defineProps<{
  stage: { name: string; progress: number } | null
  classifiedScene: { scene_id: string; confidence?: number } | null
}>()

const stageLabels: Record<string, string> = {
  asr: '语音转写',
  preprocessing: '预处理',
  classifying: '场景分类',
  extracting: '结构化提取',
  validating: '校验合并',
}
</script>

<template>
  <div v-if="stage" class="stage-progress">
    <div class="label">
      {{ stageLabels[stage.name] ?? stage.name }}
      <span v-if="classifiedScene" class="scene">
        · {{ classifiedScene.scene_id }}
        <template v-if="classifiedScene.confidence != null">
          ({{ Math.round(classifiedScene.confidence * 100) }}%)
        </template>
      </span>
    </div>
    <el-progress :percentage="stage.progress" :stroke-width="10" />
  </div>
</template>

<style scoped>
.stage-progress {
  margin-bottom: 20px;
}
.label {
  margin-bottom: 8px;
  font-size: 14px;
}
.scene {
  color: #409eff;
}
</style>

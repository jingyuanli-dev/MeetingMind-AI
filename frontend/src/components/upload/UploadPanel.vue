<script setup lang="ts">
import { ref } from 'vue'
import VoiceUploadTab from './VoiceUploadTab.vue'
import DocUploadTab from './DocUploadTab.vue'
import type { SceneOption } from '../../types/meeting'

const emit = defineEmits<{
  submit: [file: File, scene?: SceneOption]
}>()

const activeTab = ref('voice')
const scene = ref<SceneOption>('')

const sceneOptions = [
  { label: '自动识别', value: '' },
  { label: '项目进度例会', value: 'progress_sync' },
  { label: '技术评审会', value: 'tech_review' },
  { label: '通用会议', value: 'general' },
]

function onSubmit(file: File) {
  emit('submit', file, scene.value || undefined)
}
</script>

<template>
  <el-card shadow="never" class="upload-panel">
    <template #header>上传会议材料</template>

    <el-select v-model="scene" placeholder="场景选择" class="scene-select">
      <el-option
        v-for="opt in sceneOptions"
        :key="opt.value"
        :label="opt.label"
        :value="opt.value"
      />
    </el-select>

    <el-tabs v-model="activeTab" class="tabs">
      <el-tab-pane label="语音上传" name="voice">
        <VoiceUploadTab @submit="onSubmit" />
      </el-tab-pane>
      <el-tab-pane label="文档上传" name="doc">
        <DocUploadTab @submit="onSubmit" />
      </el-tab-pane>
    </el-tabs>
  </el-card>
</template>

<style scoped>
.upload-panel {
  height: 100%;
}
.scene-select {
  width: 100%;
  margin-bottom: 16px;
}
</style>

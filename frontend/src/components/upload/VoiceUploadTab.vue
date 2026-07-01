<script setup lang="ts">
import { ref } from 'vue'
import type { UploadFile, UploadInstance } from 'element-plus'

const emit = defineEmits<{ submit: [file: File] }>()

const uploadRef = ref<UploadInstance>()
const selected = ref<File | null>(null)

function onChange(file: UploadFile) {
  selected.value = file.raw ?? null
}

function onSubmit() {
  if (selected.value) emit('submit', selected.value)
}

function onExceed() {
  uploadRef.value?.clearFiles()
}
</script>

<template>
  <div>
    <p class="hint">支持 .mp3 / .wav / .m4a</p>
    <el-upload
      ref="uploadRef"
      drag
      :auto-upload="false"
      :limit="1"
      accept=".mp3,.wav,.m4a"
      @change="onChange"
      @exceed="onExceed"
    >
      <div class="el-upload__text">拖拽或点击选择语音文件</div>
    </el-upload>
    <el-button type="primary" :disabled="!selected" @click="onSubmit" class="submit-btn">
      开始生成纪要
    </el-button>
  </div>
</template>

<style scoped>
.hint {
  color: #888;
  font-size: 13px;
  margin-bottom: 12px;
}
.submit-btn {
  margin-top: 16px;
  width: 100%;
}
</style>

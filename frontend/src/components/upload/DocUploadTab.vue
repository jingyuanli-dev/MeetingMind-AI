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
</script>

<template>
  <div>
    <p class="hint">支持 .txt / .srt 转写文档，需包含说话人（如 李明：发言内容）；.srt 可保留时间轴</p>
    <el-upload
      ref="uploadRef"
      drag
      :auto-upload="false"
      :limit="1"
      accept=".txt,.srt"
      @change="onChange"
    >
      <div class="el-upload__text">拖拽或点击选择转写文件</div>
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


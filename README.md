# MeetingMind-AI

AI 驱动的会议纪要生成 MVP：上传语音或转写文档，通过 WebSocket 流式返回结构化纪要。

## 快速开始

### 后端

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate   # Windows
pip install -r requirements.txt
copy ..\.env.example ..\.env   # 可选，测试用 mock 无需 API Key
uvicorn app.main:app --reload --port 8000
```

### 前端

```bash
cd frontend
npm install
npm run dev
```

浏览器打开 http://localhost:5173

### 测试

```bash
cd backend
set ASR_PROVIDER=mock
pytest -v
```

## 项目结构

- `backend/` — FastAPI 后端（REST 上传 + WebSocket 流式推送 + Pipeline）
- `frontend/` — Vue 3 单页应用
- `data/mock_transcripts/` — 验收用 mock 转写文本
- `docs/` — 设计文档（architecture / api-spec / ui-spec / pipeline-design）

## 环境变量

见 `.env.example`。测试环境设置 `ASR_PROVIDER=mock` 启用 MockASR / MockLLM，无需 OpenAI API Key。

## 端到端流程

1. 前端 POST `/api/meetings/upload` 上传文件，获得 `meeting_id`
2. 连接 WS `/ws/meetings/{meeting_id}` 订阅进度与纪要
3. 后端 Pipeline：预处理 → 场景分类 → 四路提取 → 合并校验
4. 前端收到 `complete` 事件后可导出 JSON

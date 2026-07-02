# MeetingMind-AI

AI 驱动的会议纪要生成 MVP：上传会议转写文档（.txt / .srt），通过 WebSocket 流式返回结构化纪要。

## Docker 部署（推荐）

```bash
copy .env.example .env   # 可选；默认 LLM_PROVIDER=mock 无需 API Key
docker-compose up --build
```

浏览器打开 http://localhost:5173（前端经 Nginx 反代 `/api`、`/ws` 至后端）。

| 服务 | 端口 | 说明 |
| --- | --- | --- |
| frontend | 5173 | Vue 静态资源 + API/WS 反代 |
| app | 8000 | FastAPI 后端（可直接调试 API） |

数据与日志目录挂载至项目根目录：

- `./data` → 容器 `/data`（mock 转写、上传文件）
- `./log` → 容器 `/log`

生产环境在 `.env` 中填入 `OPENROUTER_API_KEY`，并按需设置 `OPENAI_BASE_URL`、`OPENAI_MODEL`；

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
set LLM_PROVIDER=mock
pytest -v
```

## 项目结构

- `backend/` — FastAPI 后端（REST 上传 + WebSocket 流式推送 + Pipeline）
- `frontend/` — Vue 3 单页应用
- `data/mock_transcripts/` — 验收用 mock 转写文本
- `docs/` — 设计文档（architecture / api-spec / ui-spec / pipeline-design）

## 环境变量

见 `.env.example`。测试环境设置 `LLM_PROVIDER=mock` 启用 MockLLM，无需 OpenAI API Key。

## 端到端流程

1. 前端 POST `/api/meetings/upload` 上传文件，获得 `meeting_id`
2. 连接 WS `/ws/meetings/{meeting_id}` 订阅进度与纪要
3. 后端 Pipeline：预处理 → 场景分类 → 统一 JSON 提取 → 合并校验
4. 前端收到 `complete` 事件后可导出 JSON


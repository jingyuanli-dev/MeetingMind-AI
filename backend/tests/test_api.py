import os
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ["LLM_PROVIDER"] = "mock"

from app.main import app  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
MOCK_TXT = ROOT / "data" / "mock_transcripts" / "progress_sync.txt"


@pytest.fixture
def client():
    return TestClient(app)


def test_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_invalid_file_type(client):
    resp = client.post(
        "/api/meetings/upload",
        files={"file": ("bad.pdf", BytesIO(b"x"), "application/pdf")},
    )
    assert resp.status_code == 400
    body = resp.json()
    assert body["detail"]["code"] == "invalid_file_type"


def test_upload_and_ws_flow(client):
    content = MOCK_TXT.read_bytes()
    upload_resp = client.post(
        "/api/meetings/upload",
        files={"file": ("progress_sync.txt", content, "text/plain")},
    )
    assert upload_resp.status_code == 200
    meeting_id = upload_resp.json()["meeting_id"]

    with client.websocket_connect(f"/ws/meetings/{meeting_id}") as ws:
        events = []
        for _ in range(100):
            msg = ws.receive_json()
            events.append(msg)
            if msg["event"] in ("complete", "error"):
                break

        assert any(e["event"] == "complete" for e in events), events
        llm_deltas = [e for e in events if e["event"] == "llm_delta"]
        assert llm_deltas, events
        assert all("kind" in e["payload"] for e in llm_deltas), llm_deltas
        assert any(e["payload"]["kind"] == "reasoning" for e in llm_deltas), llm_deltas
        assert any(e["payload"]["kind"] == "output" for e in llm_deltas), llm_deltas
        complete = next(e for e in events if e["event"] == "complete")
        assert complete["payload"]["minutes"]["scene_id"] == "progress_sync"



def test_upload_srt_and_ws_flow(client):
    content = (ROOT / "data" / "mock_transcripts" / "project.srt").read_bytes()
    upload_resp = client.post(
        "/api/meetings/upload",
        files={"file": ("project.srt", content, "application/x-subrip")},
    )
    assert upload_resp.status_code == 200
    meeting_id = upload_resp.json()["meeting_id"]

    with client.websocket_connect(f"/ws/meetings/{meeting_id}") as ws:
        events = []
        for _ in range(100):
            msg = ws.receive_json()
            events.append(msg)
            if msg["event"] in ("complete", "error"):
                break

        assert any(e["event"] == "complete" for e in events), events

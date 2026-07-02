import json

from app.agent.error_log import log_pipeline_error


def test_log_pipeline_error_writes_failed_issues(tmp_path, monkeypatch):
    monkeypatch.setattr("app.agent.error_log.LOG_DIR", tmp_path)
    monkeypatch.setattr("app.agent.error_log._CONFIGURED", False)

    log_pipeline_error(
        "meeting-123",
        "pipeline_failed",
        "Schema 校验失败",
        {
            "field": "decisions",
            "failed_issues": [
                {
                    "field": "decisions",
                    "rule": "required",
                    "message": "decisions 不能为空",
                    "index": None,
                }
            ],
        },
    )

    log_text = (tmp_path / "error.log").read_text(encoding="utf-8")
    payload = json.loads(log_text.split(" | ", 1)[1])
    assert payload["meeting_id"] == "meeting-123"
    assert payload["code"] == "pipeline_failed"
    assert payload["details"]["failed_issues"][0]["field"] == "decisions"

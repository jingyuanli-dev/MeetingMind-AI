import pytest

from app.services.llm_client import MockLLM


@pytest.mark.asyncio
async def test_mock_llm_dual_channel():
    llm = MockLLM()
    deltas: list[tuple[str, str, str]] = []

    def on_delta(label: str, kind: str, delta: str) -> None:
        deltas.append((label, kind, delta))

    result = await llm.chat_json(
        "场景分类",
        "今天站会讨论了 sprint 进度",
        on_delta=on_delta,
        label="classify",
    )

    assert isinstance(result, dict)
    assert result.get("scene_id") == "progress_sync"

    kinds = [kind for _, kind, _ in deltas]
    assert "reasoning" in kinds
    assert "output" in kinds

    reasoning_indices = [i for i, (_, k, _) in enumerate(deltas) if k == "reasoning"]
    output_indices = [i for i, (_, k, d) in enumerate(deltas) if k == "output" and d]
    assert reasoning_indices
    assert output_indices
    assert min(reasoning_indices) < min(output_indices)

    reasoning_text = "".join(d for _, k, d in deltas if k == "reasoning")
    output_text = "".join(d for _, k, d in deltas if k == "output")
    assert reasoning_text
    assert output_text
    assert "【分析】" not in output_text

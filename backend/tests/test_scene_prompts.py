from app.agent_presets.prompts import get_field_isolation, get_reduce_dedup, get_scene_prompt


def test_get_field_isolation():
    prompt = get_field_isolation()
    assert "三层字段强制隔离" in prompt
    assert "归属判定" in prompt
    assert "正反例" in prompt


def test_get_reduce_dedup():
    prompt = get_reduce_dedup()
    assert "key_points" in prompt
    assert "todo_list" in prompt
    assert "decisions" in prompt
    assert "统一 topic" in prompt


def test_get_scene_prompt_general():
    prompt = get_scene_prompt("general")
    assert "key_points" in prompt
    assert "静态最终结果" in prompt
    assert "四数组均衡提取" not in prompt


def test_get_scene_prompt_tech_review():
    prompt = get_scene_prompt("tech_review")
    assert "proposed" in prompt
    assert "confirmed" in prompt
    assert "decisions` **非空**" in prompt
    assert "技术最终定案" in prompt


def test_get_scene_prompt_progress_sync():
    prompt = get_scene_prompt("progress_sync")
    assert "todo_list" in prompt
    assert "阻塞" in prompt
    assert "项目静态定案" in prompt


def test_get_scene_prompt_unknown_falls_back_to_general():
    prompt = get_scene_prompt("unknown_scene")
    general = get_scene_prompt("general")
    assert prompt == general
    assert "key_points" in prompt
    assert "静态最终结果" in prompt

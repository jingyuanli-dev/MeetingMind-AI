from app.agent_presets.prompts import get_scene_prompt


def test_get_scene_prompt_general():
    prompt = get_scene_prompt("general")
    assert "key_points" in prompt
    assert "四数组均衡提取" in prompt


def test_get_scene_prompt_tech_review():
    prompt = get_scene_prompt("tech_review")
    assert "proposed" in prompt
    assert "confirmed" in prompt
    assert "decisions` **非空**" in prompt


def test_get_scene_prompt_progress_sync():
    prompt = get_scene_prompt("progress_sync")
    assert "todo_list" in prompt
    assert "阻塞" in prompt


def test_get_scene_prompt_unknown_falls_back_to_general():
    prompt = get_scene_prompt("unknown_scene")
    general = get_scene_prompt("general")
    assert prompt == general
    assert "key_points" in prompt
    assert "四数组均衡提取" in prompt

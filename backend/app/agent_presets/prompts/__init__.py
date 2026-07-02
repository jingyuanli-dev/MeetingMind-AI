from importlib.resources import files

_PROMPTS_PKG = files("app.agent_presets.prompts")


def get_scene_prompt(scene_id: str) -> str:
    path = _PROMPTS_PKG / f"{scene_id}.md"
    if not path.is_file():
        path = _PROMPTS_PKG / "general.md"
    return path.read_text(encoding="utf-8").strip()

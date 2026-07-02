from importlib.resources import files

_PROMPTS_PKG = files("app.agent_presets.prompts")


def get_scene_prompt(scene_id: str) -> str:
    path = _PROMPTS_PKG / f"{scene_id}.md"
    if not path.is_file():
        path = _PROMPTS_PKG / "general.md"
    return path.read_text(encoding="utf-8").strip()


def get_field_isolation() -> str:
    return (_PROMPTS_PKG / "field_isolation.md").read_text(encoding="utf-8").strip()


def get_reduce_dedup() -> str:
    return (_PROMPTS_PKG / "reduce_dedup.md").read_text(encoding="utf-8").strip()


def get_deadline_rules(reference_date: str) -> str:
    template = (_PROMPTS_PKG / "deadline_rules.md").read_text(encoding="utf-8").strip()
    return template.replace("{reference_date}", reference_date)

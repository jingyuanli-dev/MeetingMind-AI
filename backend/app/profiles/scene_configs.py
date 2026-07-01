from pydantic import BaseModel


class OutputProfile(BaseModel):
    require_decisions: bool = False
    min_action_items: int = 0
    emphasize_blockers: bool = False
    decision_status_distinction: bool = False


class SceneConfig(BaseModel):
    scene_id: str
    prompt_template: str
    output_profile: OutputProfile


SCENE_CONFIGS: dict[str, SceneConfig] = {
    "progress_sync": SceneConfig(
        scene_id="progress_sync",
        prompt_template="聚焦项目进度、阻塞项、待办与站会结论。",
        output_profile=OutputProfile(
            emphasize_blockers=True,
            min_action_items=1,
        ),
    ),
    "tech_review": SceneConfig(
        scene_id="tech_review",
        prompt_template="聚焦技术方案对比、架构决策，区分提议与已定结论。",
        output_profile=OutputProfile(
            require_decisions=True,
            decision_status_distinction=True,
        ),
    ),
    "general": SceneConfig(
        scene_id="general",
        prompt_template="通用会议纪要，四块内容均衡提取。",
        output_profile=OutputProfile(),
    ),
}


def get_scene_config(scene_id: str) -> SceneConfig:
    return SCENE_CONFIGS.get(scene_id, SCENE_CONFIGS["general"])

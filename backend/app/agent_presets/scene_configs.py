from pydantic import BaseModel

from app.agent_presets.output_profile import OutputProfile, get_output_profile


class SceneConfig(BaseModel):
    scene_id: str
    output_profile: OutputProfile


def get_scene_config(scene_id: str) -> SceneConfig:
    return SceneConfig(
        scene_id=scene_id,
        output_profile=get_output_profile(scene_id),
    )

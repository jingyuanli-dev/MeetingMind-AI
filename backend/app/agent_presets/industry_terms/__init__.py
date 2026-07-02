from app.agent_presets.industry_terms import software_dev

INDUSTRY_MODULES = {
    "software_dev": software_dev,
}


def get_prompt_addon(industry: str) -> str:
    module = INDUSTRY_MODULES.get(industry)
    if module is None:
        raise NotImplementedError(f"Industry {industry} not implemented")
    return (
        f"行业术语：{module.TERMS}。\n"
        f"常见角色：{module.ROLES}。\n"
        f"{module.TODO_PATTERN}"
    )

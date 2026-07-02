TERMS = "阻塞项、联调、上线、回滚、PR、Review、sprint、站会"
ROLES = "产品经理、前端、后端、测试、运维、架构师"


def get_prompt_addon(industry: str) -> str:
    if industry != "software_dev":
        raise NotImplementedError(f"Industry {industry} not implemented")
    return (
        f"行业术语：{TERMS}。\n"
        f"常见角色：{ROLES}。\n"
        "待办模式：识别「谁 + 什么时候 + 做什么」。"
    )

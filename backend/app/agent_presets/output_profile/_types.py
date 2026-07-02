from pydantic import BaseModel


class OutputProfile(BaseModel):
    require_decisions: bool = False
    min_todo_items: int = 0
    emphasize_blockers: bool = False
    decision_status_distinction: bool = False

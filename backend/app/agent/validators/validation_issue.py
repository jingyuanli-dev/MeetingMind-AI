from dataclasses import dataclass
from typing import Literal

ValidationField = Literal["participants", "key_points", "todo_list", "decisions", "unknown"]
ValidationSeverity = Literal["error", "warning"]


@dataclass(frozen=True)
class ValidationIssue:
    field: ValidationField
    rule: str
    message: str
    index: int | None = None
    severity: ValidationSeverity = "error"

    def format_hint(self) -> str:
        loc = f"{self.field}[{self.index}]" if self.index is not None else self.field
        return f"{loc} ({self.rule}): {self.message}"

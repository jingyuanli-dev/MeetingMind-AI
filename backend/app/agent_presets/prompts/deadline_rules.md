## 截止日期规范（todo_list.deadline）

基准日期（「今天」= {reference_date}）

- 有具体时间：YYYY-MM-DD HH:mm（24 小时制，如 2026-07-02 18:00）
- 仅有日期：YYYY-MM-DD
- 「今天/today」→ 基准日期；「明天/tomorrow」→ 基准日期 +1 天；「后天」→ +2 天
- 「本周X/下周X」须换算为具体 YYYY-MM-DD（X 为周一至周日）
- 「上午/morning」→ 12:00；「下午/afternoon」→ 18:00
- 禁止中英混写（如「今天 afternoon」「today 20:00」应写成 YYYY-MM-DD HH:mm）
- 无法从原文确定日期/时间 → null（禁止猜测）

## 候选合并与字段内去重（在完整转写语境下执行）

### key_points
- 合并语义相同的讨论要点，保留信息更完整的一条
- 统一 topic 命名（同义标签如「技术风险」「风险点」合并为一种）
- 同 topic 下允许多条**不同**要点；禁止同义复述

### todo_list
- 合并同一可执行任务的重复项（task 语义相同则合并为一条）
- 对齐 owner：同一任务只保留一个负责人；冲突时以全文为准
- 合并 deadline：取更明确或更早的日期

### decisions
- 合并表述不同但结论相同的决策
- 同一议题勿同时保留 proposed 与 confirmed 的重复表述；以全文时序取最终状态
- 剔除含执行动作、负责人、截止时间的条目（应归入 todo_list）

### participants
- 按 name 去重，合并 role、department 信息

### 跨字段
- 遵守三层字段隔离：讨论过程 → key_points，静态定论 → decisions，落地动作 → todo_list
- 同一事实只保留在一个字段中；同一 original_content 不得跨字段重复

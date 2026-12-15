# 显式数值视图：CPU 候选及覆盖审计

## 问题与选择

最新标题配对中，`60 km2` 和 `#10` 不符合旧严格 number 契约。这是刻意拒绝混合文本的既定行为，不能通过删掉非数字字符来修复：日期、比分、区间或多单位值也会被误解释。空证据仍可能是合法空集，不能统一作为执行失败，或一律替换为某个答案。

新增 `tableqa/numeric_views.py` 的独立入口 `execute_numeric_view(state, operation)`：仍用四个公开操作名，仅 sortby、filter、extreme 可显式增加 numeric_view 参数。默认协议仍拒绝该字段，旧 number、R2 提示、训练数据、第四章和默认配置未改。本次没有 GPU 队列、权重训练或新模型调用。

## 格式与行为

```json
{"op":"Groupby_or_sortby_column","mode":"sortby","column":"c2","type":"number","descending":true,"numeric_view":{"kind":"unit_suffix","unit":"km2"}}
```

```json
{"op":"Select_key_rows","mode":"filter","column":"c3","cmp":"is_number","type":"number","numeric_view":{"kind":"hash_rank"}}
```

- unit_suffix：完整数字、空白、声明的字面单位；允许集合含 m/km/cm/mm、m2/km2/m²/km²、kg/g/mg、s/ms/min/h、Hz/kHz/MHz/GHz。不换算、不猜单位、不把 `m2` 与 `m²` 自动当同一种输入。比较常量为该声明单位下的裸数字。
- hash_rank：完整 `#` 加正整数。名称、脚注、年份范围、比分、双单位、裸数字均不自动解释为排名。
- 排序和极值遇到非法单元格整体失败并回滚；不静默跳行。is_number 是显式检测，逐条记录解析成功与失败原因。
- 单次执行使用内部数值键，结果保留原值、列 ID、行 ID 和来源；并列极值全保留、不复活已删行。审计记录原字符跨度、来源单元格和实际 Decimal 值。

格式正确不证明模型选对列、单位或题意范围；不是链监督批准。现已提供独立模型协议和真实调用接口，但只执行了 CPU 替身验收，尚无 GPU 冻结包或提分结果。

## 真实训练侧审计

`scripts/audit_numeric_views.py` 先校验既有官方 WikiTQ 4096 训练来源哈希，再向 profile 函数仅传表，不传题目、参考答案、历史预测或得分。按内容指纹合并为 1125 表（原来源有 1126 表 ID，其中存在同内容别名）。完整保留所有表，48 表至少有一个可匹配单元格，54 列至少部分匹配，20 列由同一格式覆盖全部行，共 491 个匹配单元格。

输出：`runs/numeric-views-train-audit-20261127/verification.json` 与 cases.jsonl。这里的计数是格式覆盖，不是可改对题数、语义合格率或评测成绩；覆盖有限，不足以解释整体低分。

两个已知训练表的研究者手写 CPU 见证在 capability-witnesses.json：面积列的数值极值选择 Lake Bafa；October 7 行的 #10 在显式 hash_rank 检测下保留。没有模型自行生成这些新参数，没有重新 QA，也没有把它们计作改对题。

## 验收与后续

新增 7 项测试覆盖字典序反例、数值并列、原值和 lineage 保留、失败回滚、空表非法参数、范围/混合单位/脚注拒绝、局部匹配不等于整列支持、旧协议拒绝和删行隔离。全回归 741 项，734 通过、7 可选跳过，日志 `runs/numeric-views-full-tests-20261127.log`。

空证据问题仍需区分计划遗漏与合法空集，暂不加入统一硬拦截。独立四集成绩保持，整体准确率目标尚未达到。

## 独立模型接口与新来源预检

新增 `four-types-numeric-view-v1`，仅该版本接受 numeric_view；旧 v2、行 ID 和相邻协议继续拒绝。`numeric_view_pipeline.py` 复用真实规划、执行回滚、同题一次共享修复和原 R2 QA 表示；模型选择公开操作及格式参数，执行器记录 numeric_view_audit，QA 从原操作重放。prepare/answer 绑定公开题目、表、标题、任务及完整方法身份，换参考不改变消息，跨题或跨配置拒绝。没有新增模型摘要、第五操作或训练链批准。

`run_r2_training_pilot.pipeline` 增加显式 numeric-view-train-pilot-v1 分派，验证入口检查新方法/来源身份并重放完整数值审计。条件声明提示按新协议展示格式参数。旧提示常量和默认配置不变。

`scripts/prepare_numeric_view_pair.py` 先排除此前原百题、Wiki QA512、relative 百题、title 百题及既有评测表 ID/结构/cell-bag 指纹，再按 seed `numeric-view-new-train-pair-20261127` 身份哈希从 1352 个可选来源固定 100 题/92 表。选择不使用题型、答案、格式或长度，之后才查看预算与格式覆盖。

真实保留 32B tokenizer 预检：基线首轮最长 3597、候选 3961 token，两组各 2 题超过 3584；不删题、不截断或重选。200 次计划替身和 200 次 QA 替身全部走实际入口，首轮公开题表数据除协议版本外相同，完整表 fixture 的 QA 消息逐字相同。真实模型生成 0。

新百题中仅 2 个来源表包含部分格式匹配，0 个来源含整列单一格式覆盖；这不代表绝对没有可用子域，但不足以支持把它作为当前主要提分方向，且更长提示会增加输入成本。本轮不启动 GPU、不换一批题来提高适用率，也不缩短既定提示重新调这批题。当前候选保留为有边界的备用能力。

本轮新增 7 项真实接口测试，全回归 748 项中 741 通过、7 可选跳过，`runs/numeric-view-runtime-full-tests-20261127.log`。新来源、消息/token 哈希、隔离与方法配置位于 `runs/numeric-view-pair-cpu-20261127`。没有服务器预检、GPU 冻结/队列或新准确率；不把 CPU 接口完成当作模型已使用该能力。

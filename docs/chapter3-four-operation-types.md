# 第三章四类操作接口

2026-11-12 修订：第三章限定四类操作，模型按需选择、重复和排列；第四章保留独立长表查询协议。当前新实验默认版本为 `four-types-v2`。

## 当前语义：表格准备 → 行级摘要 → QA

用户说明的第四类操作用于把问题、表头与每一关键行的值转换成文本证据。v2 已将这一步与最终回答分开，详见[行级摘要与 QA](chapter3-row-abstract-qa.md)。

| 类型 | 参数 | 执行职责 |
|---|---|---|
| `Delete_unrelated_column` | `keep_columns` 为保留列 ID 列表 | 删除其余列，保留后续计算依赖 |
| `Groupby_or_sortby_column` | `mode: sortby` 加 column/type/descending；或 `mode: groupby` 加 by/aggregations | 排序或 count/sum/mean/min/max 聚合；空 by 表示全局聚合 |
| `Select_key_rows` | `mode: filter` 加 column/cmp/value/type；first/last 加 n；extreme 加 column/which | 筛选、按当前顺序取行或保留全部并列极值 |
| `Generate_key_rows_abstract` | 默认无额外参数；可列出与当前列完全一致且同顺序的 columns | 结束表格准备，触发全部关键行的文本描述；不接受 value、assert 或最终答案 |

筛选 is_null/is_number 不需要 value；其余比较需要。反馈依赖用布尔 requires_feedback，必须开始新块。未知字段、错误参数、旧原子名和第五类操作均拒绝。独立 derive 不属于四类池。

```json
{
  "operations": [
    {"op":"Select_key_rows","mode":"filter","column":"c0","cmp":"eq","value":2023,"type":"number"},
    {"op":"Select_key_rows","mode":"extreme","column":"c2","which":"max"},
    {"op":"Generate_key_rows_abstract"}
  ]
}
```

上例只完成表格准备。之后摘要模型按每行的表头和值生成描述，再由 QA 模型读取问题与描述回答。三步链包含两次 Select_key_rows，符合四类按需组合。fixed 是独立固定四步对照，动态组不要求四类各执行一次。

## 版本与默认入口

| 版本 | 第四类含义 | 使用方式 |
|---|---|---|
| `four-types-v2` | 逐行文本证据，后续独立 QA | 当前 declare3/predict3、通用 predict/build-records、manifest、样例配置与 demo 的默认 |
| `four-types-v1` | 原先映射 answer，直接读出／断言／终止 | 显式选择后仅作旧协议回放，不称为行级摘要实现 |
| `atomic-v6` | project/filter/sort 等原子协议 | 显式选择进行历史回放 |

低层 Settings、system_prompt、build_records、state_cost_partition 保留原子缺省以兼容旧脚本；直接调用库开始新版实验需显式传 `operation_protocol="four-types-v2"`。teacher_prediction 默认 v2。

v2 默认每次摘要只见一行（summary_batch_size=1），最多64次摘要调用，包含摘要修复尝试。可显式调整批次大小与预算；超限报错，不能截断未处理的行。QA 和计划／摘要共享整题修复预算。

## 训练、重放与记录

- 模型只在计划阶段输出四类 operations。`operation_chain` 保存公开名称，`operations` 与 trace 保存实际执行算子；v2 的第四类内部请求为 abstract，标记准备完成而不是 answered。
- `row_abstracts` 保存逐行文本、来源字段／单元格与审计信息；`generation_trace` 保存 plan、row_abstracts、qa 三阶段实际消息、原回复、失败和接受状态。
- 最终 QA 的 answer 不作为第五种表格算子；数值统计仍可在前面的程序操作中执行。QA 从文本作出的结论不等于程序断言证明的真值。
- v2 build-records 必须提供完整预测，不能仅给一串操作。编译前重建摘要／QA可见输入并精确重放，成功阶段成为 plan、row_abstracts、qa 三类监督。只有 qa 为 answer 损失类型。
- 旧轨迹不能仅替换协议名或把 answer 改成 abstract 就用于新版训练；需要真实生成摘要及 QA 回复。源协议和候选哈希保存在编译记录中。
- 新旧协议目标不能混训。自由文本批准绑定完整预测，包含摘要与最终答案；修改摘要后原批准失效。
- 分块优化只计算表格准备阶段的 token 代理；在线总成本另包含全部摘要与 QA 调用。不同分块对照必须保持摘要／QA监督相同。

## 验证边界

v1 的19项回归继续以显式版本运行；v2 使用 tests/test_row_abstract_qa.py 检查阶段隔离、行和值覆盖、回滚／修复、来源、训练闭环与成本。程序可检查字段和值的表面覆盖以及未见数值，不能自动证明自由文本关系完全忠实，故保留 semantic_correctness=not_proven。

旧60题开发分数、94个候选AI审核和第四章v6采集结果仍属于各自冻结版本。工程测试及两个合成题接线检查均不证明真实数据集准确率提升。

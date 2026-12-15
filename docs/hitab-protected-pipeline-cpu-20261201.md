# 首次投影元数据保护：真实推理接口及新来源CPU预检

## 已完成的改动

新增`tableqa/hitab_protected_pipeline.py`，独立方法`hitab-protected-first-projection-two-stage-v1`。仍由模型按需组合四类公开操作，正常两轮规划加一轮原QA，全题共享一次修复、最多四次调用。没有模型摘要、第五种操作或默认回退。

首轮真实消息事先声明：程序仅保护两列派生结构元数据，模型仍显式选择原表必要左轴、条件及度量列；遗漏原表必要左轴仍报出实际缺少的列ID。首次投影以后继续使用原严格操作语义，不自动补列或恢复删行。

准备记录同时保存模型原始`requested_operation_chain`和实际执行的`operation_chain`/原子操作，另记`projection_binding`中的requested/effective列、源表hash、新契约版本及首轮边界。不会把编译后的操作冒充模型原始输出，也不会重新计分旧v2。

QA先用已记录响应重新生成每次规划/修复消息，真实执行各阶段事务，再比对原始请求、实际操作、审计、trace、state_signature、evidence和非时间账本。篡改消息、请求、方法、来源或修复计数都不能绕过重放。阶段边界按真实两轮分别重放，合法的数据轮首步反馈标记不会被误当成同一块中途反馈而拦截。相同证据继续使用原HiTab QA消息。

`scripts/run_r2_training_pilot.py`新增显式`hitab-protected-projection-train-study-v1`分派，严格限制HiTab train100；selected保留旧选列基线，catalog_only/nodes走新方法，调用上限均4。正式verify比较原始请求/实际链/首轮审计，不只比较最终答案。旧方法预算未增加。

## 完整回复schema检查

初版CPU目录`runs/hitab-protected-study-cpu-20261201`已完成400对接口预检，但静态检查发现其schema仅描述单个投影对象，外层`operations`数组仍可能被误解。没有为这个初版启动GPU。

当前消息使用完整JSON回复schema：最外层仅有operations数组，首步为投影；nodes组才允许可选第二步节点操作。列ID枚举来自本表，不提供固定c0/c1答案示例。schema只是模型可见接口说明，不是约束解码器；执行时仍使用严格解析和真实校验。

修正后新目录`runs/hitab-protected-study-cpu-v2-20261201`，保留初版原件。逐题证明来源/路径fixture未变，300条首轮消息改变，其他900个阶段消息/token结果保持。新目录400对再次按真实批量入口及实际tokenizer完成核验，不沿用初版凭证。catalog_only/nodes除回复schema的一步/可选两步差异外，公开目录数据相同，未声称整个payload逐字相同。

## 固定新训练来源

按seed `hitab-protected-projection-fresh-train-20261201`的身份哈希取100题、91表ID/91原结构，样本hash：

`d2fc50f05d30c79cd58c389c17ba12088a69c7c3218996eaa403314fb655407f`

5208条隔离注册记录（含重复来源，不是独立训练样本数），剩余825条候选；排除原512/4096训练研究、全部官方dev表、既有开发/确认及两批schema研究表、刚完成的节点v1/v2同批研究表。先按ID、表ID、结构及cell-bag隔离，再固定哈希取题，不按题面、参考、长度或分数选题。禁用来源官方ID/表/原指纹实际核验，100入选题重新从已认证官方raw重建。

通用select_sources结果中的`official_source_authenticity_verified_here=false`描述选题函数自身的职责；来源重建证据另在runtime-entry-verification中，不把该标记改写成已经做过的官方评分。

## 实际token预算（输入3584）

| CPU fixture阶段 | selected | catalog_only | nodes |
|---|---:|---:|---:|
| 首轮最大token / 超限数 | 3072 / 0 | 4121 / 2 | 4287 / 2 |
| 保留整表数据轮最大 / 超限数 | 8268 / 72 | 8403 / 73 | 8529 / 75 |
| 相同整表证据QA最大 / 超限数 | 7699 / 63 | 7699 / 63 | 7699 / 63 |

研究者按坐标选首个最长左路径的nodes fixture：数据轮4346 / 2超限，QA3233 / 0超限。100条路径fixture均完成，但不是模型选择、证据充分性或恢复题数。未来真实选择、修复及QA长度仍未知，超限不重选或删除。

候选整表fixture故意只请求原表列，让程序实际绑定两列元数据；不是手写“已含全部附加列”的回复绕开新接口。三组300整表记录对和100节点前缀记录对的真实消息hash及input_ids逐字匹配，两实际tokenizer文件身份已核验，0真实生成或训练。

## 回归与旧方法保真

11项新增测试覆盖完整请求/执行/QA闭环、元数据保真、原表必要列遗漏、跨来源/方法拒绝、共享修复、整块回滚、篡改和合法阶段边界。全回归829项，822通过、7可选跳过，日志`runs/hitab-protected-reply-schema-full-tests-20261201.log`。

旧节点v2固定来源另复制预检文件到`runs/hitab-node-legacy-preflight-recheck-20261201`，用修改后的实际批量入口再跑300整表+100节点前缀CPU记录对，旧消息和实际token IDs逐字相同。旧v1/v2的819/825原始payload再次逐SHA保持；原节点、schema-first模块及默认retained配置与冻结v2副本一致。证据`old-method-preservation.json`。

## 接下来的实验边界

当前尚无本候选GPU冻结包、服务器预检或新队列，不能把CPU闭环称为模型提分。旧v1/v2已结束，不得重启。

下一步需要新增新方法专用的冻结、服务器预检和完整统计/归档入口；旧freeze/report目前绑定旧节点study身份，不能直接把新记录套入旧协议或手改JSON通过。应绑定本v2 CPU目录、现有100题和同原模型/解码/预算，在新目录完成真实试跑。selected/cat/nodes各最多400、总1200尝试，仍不训练、不扩采、不运行dev/确认/test或更改默认。

这将检验整个新接口的可行性；selected与候选的差异包含目录、schema提示及首轮契约，不能把差值全部归因于某一项。nodes与catalog_only的同源对照用于进一步分析节点筛选。只有完整独立重放和官方配对统计后才能谈收益，未达质量门槛不扩大。四集历史独立分数保持，整体目标未达。

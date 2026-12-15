# 节点目录首轮接口说明补齐（本地v2，未部署）

## 静态发现

冻结v1的SCHEMA_COMMON只写Delete_unrelated_column操作名，未给出keep_columns字段定义；catalog_only/nodes首轮系统提示均无该参数名，而实际四类解析器要求keep_columns，传columns会报unknown/missing。execution/schema-doc-audit.json记录了静态源SHA及真实解析器反例。此为提示接口说明缺项，不证明运行中模型一定选错字段，不据此推断准确率损失。

## 修正与隔离

本地tableqa/hitab_node_pipeline.py补齐实际可解析的选列JSON示例，明确keep_columns和实际mandatory列要求，并把方法标识升级hitab-column-left-node-two-stage-v2。默认策略、执行/目录/数据轮/QA逻辑、操作类型和预算均不改。AST归一化核对确认只改变METHOD与SCHEMA_COMMON两个常量。新增检查从实际首轮提示抽取JSON示例并交给真实FOUR_TYPES解析器，避免只测试手写回复而遗漏接口描述。

全回归810项，803通过7可选跳过，runs/hitab-node-schema-doc-v2-full-tests-20261130.log。重新CPU预检输出runs/hitab-node-study-cpu-v2-20261130，样本hash仍d4729cf8710987a3eebdc13276c004e7339d6ca4e491aa3bb4d9a3d4f01096ea，题目/原表/路径fixture完全相同。三个组的selected全部阶段不变；catalog_only/nodes只有首轮提示变，每条增加48token，数据轮与QA消息/hash不变。

v2的catalog_only首轮max4378/1超3584，nodes4569/1超，其余数据/QA预算同原CPU版本；不选择性删除超限题，不把CPU演练算模型恢复。schema-doc-correction-verification.json保存逐题差异及AST边界核对。0新模型调用，无v2 GPU冻结/服务器预检/启动，也没有沿用v1的runtime-entry-verification冒充v2批量验收。

## 运行中的v1仍原样完成

原GPU14队列3217468/start1178129197继续用原462源码/488payload冻结v1，实际部署快照逐SHA保持，未热修复、未重启，也不重复启动任何组。最新unix1796036180.4268367 selected100已真实重放100，原队列自动进入catalog_only/run，catalog_only0、nodes0（模型重核/加载期），无terminal。

v1结果要按真实使用的提示版本解释，不能把v2说明补齐归入v1收益，也不能因发现文档缺项抛弃不利结果。完成后先审计真实参数错误与修复占比，再决定是否需要后续正式修正版验证，不保证修复会提高分数。本轮新train可做CPU接口复核；已消费dev100绝不用于调参/重跑。

本地当前模块已v2，完成v1结果验收时必须使用归档中source的冻结旧模块。现有runs/verify-hitab-nodes-local-20261130.py会先插入复制后的冻结source，不能直接用工作区v2 imports对原v1调用inputs，也不能修改原proposal/strategy_spec让它“通过”。

额外对固定100个官方参考答案执行官方评分器可评分/自匹配检查，全部通过；execution/reference-integrity.json只证明参考合法，不是模型100%准确率，无参考进入任何模型消息。

## v2批量入口实核与冻结保护

新增scripts/verify_hitab_node_preflight.py，在v2固定来源上实际复核三组300整表记录对与100节点前缀记录对。100官方训练来源重新重建，规划/QA消息hash和两实际tokenizer的input_ids均逐字匹配CPU预检；runtime-entry-verification.json记录真实完成，0模型生成。这里的400对为CPU替身接口验证，不是模型轨迹或准确率。

scripts/freeze_hitab_node_study.py提前核对所有方法版本，再创建冻结目录。实际将旧v1预检交给工作区v2时，在写入前拒绝，未创建部分目录；old-version-freeze-guard.json保存验收。没有据此冻结、部署或启动v2。原GPU v1仍单独运行。

## 终态后的接口诊断入口（已测试，未执行真实结果）

新增scripts/audit_hitab_node_attempts.py，要求原件manifest逐SHA一致、三组真实成功终态及本地300计划/300QA完整独立重放凭证后才统计。逐条读取实际schema_columns响应中的keep_columns/columns字段和错误、后续首轮接受情况；不读参考答案、不把字段修复称为语义或答案修复、不自动重跑v2。2新增边界测试和原2统计测试共4项通过；当前仍等待原v1，尚无实际接口错误率结论。

新增接口诊断后全回归812项，805通过、7可选跳过；日志runs/hitab-node-attempt-audit-full-tests-20261130.log。原GPU最新unix1796037402.1574767：selected100并重放100、catalog_only68、nodes0、原PID存活，无terminal；不作为新成绩。

# 精确左轴节点：两阶段模型接口CPU验收

## 已实现的行为

新增tableqa/hitab_node_pipeline.py显式prepare/answer，保留原32B规划+原Hi512适配器3B QA、原四类公开操作、8步总预算和一次全题共享修复。两次正常规划+QA最多3次调用，含修复上限4，不恢复摘要，不接默认策略或第四章。

catalog_only和nodes第一轮看到相同的问题、列目录与完整公开左轴节点目录。目录按节点出现保存[原单元格,原值,父索引]，父索引-1为虚根；相同cell在不同分支重复出现不合并父边，避免制造不存在的路径。目录不含数值数据行/问题监督。模型先真实选列；nodes可额外选择一个精确左路径条件，仅在题面标签足够时使用，多分支或依赖未见数值应保留充分行。

第二轮严格重放已提交前缀，显示当前原行/原值和新协议真实历史，按当前来源裁剪合并结构。第一阶段操作占总8步，不能把预算重置；失败块不提交，保留已成功前缀。QA再次重放整个新协议链，核对公开/原子链、trace、终态签名、证据与调用账本，不直接读取缓存行。只有真实终态才构造原HiTab QA消息，相同证据的QA逐字不变。prepare/answer绑定公开来源、方法/参数协议；跨来源、跨变体、伪造缓存/预算在QA生成前拒绝。

原选列selected对照继续调用已完成试验的hitab_schema_first。批量run_r2_training_pilot.pipeline/inputs/run/verify已显式支持hitab-left-node-train-study-v1三变体，均每题4次上限；旧方法预算、默认协议注册表/core不变。新的链尚无训练语义批准，旧训练导出不能把它混成旧协议监督。

## 验收

9新增接口测试验证真实节点前缀/当前行、同cell多父出现不被合并、共享修复不重置、后块回滚、缓存/账本篡改拒绝、参考/私有标注隔离、来源/方法绑定、相同证据QA一致、超限保留及三批量入口。全回归807项，800通过7可选跳过，runs/hitab-node-runtime-full-tests-20261130.log。较早806项是补批量入口测试前时点，不混用计数。

## 新训练来源与真实token预检

scripts/prepare_hitab_node_study.py认证官方raw及原两模型tokenizer，排除全部official dev整表（含已消费新dev100）、原Hi512/4096研究与QA训练整表、上一轮两份CPU研究train100整表；先按seed hitab-left-nodes-new-train-study-20261130的身份hash固定100题/92表，再检查长度，不按问题/参考/预算选择。剩1149题可选，阻断输入5108记录，按ID/原结构/无表头cell-bag/原raw指纹保守隔离。

样本hash d4729cf8710987a3eebdc13276c004e7339d6ca4e491aa3bb4d9a3d4f01096ea。runs/hitab-node-study-cpu-20261130的samples/cases/path-fixtures/preflight/runtime-entry-verification保存来源和消息/token SHA。100题官方train逐条重建，512/4096来源身份、旧研究hash及已消费dev原归档SHA复核；三组300个完整表计划/QA记录对与100个节点前缀计划/QA记录对通过实际批量pipeline再次执行，全部消息hash逐字等于最初token预检。所有回复均CPU替身，0真实生成、0准确率。

| CPU替身路径 | 首轮目录max/超3584 | 数据轮max/超3584 | QA max/超3584 |
|---|---:|---:|---:|
| 原selected，保留全列全行 | 1516 / 0 | 9306 / 66 | 8779 / 63 |
| catalog_only，保留全列全行 | 4330 / 1 | 9267 / 66 | 8779 / 63 |
| nodes，保留全列全行 | 4521 / 1 | 9399 / 68 | 8779 / 63 |
| nodes，研究者固定最长路径 | 4521 / 1 | 3740 / 1 | 1556 / 0 |

每行分母100。最后一行不是模型选节点，不证明所留证据可答，不能称救回67题。新目录本身有1题超限，未来真实修复/QA长度未知，必须保留失败、不换题。相同整表证据的三组QA逐字相同；catalog_only/nodes首轮用户载荷完全相同。

## 下一步与边界

可准备三组同源有界训练侧可行性：原selected、目录控制catalog_only、精确nodes；每臂最多400、总1200新尝试，同原权重/解码，无训练、扩采、dev确认/test、warmup或默认切换。先完成源码/来源/模型/预算冻结及服务器完整CPU身份/token验收，再真实执行和跨机重放。当前尚无本候选GPU冻结包、服务器预检或队列，不把CPU通过当提分。

此前新dev独立33→38%、CI[-3,+13]仍单列为初步候选，不用于本轮调参或再确认。四集历史独立Wiki45/Tab66/FeBLEU26.7498/Hi49和当前默认不变，整体目标未达。


## 2026-11-30 实际冻结、服务器验收与启动

scripts/freeze_hitab_node_study.py已冻结同一100题/92表三组，462源码配置/488部署payload；protocol d636d3c6868fba3e6d7760a42d1acda147b884008e622b76ce213d03d948812c，zip e445c11eab21f444d8aaf88abe46d4d4d026d7b116dc2b45a77a8ec8aea3f41c，launcher a4e82f2aa263c28950b47813f604c35538cea0bbd7d3e003fbaa7fe1d08c79d3。目录runs/hitab-node-study-ready-20261130。

服务器独立目录/memory/tableqa/runs/hitab-node-study-20261130实际通过488SHA、5108 blocked官方身份/原结构/内容指纹、完整train/dev隔离与哈希取题重算、100官方样本重建、两模型全文件及原Hi512 checkpoint64适配器、三组各100整表CPU入口及100节点前缀消息/token逐字核对。超限fixture仍保留，未当真实模型成绩。

唯一队列PID3217468/start1178129197，启动unix1796034726.8548462；最新unix1796034913.7263217原进程/启动ticks持续匹配，selected6/100、catalog_only0、nodes0，仍selected/run，无terminal。按selected run/verify→catalog_only run/verify→nodes run/verify顺序，成功terminal应hitab_left_node_three_replayed/exit0，配对统计仍独立完成。恢复直接查原PID/queue/terminal，不重启，不改冻结源码。

本地runs/hitab-node-study-execution-20261130保存实际部署/CPU预检/进程观察。scripts/report_hitab_nodes.py已准备，2个统计反例测试通过缺失终态拒绝/全失败100仍在分母/未知成本传播/伪造重放计数拒绝；该脚本在冻结推理库之外，尚未实际统计。归档与本地300计划+300QA独立重放入口均已准备并语法检查，未提前运行，不把脚本存在当验收完成。

当前仅处理进度，没有新准确率，原权重/默认和四集历史独立成绩保持；上轮新dev100不重跑、不用于本次训练题选择或提示调参。

后续只读观察unix1796035210.9998903：原PID/start持续匹配、selected27/100、其余0、无terminal。观察session74272有界运行中，延续原队列；额外实际核对本地462源码与488payload逐SHA保持，execution/frozen-local-recheck.json。无新模型任务或中途分数。

原队列后续观察unix1796035411.203141为selected46/100、其余0，原PID/start仍存活，无terminal。观察74272按5分钟上限正常退出，不再轮询关闭句柄，恢复须直接核查原模型队列；未更改方法或查看中途成绩。

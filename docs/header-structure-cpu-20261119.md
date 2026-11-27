# 训练侧表头结构规则与CPU修复验收

## 本轮结论

已按用户授权完成训练侧结构规则及CPU验收，不训练模型、不启动GPU、不访问服务器。当前交付为FeTaQA列上下文的保守候选，不是已验证提分的方法，不自动推广到WikiTQ、TabFact或第四章。未修改默认推理、既有训练记录或旧分数。

规则从已验收的4096道FeTaQA官方train来源的公开矩阵制定；问题、参考、highlight、公式、答案target均不参与结构识别。JSON训练容器中的这些字段会随解析进入内存，source_sample_hash也绑定完整历史样本，但算法没有用答案、标注或任务分数决定表头行。训练题面仅用于检查历史QA消息与来源对应。未在本阶段重新打开基准dev、确认或test题。

## 训练结构与冻结

4096个来源对应3977张有序原表，按原表内容指纹划为3221张规则制定表、756张保留结构审阅表，内容重叠为零。最早查看过的18张训练表全部强制放在制定区。分区按固定哈希，不看题目或答案；这不是模型独立确认集，也不是正式test。

冻结配置header_structure_candidate_v1.json：首行标签最长64字符，向后看3行，至少2个含数字字符或数值类型的对比单元格。规则只提出候选：

1. 需要重复且连续的父表头组，首行必须为短文本标签，不能有数字或缺失占位符。
2. 重复父组要被不同子标签细化；独立列须镜像其父表头，或不同父组有相同子标签模式。
3. 后续数据需提供上述格式对比（不是严格数值解析或可计算性证明）；不满足时弃权，保留原提示和全部来源。

这些条件会漏掉年份表头、文本型子列、占位符和不同子组模式，不能视为完整表头识别器。归一化只用于比较，写入上下文的值始终为原值。规则、配置、输入和脚本在审阅前冻结，未据结构审阅结果调参。

## 结构结果

| 训练内部部分 | 原表数 | 结构候选数 |
|---|---:|---:|
| 规则制定区 | 3221 | 385 |
| 保留审阅区 | 756 | 93 |
| 合计 | 3977 | 478 |

478是规则命中数，不是正确识别数。它们对应492个不同训练问题来源，不把同表多题当多张表。478张候选原表的上下文原坐标、原值回读通过；4096条训练消息与固定保留末行的CPU夹具使用同一候选函数，展开后的列上下文一致。末行夹具只是可逆性测试，不是模型选行或问答成绩。

## 结构抽查的证据边界

按冻结的分层/哈希次序抽60张保留审阅表，只查看父表头、完整r0及下一行前6格；无问题、答案或外部HTML。由同一名AI助手进行结构观察，不是独立盲审、人审或官方真值：

| 抽查层 | 数量 | 单AI观察 |
|---|---:|---|
| 规则命中 | 24 | 24个看似额外表头，未见明显普通数据首行 |
| 重复父表头但弃权 | 24 | 15个普通数据、8个额外表头、1个父子对齐不确定 |
| 其他弃权 | 12 | 12个普通数据首行 |

分层样本未做总体加权，不据此宣称总体precision/recall，也不把24/24写成通用100%准确率。8个明确漏识和1个对齐不确定案例已保留，未针对它们重写冻结规则。多层结构中本版只提议r0，不能证明所有后续表头层级均保留。

## 解决上下文附加造成的超预算

最初把完整声明、SHA、重复父表头和每格证明信息放入模型提示，会让3条旧训练来源超3584。此失败结果保留在summary.json；没有删来源、扩大预算或截表。

新表示只改变上下文序列化，检测规则不变：

- 若声明表头行仍在QA证据中，只添加原行ID引用，直接复用已可见的原值。
- 若表头行已被筛掉，附加原行ID、原列ID与原值矩阵。
- 两者均能还原同一有序原坐标矩阵；SHA、声明证明等冗余字段留在审计侧。父表头仍在原evidence.columns中。

| 同一4096来源的CPU输入统计 | 原记录 | 完整证明载荷 | 无损引用/矩阵载荷 |
|---|---:|---:|---:|
| 最长输入token | 3512 | 4486 | 3512 |
| 超3584来源数 | 0 | 3 | 0 |

固定选行夹具的无损候选最长982 token，无超限。全部4096来源保留；没有改变原数据行、筛选结果、目标答案或规则。原输入token总量4,084,154与旧训练曝光统计完全一致；新候选消息输入合计4,099,843。这是CPU消息统计，不是新训练曝光或推理耗时。

使用本地已缓存、固定官方3B快照aa8e72537993ba99e69dfaafa59ed015b17504d1，四个tokenizer文件身份再次核验。input3584加预留生成512，总预算4096。只对改变的492条候选消息重新分词，其他消息在SHA完全相同后复用已校准计数；没有加载生成模型或安装依赖。

## 实现、检查与剩余工作

- tableqa/header_structure.py：矩阵结构候选及明确弃权。
- tableqa/compact_column_context.py：可见行引用／原坐标矩阵，两种表示可逆。
- scripts/audit_training_header_structure.py：先冻结，再做训练来源与全文/末行夹具审计。
- scripts/audit_compact_header_context.py：固定相同规则，只比较序列化和真实token预算。
- scripts/verify_header_structure_cpu.py：独立回读冻结产物，并逐条检查3604条复用计数的原消息与选行消息SHA完全相同。
- configs/header_structure_candidate_v1.json：冻结阈值。

91项针对性检查全部通过，覆盖规则弃权、坐标/值/布尔类型、源绑定、重复引用、监督隔离、四类操作和既有数值/序列化行为。4096来源的实际CPU闭环另由审计脚本完成，不拿单元测试代替数据回读。

当前仍是候选：没有独立人审质量证明，没有新QA答案、BLEU或准确率；尚未接入默认教师与QA，没有训练新适配器，也没有修复全部时序、计数和QA遗漏。聚合行/派生列与文本表示仍明确不支持；该限制不能静默伪装为训练通过。原表头行也未从执行器中删除或从count中扣除，不能把本修复说成已解决所有表头计数问题。

原三集独立确认45%／66%／BLEU26.7498、HiTab49%保持不变。后续如需GPU对照或训练，仍必须另行确定范围；本轮仅交付CPU候选和证据。

## 归档与复现

目录runs/header-structure-cpu-20261119：source-partition.json、protocol.json、summary.json、table-decisions.jsonl、message-audit.jsonl、review-cases.json、structure-single-ai-review.json、compact-protocol.json、compact-summary.json、compact-message-audit.jsonl以及日志。首轮完整证明表示与无损表示使用不同方法摘要，旧记录保留。

只复现规则与消息CPU检查：

```powershell
python -X utf8 -B -m scripts.audit_training_header_structure --stage freeze
python -X utf8 -B -m scripts.audit_training_header_structure --stage audit --tokenize
python -X utf8 -B -m scripts.audit_compact_header_context --stage freeze
python -X utf8 -B -m scripts.audit_compact_header_context --stage audit
python -X utf8 -B -m scripts.verify_header_structure_cpu
```

真实tokenizer步骤须先将runs/hitab-tokenizer-runtime加入PYTHONPATH，设置HF_HUB_OFFLINE=1、TRANSFORMERS_OFFLINE=1，并将HF_HOME指向本目录可写hf-cache。未满足本地依赖时不自动下载。冻结后源码或输入变化会中止，不应覆盖原协议绕过检查。

完整本地证据包为evidence.zip，成员哈希回读记录见archive-verification.json。verification.json记录输入未改写、设计/审阅表隔离、来源全覆盖、无损展开、预算与测试范围。结构单AI标签为独立观察文件，不是脚本自动真值或训练批准。

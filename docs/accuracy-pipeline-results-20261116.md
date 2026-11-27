# 完整管线选择与教师提示对照

原4096题训练及512／4096完整开发网格均已完成。每集两个epoch与R1、R2共8种组合，三集合计2400条新预测完整重放通过；只使用原开发集，不是正式test。

| 数据集 | 512题管线最优 | 4096题管线最优 | 当前R3对照固定QA |
|---|---:|---:|---|
| wikitq | 57% | 53% | 512题，epoch 1，原教师R2 |
| tabfact | 73% | 77% | 4096题，epoch 1，原教师R2 |
| fetaqa | 26.3103 | 26.4432 | 4096题，epoch 2，原教师R2 |

原表QA诊断的4096题分数为58%／86%／BLEU31.9093，不能替代最终管线分数。此前以原表QA选epoch的记录保留为容量诊断；完整管线网格修正了最终选择目标，选择规则在读取新4096分数前登记于 `runs/accuracy-pipeline-selection-objective-20261115.json`。新候选在原开发集上选择，存在选择偏差，不能借用已看过的旧确认集作为新独立证据。历史ABC的TabFact开发77%与当前训练候选持平，不声称新方法超过全部历史版本。

三份归档共4197个文件已同步本地逐一核验，权重留GPU14且已验收有限性、实际身份及每集512优化步：

- 4096规模：1672文件，SHA256=`114f9fe822e2b7e1cb5484693ff1fd8bc775a24fa76ae02553baba0d077c229c`。
- 512网格：1262文件，SHA256=`9aa4abe894ca594798953e52b737fa7883d395d474bc451858a26bdcadbd597d`。
- 4096网格：1263文件，SHA256=`c03c282e965fdcb079dd88efd7e54a0ba111431cd79abd9d11e35e7e21e547ce`。

## 当前已启动：教师参数语义R3

不再根据原表QA诊断分数盲目扩量，先固定上述QA模型，只改教师提示。新增全局计数by=[]的合成示例，区分行数／分组数；要求比较或验证保留完整总体和反例；自由文本保留描述列、日期单位关系，不作多余聚合。四类操作、3584输入＋512生成、最多8操作、全题一次修复、无模型摘要均保持；不增加语义硬拦截。

目录GPU14 `/memory/tableqa/runs/teacher-contract-v3b-20261116`，队列PID1121993，冻结入口SHA256=`dc311807d36a0ea933a6f3a0e9417de0431fec540fcadcca4a81c452ecdf2116`。已核实真实32B计划生成8/100（WikiTQ）并占用双A40，这只是启动快照。三个数据集各100题，计划完成后用固定QA、再完整CPU重放与官方／标准判分。QA模型按同一路径实际字节在每阶段检查，防止权重替换造成错误归因。

初始提示真实tokenizer预检300题无超限，最大分别2705／2781／3052。最初8c4b8c版本只做预检，未调用模型，保留为preflight-only；实际运行是v3b，不能混用计数或改写冻结源码。当前没有R3答案分数。

本地331项检查中327通过、4可选依赖跳过：合成全局计数包含空表与空值，预算预检等于实际首轮消息，QA逐字沿用R2，引用答案隔离，同路径权重替换拒绝。服务器依赖仍是原228文件／299项版本，新增独立入口由自身SHA绑定。

正式test、seed43／44和人工事实一致性仍未完成；没有训练S1／S2自主操作链学生。第四章保持原方案。


## R3 完成验收与后续诊断

连接已恢复，R3已完成并同步验收；此前VPN阻塞及运行中快照均为历史。原PID1121993已退出，终态development_verified，两卡空闲。三个数据集各100条新计划与QA经冻结真实tokenizer逐字重放；635文件归档本地逐一核验，runs/teacher-contract-v3b-20261116/final-verified.zip SHA256=2d63ea3223742c99038ff3e88ee8b1676452d7ee3cff85cd539a3f0af4fb8051，入口摘要仍dc311807。

原开发R2→R3：WikiTQ57%→61%，差+4pp、95%区间[-5,+13]pp；TabFact77%→75%，差-2pp、[-8,+4]pp；FeTaQA标准BLEU26.4432→23.5107，差-2.9325、[-6.7916,+0.7503]。三者区间均跨零，不能称可靠提升。WikiTQ R3仅保留探索候选，TabFact与FeTaQA保留R2。默认配置未改，未跑新确认或test，目标未完成。

逐题诊断已导出paired-answer-diagnostic.jsonl及summary。WikiTQ执行恢复7题、新失败2题；TabFact恢复1题、新失败3题；FeTaQA恢复4题、新失败5题。三集答案变化28／8／43题，语义归因待审核，变化与执行成功不等于答对。后续重点诊断FeTaQA证据选择与回答，禁止按参考答案在线择路。


## R4 提示继承对照

R4独立开发对照已启动，目录/memory/tableqa/runs/teacher-contract-v4-20261116，队列PID1345844；入口scripts/run_accuracy_teacher_contract_v4.py SHA256=dc4c474c4b0bd1dccfa4306a95630984d2ab354dd3b338d861f1f7af4003ef36。R3未完整继承R2提示，FeTaQA实例21208、20973分别连续eq不同年份导致空表，10539在Role搜索主体Rain导致空表，随后QA幻觉；这是实际轨迹诊断，不是执行器错误。R4保留完整R2规则及其合成示例再叠加R3，其他预算／操作／QA权重不变，不更改旧冻结源码。独立方法哈希绑定完整R2与新增规则。真实tokenizer300题无超限，最大3015／3091／3362；本地332项328通过4可选跳过。启动不等于完成，继续先查原PID／progress／report，不重启。暂无R4分数，不运行test。


R4原PID1345844已复查存活，WikiTQ计划4/100；只是运行快照，无新准确率。冻结输入12文件均已本地核验，runs/teacher-contract-v4-20261116/frozen-inputs.zip SHA256=4cdec54041ab734eb49ec1442553c70794589d82eb3bfc50a7152680788f7f1e，入口与本地逐字一致。R2→R3已完成QA中的空证据数：WikiTQ9→5，TabFact24→26，FeTaQA8→12；完整清单为runs/teacher-contract-v3b-20261116/empty-evidence-audit.json。空证据不自动等于语义错误，尤其TabFact存在合法空筛选，不能直接硬拒或计错。待R4全量结束后按同口径复核，运行中不改规则。


R4已完成WikiTQ100题计划并推进TabFact2/100，原PID1345844仍存活。WikiTQ prepared86、failed14；8个数值解析失败，另有聚合参数、预算、not_contains、非法Count、已删列引用、反馈分块边界各1。与R2相同执行成功数、低于R3的91，但不是答案准确率或语义结论。汇总为runs/teacher-contract-v4-20261116/wikitq-plan-mechanical-audit.json。继续等待原队列全量QA与CPU重放，不以部分执行状态提前选方案或改正在运行规则。


R4 WikiTQ100条计划已额外通过CPU真实tokenizer逐字重放：输入／输出、操作链、状态、证据、条件告警与阶段成本一致，86 prepared、14 failed全部覆盖。报告runs/teacher-contract-v4-20261116/wikitq-plan-independent-replay.json；仅计划阶段验收，不是QA／准确率或全实验终态。原队列1345844仍存活，最近进度TabFact计划47/100，未重启。


R4 TabFact全部100条计划已通过CPU真实tokenizer逐字重放，包括91 prepared与9 failed；报告runs/teacher-contract-v4-20261116/tabfact-plan-independent-replay.json已本地核验。WikiTQ与TabFact计划重放均通过，不代表QA或答案正确。原PID1345844存活，已进入FeTaQA计划8/100；尚无R4分数。


R4三集300条计划均已完成并通过CPU真实tokenizer逐字重放，WikiTQ86/14、TabFact91/9、FeTaQA91/9（prepared/failed），报告均已本地同步。原队列已从generating_teacher_plans切换answering_fixed_qa，最近查验WikiTQ QA85/100。仅计划验收完成，最终QA分数与全量CPU判分未完成，不能称R4已提分或采用。


## R4 最终结果

R4已完整结束并通过300题计划与QA真实tokenizer逐字重放、固定权重字节绑定和正式口径判分；原PID1345844已退出，development_verified。原开发R2→R4：WikiTQ57%→52%，差-5pp CI[-12,+2]pp；TabFact77%→75%，差-2pp CI[-8,+3]pp；FeTaQA标准BLEU26.4432→26.6523，差+0.2091 CI[-2.9194,+3.4596]。均跨零，没有可靠增益。637文件最终归档已本地逐一核验，runs/teacher-contract-v4-20261116/final-verified.zip SHA256=6661170d2de70b87d212d6c347c217a40d61d3428ddb15a873ea7a78a042075e。两条已知计划案例恢复未带来整体可靠提升，不能据少数案例称有效。停止继续盲目叠加教师提示，下一步分析完整失败与QA证据／训练输入差异。默认配置未改，WikiTQ R3 61%、TabFact R2 77%、FeTaQA R4 26.6523仅为原开发探索最优观测，非独立确认，未运行test或新种子。目标仍未完成。下文R4运行中快照均为历史。


## FeTaQA 证据直接可见诊断

新增离线诊断scripts/audit_fetaqa_evidence.py，按原table_array坐标扣除表头偏移，核对QA实际直接可见单元格，不用累计read证据冒充最终可见，不把聚合lineage当原值仍在。FeTaQA原开发100题的全部标注数据单元格直接可见数：R2 32、R3 25、R4 35；其余不能直接判错，可能有合理计算或标注边界问题。逐题产物runs/fetaqa-evidence-audit-20261116/{R2,R3,R4}.json。只用离线标注诊断，不将highlight或reference注入推理；未改旧模型、分数或运行配置。新增坐标偏移／重复／缺失／越界测试。本地333项329通过4可选跳过，日志runs/fetaqa-evidence-audit-tests-20261116.log。后续需分析标注证据丢失与QA理解两项因素；QA训练目前官方完整原表，推理为选择后证据，输入分布差异是待验证原因，不能仅据覆盖数证明因果。


## 同权重原表与关键行分组诊断

已对同一FeTaQA checkpoint-512核对样本哈希和适配器路径，离线复算原表／关键行分组BLEU。原表31.9093；R2全部26.4432，其中all_visible32题25.3780对原表24.9897、some_missing_completed59题31.5282对35.8475、failed9题0对29.8641。R4全部26.6523，all_visible35题26.6136对26.5443、some_missing_completed56题31.9736对34.5590、failed9题0对35.9044。报告runs/fetaqa-evidence-audit-20261116/matched-qa-report.json。只为事后诊断，各组题目难度和答案长度不同，BLEU不可按组数加权相加、不能证明因果，不能据参考答案选择在线原表／关键行路径。证据保留和执行失败值得优先检查；完整证据组也有QA局限，不能称QA已解决。未新训练或新推理，保持目标active。


## 文本否定与空表参数校验

工作树补充Select_key_rows文本比较符not_contains（casefold字面子串否定，与旧contains的字符串化规则互补；仅text），公开操作仍四类。另修复真实漏洞：未知比较符原本空表不扫描时可静默通过，现扫描前拒绝；未放宽数值解析、预算、反馈分块规则。新增tests/test_text_negation_filter.py验证真实执行、互补、null/空串/零、字面匹配、来源、原状态不变及空表校验。335项331通过4可选跳过，日志runs/text-negation-filter-tests-20261116.log。对旧R3/R4首候选离线执行，2条记录均恢复可执行，但仅来自同一WikiTQ题nt-7161，不能写成2道新题或准确率提升；结果runs/text-negation-filter-20261116/fixed-candidate-replay.json。未产生新QA、未覆盖服务器8a冻结库、旧335前分数不重写；新模型预检和端到端对照仍需独立冻结源码及新方法标识。主要FeTaQA证据保留瓶颈仍未解决，不能用这个小修复替代整体目标。

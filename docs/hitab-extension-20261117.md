# HiTab 独立扩展准备

用户已明确授权“纳入HiTab，保留三集主线”。扩展不替代WikiTQ、TabFact、FeTaQA，不改变第四章DataBench，也不新增第三章公开操作类型。HiTab适配、训练来源、适配器和评测记录独立绑定，不把其他数据集微调的LoRA当作HiTab独立训练产物。

## 已完成的官方来源核验

[官方仓库](https://github.com/microsoft/HiTab)固定提交为`d179602662b490249baf068a76fbe4137029126e`。`scripts/download_hitab.py`只允许清单中的8个train/dev、表包、说明／许可与评价源文件，逐一核对Git blob及大小，再记录SHA256。不请求test题或答案；表包包含所有表文件，已逐一打开train/dev引用的3059个raw表成员，未打开未引用成员或test题答案。

本地缓存`runs/hitab-extension-20261117/`：

- `download-manifest.json`：固定提交、文件大小及官方Git blob。
- `source-verification.json`：8文件实际字节核验通过。
- `schema-profile.json`：只读格式检查，不是模型推理或准确率。

实际train7417题／2519张表，dev1671题／540张表，表ID零重叠。训练答案全部为非空列表，元素为数值或字符串。内容检查另发现51个dev表ID与训练内容重叠，已经排除；零ID重叠本身不足以证明隔离。

## 适配约束与待做工作

官方raw表提供原始矩阵、上／左表头树与合并范围，不能直接用第一行当平面表头。实际首个训练表`0_totto74-1`的`top_header_rows_num=3`，但left_root已引用原矩阵第2行；不能盲目按该数字删行。后续适配应保留完整原始矩阵、原坐标及层次／合并关系，并验证可还原性。现已实现独立适配器`tableqa/hitab.py`：全部2519张train和540张dev表可逆还原通过，原坐标、空值、空字符串和零保持区分。追加两列记录左轴路径和轴角色，原数据行完整保留。99张train和14张dev表的原合并范围延伸至裁剪矩阵之外，保留该范围并公开可见交集，不补造数值。

模型输入只用原问题、原表及其公开结构；`sub_sentence`、`aggregation`、`linked_cells`、`answer_formulas`与`reference_cells_map`是监督侧字段，不能进入推理或按其选行。后续先做CPU结构、隔离与真实tokenizer预算检查，再启动固定小规模开发对照；超限与失败保留，不能靠选短表制造主成绩。

主分数需复用固定官方`qa/table/utils.py`中的`hmt_score`及`qa/datadump/utils.py`转换逻辑，其列表比较保留顺序、数值采用绝对容差1e-5；不能直接沿用WikiTQ集合判分。独立评价封装`tableqa/hitab_evaluation.py`已核验官方源Git blob，原样提取5个评分／转换函数；10项自检和7417个train答案自反检查通过。保持列表顺序和重复项；官方百分号转换语义与执行器不同，按官方原函数评分。此项仅验证评价器，不是HiTab模型成绩。

[官方质量说明](https://github.com/microsoft/HiTab/blob/d179602662b490249baf068a76fbe4137029126e/data/quality_check.md)另外描述了2025年的test修订；本轮没有读取该test文件。正式测试前须冻结具体数据版本，不能直接把不同版本的分数与目标图片比较。

## 2026-11-18 CPU验收与后续

`adapter-audit.json`记录3059张表全覆盖检查；`table-fingerprints.json`保存结构和保守非空单元格多重集指纹。排除51个与train重叠的dev表ID后，有485个不同内容组。`question-freeze.json`按seed2080的公开身份哈希冻结开发100题和确认100题，两组内容隔离；选题不读答案、长度或分数。

`tableqa/hitab_pipeline.py`将公开层次与合并信息接入实际计划／QA消息，保留四类操作、共享一次修复预算及表格证据表示，不启用模型摘要，不修改原三集ARMS。选后合并信息按来源裁剪，答案与分析标注不进入模型；执行和QA调用路径已用Replay验证。

`scripts/preflight_hitab.py`已导出200题公共提示。当前待用`budget-prompts-v2.jsonl` SHA256为`d3059bb5f0fd50dc138628e506f72122e8776eebb326077c5a86d3b46f533cff`，绑定HiTab规则和基础R2规则。早期`budget-prompts.jsonl`保留历史，不用于后续运行。完整原表QA计数只作为长度诊断，不代表任意执行后QA必然不超限。

本地375项回归370通过、5项可选依赖跳过，日志`runs/hitab-adapter-tests-20261118.log`。GPU14本次SSH连接超时，本机VPN断开且无内网路由；已请求连接，未启动远程任务。恢复后先查服务器现状，再用服务器固定32B／3B真实tokenizer检查输入3584、生成512预算；全部超限保留，不换短题。此后才能冻结模型身份和完整源码，运行独立小规模开发对照。确认集不用于选择提示或检查点，test尚未读取。

当前仍无HiTab教师轨迹采集、训练、模型输出或准确率；三集已确认主线另见[当前状态](accuracy-status-20261117.md)。


## 2026-11-18 真实预算与首轮开发启动

VPN已恢复。真实计数表明初始层次表示造成开发45题教师输入超限、26题完整原表QA超限。新增可逆结构数组编码`hitab_serialization.py`，仅压缩重复字段、转义和JSON空格，每次转换立即反解比对，不删原格或路径；开发超限降至21／8，最大5983／5564 token。确认集只做预先允许的CPU长度检查，20／11超限，没有模型输出或成绩。模型输入上限3584、生成512不变，失败保留，不换短题。

当前协议`hitab-four-operation-table-qa-v2`，提示`budget-prompts-v3.jsonl`；早期v1/v2提示保留历史。固定官方32B快照`5ede1c97bbab6ce5cda5812749b4c0bdf79b18dd`、3B快照`aa8e72537993ba99e69dfaafa59ed015b17504d1`共24／9运行文件按官方SHA／Git blob完整核验。200题本地／服务器token计数逐一相同。归档的旧训练后3B tokenizer不含聊天模板，不能直接拿它替代原生模型tokenizer；本次已另取官方固定版本并核验，不修改旧产物。

`scripts/run_hitab_development.py`建立独立零样本开发基线：32B计划＋原生3B表格QA，对照同一原生3B直接读取完整原表。adapter均为null，不把其他数据集LoRA用于HiTab，不训练。两条路径分别计分，不按参考答案择路，不能把差异当成蒸馏效果。

服务器目录`/memory/tableqa/runs/hitab-development-20261118`，队列PID2225191、启动时钟1075342695，子进程2225194已在双A40完成32B加载。队列依次plan、chain、direct、verify；只有100计划和200QA全部重放、官方评分后才能报告分数。恢复时先查原进程，不重启，不访问确认或test。

源码hash `34f6d0371bd31bd18755bd25370ebbcc29356f981763cd989383ab7fca335e9d`，输入包`development-inputs-v2.zip`正确SHA256 `ebdbd0f54ee6c0f341c1b492406171ec85da3978b8850c881f971dc503b140a0`。第一次摘要误在ZIP关闭前计算，被校验门槛拦下，未解包或调用模型；现已修正为关闭后计算并逐项回读。最新本地回归380项375通过5可选跳过，日志`runs/hitab-development-tests-20261118.log`。目前仅已启动，尚无HiTab分数。

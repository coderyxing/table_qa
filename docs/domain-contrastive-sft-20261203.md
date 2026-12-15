# 操作链对比学习、行域监督与过程加权 SFT

## 当前实现与边界

独立方法标识为 `chapter3-domain-contrastive-sft-v1`，联合输出协议为
`four-types-step-domains-v1`。代码没有修改旧学生、旧训练器、默认配置或第四章。
不使用 RL、参考模型、额外编码器或模型摘要，公开操作仍只有原来的四类。

已实现审核包、五组监督记录、真实 tokenizer 预检、单卡训练、原开发评测、CPU
独立重放及检查点选择命令。正式训练还没有启动，不能把合成测试当成真实数据提分。
独立确认集、三种子实际训练、正式 test 和 GRPO 均未执行。

### 五组方法

|组|正链/答案CE|序列对比|行域与见证CE|过程加权|
|---|---|---|---|---|
|B0|是|否|否|否|
|B1|是|是|否|否|
|B2|是|否|是|否|
|B3|是|是|是|否|
|B4|是|是|是|是|

这是新方法内部的 B0–B4，不等于历史操作协议中的 B0/B1 模式或旧论文 D0–D4。
实际执行模式固定 A4/four-types-v2。B2–B4 同时改变输出协议和监督目标，不能把
对 B0 的全部差异都归因为损失权重。B3 对 B4 才是相同目标序列的权重消融。

## 数据与协议

每条审核包包含原始 train 样本、独立条件声明、正链的逐步重放见证和至多两条
待审负链。自动变异仅提议删步、遗漏候选或反转排序，不自动认定语义错误。
两位不同的真人必须逐项确认正链、题意条件、行域、证据与答案；负链必须两人
均确认无效才能组成对比对。缺失、未知或分歧不默认通过，审核者类型 AI 不通过。
代码只能校验签认字段和绑定，不能技术上证明填写者是真人；组织者须保留真实审核记录。

每次建训练记录都重建审核对象和目标，拒绝只添加 `human_approved=true`。
所有组使用同一获批正负来源池。题目ID、表ID、结构指纹和可用的单元格内容指纹
均用于隔离；无法解析的注册表身份会报错。原始语料发布版本和隔离注册表完整性
仍需由实际来源验收提供，不能由任意“官方”文件名证明。

联合 JSON 的顶层为 `operations` 和 `step_domains`。每步有 `step`、`input_rows`、
`output_rows`、`witness`。原行按列表/无损区间编码；等价编码可以互换，未知不等于空集。
见证保留输入/输出物理单位、原列、精确来源单元格；源行单位用 `source_rows`，
聚合单位用 `groups`，组数、分组与顺序均不能压成原行并集。
模型不预测 SHA，摘要只用于离线绑定。

推理通过显式新入口调用同一学生规划与回答。行域不一致只告警，不自动修计划、
不硬拒绝合法空集、不赠送额外修复。训练/推理首次提示已测试逐字一致。

## 损失、预算与训练

正监督为操作、行域、见证、答案四类 CE 的和，各自按该类有效权重总和归一。
负链不做正向 CE。操作对象 token 平均对数似然分别为 s+、s-：

`Lcontrast = softplus(0.2 + s- - s+)`，总损失加 `0.1 * Lcontrast`。

对比 mask 不覆盖行域、见证、答案或外层 JSON。目标用真实 fast tokenizer 的字符
offset 分配类型；跨字段 token 按最大字符重叠分配，平局取较早片段，并记录边界数量。
提示与目标分开编码，提示为 -100。B4 对 filter/select/sort/group_aggregate 对应
操作、行域及见证片段加权2，其余1；答案权重不变。

配置为原3B、BF16 LoRA r32/alpha64、lr1e-4、microbatch1、累积16、seed42/43/44、
最多3epoch。每个微批次是一题的正计划、QA、可选负计划；按题做显式累积平均。
记录成功反向传播的来源曝光、分支token和分项损失。末批重复来源必须报告；
近似监督token实验只保留完整优化批次，并单列负链的额外计算量。

输入3584/目标512，不静默截断。先求五组真实预算共同交集，再训练各组；否则
不能声称同来源公平比较。100题试采中，语义批准与实际预算共同合格不足70%，
禁止训练和扩采。扩采必须包含原100次尝试，Wiki固定1000、Tab固定500。

## 命令入口

统一使用 `python -m scripts.run_domain_supervision`，防止直接运行脚本时遗漏项目路径。

```powershell
# episodes: 每行 sample、独立 conditions、已有原子 operations；不是自动批准文件。
python -m scripts.run_domain_supervision packets --episodes EPISODES.jsonl --official-train OFFICIAL.jsonl --blocked HELDOUT.jsonl --root runs/domain-review
# 两位真人独立填写 reviewer-A.jsonl / reviewer-B.jsonl。
python -m scripts.run_domain_supervision build --root runs/domain-review
# 若保留了先前的未批准快照，使用新输出目录，不覆盖旧证据。
python -m scripts.run_domain_supervision build --root runs/domain-review --output runs/domain-training-approved
python -m scripts.run_domain_supervision preflight --root runs/domain-training-approved --group B3 --seed 42
$env:CUDA_VISIBLE_DEVICES='0'
python -m scripts.run_domain_supervision train --root runs/domain-training-approved --group B3 --seed 42
```

`evaluate` 的 `--samples` 只允许配置登记的原开发100题，需提供所属组/种子的实际
epoch检查点；同一适配器规划与QA。Wiki必须提供 `--official` 官方评分器目录。
`verify` 在CPU上用实际tokenizer重建计划与QA，再复算分数；没有输出token IDs，
不能称逐生成ID验证。`select` 只接受已重放的全部epoch开发结果，按准确率取最高，
并列取更早步骤；不使用确认或test，不自动切默认。

### 定位与路由

机制模块分别报告行域集合F1、物理单位顺序一致和见证一致，不能用集合F1取代
计数/顺序正确性。提供 always_symbolic、always_text、adaptive 三条实验路径。
当前自适应依据是执行状态、域声明核验、冲突筛选和空证据，不是完整自然语言
条件可解析性判定器。后者仍需接已有独立条件声明并单独验收，不能声称已经完成。
路由不读取参考答案。always_text省略规划，调用量不同，须如实计成本；切换后
保留原规划失败与调用账本，最多一次全题修复，原表超限保留失败。

## 实际验收与数据发现

本地新增测试覆盖协议、审核缺失/AI拒绝、泄露、等价域编码、回滚预算、掩码、
共同来源和路由；本机Torch缺失的测试明确跳过。服务器CPU屏蔽所有CUDA，
使用真实Torch验证对比梯度方向、掩码隔离、五组优化器更新，以及真实Trainer
累积梯度和一步更新与完整批次一致。CPU tiny模型不等于3B真实训练。

合成小表使用服务器实际3B tokenizer：B0/B1正计划目标47token，B2/B3/B4目标270，
QA目标6，负计划42，首次消息input IDs与训练编码完全相同。这不是全真实数据预算保证。

既有TabFact训练侧100次尝试已从原归档重建官方样本、核验484原件SHA，整理为
`runs/domain-sft-real-review-20261203`。这是旧尝试的离线审核与预算诊断，不是新GPU实验：

- 52条可生成待审包，48条缺少完整机械链/独立声明；人工批准0。
- 52条的B0规划均在预算内；联合B3规划36条在预算内，最长目标1146token。
- 该36只是规划预算上界，尚未验收QA/负链预算或语义。不能称36条合格训练数据。
- 旧声明质量、全链联合目标长度仍是限制，不能靠截断见证、删失败题或放宽人工标签凑70%。

真人审核模板位于该目录 `review/reviewer-A.jsonl` 和 `review/reviewer-B.jsonl`。
已有 `training-data` 是0批准的失败快照，不可训练；后续签认使用新输出目录。
隔离来源为旧已知历史注册表加当前开发题，未新证明完整官方dev/test全量普查。
在正式训练前，还须补齐该证明、可靠的语义正负对、真实预算共同合格来源及独立确认冻结。

## 文献与论文表述

区域监督参考 Table-R1: Region-based Reinforcement Learning，ACL Findings 2026，
https://aclanthology.org/2026.findings-acl.1364/ ，与项目原有同名推理时扩展论文分开登记。
过程反馈动机参考 TableGPT-R1 https://arxiv.org/abs/2512.20312 ，本方法实际使用监督损失而非RL。
定位与路由参考 TableMaster https://arxiv.org/abs/2501.19378v6 ，不宣称简单路由是独创。
CL-CoT仍待核实，不写未经确认的作者和增益；“确定性”仅指执行忠实于获批语义声明，
不能替代题意正确性。正式训练、三种子、独立确认、test和可选GRPO均未完成。


### 最终本轮验证凭证

本地全回归972项：960通过、12可选跳过（含本机缺Torch的5项）。服务器v3将新21项
全部实际跑过，无跳过、CUDA可见设备0；包含真实Trainer完整一步优化与完整批次等价，
不是仅检查损失函数的公式。凭证为runs/domain-sft-cpu-v3-20261203/server-cpu-report.json
及tests.log，源码包SHA a00d04cd5b931d4133cb3cc2a6f2749b428d864308611394b28b4bf3c4480509。
原数据审核快照生成后训练代码又加入共同预算门槛，因此其0批准training-data不是最终
训练冻结包；真人签认后须用build --output新目录重建全部源码/数据绑定。

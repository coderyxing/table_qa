# 文库代码核查与四数据集原型

核对目录 `deepseek-harness/论文撰写/我的文库/files` 中的 40 份 PDF 和 16 份 HTML。HTML 有 15 份对应已有 PDF，结构图自编码的网页全文单列，合计 41 项。逐项清单见下文。公开源码按作者仓库核对，本项目实现沿用自己的执行器、数据来源与四类操作协议。

## 入选机制与代码落点

| 数据集 | 文献或作者代码 | 代码观察与项目实现 |
| --- | --- | --- |
| WikiTQ | TableRAG | 作者 `retriever.py` 的 `Retriever` 分设表头与单元格索引，`rag_agent.py` 分别调用两路查询。这里保留完整表，仅将表头词和原单元格短语匹配结果作为有限的 `cN` 列绑定提示。重复表头仍用不同列号，原操作计划负责选择与聚合。 [作者检索代码](https://github.com/google-research/google-research/blob/master/table_rag/agent/retriever.py) · [调用方](https://github.com/google-research/google-research/blob/master/table_rag/agent/rag_agent.py) |
| TabFact | TableMaster、Chain-of-Table | 作者的 `tableqa.py` 顺序调用表结构分析、内容分析和推理。`structure.py` 分开找行与列，`content.py` 据索引构造子表，`reasoning.py` 分流文本与符号推理。项目在显式范围声明下用执行器的严格数字解析遍历完整比较域，保留所有并列者。遇到歧义数值走现有范围防护。没有范围声明时沿用原提示。 [TableMaster 论文](https://arxiv.org/abs/2501.19378) · [固定版本源码](https://github.com/zzlang-c/TableMaster/tree/7cf8e22b645aa9300d8bf230c3afdf25f40bbcd6/tablemaster) · [Chain-of-Table 项目审计](chain-of-table-reproduction-audit.md) |
| FeTaQA | Gong 等，TableGPT | 作者 `train_attribute_ot.py` 的 `FieldLabelClassify` 从值的隐藏表示重建字段标签，训练时将语言模型损失、字段分类损失和内容匹配的最优传输损失合并。项目将其中字段和值的绑定落实到推理证据格式，按原行与稳定列 ID 构造记录，沿用同一执行结果。代码归档未见许可文件，原型未引入作者源码。 [论文](https://aclanthology.org/2020.coling-main.179/) · [作者字段与内容匹配实现](https://github.com/syw1996/TableGPT/blob/main/train_attribute_ot.py) |
| HiTab | HiTab 作者数据处理 | 官方 `qa/datadump/process_input.py` 中的 `string_in_table_tk`、`string_in_table_str` 同时遍历 `top_root` 和 `left_root`。项目为真正交付的原始单元格挂接已有的两轴父子路径，继续使用原有坐标、合并区域和层级表示。 [固定版本源码](https://github.com/microsoft/HiTab/blob/d179602662b490249baf068a76fbe4137029126e/qa/datadump/process_input.py) |

Table-R1 源码的 `table_area.py::compute_score` 将区域与答案评分分别计算再组合，是后续按行域做过程监督的参考。该固定提交包含 LLaMA-Factory 和 veRL 的许可证文件。TableMaster 固定提交归档中未见根许可证文件，本原型未引入其代码或提示词。TableGPT-R1 的过程训练和 CL-CoT 的轨迹对比保留为论文相关工作，本轮原型只测推理端变化。 [Table-R1 固定版本源码](https://github.com/wuzhenhe/Table-R1/blob/59fd7e3d2604414f2ea05bb69412bea5f107e8f9/verl/verl/utils/reward_score/table_area.py)

TableGPT-R1 的作者公开了模型权重和 tokenizer，所核验的模型文件列表中未找到训练管线。CL-CoT 未找到可确认的作者源码。这两项的技术结论按论文来源引用。Deng 等的基座与数据消融保留作实验设计依据。 [TableGPT-R1 文件列表](https://huggingface.co/tablegpt/TableGPT-R1/tree/main) · [CL-CoT 论文记录](https://dblp.org/rec/journals/access/YinLMZZWYSX26) · [基座与数据归因项目](https://github.com/dnaihao/table-sft-eacl-2026)

实现入口为 `scripts/run_selected_representation.py --literature-candidate`。TabFact 的 `--comparison-scopes` 按题目 ID 接收 `row_ids`、`columns`、`measure`、`extreme`，这些声明须从题面和原表预先冻结。成对开发验证入口为 `python -m scripts.run_literature_development`，同一冻结包可先重放结构、再使用真实 tokenizer 检查预算、最后上单卡生成答案。

## 验收口径

使用同一公开输入、原开发样本、权重、预算和评分器。比较两组逐题净变化，并报告计划失败与真实 tokenizer 超预算。WikiTQ 使用项目现有官方匹配，FeTaQA 记录语料 BLEU、ROUGE 与事实复审状态。只有通过冻结继续门槛的候选才能进入新的独立确认。单卡串行，短答准确率、事实核验准确率与文本生成指标分别报告。

### 已完成的真实 tokenizer 预检

| 数据集 | 开发题数 | 预检阶段 | 基线最长输入 | 候选最长输入 | 基线／候选超限数 |
| --- | ---: | --- | ---: | ---: | ---: |
| TabFact | 8 | 回答 | 330 | 1927 | 0／0 |
| WikiTQ | 100 | 操作链 | 2709 | 2734 | 0／0 |
| FeTaQA | 100 | 回答 | 867 | 1484 | 0／0 |
| HiTab | 100 | 回答 | 952 | 1458 | 0／0 |

WikiTQ 共有 81 道题实际加入列绑定提示。TabFact 复用原范围析因实验的 8 道开发样本，只诊断全局最值。FeTaQA 和 HiTab 分别沿用 91 条和 76 条可重放的原开发计划，原有计划失败保留在分母。WikiTQ 的 100 题须重新用同一个 32B 比较两种计划输入，因此当前 86 条可重放历史计划只作预检参考。冻结包 SHA-256 为 `804e652d4576efe5369000b7cf2fd2e4fa6c0f775b2a1ba0e9b62b6557fcdf69`。

额外逐题检查表明，TabFact 有 5 道可严格执行全域极值，3 道遇到无法无歧义转换的值后走范围防护。FeTaQA 的 91 个可执行计划均按行复算了每个值和来源坐标。HiTab 的 76 个可执行计划均保留原有证据，其中 65 个有可补充的原始单元格层级路径。

### TabFact 开发诊断已完成

同一 3B 权重及保留适配器，基线 5/8，候选 6/8。救回 1 题，退化 0 题，开发配对区间为 0 至 +37.5 个百分点。发生变化的是核对 1999 年 4 月 8 日是否为全表观众人数最高的一题。基线已选出目标行，但单行证据无法建立全局最高，候选补的是遍历全域得到的极值见证。开发信号只有一题，区间包含零，本项不进入独立确认。逐题复算见 `runs/literature-development-20261210/gpu-tabfact-verified.json`。

同一 GPU0 队列位于 `/memory/tableqa/runs/literature-development-20261210`，worker PID `3834390`，`start_ticks` 为 `1264314936`。核对 `progress.txt`、`terminal.txt` 和各 `gpu-*/report.json`。WikiTQ 保留 32B 的 BF16 权重，部分权重由 CPU 内存承载。当前线上冻结包还未写出逐题教师计划，仓库入口已加上 `teacher-plans.jsonl` 和计划阶段进度，供之后运行与验收使用。

每个数据集出齐后可用 `python -m scripts.verify_literature_development` 独立验收。该入口核对冻结题目与适配器摘要，从生成轨迹复建可重放的提示，复核真实 tokenizer 计数并重算配对分数。当前 WikiTQ 冻结包只能复核完整预测与官方分数，逐题教师计划回放需有 `teacher-plans.jsonl`。

### 2026-12-11 单卡队列终态

FeTaQA 和 HiTab 各完成 100 道开发题。两组共 400 条问答记录通过逐题回放、真实 tokenizer 计数与配对评分复算。下列差值均为候选减基线，样本失败计入原分母。

| 数据集 | 开发结果 | 配对 95% 区间 | 独立确认 |
| --- | --- | --- | --- |
| TabFact | 5/8 到 6/8，净增 1 题 | 0 至 +37.5 个百分点 | 未达门槛 |
| FeTaQA | SacreBLEU 26.44 到 26.59，ROUGE-L F1 0.5104 到 0.5037，两组各有 9 道失败 | BLEU 差 −1.62 至 +1.85 | 未达门槛，人工事实性复审待做 |
| HiTab | 47/100 到 46/100，少答对 1 题 | −3 至 0 个百分点 | 未达门槛 |
| WikiTQ | 32B 规划结束后，加载 3B 问答模型的适配器时显存耗尽 | 无 | 问答阶段缺失 |

原队列的 WikiTQ 教师计划只存在于已退出进程内存，因此问答阶段需要先重建规划。原队列终态、失败日志和两集原始记录已归档到 `runs/literature-development-20261210/verified-download/`，各集 CPU 验收凭证位于同一运行目录的 `gpu-*-tokenizer-verified.json`。

### WikiTQ 分阶段恢复与验收

恢复队列在 GPU0 单卡串行运行。32B 规划进程逐题保存计划并退出，随后 3B 问答进程读取计划。前 3 题通过 CPU 回放后，两个阶段复用已有记录并续跑其余 97 题。最终 100 道题的基线和候选均答对 58 道，候选救回 4 道、退化 4 道，配对差为 0 个百分点，95% 区间为 −5 至 +6 个百分点，未达到独立确认门槛。

200 条问答记录通过逐题回放。本地核对了冻结题目顺序、计划和预测覆盖、报告摘要，并按官方逐题分数独立复算配对区间。原始计划、预测、评分、日志和验收凭证保存在 `runs/literature-development-20261210/wiki-retry-20261211/verified-download/`。

## 逐项清单

| 文库 PDF | 本轮用途 |
| --- | --- |
| Borisova 等 - 2025 - Table Understanding and (Multimodal) LLMs A Cross-Domain Case Study on Scientific vs. Non-Scientifi | 数据集、表格表示和评测背景 |
| Cao和Liu - 2026 - TableMaster A Recipe to Advance Table Understanding with Language Models | 入选代码与方法核查 |
| Chen 等 - 2024 - TableRAG Million-Token Table Understanding with Language Models | 入选代码与方法核查 |
| Cho - 2024 - ACCIO Table Understanding Enhanced via Contrastive Learning with Aggregations | 对比训练、过程信号或范围监督的相关工作 |
| Cholakov和Kolev - 2022 - The GatedTabTransformer. An enhanced deep learning architecture for tabular modeling | 表示、模态或骨干工作，本轮不改骨干 |
| Deng 等 - 2024 - Tables as Texts or Images Evaluating the Table Reasoning Ability of LLMs and MLLMs | 数据集、表格表示和评测背景 |
| Deng 等 - 2025 - Enhancing Temporal Understanding in LLMs for Semi-structured Tables | 日期、符号操作或路由的后续消融线索 |
| Deng 等 - 2026 - What Really Matters for Table LLMs A Meta-Evaluation of Model and Data Effects | 基座和训练数据的控制变量 |
| Deng和Mihalcea - 2025 - Rethinking Table Instruction Tuning | 基座和训练数据的控制变量 |
| Eisenschlos 等 - 2021 - MATE Multi-view Attention for Table Transformer Efficiency | 表示、模态或骨干工作，本轮不改骨干 |
| Gong 等 - 2020 - TableGPT Few-shot Table-to-Text Generation with Table Structure Reconstruction and Content Matching | 入选代码与方法核查 |
| He 等 - 2023 - AnaMeta A Table Understanding Dataset of Field Metadata Knowledge Shared by Multi-dimensional Data | 表格预训练、指令微调或数据标注相关工作 |
| Jin 等 - 2023 - TabPrompt Graph-based Pre-training and Prompting for Few-shot Table Understanding | 层级、结构或图表示的备选思路 |
| Jin 等 - 2025 - HeGTa Leveraging Heterogeneous Graph-enhanced Large Language Models for Few-shot Complex Table Unde | 层级、结构或图表示的备选思路 |
| Kimura 等 - Shared Tasks for Table Retrieval and Table QA on Japanese Annual Securities Reports | 数据集、表格表示和评测背景 |
| Li 等 - 2024 - 2D-TPE Two-Dimensional Positional Encoding Enhances Table Understanding for Large Language Models | 表示、模态或骨干工作，本轮不改骨干 |
| Li 等 - 2024 - Table-GPT Table Fine-tuned GPT for Diverse Table Tasks | 表格预训练、指令微调或数据标注相关工作 |
| Liu 等 - 2026 - Multimodal Table Understanding with Difficulty-aware Reinforcement Learning | 表示、模态或骨干工作，本轮不改骨干 |
| Nassar 等 - 2022 - TableFormer Table Structure Understanding with Transformers | 表示、模态或骨干工作，本轮不改骨干 |
| PetitBikim - Leveraging GPT Models For Semantic Table Annotation | 表格预训练、指令微调或数据标注相关工作 |
| Press 等 - 2022 - Train Short, Test Long Attention with Linear Biases Enables Input Length Extrapolation | 表示、模态或骨干工作，本轮不改骨干 |
| Shen 等 - 2023 - SPSQL Step-by-step Parsing Based Framework for Text-to-SQL Generation | 日期、符号操作或路由的后续消融线索 |
| Shrestha 等 - 2025 - Tabular Embeddings for Tables with Bi-Dimensional Hierarchical Metadata and Nesting | 层级、结构或图表示的备选思路 |
| Su 等 - 2024 - RoFormer Enhanced transformer with Rotary Position Embedding | 表示、模态或骨干工作，本轮不改骨干 |
| Sui 等 - 2024 - Table Meets LLM Can Large Language Models Understand Structured Table Data A Benchmark and Empiric | 数据集、表格表示和评测背景 |
| Trabelsi 等 - 2022 - StruBERT Structure-aware BERT for Table Search and Matching | 表示、模态或骨干工作，本轮不改骨干 |
| Wang 等 - 2024 - Chain-of-Table Evolving Tables in the Reasoning Chain for Table Understanding | 入选代码与方法核查 |
| Wang 等 - 2026 - HIPPO Enhancing the Table Understanding Capability of LLMs through Hybrid-Modal Preference Optimiza | 表示、模态或骨干工作，本轮不改骨干 |
| Wu 等 - 2026 - Table-R1 Region-based Reinforcement Learning for Table Understanding | 对比训练、过程信号或范围监督的相关工作 |
| Xing 等 - 2026 - MMTU A Massive Multi-Task Table Understanding and Reasoning Benchmark | 数据集、表格表示和评测背景 |
| Yang 等 - 2022 - TableFormer Robust Transformer Modeling for Table-Text Encoding | 表示、模态或骨干工作，本轮不改骨干 |
| Yang 等 - 2025 - TableGPT-R1 Advancing Tabular Reasoning Through Reinforcement Learning | 对比训练、过程信号或范围监督的相关工作 |
| Yin 等 - 2020 - TaBERT Pretraining for Joint Understanding of Textual and Tabular Data | 表示、模态或骨干工作，本轮不改骨干 |
| Yin 等 - 2026 - Contrastive Learning-Enhanced Chain-of-Thought Optimization for Complex Table Question Answering | 对比训练、过程信号或范围监督的相关工作 |
| Zha 等 - 2023 - TableGPT Towards Unifying Tables, Nature Language and Commands into One GPT | 表格预训练、指令微调或数据标注相关工作 |
| Zhang 等 - 2025 - TableMoE Neuro-Symbolic Routing for Structured Expert Reasoning in Multimodal Table Understanding | 日期、符号操作或路由的后续消融线索 |
| Zhao 等 - 2024 - TabPedia Towards Comprehensive Visual Table Understanding with Concept Synergy | 表示、模态或骨干工作，本轮不改骨干 |
| Zheng 等 - 2024 - Multimodal Table Understanding | 表示、模态或骨干工作，本轮不改骨干 |
| Zhou 等 - 2025 - Texts or Images A Fine-grained Analysis on the Effectiveness of Input Representations and Models fo | 数据集、表格表示和评测背景 |
| Zhou 等 - 2026 - Benchmarking Multimodal LLMs on Recognition and Understanding over Chemical Tables | 数据集、表格表示和评测背景 |

### HTML 快照

- 101/2305.html · [2305.11061] SPSQL: Step-by-step Parsing Based Framework for Text-to-SQL Generation
- 108/2108.html · [2108.12409] Train Short, Test Long: Attention with Linear Biases Enables Input Length Extrapolation
- 115/2203.html · [2203.14278] StruBERT: Structure-aware BERT for Table Search and Matching
- 120/2201.html · [2201.00199] The GatedTabTransformer. An enhanced deep learning architecture for tabular modeling
- 130/2401.html · [2401.04398] Chain-of-Table: Evolving Tables in the Reasoning Chain for Table Understanding
- 22/2409.html · [2409.19700] 2D-TPE: Two-Dimensional Positional Encoding Enhances Table Understanding for Large Language Models
- 28/2307.html · [2307.08674] TableGPT：将表格、自然语言和命令统一为一个GPT
- 31/2512.html · [2512.20312] TableGPT-R1：通过强化学习推进表格推理
- 35/2502.html · [2502.17315] HIPPO: Enhancing the Table Understanding Capability of LLMs through Hybrid-Modal Preference Optimization
- 39/2506.html · [2506.05587] MMTU: A Massive Multi-Task Table Understanding and Reasoning Benchmark
- 42/2501.html · [2501.19378] TableMaster: A Recipe to Advance Table Understanding with Language Models
- 46/2506.html · [2506.21393] TableMoE: Neuro-Symbolic Routing for Structured Expert Reasoning in Multimodal Table Understanding
- 60/2507.html · [2507.00152] Table Understanding and (Multimodal) LLMs: A Cross-Domain Case Study on Scientific vs. Non-Scientific Data
- 65/2501.html · [2501.14717] What Really Matters for Table LLMs? A Meta-Evaluation of Model and Data Effects
- 8/S0306457325002390.html · Efficient Table Embeddings via Self-Supervised Structural-Semantic Graph Autoencoder - ScienceDirect
- 84/S0925231223011864.html · RoFormer: Enhanced transformer with Rotary Position Embedding - ScienceDirect

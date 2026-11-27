# 当前采用的第三章方案

## 2026-11-23 推荐入口与保留权重

统一入口仍是`python -m scripts.run_selected_representation`，默认配置改为`configs/retained_method_20261123.json`。此前推荐文档仍指向未微调3B，不能代表后续已保留的模型；现在按数据集加载各自LoRA，原三集使用R2单任务提示，HiTab使用层次表管线，均关闭模型摘要。准备与回答分进程运行，全题最多一次修复，输入3584/生成512 token。

| 数据集 | 保留的3B适配器 | 历史一次独立确认 |
|---|---|---:|
| WikiTQ | 原512训练来源，checkpoint-32 | 45% |
| TabFact | 4096来源，checkpoint-256 | 66% |
| FeTaQA | 4096来源，checkpoint-512 | 语料BLEU26.7498 |
| HiTab | 独立512来源，checkpoint-64 | 49% |

这些分数来自已冻结的历史源码和样本，不是本次入口修正后新测的分数。当前修复代码保留独立版本；严格复现历史结果请用相应归档。HiTab52%开发探索、原生32B回答及新的行ID选取协议均未进入默认。

上述LoRA是各数据集的答案监督适配器，规划仍由32B完成，不能称为单个3B操作链学生；S1/S2蒸馏尚在准备。

在GPU14模型文件可用的仓库根目录执行：

```bash
python -m scripts.run_selected_representation prepare --samples path/to/samples.jsonl --output runs/retained-new/prepared.jsonl
python -m scripts.run_selected_representation answer --samples path/to/samples.jsonl --prepared runs/retained-new/prepared.jsonl --output runs/retained-new/predictions.jsonl
```

HiTab输入须保留适配器生成的层次元数据，不能当普通扁表载入。混合数据集输入会按数据集切换QA适配器；元数据逐一记录实际模型配置。两阶段启动前校验所需适配器两文件联合hash，禁止因路径相同就接受被覆盖的权重。缺少对应适配器时明确失败，不回退原生3B。答案评测继续分别使用WikiTQ官方指称、TabFact标签、FeTaQA标准BLEU/ROUGE、HiTab官方有序匹配，不把这些分数混为同一指标。

## 历史表示对照：2026-11-12

以下为保留的旧流程。需要运行时在两条命令中均显式添加`--policy configs/active_method.json`；该文件不包含后续任务LoRA。

2026-11-12 按用户要求，暂不使用模型生成行级摘要。选择本轮相同模型、公共操作计划下的开发对照中得分最高的读出方式：

| 数据集 | 当前读出方式 | 开发对照分数 |
|---|---|---|
| WikiTQ | 程序模板：表头与单元格值转成文本 | 准确率 37% |
| TabFact | 程序模板：表头与单元格值转成文本 | 准确率 67% |
| FeTaQA | 关键行表格 | BLEU 15.2075 |

这里的“最高”仅指本轮三种表示的开发对照。FeTaQA 按 BLEU 选择，其他指标并非全部最高；WikiTQ 模板相对表格的差值置信区间仍跨零，不能声称已证明更优。原始结果见 [WikiTQ 对照](chapter3-representation-development-results.md)和[扩展对照](chapter3-representation-extension-results.md)。

## 执行方式

在 GPU14 仓库根目录、已安装本项目的环境中运行；模型路径在 `configs/active_method.json` 中指定。使用已冻结的规范评测样本 JSONL，不需要重新采样或训练。

```bash
export PYTHONPATH="$PWD"
export MKL_THREADING_LAYER=GNU
python scripts/run_selected_representation.py prepare --samples path/to/samples.jsonl --output runs/selected-new/prepared.jsonl
python scripts/run_selected_representation.py answer --samples path/to/samples.jsonl --prepared runs/selected-new/prepared.jsonl --output runs/selected-new/predictions.jsonl
```

两个阶段分进程，分别复用原对照的 32B 计划模型和未微调 3B QA 模型。输入上限 3584 token、生成上限 512 token，全流程最多一次修复。prepare 只执行操作链并保存关键行；answer 复用已评测控制组的提示，直接读取表格或确定性模板，无模型摘要生成、摘要校验和摘要修复调用。

四类公开操作名称仍保留；`Generate_key_rows_abstract` 在这一准备入口作为交接边界，不实际生成模型文本。准备产物绑定样本、策略和推理配置哈希；缺失、重复或变更会报错，准备失败保留在预测分母中。输出标为未批准训练，不能直接视为新的合格监督数据。

运行时选择新的输出路径，入口拒绝覆盖旧结果。旧摘要实验入口、通用 CLI 默认值、检查点与冻结产物继续保留用于复现；后续采用本页入口。第四章查询计划不变。本次仅切换采用方案，没有重新启动 GPU 评测或训练。

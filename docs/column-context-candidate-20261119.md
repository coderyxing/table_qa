# 二级表头列上下文：CPU候选

## 训练侧后续（仍无新准确率）

用户已授权训练来源CPU修复，已完成保守结构规则与可见行引用/不可见原值矩阵验收。3977训练表中478结构候选，4096来源无损消息闭环通过；完整证明载荷造成3个超限，改为无损引用/矩阵后零超限。只是训练侧CPU证据，不是通用识别质量或提分证明，详见[训练侧验收](header-structure-cpu-20261119.md)。下文保留首轮3个显式夹具的过程，原包不改写。

## 后续补充：三例真实tokenizer预算已通过

已复用本地独立依赖，对旧91条实际QA输入计数校准全部一致。三个候选输入分别600／1293／714 token，均未超3584；仅三例，不外推为通用方法验收或提分。详见[column-context-tokenizer-20261119.md](column-context-tokenizer-20261119.md)。原候选归档保持原样，以下首轮字节统计仍为历史记录。

## 已实现的范围

针对原开发诊断发现的二级表头在筛选后丢失问题，新增独立候选模块tableqa/column_context.py。它不接入默认教师、QA、训练或执行器，不改变四类操作；只提供显式声明、原值回读和可选QA载荷构造函数。没有新模型输出或准确率。

声明绑定完整有序原矩阵摘要与规范rN坐标。调用者明确提供上下文行，模块仅从table读取对应原值，输出原cN、父表头与原单元格坐标。它不猜测首行，不删除或填充表，不把单元格文字改写成推断标签。坐标校验只能证明声明来自该表，不能证明其语义角色确实是表头。

候选拒绝越界、重复或布尔坐标，拒绝错表或换行后复用旧声明，拒绝未知元数据字段、派生列和聚合行，拒绝与原表值不符的QA证据。None、空串、零和False保留原类型。当前只支持带原行列坐标的table证据，不假装覆盖文本证据和聚合上下文。

## CPU验收

12项新增测试全部通过；连同原表示、QA修复、序列化和诊断边界检查，共38项通过，日志runs/column-context-candidate-20261119/tests.log。

原开发11878、17620、1773三个案例逐一验收：显式r0上下文在筛选后仍能回读Apps/Goals、Season/Club/League、Actual Votes/Percentage；旧系统消息和旧QA载荷其他字段完全保持，原矩阵未修改。移除参考、highlight等监督字段后新提示逐字不变。

这3个r0声明只是已检查案例的诊断夹具，不能充当通用规则、训练批准或测试侧人工干预。原开发100题有18题出现重复父表头，这只是结构审阅信号，不能称18题有表头丢失或18题会改善。

| 案例 | 原QA用户载荷UTF-8字节 | 候选字节 |
|---|---:|---:|
| 17620 | 451 | 1180 |
| 11878 | 1629 | 2702 |
| 1773 | 493 | 1438 |

字节不是token。首轮默认Python搜索路径没有transformers/tokenizers，未安装依赖、下载模型或访问服务器；当时真实tokenizer预算未验收。后续找到项目已有独立依赖并完成上述三例验收，完整记录另存补充文档。新增上下文会增加输入长度，需要后续实际检查。

## 尚未解决的部分

1. 真实数据的表头识别与声明来源尚未冻结。必须依靠可靠结构或训练侧审核，不能把三个开发ID的手写声明推广到正式推理。
2. 教师与QA共同使用、训练／推理提示一致性和独立方法标识需要在正式候选协议中统一。目前只有CPU消息候选，方法摘要绑定本轮源码、三个声明与实际提示。
3. 聚合列的上下文来源映射未实现；当前显式拒绝。它不修复所有计划语义错误或QA遗漏，也不能解决11878实体沿革导致的统计范围歧义。
4. 无新GPU调用、训练、确认或test；没有准确率增益。现有三集与HiTab成绩不变。

## 文件与复现

- tableqa/column_context.py：候选构造及校验，未由现有推理入口导入。
- tests/test_column_context.py：12项新边界测试。
- scripts/preflight_column_context.py：固定原开发3例CPU回读，并只对原100题统计结构审阅信号。
- runs/column-context-candidate-20261119/report.json：源码、原输入与候选提示摘要及验收范围。
- candidate-prompts.jsonl：仅3个诊断提示，标明training_approved=false；不能送入训练或评测队列。

```powershell
python -X utf8 -B -m scripts.preflight_column_context
python -X utf8 -B -m unittest tests.test_column_context tests.test_representation tests.test_selected_representation tests.test_accuracy_repair tests.test_serialization tests.test_development_error_audit -v
```

用户此前要求不启动GPU，本轮遵守。新增GPU对照或训练仍需另行确定范围。

完整候选包为runs/column-context-candidate-20261119/evidence.zip，逐成员回读记录在archive-verification.json；默认管线7个文件已与前一轮诊断归档逐字比对相同。

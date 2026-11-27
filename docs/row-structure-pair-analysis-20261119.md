# 配对结果的离线诊断与审阅工具

## 统计口径

新增 `scripts/analyze_row_structure_pair.py`，只读取已独立重放的数据，不调用模型。输入必须保持两组同题、同顺序、同公开样本hash及所声明方法/反馈版本；失败题不得缺失。

报告按组统计prepared题数、QA实际被调用的题数、QA实际空证据题数、超限、最终失败类型、调用/修复/token及后端时间。未进入QA的失败不会算成“QA空证据”；未知token不会当成零。另列双完成、仅控制完成、仅候选完成、双失败的逐题转移，以及两组都完成时的答案文字变化。answer_accuracy与人工事实一致性保持null，文字变化不当纠错。

## 与实际验证数据绑定

配对独立重放报告新增proposal hash及两组逐条record_hashes。分析入口必须核对这批摘要，拒绝对重放后被改动的答案或成本继续出报告。新冻结v3包68输入manifest为 `c9a77e9c7d51972910f98ef9ccf3d9e8034aa75ecd32b373655b0c30da6b56a8`，试跑范围proposal hash仍为694983581c3c968fbdcad2d047043e3f9e89a6087c24cf788d5ebf18eb8e4c5b，样本/模型/调用上限不变。

## 方法隐藏审阅清单

真实结果通过重放后，工具才生成公开问题/原表/实际QA证据及随机A/B答案清单；无合法答案以null保留。方法、原问题ID、记录摘要和失败状态映射放在包外私有文件，不进入reviewer-package.zip。计算声明仅作为公开证据，不包含规划输入的编码/组别元数据。

人工模板分别检查答案支持、范围支持、新增/遗漏事实和数字实体问题，human_reviewer/signed_at为空、review_complete=false。空问题列表不是审核通过，不生成训练批准。工具没有发送给任何审核者，也没有进行真人或双盲审核。

## CPU验收与当前状态

51项相关测试通过，含缺失失败题/混组拒绝、文字变化不等于准确率、无QA不当空QA、未知成本保持未知，以及公开审阅材料隔离。新冻结包的40条合成记录/80次回放及逐条摘要绑定通过，分析预览成功。

合成模式仅生成analysis-preview/summary.json，不制作含假答案的正式审阅包，避免把CPU样例误当真实预测。真实运行需要使用不带--synthetic的入口，且必须已有完整独立重放报告。

```text
python -X utf8 -B -m scripts.analyze_row_structure_pair --root <配对目录> --synthetic
python -X utf8 -B -m scripts.analyze_row_structure_pair --root <实际配对目录>
```

截至本次准备，GPU范围选择仍待回复；无authorization、无真实results、无GPU队列。没有新LLM/训练/开发确认test评测或新准确率，旧结果不改。

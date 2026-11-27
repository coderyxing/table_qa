# FeTaQA 一次预算教师复查对照

已启动独立FeTaQA一次预算教师复查对照。GPU14 /memory/tableqa/runs/fetaqa-plan-review-20261117，原队列PID1581418，最新实查review5/100且双A40实际推理。复用原R2的100个固定准备：89个prepared且repairs=0的候选用剩余一次预算复查，11个失败或已用预算者保持原准备，不删题。32B只看公开原表、候选四类操作和执行后行列ID／派生值，无参考答案或标注行；可原样返回或修订，失败不回退旧候选。新增复查消耗唯一共享预算，3B QA无额外修复；每个最终提交候选最多8操作，原候选与修订的实际执行／调用成本分别留存，原首轮成本复用不当作新测端到端延迟。metrics.repairs在这里包含复查预算消耗，不等于实际改对次数，后续另报计划JSON变更与复查新增失败。

模块tableqa/plan_review.py SHA=0cc7e9c170ee81a87e9b8b12fed5c2b29c94184912a30b2ec27bc43c1643124e；入口scripts/run_fetaqa_plan_review.py SHA=d22ac4bc3530121c97b41fd1f4bf8cd254ff3018f91e008dd07c769b7f90aad6。服务器继续用8a冻结库及原4096题FeTaQA QA权重，未带入新not_contains或双视图失败适配器。真实tokenizer89个提示最长2745/3584，生成512；预算预检与实际首次消息逐字一致的回归通过。本地343项339通过4可选跳过，日志runs/teacher-plan-review-tests-20261117.log。8文件冻结归档已本地逐一核验，runs/fetaqa-plan-review-20261117/freeze-evidence.zip SHA=d64cc9938ea8d515e5cd1229da16d7a9d80c1e939aa50e426d79fa523a95149c。队列顺序复查→固定3B QA→全量CPU重放与配对判分，无新训练／确认／test或新分数；继续先查原PID不重启，不改运行中冻结代码。


## 最终结果

FeTaQA一次预算教师复查已完成，原PID1581418退出、development_verified，两卡空闲。100个准备及200条QA通过真实tokenizer精确重放；实际复查89次，操作JSON变化12题，新增1个JSON格式失败，失败9→10。标准BLEU26.4432→25.4246，差-1.0186，本次配对95%CI[-2.0706,-0.2142]（探索对照，未做全研究多重比较校正）；ROUGE亦下降，不采用、不扩大此方案。新增复查115058输入token、6821输出token、936.33秒模型生成（不含加载／预热；原首阶段成本复用，不冒充端到端）。449文件归档已本地逐一校验，runs/fetaqa-plan-review-20261117/final-verified.zip SHA=be127606c06c85a8983557aa359fca4744b3dc55346ea204f1f9e919c28475e1。此前运行快照过时，不重复启动。

已异步询问是否允许新增7B QA独立规模对照并保留3B；原用户要求32B＋3B，未答复前不更换规模、不下载或启动7B。默认配置不变；原开发最高观测仍61%／77%／标准BLEU26.6523，不能称单3B链学生、正式test或可靠达到图片水平。目标active，当前汇总docs/accuracy-status-20261117.md。

# 独立确认题冻结

已更正独立确认可用性判断：原用户计划每集100题，不要求100张不同表。旧select_confirmation每表一题是额外限制，保持旧实现供历史复现；新tableqa/confirmation.py按题公开身份哈希seed2078抽样，不读答案、分数或输入长度，排除全官方训练表和900道已用评测表ID及指纹，同表标点／空白重复题不充数。实际WikiTQ45张未用表有356题，已冻结100题来自38张表；TabFact100题来自95表，FeTaQA100题来自100表。是300题／233张表，不是300张独立表；后续必须按表配对bootstrap，不可独立按题bootstrap。

独立CPU重建排除集验证零表ID／指纹重叠、题目覆盖和哈希，冻结时无模型调用或分数。8文件归档已本地逐一校验，runs/confirmation-questions-20261117/frozen-questions.zip SHA=680e0af0b04d1a9efedb0992f18a9ffcf3806b3060dd59727173b6e5b052613e。冻结时346项342通过4可选跳过，runs/confirmation-question-tests-20261117.log。后续WikiTQ／TabFact一次独立确认已完成，分别R2/R3 45%/43%、512/4096 64%/66%，见[independent-confirmation-20261117.md](independent-confirmation-20261117.md)；用户已授权7B独立规模对照并保留3B，FeTaQA已按开发结果冻结7B候选并运行，见[fetaqa-independent-confirmation-20261117.md](fetaqa-independent-confirmation-20261117.md)。不能据确认结果调参。早前只能45题的判断已被实际题数核查纠正，不能继续据它宣称100题确认不可行。

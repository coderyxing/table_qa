# P0声明重抽取终态与解析修复

原队列PID3608364/start1185878177已退出，成功终态`condition_declarations_replayed`、exit0，unix1796115222.0219007。60题全部保留：59次实际生成及返回，1题输入超限。不要重启此队列。

完整397 payload归档SHA为`f2e62af9452c6eb7fb6ba36e94204ef2e09841192aab26efdc911250629877ef`。本地从归档source执行真实60条输入token、输出解码、JSON停止处理及旧解析结论独立重放，全与服务器一致；原397 SHA保持，0新模型调用、未本地加载远程权重。实际凭证：`runs/p0-condition-declarations-execution-20261201/local-independent-replay.json`。

## 确认并修复的解析缺陷

冻结v1入口直接用严格JSON解码，而59条真实返回均带外层代码围栏，因此原结果为59 invalid、1输入超限。该原始失败保留，不能改成“当时成功37条”。59条中12条output_limit_hit，生成长度并非所有失败的原因。

当前解析器`condition-declaration-json-envelope-v2`接受完整外层json/空语言围栏，再用原严格解码器处理全文；拒绝不完整围栏、散文包裹、其他语言、额外尾文、重复键和非有限值。不猜括号、不改列/行域、不把不确定声明伪装resolved。公开声明协议和消息没有改变，但解析器版本及源SHA独立记录，历史source不覆盖。

`scripts/reparse_condition_declarations.py`先重新核对全部397原件SHA及实际独立重放凭证，再离线解析同59条原始text。产物`runs/p0-condition-declarations-reparsed-20261201`：

|结果|题数|
|---|---:|
|结构解析通过|37|
|其中结构可进入CPU条件检查|22|
|其中仍标未解析|15|
|未通过声明解析/约束|22|
|输入超限|1|

22条失败包括：不完整/不支持围栏12、引文不在题面7、resolved两侧均null 2、引文无效1。37并不是语义正确数，22也不是人工批准数；旧错误的主体/列绑定及等价方案仍需审核。没有重新生成响应或重算问答分数。

新解析记录hash为`2ec3ffdf2b391b25c470b66ed05851d3d7f00a5030eac0744c03ff479acebb88`，解析器源SHA为`3e2d03d955163047987c09f9ba3fa3a29905ac318d51dca5b45f2367eabad8e0`。22项相关测试实际通过，日志`runs/p0-fenced-declaration-tests-20261201.log`；新增围栏回归覆盖严格拒绝边界，不把宽松修补当合法计划。

## 后续仍需完成

五种校准策略已在读取新逐题输出前登记，`runs/p0-calibration-registration-20261201.json`绑定协议及规范SHA。下一步固定这37条可解析声明及23条失败/超限状态，按同51个旧首候选分别执行无语义规则、条件、输入域、双侧域和声明必需对照，完整报告20/31历史AI分母、未覆盖、误拒和错误放行。规则未覆盖不是语义通过；人工审核仍缺，不冻结正式配置，不据标签逐题改条件。

本轮另完成P1—P3证据盘点及第四章采集阶段覆盖审计，见`docs/experiment-requirements-inventory-20261201.md`。当前无GPU队列；P0—P3完整目标未完成、四集历史独立成绩和默认不变，未推GitHub。

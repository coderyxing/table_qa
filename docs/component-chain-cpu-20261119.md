# 显式分量候选的完整链验收

新增 `tableqa/component_chain.py` 独立入口 `run_component_chain`，方法 `explicit-component-chain-cpu-v1`。仍只接受四个公开操作名，最多8步，必须以Generate_key_rows_abstract交给QA。先检查全链列依赖，再执行；未来使用聚合输出筛选、分组丢列、提前投影删列均按实际依赖处理。此CPU入口没有模型交互，显式拒绝requires_feedback=true，避免绕过反馈边界。

候选只给groupby声明的component使用新算子，其他步骤复用现有执行器。每步保留公开操作、前后状态及累计证据，分量聚合另保存源字符跨度和输入行域。解析失败携带步骤号，调用者原表不变；旧纯标量链结果与原执行器一致。默认解析器/推理/训练没有调用这个入口。

## 真实训练表执行

读取已绑定4096条官方train来源的公开表，选取此前训练盘点中表hash为 `00b9b1c029a171e14ad2359b3067b8e01a105caddaa02fa3ba3f0492f4ea02fa` 的Ralph Graham表。

研究者构造四步链：Team列等于Wichita；保留Year/Team/Overall；Overall以显式两个分量求和；交给QA。实际输入行r1、r3、r4为5–4、5–5、7–4，结果17–13，与原表r5小计一致。数值lineage仅为r1:c2、r3:c2、r4:c2，未混入r5小计或其他球队。原表状态不变，重复执行的状态与完整trace相同。

这是研究者在训练表上指定的范围，不是原官方问题的模型计划、不进入监督，也不是模型选行能力的证明。小计一致只说明本例计算和来源可还原，不能把它泛化为所有表都有可靠小计。

## 验收及边界

24项相关测试通过，覆盖完整链、未来输出依赖、投影误删、晚步骤失败回滚、操作预算、终止边界、反馈约束、旧标量等价及已有聚合边界。

运行：

```text
python -X utf8 -B -m scripts.verify_component_chain_cpu
python -X utf8 -B -m unittest tests.test_component_chain tests.test_component_aggregation tests.test_empty_aggregate_validation -v
```

产物 `runs/component-chain-cpu-20261119/verification.json` 绑定训练来源SHA及候选源码，保存公开表、完整链、trace、独立逐分量算术检查。`tests.log` 保存测试结果。

未修改先前候选证据包、服务器冻结库或历史预测。无模型调用、训练、开发/确认/test读取或新增分数。下一步应明确模型可见的参数规范和行域声明，检查其与QA证据及未来训练提示能否保持一致；不能因为CPU链跑通就直接扩大训练或宣称提分。

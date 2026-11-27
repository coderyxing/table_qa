# 行结构候选的独立运行接口

## 接入方式

component_runtime.predict_component_candidate新增显式 `plan_variant='row_structure'`。默认仍选component；主推理流程及旧冻结包均未接入行结构候选。未知名称明确拒绝，不能因拼写错误静默改用其他方法。

行结构版本使用row_structure共享构造器，独立method_spec绑定基线提示、编码说明、适用条件及不自动选行的策略。结果记录plan_variant和plan_source_audit，包括原表摘要、结构位置、压缩位置及适用情况。与旧方法区分，不混入旧摘要或旧训练记录。

规划输入可无损编码重复行；执行器始终读取原始sample.table。模拟链证明：插入一个重复章节行后，筛选A/B赛季的实际行ID仍为r1/r2、分量结果19/7，章节行并未由程序自动删除。原始矩阵不变，QA仍由实际执行结果重建。修复只在同一编码载荷上增加短码，题目、原表信息和row_patterns保持一致。

## 验收

41项相关测试通过，覆盖新opt-in闭环、原矩阵绑定、修复载荷不变、独立方法身份、默认路径区分，以及原分量/预算/JSON/操作链回归。

官方32B tokenizer检查全部4096train输入，枚举12种短反馈码、固定步骤号7，共49152个修复载荷。当前行结构候选首轮最长3444、修复最长3459，超3584题数0。source/代码hash与方法说明保存在 `runs/row-structure-runtime-cpu-20261119/budget/verification.json`；tests.log保存测试结果。旧预算报告没有被覆盖。

重建命令：

```text
python -X utf8 -B -m scripts.audit_component_repair_budget --plan-variant row_structure --output <新的证据目录>
python -X utf8 -B -m unittest tests.test_row_structure_runtime tests.test_row_structure tests.test_component_runtime tests.test_component_feedback tests.test_component_messages tests.test_component_chain tests.test_component_aggregation tests.test_plan_error_location -v
```

预算检查使用已有本地依赖与官方缓存，不加载模型。QA消息规则未因编码而改变，但未来新计划生成的QA状态仍需逐次预算校验，不能把本预检理解为所有未来QA都安全。

## 后续比较必须保持的条件

若准备新GPU对照，应该让控制与候选共享当前错误码v2、静态校验定位修复、模型及解码设置，仅改变规划行结构输入；不能直接把它与旧20题反馈v1结果相减，称为行结构因果收益。新方案还要独立绑定冻结入口和范围，取得新增GPU选择后才启动。

当前全部为CPU/回放后端验证：无新真实模型调用、训练记录、训练、dev/确认/test评测或准确率结果。模型是否读懂编码、是否选择正确数据/汇总行仍未证明，整体提分目标未完成。

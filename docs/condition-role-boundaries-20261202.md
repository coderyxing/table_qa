# 条件声明角色边界

selection负责改变候选行、顺序或位置：filter、sortby、first/last/relative/extreme均属于此类，即便题目在比较数值或询问最高/最低。statistic专指group_aggregate的聚合计算；不能因为操作“看起来像统计”就把排序或取首行归入statistic。assertion检查已准备证据上的主张真假，不改变候选行。after仍记录依赖，input_from单独指定数据来源。

独立合成题使用三行owner/price，声明排序selection→first selection→cell assertion，实际四类计划完整执行及重放。真/假断言均完成，不强迫真值；将sort或first改标statistic仍拒绝，保持原契约。tests/test_role_order_selection.py两项新增机制测试与范围/schema相关测试合22项通过。

这说明现有执行器具备正确角色路径，不说明旧10题均可被纠正或语义合法；没有改旧声明/历史分数，没有放松规则。未来接口应明确此表并使用完整合成示例，必须独立方法/来源/预算验收后再验证，不在已研究100题无限叠提示。当前没有新增GPU或训练。

## 复合断言的适用边界

对本轮17未解析来源的末次声明，14题含多个assertion：10题同input_from，4题不同input_from（含主动unresolved）。同引用只说明候选状态相同，不证明单行、充分证据或and/or语义；未自动合并、未改分数。逐例记录multiple-assertion-scope-audit.json。

现有expression对单行可执行and/or比较树；合取真假、析取两真一假及多行拒绝均经完整predict/replay实际验证。tests/test_role_compound_assertion.py与排序边界合4项测试通过。不能用该能力冒充跨分支断言支持，也不能把多行取首行来强行通过。下一接口应展示明确的单行合成表达式语法，跨范围需另有只读分支绑定与终点合成设计，不能复活删行或从答案倒推范围。

# 显式分量聚合CPU候选

## 实现与接口

新增独立模块 `tableqa/component_aggregation.py`，方法标识 `explicit-component-groupby-cpu-v1`。入口 `execute_component_groupby(state, operation)` 返回新表状态及来源审计，仅接收原四类中的groupby动作，不增加第五类动作，不生成代码。

例：对已经选定行域的Record列c1计算第一个分量：

```json
{"op":"Groupby_or_sortby_column","mode":"groupby","by":[],
 "aggregations":[{"fn":"sum","column":"c1","as":"wins",
 "component":{"delimiter":"–","parts":2,"index":0,"label":"wins"}}]}
```

模型必须显式指定分隔符、2或3个分量、零起始位置及标签。首版只接受完整非负整数元组；缺失、负数、括号百分比及其他后缀均拒绝，不自动规范化或跳过行。标量sum/mean/min/max和count可在同一聚合中并存，count不允许component。

算子内部使用临时数值缓冲列执行已有聚合，输出不暴露内部列；不向模型增添derive步骤。审计记录实际输入行ID/列、原列、输出列、当前源单元格字符跨度、原始单元格lineage及声明标签。分量标签不证明语义；年份2020–2021也可能机械解析成功，semantic_correctness与range_correctness均明确为not_proven。

## CPU验收

17项测试通过，见 `runs/component-aggregation-cpu-20261119/tests.log`，覆盖分组、两个分量、三个分量、零值、sum/mean/min/max及标量混合、字符跨度及来源、未知列、空行域参数校验、重复输出、临时名称冲突、解析失败后原状态不变，以及旧协议仍拒绝新参数。

专门的行域例证明：8–3、11–4、Total19–7一起累计会得到38–14；先明确保留两个赛季行才得到19–7。算子不会自行识别并删Total，因此这项能力不能代替范围检查或教师计划语义审核。

`python -X utf8 -B -m scripts.verify_component_aggregation_cpu` 只读取已绑定官方train来源及训练侧盘点。1872个表头线索单元格逐个核对原表hash/坐标/值，1801个完整元组通过、3602个字符跨度验证；71个按首版完整元组规则拒绝，未静默转换。仅记录机械可解析比例，非语义正确率或轨迹合格率。单行真实训练表执行演示保留原坐标，明确标为研究者构造，不是教师轨迹或训练监督。

## 使用边界与后续门槛

尚未接入默认操作解析器、提示、推理、蒸馏或训练。原four-types-v2仍拒绝component字段，避免新参数混入历史记录；旧core和服务器8a库本轮未修改。产物 `runs/component-aggregation-cpu-20261119/verification.json` 绑定当前候选及core源码hash，历史分数不变。

下一步应在训练侧构造完整候选链，验证显式列/范围声明与汇总行的关系，明确复合字段语义及不支持形状如何保留原证据。只有这些验收通过，才值得准备独立版本的协议、提示及模型对照。当前没有新训练记录、模型调用、确认/test读取或提分结论。

# QA预算压力检查与调用前校验

## 本轮修改

独立component_runtime入口增加首轮/修复的调用前tokenizer检查，固定输入3584、真实后端生成上限512。真实后端必须提供阶段tokenizer或自身tokenizer，没有分词依据时明确失败，不凭字符估算。ReplayModel可无预算回放，但记录为CPU回放专用，不能当预算验收。

超限在CallLedger调用生成后端前抛出ContextLimitError，保存实际长度、预算及失败记录；不裁剪，不补调用，也不把超限本身再送模型修复。预算检查另列budget_checks，后端调用数不包含被预检拦截的生成。QA格式错误消耗唯一修复机会后，若修复输入超限，仍失败且不调用第二次QA。

30项相关测试通过，含上述QA首轮/修复超限边界、真实后端缺tokenizer拒绝，以及既有提示/链/算子回归。已存在的默认LocalModel预算逻辑未修改；本候选增加前置记录和保护。

## 真实训练输入压力检查

只读已绑定官方train4096来源，用单步Generate_key_rows_abstract保留完整原表交给QA，构造研究者压力路径。全部用官方3B tokenizer实际编码：首轮最大3295，QA无步骤号的JSON_FORMAT/QA_SCHEMA/PARAMETER三种修复最大3303，超限均0。并用最坏修复样本进行实际tokenizer＋ReplayModel闭环检查。

这不是默认全表回退，也不是教师选出的轨迹，没有生成训练记录或新答案评分。未来模型可能输出更长计算标签、多次聚合或其他状态，不能由这组压力输入证明所有未来状态都不超限；逐次前置校验负责明确拒绝这些情况。

产物 `runs/component-qa-budget-20261119/verification.json` 保存逐题长度、回放记录与代码hash；tests.log为30项测试日志。运行：`python -X utf8 -B -m scripts.audit_component_qa_budget`，使用已有离线tokenizer依赖。

## 待选择的真实模型小试跑

已准备独立方案 `runs/component-train-pilot-proposal-20261119/proposal.json`，执行未批准。不是重新运行原开发或确认集：从已验收train来源中，按表头线索及record/overall题面筛出49题48表，按seed2090身份哈希固定20题/20表，不读答案或成绩排序。

保留32B教师＋原3B checkpoint512，不训练；最多40次首轮生成，加全题共享一次修复共不超过60次，无预热调用。两阶段3584/512、greedy、BF16、seed42。所选规划首轮最大2005、固定反馈最大2020。

目标是20题全覆盖的生成可执行性、独立重放与范围/分量语义诊断。训练题被现有QA训练使用过，因此不能据此宣称准确率泛化提升。失败保留、不按参考筛选在线计划，不扩采、不自动训练、不读dev/确认/test。

方案hash：`5028b4c163a9c50cdba3f8c3b881e8b0cfae36480a3eb59a201973b8e05a097d`。真正启动前仍需补独立冻结入口、源/权重身份检查和实际token记录，再取得用户对新增GPU范围的选择；当前无队列或模型调用。

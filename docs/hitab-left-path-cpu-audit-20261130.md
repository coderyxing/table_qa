# HiTab层级条件的CPU能力复核

## 结论

只复核已使用训练题446a814fd4cb13a68ae1ed90e7508b25的公开原表，未查看正在运行的独立验证中途答案。官方train重建与原归档SHA匹配。原模型链保留c1=1994/1995 mean和c11=2015 mean，但在c0先eq females再eq65to74导致空集。表格和左轴路径未丢失；不是必须增加第五操作才能表达该筛选。

研究者使用现有四类操作CPU演练：先保留c0/c1/c11/c15/c16，在@left_header_paths的c15 contains females，再c0 eq65to74，得到原r18，两个年份值0.787和0.825均保留。没有新模型QA、自动计划修复或准确率改善。

另做同表男女性别边界反例：contains males同时匹配males和females，留下r9+r18；这符合普通字符串contains定义，却不能当作精确层级节点匹配。利用已知canonical JSON的完整value字面边界可在本表单独留下r9，但不应把依赖序列化细节的手写模式当成通用节点API或模型能力。

## 研究边界

该结果支持今后研究更明确的祖先/叶条件绑定与精确节点匹配，不能凭单表见证声称普遍收益。不要修改通用contains语义，以免破坏合法子串筛选；不要因合法空结果统一硬拦截。若未来增加参数，仍应放在原Select_key_rows类型内，以独立协议、一般规则和新训练来源进行CPU/真实模型对照，不能偷偷混入当前独立验证。

完整操作/执行trace/原单元格/模型旧链与来源SHA存于runs/hitab-left-path-capability-20261130/evidence.json。0新模型调用、0训练批准；不作为few-shot示例或训练数据，不改变当前默认/四集独立分数。


## 独立精确坐标CPU原型

新增tableqa/hitab_left_nodes.py的select_left_nodes：只接受经过canonical可还原检查的原HiTab左轴节点单元格坐标，要求全部节点属于同一条原左路径；跨分支或同一行的不同路径不拼成虚构路径。只从当前投影/筛选/排序后的原行域保留，保持原值/类型、顺序和lineage；拒绝聚合/外来行、被篡改值与来源、已交接状态和删除的路径列。先检查再深拷贝，失败不改调用者；记录决策读取的路径特征和原节点证据。合法不匹配返回空域。

该函数没有注册到core或operation_language，也没有模型提示、协议或默认推理入口调用。旧four-types-v2仍拒绝left_nodes模式，不增加第五类型。未来若接模型，必须使用独立协议/方法身份/训练来源与真实调用重放，不能因CPU函数存在就称已具备模型层级推理能力。

7新增测试覆盖males/females精确分离、0/False/None/空串保真、同路径与跨路径、当前域不复活、删路径列拒绝、未知/重复节点与来源篡改回滚、监督隔离、未接模型协议。全回归791项，784通过7可选跳过，runs/hitab-left-nodes-cpu-full-tests-20261130.log。

同一已知train来源的研究者见证已执行：女父/女叶坐标留下r18、男父/男叶留下r9、女父/男叶留下空集；原投影状态签名三次均不变。runs/hitab-left-nodes-cpu-20261130/capability-witness.json保存实际值、trace签名、audit和源SHA。0模型生成/新准确率/链批准，未影响冻结独立验证。

父节点坐标单独选择时，该父节点自身所在行也可能保留；不自动删祖先行、小计或空值行。模型仍须按题意决定观察域，不能把路径选择等同于叶数据计数。另实际核对451个当前冻结文件与工作区仍逐SHA相同，新CPU模块不在冻结清单或远程运行中；证据为frozen-validation-isolation.json。


## 官方训练表覆盖审计与独立参数协议

scripts/audit_hitab_left_nodes.py逐SHA认证官方train/dev/表包和评分器源，画像/选择函数仅接收原表级树与单元格，不把题面、参考或模型输出传入。官方2519个train表ID，排除62个与dev按ID/原结构/非空cell-bag重叠的表ID，分母2457；其内容结构2358种、cell-bag2357种，覆盖数字按表ID而非独立内容计算。

2457个有效画像中，2122含嵌套左路径、835含同一原始列的祖先/后代、1207含不同父路径下的重复节点标签、1260含至少两字符完整标签的子串碰撞。后两项是公开结构风险，不是模型实际错误数，更不是可改对题数。按坐标固定取最深路径的2122个嵌套表CPU见证全部成功，原端点行保留、调用者状态不变；335个非嵌套表未做此嵌套见证，不冒充全部执行。

结果runs/hitab-left-node-train-audit-20261130/report.json、cases.jsonl保留官方SHA/表指纹/完整状态，不看题型或答案筛支持题。0模型生成/QA/训练批准，不代表语义质量、70%门槛或准确率。2新增画像反例测试确认重复父路径计数、子串风险和题目/监督旁路字段不影响画像。

新增tableqa/hitab_node_protocol.py独立CPU解析执行协议four-types-hitab-left-nodes-v1：原Select_key_rows新增显式mode=left_nodes、node_cells；其余三类及原筛选/聚合参数仍使用原four-types-v2转换。严格1–8步、字段和节点列表检查，完整前后状态/来源trace、真实错误位置和整块回滚，静态路径列依赖不因自定义执行分派丢失。没有修改默认协议注册表/core或接入模型；旧协议仍拒绝新模式。Generate_key_rows_abstract仍是QA交接，无模型摘要/第五公开类型。

5新增协议测试验证四类公开链往返/执行/重放、旧协议隔离、前置投影删未来路径依赖、错误索引与回滚、终止位置、空结果和禁证据开关。全回归798项，791通过7可选跳过，runs/hitab-node-protocol-full-tests-20261130.log。已知train研究者完整三步链（选列→精确节点→交接）留下r18及0.787/0.825，协议往返和执行trace逐字一致；runs/hitab-node-protocol-cpu-20261130/witness.json保存源SHA、代码SHA和见证。仍0真实模型输出/新分数。

下一阶段须独立接通prepare/answer和source/method绑定。现有answer_arm的restored_rows只调用默认run_plan，会拒绝自定义原子，因此不能直接把新准备结果送入旧QA；必须为新方法实现真实重放后再构造相同HiTab QA消息，不能信任缓存选后行。二阶段计划历史也不能交给旧HiTab.plan_messages按four-types-v2反解析，必须显式使用新协议重放真实前缀并按当前域裁剪层级结构。先做CPU接口/新train来源/真实token预检，再决定GPU；不在消费dev100继续调参或复用旧队列。

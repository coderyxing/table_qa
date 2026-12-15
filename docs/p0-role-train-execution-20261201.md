# P0新训练来源冻结与真实角色可行性启动

本轮把已完成的CPU入口推进到真实模型可行性，不是正式测试或学生权重训练。新来源与保留3B适配器训练数据隔离，模型声明和计划的真实质量仍待本队列终态与独立审核。

## 来源与隔离：已实际核对

本地官方原始归档`official-training-raw.zip`与既有metadata SHA一致；其中TabFact完整train包含92283题、13182表，原JSON SHA与已验收官方池的固定值一致。所有train表CSV都在缓存中，按原#分隔恢复，不改值或规范化答案。

`scripts/prepare_role_train_sources.py`实际扫描398份已存在的规范来源文件，收集110794条身份记录、去重后18917条注册记录；不是110794道不同训练题。包括保留QA来源Wiki512、Tab4096、Fe4096、Hi512，以及已记录开发/确认/研究来源。表ID、结构指纹及忽略排列的单元格多重集分别排查；无缺失表身份记录。

整表排除后剩61042题，按`sha256 JSON [role-condition-fresh-tabfact-train-20261201, tabfact, id]`固定新100题/100表，不看题面、标签、长度或分数选题。samples hash：`51a0bd61a96050a6e97644fd008610c93068d3f768c592781d4cffedcf891aaf`。

与保留3B TabFact适配器4096题的题ID、表ID、结构、cell-bag重叠均为0。这里仅指已登记适配器/研究来源，不证明基础模型预训练从未见过这些公开表，也不假称完成所有未索引历史产物或完整官方dev/test内容的普查。训练身份以固定官方train原件证明；未做dev/确认/test推理或用其成绩选题。

实际来源产物：`runs/p0-role-training-sources-20261201`。1项新增选源反例验证同内容改表名/重排仍排除，隔离不足会报错，不静默放宽。

## 真实tokenizer预检：已执行但不是无超限保证

`scripts/preflight_role_training.py`校验原32B/3B tokenizer全部文件SHA，并通过真实三阶段入口对100题构造占位声明、整表准备和QA记录；100完整记录/300条消息的实际CPU input IDs与fixture解码、消息、执行、预算账本均重放一致，替换私有参考字段后消息仍相同。

|阶段|最长输入|输入超3584|最长占位输出|占位输出超512|
|---|---:|---:|---:|---:|
|首次声明（真实请求已完全确定）|3577|0|558|1|
|计划（占位声明下）|3858|2|13|0|
|QA（整表占位下）|3522|0|6|0|

占位声明“行数≥0”只用于检查入口，**不表示原问题语义正确**，不进入训练、不计准确率。fixture为收集全部阶段长度而不执行真实模型输入截断/输出停止，报告明确input_limit_enforced=false。真实模型生成的声明/计划/修复可能不同，未来长度未知；2个计划超限和1个占位输出超限均保留，不改题、不截断，不把300消息一致当模型未来都能完成。

产物：`runs/p0-role-training-preflight-20261201`。首次声明只剩最小7token余量的样本，追加反馈仍可能超限，真实失败保留在100分母中。

## 冻结、服务器预检与真实启动

新入口`scripts/run_role_train_study.py`已freeze/bootstrap实际通过。协议hash：`657493493cb30a1e6cb12238b87675c8ad863fd6f43d2efab67e874c00782e62`；部署zip SHA：`37d8dad54b5ca849d1cb54b68838e76f9807c7058dbde0a42206ed241caa3009`，340 payload。

服务器新目录`/memory/tableqa/runs/p0-role-train-20261201`已实际通过：全部340 SHA；官方100题/原表重建；全train和冻结注册表的固定哈希选题重算；原32B、原3B所有文件和原Tab适配器SHA；100占位完整记录及300消息/input IDs与本地逐字核验。预检0生成，fixture语义/真实后续预算仍未认证。原始preflight/deployment/launch文件已下载到`runs/p0-role-train-execution-20261201/server-snapshot`；本地340冻结文件再次SHA保持。

范围：100道TabFact train、原32B声明及规划＋保留3B回答、输入3584/生成512、seed42/贪心、全题共享一次修复、每题最多4次/总400尝试；无warmup、训练、扩采、dev/确认/test或自动采用。设置mode=A4只表示旧完整计划接口，不是论文A4正式组结果。15项相关测试实际全过，本轮源脚本和runner另通过真实bootstrap/服务器CPU入口；此前867全回归属于上一轮代码时点，不冒称本轮全回归868已跑。

唯一新队列已启动，PID3734634/start1188394663，unix1796137381.4215071。最新实际只读观察unix1796137644.9565618：同PID/start存活、role_train2/100、无terminal。后续直接检查同一PID/start/queue/terminal；观察到期或连接失败都不授权重启。旧3608364声明队列和HiTab各队列已终止，不再重启。

## 后续验收

成功终态必须`role_train100_replayed`/exit0，100条完整重放，实际输入/输出张量、解码、消息、执行、QA核对及全题共享预算一致。错误、超限和未解析不删，答案吻合仍只算弱命中，不批准语义正确或训练。

`runs/archive-role-train-20261201.py`和`runs/verify-role-train-local-20261201.py`已准备并检查外层/内嵌源码语法，**尚未执行**，execution/archive-entries-ready.json为executed=false。终态及原PID退出后才归档SHA、本地从归档source独立重建100官方样本与固定哈希选择，再核验100实际记录，原件SHA保持，不本地加载远程权重。不能把已准备脚本当已归档或本地验收通过。

当前没有新分数或新误拒率。最近真实开发AI校准仍30%误拒/35.48%错误放行，人工审核及配置冻结未完成。P0—P3完整目标、四集历史独立成绩和默认方法保持不变；源码文档未再次推GitHub。

后续只读观察已推进：unix1796138201.8385684原PID/start仍存活、8/100、无terminal，execution/latest-observation.json已更新。已另备终态全分母报告及独立审核模板工具，4项反例测试通过，但真实结果未读取/未统计，详`docs/p0-role-terminal-tools-20261201.md`；不改变原冻结包或预算。

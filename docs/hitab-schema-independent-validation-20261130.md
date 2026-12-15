# HiTab先选列方法的一次独立验证登记

## 方法与采用规则

上一轮新长表训练侧100题原15%、候选22%，有名义配对区间改善证据，但含空证据猜对且分布长表富集，不能替代独立验证。当前原规划/执行/QA方法、原32B、原Hi512 checkpoint64适配器3B、3584输入/512生成、解码和一次共享修复均保持。仅比较原方案与预选选列候选；不增全列控制或其他候选，不训练。

先固定新官方dev100题并只运行一次，结果不用于再调提示、选择检查点或题目。候选主指标点估计提高且无确定性隔离/执行问题，方可考虑采用；95%CI跨零只称初步改善，下界大于0才称本次对照有可靠收益。不是重新运行旧确认或test。原四集独立成绩仍Wiki45/Tab66/Hi49/FeBLEU26.7498，目标未达。

## 来源冻结

认证官方train_samples/dev_samples/tables.zip SHA，逐官方训练原表ID、原结构、非空cell-bag隔离全部dev候选；再排除旧开发/旧确认四份认证清单的身份与整表内容。选择函数只接收id/table_id/指纹，不接收题面、参考、模型输出或长度。seed hitab-schema-independent-new-dev-20261130，原dev1671题，隔离后955题可选，按身份hash选100题/100个内容唯一表，先选题再看长度，不换超限。

samples hash a9a2afb13f2bdf073b504de5e07c73b60e5f530c6d946170fee53db13ea30bc0。CPU目录runs/hitab-schema-validation-cpu-20261130；原方案规划max5800/36超3584，整表交接QA替身max5341/18超；候选目录max1435/0超，保留全列替身数据轮max5858/37超、QA逐字相同。此为CPU替身，不是模型选列或真实QA预算认证。

## 代码与冻结

prepare_hitab_schema_validation.py和2个选题隔离反例测试；批量入口显式允许独立validation方法，只准original/selected，旧train方法仍拒绝validation。独立评测只产生官方分数，不生成训练审核清单、扩采gate或训练记录。784项回归777通过7可选跳过，runs/hitab-schema-validation-full-tests-20261130.log。

最终冻结runs/hitab-schema-validation-ready-v2-20261130：451源码配置/471payload，protocol e9857a1e4ee1442779f2d72f333bc4580e96d9dafa6709109cc398e6b75894c1；zip cc4f24c516b2a4182eff31ec253b80ea4478c0b9aef49f0e829370ec3735c212。v1仅本地冻结后增加可携带的blocked-identities供服务器重算完整排除/哈希选题，因此另冻结v2；未改变样本、方法或消息，不上传/运行v1。原组每题至多3次、候选4次，整题一次共享修复，合计700上限，无warmup/训练/摘要/第五动作或test。

服务器路径/memory/tableqa/runs/hitab-schema-validation-v2-20261130，须重新认证全模型/适配器、从官方来源复现100题及完整隔离选择、两组100消息与input_ids逐字一致后才启动。恢复时以实际launch-observation/queue/terminal为准，不将本登记当运行证明。本地独立重放入口runs/verify-hitab-schema-validation-local-20261130.py已准备并语法检查，须取得真实完整归档和明确SHA后才能执行，当前未把预备脚本当已验收。


## 实际启动记录

服务器CPU已通过471项部署文件、完整训练/旧评测隔离与哈希选题重算、官方100题重建、全模型与适配器及两组100消息/token逐字核验。原队列PID3189819/start1177612300，实际进程存活，最近original0/selected0，无terminal；当前模型身份重核/加载期，不是新的准确率。实际验收与进程记录见execution/launch-observation.json。恢复核查原队列，不重启或改变冻结方法。完整结果仍须真实重放、官方配对及跨机归档验收。

后续只读复核unix1796029702.815063：原PID及启动ticks持续匹配，original3/100、selected0，无terminal；实际开始生成，来源与配置未变。


后续有界只读观察于unix1796030220.9669654确认原PID/start持续匹配，original61/100、selected0、无terminal。观察session3376正常到期，不能再轮询此已结束句柄，不代表模型停止。新增成本/预算诊断入口仅在完整SHA和200计划+200QA重放通过后使用；替身烟测通过未知token传播/累计QA重复计数反例，真实分析尚未运行。终态归档入口已准备并语法检查，要求真实原终态/原PID消失/两组100重放，未提前运行。原冻结方法不变，无新分数。


阶段更新unix1796030607.9364002：原PID/start持续匹配，original100并实际records_replayed100，队列自动进入selected/run（切换unix1796030533.4930468），selected0加载中，无terminal。观察5527已因阶段切换正常结束，不重启原队列。额外核对本地451冻结源码和两臂提案/样本hash全保持，execution/frozen-local-recheck.json；未查看单臂中途分数，等待完整配对。

最新unix1796031315.3285148原PID/start仍匹配，original已重放100，selected42/100、无terminal。观察31397按5分钟上限正常结束，勿再轮询关闭句柄或重启原模型。等待期间的层级边界CPU复核仅用旧训练来源，没有改变本轮源码/提示/题目或查看中途分数。


## 最终完成

原队列终态hitab_schema_validation_replayed/exit0，unix1796032256.094629，PID已退出。694payload完整SHA下载与本地200计划+200QA重放通过；官方33→38%，+5pp，95%CI[-3,+13]pp，仅初步改善。成本/预算诊断及不自动采用/训练的决定见docs/hitab-schema-validation-results-20261130.md和execution/decision.json。该新dev100已消费，不能用于后续提示/权重选择或再次确认；不重启旧队列。原登记文件保持历史冻结状态，不把协议中pending字段当现时队列状态。

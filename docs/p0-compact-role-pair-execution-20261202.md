# 紧凑声明配对研究：冻结、服务器验收与运行记录

本轮推进P0声明质量可行性；P0误拒与放行门槛、P1正式矩阵、P2机制／案例及P3人工审核／三种子／正式test仍未完成。

## 已实核来源及预算

新TabFact train100／100表，样本hash `9f158900191920bf45fad077baabb4023a53fd35293a65254cb6d492d7258b27`。完整官方train与已登记来源做整表隔离后按固定身份哈希选择；原研究100题及保留QA4096的题ID、表ID、结构、cell-bag重叠均为0。来源登记111294记录／19017去重项，无缺失表身份，不等于已证明预训练或全部历史未见。

两组同源、同原32B及保留TabFact3B适配器，3584输入／512生成、seed42、全题共享一次修复；每臂最多400、合计800次尝试，不训练／扩采／开发／确认／test或默认切换。方案在输出前写入并冻结，见[p0-compact-role-pair-protocol-20261202.md](p0-compact-role-pair-protocol-20261202.md)。原协议首轮输入最长3462、0超限；紧凑3599、1超限，保留该题。占位后续长度不作为真实生成长度保证。

## 冻结与服务器实核

- ready：`runs/p0-compact-role-pair-ready-20261202`。
- 配对protocol：`95230934ac9c41b0f3e02ab07142030b4934ba05320cbab698f7d025f9de1992`。
- expanded arm：`12e43fab996f8db54cb7e8098b6222c839228415711784478ebdf7976faaf820`。
- compact arm：`91536bac06116bc98402c015498c51dba8cc5f0aabd0c0ffda45fbdb19857e26`。
- 部署zip：`29a7b6882ccbf3bdfeda62984332644bc4e6c0711305442adf49378fe2cf6690`，697payload。

两臂各339份Python源副本，来源、原模型文件、适配器、解码和预算一致，研究差别为声明协议及其提示组合。服务器实际校验697payload SHA；各自从完整官方train重算身份哈希选择、100官方样本、原模型全部文件与适配器，各300组实际入口消息／input IDs及替身输出解码一致，预检CUDA禁用、0真实生成。两个预检及部署原件已下载至execution目录。

本地再次核对697payload和678源副本与当前代码相同；原451归档SHA保持，上轮100真实记录在当前默认入口全部重放一致。本次复核未重新验证旧实际token IDs，旧完整独立验证仍由原凭证支持。全回归881项874通过7可选跳过；13项研究协议相关测试通过。

## 唯一新队列

服务器目录 `/memory/tableqa/runs/p0-compact-role-pair-20261202`。启动unix `1796155192.1171036`，PID `3825719`／start `1190175715`，绑定上述配对protocol。原有队列均已结束，没有重启。

初次实际观察unix `1796155229.318144`：该原PID/start存活，expanded/run，loading_models，0条完成，compact尚未启动，无terminal。该段为初次观察；最新实测以 `runs/p0-compact-role-pair-execution-20261202/latest-observation.json` 为准，不能把旧快照当当前进度。先expanded run/verify，再compact run/verify，必须两组各100真实重放后才有 `compact_role_pair200_replayed/exit0`。不得因为SSH观察结束或无即时输出而重启。

## 终态验收工具与限制

`runs/archive-compact-role-pair-20261202.py`、`runs/verify-compact-role-pair-local-20261202.py`已语法检查；当前execution/archive-entries-ready记录executed=false。终态后需原PID退出、完整归档SHA、从各自冻结source本地200条实际token／解码／消息／执行重放及100官方来源重建。工具准备不等于已验收。

`scripts/report_compact_role_pair.py`只在完整本地重放、原件SHA保持及真实双组终态后报告全100分母；从归档冻结库加载统计，不能用工作区覆盖。按原表做紧凑减原协议的配对bootstrap，弱答案命中仅作合格轨迹上界，未知成本null。没有人工合法性分母时FR／FA保持null，不自动训练／采用；运行顺序固定，耗时不能作为正式教师／学生加速比。

截至本记录尚无新分数、训练或默认变化。四集历史独立Wiki45%、Tab66%、FeBLEU26.7498、Hi49%保持；本研究train结果不能与它们拼接。源码文档未推GitHub。

接续实际观察：unix 1796155341.4678533，原PID3825719/start1190175715仍存活，expanded进入role_train并完成1/100，compact尚未启动，无terminal。已开始真实逐题生成；不读取中途准确率，不修改冻结配置。

本轮末实核：unix 1796155887.8301437，原GPU PID/start存活，expanded 5/100，compact未启动，无terminal。另有独立第四章原表CPU审计并行；不使用本轮耗时推断正式加速比。

最新终态：两臂已结束并完成914payload归档及本地200真实记录独立重放，12%→17%、CI[-2,+12]pp，不采用。归档/报告ready标记已真实执行，详p0-compact-role-pair-results-20261202.md。

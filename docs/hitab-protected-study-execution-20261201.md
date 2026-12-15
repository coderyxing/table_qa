# HiTab 首次投影保护对照：冻结、预检和启动

## 本轮范围

沿用已独立CPU验收的`runs/hitab-protected-study-cpu-v2-20261201`，固定新train100题、91表。样本hash `d2fc50f05d30c79cd58c389c17ba12088a69c7c3218996eaa403314fb655407f`，没有按长度、题面、参考或分数重选。

三组为旧schema-first选列基线selected、新接口目录控制catalog_only、新接口精确节点nodes。正常两轮规划+原QA，全题共享一次修复；每组最多400、总1200尝试。同原32B及原Hi512 checkpoint64适配3B、3584输入/512生成、相同解码。无训练、扩采、dev/确认/test、模型摘要或默认切换。候选对基线包含目录/schema/首轮契约的组合差异，不能全归因于元数据保护。

旧节点v1/v2均已完整结束，不重启，也不把新结果写回旧目录。

## 新方法专用入口

`scripts/freeze_hitab_protected_study.py`调用明确的protected_metadata冻结分支，要求本方法的CPU凭证、完整实际token核验、新来源隔离和匹配的方法hash。旧凭证不能写出部分新冻结目录。

`scripts/report_hitab_protected.py`只接受新方法的真实成功终态。统计时从原模型请求重新编译投影审计，逐题检查实际执行列，拒绝将补入原表列冒充保护元数据。失败仍留在100分母，未知token保持null。旧report/freeze默认分支未换方法。

新增3项负例测试通过；全回归832项，825通过、7可选跳过，日志`runs/hitab-protected-freeze-full-tests-20261201.log`。

## 冻结身份

本地：`runs/hitab-protected-study-ready-20261201`，476源码、502部署payload。服务器独立目录：`/memory/tableqa/runs/hitab-protected-projection-20261201`。

| 身份 | SHA256 |
|---|---|
| protocol | `187b6dff376899c8f55096cf4d42a179ae1565ff73f126f1a256b72c1c0172ba` |
| 部署zip | `92ec1c97e3d16e5bdb947809a20aa9b58d82c63d605f6e70278f01810f933841` |
| launcher | `0611f1291a1d4d10cfb33521fe7c436cb81617478348fd85734117810bb8bf57` |
| server CPU preflight入口 | `a442353b4985fc815f91b52f526b57c3769b0b194f8294f32da6eab69ebb548d` |

部署前检查新目录及zip不存在、旧v2终态成功和GPU空闲；没有覆盖旧结果。本地502payload及部署zip再次逐SHA保持，运行入口与CPU-v2凭证一致。

## 实际服务器CPU验收

部署502个payload全部SHA通过。官方100来源重建、5208隔离注册记录的官方ID/表/原指纹/canonical身份、完整train/dev表隔离及固定哈希选题重算通过。两模型全部文件和原适配器身份通过。

三组各100整表记录对及100节点前缀记录对的实际消息与input_ids逐字等于本地CPU-v2预检。候选确实只请求原表列，由程序实际绑定两列元数据，requested/effective审计和完整QA重放通过。首轮和后续fixture的超限保留；这些都是CPU替身，不是模型正确率，预检阶段0模型生成。

原始凭证位于`runs/hitab-protected-study-execution-20261201`的`server-deployment-verification.json`、`server-preflight.json`和`local-frozen-recheck.json`。冻结清单中的gpu_started=false是启动前快照，不改写它伪装动态进度。

## 实际启动及后续验收

唯一新队列PID **3549917**，start_ticks **1184744875**，启动unix **1796100883.6081417**，已实际核查/proc存活，首阶段selected/run。原始`launch-observation.json`已保存。启动不是成功或新准确率。

顺序selected run/verify→catalog_only run/verify→nodes run/verify。成功终态必须为 **hitab_protected_projection_three_replayed / exit0**，不能借用旧节点的相似终态。恢复任务先查这个原PID/start、queue和terminal，观察器到期不重启模型；运行中源码、规则及预算冻结。

`runs/archive-hitab-protected-20261201.py`与`runs/verify-hitab-protected-local-20261201.py`已准备并语法检查，尚未执行。归档要求本协议、三组100真实重放、原PID退出及0自动训练批准；本地验收必须使用真实归档SHA，重放300计划+300QA及实际token/解码/消息/请求/执行/官方配对。统计入口从归档冻结source加载，不随工作区后续改动漂移。

只有全部真实结果与独立复核完成后才能判断收益；本轮没有新分数或训练批准，四集历史独立成绩保持，整体提分目标尚未完成。

启动后实际观察unix1796101013.9758592：原PID/start一致存活，selected3/100、其余0；子进程3549921占双A40约35236/36986MiB，确认真实生成开始，无terminal或最终分数。

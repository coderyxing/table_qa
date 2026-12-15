# HiTab 节点接口 v2：同批训练题复测

## 目的和边界

v1完整验收为选列基线31%、目录0%、节点2%，并确认大量实际首轮字段/封装错误。v2的补充说明已在v1结果统计前准备，现在据真实失败开展一次有边界的接口修正复测。只改方法标识及首轮参数说明，执行器、目录、数据轮与QA逻辑保持；不宣称已经提分。

本次仍是同100道训练题、92张表，样本hash `d4729cf8710987a3eebdc13276c004e7339d6ca4e491aa3bb4d9a3d4f01096ea`。三组均重新生成，selected作为相同配置复测控制；这些重复调用真实计费，不能算作缓存或零成本。每组最多400、总1200尝试，全题共享一次修复，原32B规划及原Hi512 checkpoint64适配3B回答。没有训练、扩采、dev/确认/test或默认更换。

同批复测不是新的独立验证；v1的完整失败结果继续保留。若恢复执行，仍须同时看官方答案正确率、超限和成本，不能只凭准备成功率采用。未达到训练质量门槛不进入训练。

## 冻结与实际预检

本地冻结：`runs/hitab-node-study-v2-ready-20261201`，467源码、493部署payload；新服务器目录：`/memory/tableqa/runs/hitab-node-study-v2-20261201`。

| 身份 | SHA256 |
|---|---|
| protocol | `23a39752fd24ee8ff7874212e7d36b22e64c10ee4bb0b6e2650fc18f043d0ca9` |
| 部署zip | `1045ae0b1b84322166379664ea9dd6536d9c35cb4947e4c14d84d5d39aff45b7` |
| launcher | `a4e82f2aa263c28950b47813f604c35538cea0bbd7d3e003fbaa7fe1d08c79d3` |

本地对比实际确认来源/模型/预算相同，selected方法完全相同；推理模块AST除METHOD、SCHEMA_COMMON外一致。另有冻结工具提前检查及测试变化，不能声称整个源码只有两个常量不同。所有493冻结payload再次逐SHA保持。

服务器实际通过493个payload SHA、100官方来源重建、5108隔离来源官方身份/指纹、固定哈希取题重算、所有模型文件和适配器身份、三组各100整表CPU记录对及100节点前缀记录对。实际消息及input_ids与v2预检完全相同；CPU超限fixture保留。0真实模型生成属于预检阶段，不代表未来生成零超限。

原v1进程已退出、原终态已验，部署前确认GPU空闲和新目录/zip均不存在。没有覆盖或重启v1。

## 实际启动

新队列PID **3330250**，start_ticks **1180351523**，启动unix **1796056950.0847135**，真实/proc检查存活，首阶段selected/run。启动即刻尚无完成题或准确率，不能将启动当作接口恢复成功。

后续始终先查上述原PID/start、queue-status及terminal，禁止因观察器到期重复启动。顺序selected run/verify→catalog_only run/verify→nodes run/verify，成功终态仍为`hitab_left_node_three_replayed`、exit0。

本地执行凭证在`runs/hitab-node-study-v2-execution-20261201`：`frozen-package.json`、`authorization.json`、`local-freeze-independence-verification.json`、`server-deployment-verification.json`、`server-preflight.json`、`launch-observation.json`。冻结清单记录的是启动前快照，不覆盖其gpu_started字段来伪装动态状态。

终态后的归档入口`runs/archive-hitab-nodes-v2-20261201.py`及本地重放入口`runs/verify-hitab-nodes-v2-local-20261201.py`已语法检查，尚未执行；二者绑定新目录/协议，不能借用v1归档SHA。本地完整300计划/300QA重放后再用`scripts/audit_hitab_node_attempts.py`统计实际字段错误和修复比例，不用研究者手写回复代替模型结果。

启动后实际观察unix1796057053.0628471：原PID/start一致且存活，selected1/100，子进程3330254占双A40约34938/36744MiB，确认真实生成开始，无terminal或最终分数。

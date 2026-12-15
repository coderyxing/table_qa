# 程序范围新train100：冻结、服务器验收与唯一队列

## 来源和范围

新TabFact官方训练100题／99表，seed `role-program-scopes-fresh-tabfact-train-20261202`，样本hash `9b9427859ae8324e9684312b4564204a7ecd06d5b8546d509f6869dbf2f96cbd`。按身份先固定、后测预算；111994条已登记原身份、19117去重项、无缺表身份，隔离后余59442题。与保留QA4096及此前两批角色研究100题的题ID、表ID、结构、cell-bag均实际零重叠。不证明基础预训练或未索引来源未见。

本轮单臂可行性，没有同源基线，不与旧12%／17%或历史TabFact66%直接比较增益。原32B声明与规划＋保留TabFact3B回答，3584／512、seed42、全题共享一次修复／最多4调用，总上限400次尝试。无warmup、训练、扩采、dev／确认／test或默认切换。输出前登记见[p0-program-scope-train-protocol-20261202.md](p0-program-scope-train-protocol-20261202.md)。

## 启动前修正及版本保留

1. 新协议预先报告明确的缺失／未知字段，不自动改写输出；修复仍共享同一个预算。
2. 审核包补齐首计划实际收到的role_scope_inputs，隐藏执行器裁决和最终参考；报告和审核工具按方法绑定真实终态。
3. 启动前用不同PYTHONHASHSEED复现了重复义务同时越域时的报错ID不确定性：原实现可能报a或b。现将condition_roles两处matched遍历排序，拒绝条件及合法执行不变，但反馈可跨进程重放。新增4种哈希种子的回归测试通过。

v1只在本地冻结；v2实际完成服务器CPU预检，但没有submission／launch／results或模型调用，因上述确定性修正不用于推理。两版均保留，不修改旧结果。最终独立v3目录重新封装、重新CPU验收，未借用旧SHA或旧凭证。

## 当前实际CPU证据

当前39合成三阶段记录、117实际tokenizer消息／替身解码均重新验证，旧200真实记录在当前工作区重放一致，914原件SHA保持；结果 `runs/p0-program-scope-pipeline-cpu-v3-20261202`。范围声明源7749ce8b1a984a3cc45c307def998dc9dadb62f635a2a377a88ab836b3e9db6e；角色核验源547b16d5c6e7990dff7d98cbe0d5e7d9c8f4f6776d604749bec9d5eb859d3bf0。

新100题正常占位声明／规划／QA最大输入3549／3527／3186，均0超；占位声明最大输出91。另300独立修复记录、1200消息真实入口重放：声明字段／未知列／QA类型三个修复场景最大重试3590／3560／3218，声明修复1题超3584。替身不强制预算、占位声明与题意无关，不能当监督、准确率或未来无超限保证；该题及未来真实超限均保留。

全回归903项896通过7可选跳过，`runs/p0-program-scope-study-v3-full-tests-20261202.log`。当前批量冻结与入口已显式登记derived_scopes，绑定scope_compiler、declaration_method及300修复记录／1200消息；不能配旧缺失证明冻结或启动。

## 最终v3冻结与服务器验收

- ready：`runs/p0-program-scope-train-ready-v3-20261202`，346份Python源、357payload。
- protocol：`209e78dc2d6a821a57532ee62d46fe76eb2a43883e64b3e146e10bf7a80c18c8`。
- zip：`0d99c3ce969506e07cb907911bbf92afcac86e74eb4e217d15e3c71a6dc46d71`。
- 服务器：`/memory/tableqa/runs/p0-program-scope-train-v3-20261202`。

实际服务器重新通过357SHA、完整官方train身份／固定哈希选择、100来源原样重建、两模型全部文件和原适配器、300正常及1200修复消息／实际input IDs与输出解码一致。预检禁用CUDA、0真实生成。两份原始凭证已下载至 `runs/p0-program-scope-train-execution-20261202`，本地再次校验357payload和全部启动门控。

## 唯一新GPU队列

启动unix1796187454.8175218，PID4013584/start1193401975。初次实际观察unix1796187516.8130045：该PID/start存活，loading_models、0完成，无terminal。最新实际进度以execution/latest-observation.json为准；观察器结束或网络暂时超时不代表模型终态，不重启或改冻结配置。

后续先检查原PID/start和queue／terminal。只有100题全部服务器实际重放且 `program_scope_role_train100_replayed/exit0`、原PID退出后，才能归档、下载SHA、本地从归档source重新核对官方身份／固定选择及100条实际token／解码／消息／执行／共享预算。管理工具archive及本地verify脚本当前仅准备，`archive-entries-ready.executed=false`。

弱命中低于70%不扩采／训练，达到也仍待独立语义审核；人工合法性缺失时FR／FA保持null，不自动批准训练。未知成本null，不根据中途成绩改规则。当前没有新分数，四集历史独立45／66／BLEU26.7498／Hi49保持，P0—P3仍未达。

接续实际观察：unix 1796187644.7754629，原PID4013584/start1193401975持续存活，进入role_train并完成2/100，无terminal；已真实开始逐题生成，不读中途分数或改冻结配置。

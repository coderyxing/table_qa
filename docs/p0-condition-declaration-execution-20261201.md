# P0 条件声明重抽取执行记录

本轮只重做原开发60题的条件声明，不重新生成答题操作链，不调用3B、不训练、不运行确认或test。新版声明用于后续同首候选校准，不是新的问答准确率实验。人工作为合法性依据的审核仍未完成。

## 冻结范围与预算

- 方法：`condition-declaration-input-output-v1`；原开发WikiTQ、TabFact、FeTaQA各20题，全部保留。
- 模型：原Qwen2.5-32B-Instruct，原文件身份；balanced、BF16、seed 42、贪心解码。
- 输入3584／生成512 token，每题最多一次、无修复，总尝试上限60。预算超限不截断、不换题、不补采。
- 只读取公开题目和原表，部署样本剔除参考答案、highlighted_cells及私有审核标签。
- 请求逻辑hash：`a3457eca4fc3dccfaabb4776dcc697d2f55f1f740da57e015402f85f51e2f0ac`，与上一轮准备的60条消息一致。
- 协议hash：`f33690a32a2369dffb241f0f1bfb8f76cabbb19b1c160a821f669d6d5acb17ca`。

`scripts/run_condition_declaration_study.py`提供freeze/preflight/run/verify。旧初版ready目录没有完整协议自校验，仅为本地准备阶段，保留不部署；实际使用`runs/p0-condition-declarations-ready-v2-20261201`。两次token预检结果一致，均为真实tokenizer CPU计算、0生成。

## 已实际完成的预检

本地核对原32B tokenizer四文件SHA，直接重建真实入口的全部60条消息及input IDs：59题预算内，1题8343 token超限；不据长度换题。实际最多59次模型生成，但完整分母仍为60。

冻结包326 payload，zip SHA：`49faf5ae186de30f4d4e334930e3136cebae90f0fab00872d879dbeab90f9264`。服务器新目录`/memory/tableqa/runs/p0-condition-declarations-20261201`实际核验全payload SHA、原32B全部文件及60题token IDs与本地逐字相同。预检不加载模型权重生成，`server_model_files_verified:true`。

24项相关测试实际通过，日志`runs/p0-declaration-study-tests-20261201.log`。新增张量审计反例验证：输入ID、输出ID、解码原文、JSON停止后的文本、计数及回放后端冒充均被拒绝。

## 真实启动与观察

2026-12-01已启动唯一新队列：PID `3608364`，`/proc`启动标识`1185878177`，启动unix `1796112216.5617874`。实际只读观察unix `1796112322.980228`，同PID/start存活，queue=declarations，完成1/60，尚无terminal。旧HiTab研究已结束，不重启任何旧队列。

本地`runs/p0-condition-declarations-execution-20261201/server-snapshot`已真实下载部署校验、协议、预检及启动原件。snapshot中的queue只是下载时快照，不代表未来实时进度；恢复应直接查同一PID/start、queue及terminal。观察超时不代表模型停止，不可据此重启。

后续最新实际观察unix`1796112575.1952932`：同PID/start存活，完成6/60，无terminal；原始JSON已写入execution/latest-observation.json。无持久观察会话需要恢复，后续直接重新核查原进程。

## 后续验收

等待同一队列生成及独立重放；成功终态应为`condition_declarations_replayed`、exit0，且60条全覆盖。`verify`重建真实消息/input IDs、解码输出张量、重算JSON停止处理和声明解析结论；输入超限及后端异常单列，失败不删分母。

终态后需完整归档SHA、在本地从归档source独立重放，再分析声明引文、条件完整性、输入/输出域及真实前缀。硬规则放宽、二阶复核和不拦截对照均须同首候选配对统计误拒与错误放行，不能仅按解析成功或答案吻合批准声明。未解析不伪装通过；不能将hard_check_eligible解释为人工语义批准。

本轮尚无新声明质量汇总、误拒率或问答准确率。四集历史独立45%／66%／BLEU26.7498／HiTab49%不变，默认未切换。P0—P3完整目标仍未达到。

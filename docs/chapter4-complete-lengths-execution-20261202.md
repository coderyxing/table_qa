# 第四章完整原表长度检查执行记录

本任务补齐P1主矩阵的统一长短表口径；不是教师采集或问答成绩。预登记见[长度检查协议](chapter4-complete-lengths-protocol-20261202.md)。使用原共同官方train100／44表，先选来源再测长度，不按结果换题。

## 实际部署与启动

独立包`runs/chapter4-complete-lengths-20261202.zip`，SHA `d0e1bf108891638a97b525fc9a79ced400f702f595b8769486f6c4db23a7fb4e`，5383字节、2payload。服务器部署前确认新目录与管理脚本不存在、前序完整阶段CPU已成功终态且原PID退出；上传后核验包及两个输入SHA。原GPU代码和预算未变。

服务器目录`/memory/tableqa/runs/chapter4-complete-lengths-20261202`，唯一CPU PID4029933/start1193639528，启动unix1796189830.0780864。实际unix1796189873.8294275同PID/start存活、7/100、无terminal；最新实测以`runs/chapter4-complete-lengths-execution-20261202/latest-observation.json`为准，不将本段历史进度当当前结果。不可因观察结束或网络暂时中断重启。

程序在处理首题前核对冻结首请求库manifest SHA `c796e7d43e85983e120aa7b2e863dd0bd9083d810827a812752367d87a09ed72`及356payload、原80表实际审计report SHA `9352e4e8f8cc9778b72d30a062c4ccb53604189c09b745960fbea6610a1c797b`、原100题hash及评测表零重叠、tokenizer文件。每次加载表前再核对原Parquet SHA。7题已完成说明上述前置检查实际通过，尚不能说明100题都可测量。

实际入口为冻结`complete_input_tokens`的完整answer聊天模板、原3B tokenizer；保存长度及消息／实际IDs摘要，不截断、不将短视图当原表。3584输入阈值、512生成预留、4096总预算。独立进程32GiB地址空间上限、低优先级、单线程并禁用CUDA；不加载权重或调用模型，0官方评分／训练。

## 验收边界

新增3项长度测试与已有首次请求、完整阶段、归档测试共11项实际通过；全量回归没有再次执行。测试覆盖整表保留、参考隔离、预算边界、资源失败unknown与错误入口拒绝，不是大表成功测量保证。

原PID退出且100条完整覆盖后才能导出。全部测量成功终态为`chapter4_complete_lengths_measured/exit0`；存在资源未知时为`chapter4_complete_lengths_partial/exit0`，必须报告unknown，不能声称已完成完整分层。异常失败查原进程、日志及保留记录，不覆盖重启。finalize仅准备，`finalize-entry-ready.executed=false`，尚无真实最终归档／本地完整验收。

CPU用时含大表序列化／分词，与P0推理并行，不作正式模型效率或加速比；长度也不证明选列或证据充分。后续真实教师调用、共同语义合格来源、监督编译、独立适配器、三种子与正式L0—L4／三消融仍缺，P0—P3目标未完成。

## 接续验收准备与真实运行观察

新增`report_chapter4_complete_lengths.py`在原任务终态归档后复核100来源唯一全覆盖、3584边界、未知保留、原PID/start、冻结输入／输出SHA和逐条统计；输出明确本地只复核记录与统计，不声称重新加载整表分词。2项报告负例测试与3项长度测试共5项通过，覆盖漏题／重复、错分长短及把unknown偷换成长表。报告入口尚未对真实最终归档执行。

本地额外用原3B tokenizer和冻结模板实际测量合成0／40／500行样例，分别386／715／5369输入token；长度和实际IDs摘要与直接调用完全相同，参考哨兵不入消息。凭证`local-synthetic-actual-tokenizer-verification.json`。这些是合成程序校验，不并入真实100来源或问答成绩；未加载模型权重。

实际unix1796190242.4221563原CPU仍存活并已推进13/100。此前大表阶段曾保持11/100，实查CPU100%／RSS约10.5GiB，并非已经退出或停止；不能因单题耗时长重启。日志超模型长度警告来自完整分词，任务不把该输入送入模型。完整100长度尚未知，不能提前写出长短表数量。

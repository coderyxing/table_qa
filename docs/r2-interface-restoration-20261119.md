# 新候选的R2接口偏差与恢复

## 发现的实现偏差

对实际消息检查发现，新增component原型并未完整继承原R2：20题控制输入均只含原始headers/rows，没有显式cN列映射和rN行ID；教师系统也未保留完整R2题意/数值策略，QA则改回混合short/verification/freeform示例的通用提示。

原R2实际消息明确包含state.columns、state.row_ids、state.original_headers和无损数组，教师有数值范围/比分/脚注不可随意转数、保留描述性证据等完整规则，QA使用单任务提示。这些差异是新候选的接口退化，不能把20题原型表现当成原R2的直接复现，也不能直接归因于3B能力。尚未量化各差异造成多少错题。

旧主线、服务器8a库及已结束模型结果没有被覆盖。此前双组对照仍可证明其固定原型条件下的输入差异，但不能自动外推到完整R2基线。

## 恢复方式

从100条真实历史R2首轮规划、91条QA消息提取唯一的公开系统文本及规划指令，写入r2_legacy_prompts.py；不人工改写，不含参考答案或真实基准题示例。提示中保留的演示来自原R2合成例。

新增r2_messages.py，使用已有context和R2无损数组接口显式传列/行ID及原始表头，并恢复单任务QA。FeTaQA/freeform范围明确检查，其他数据集或任务拒绝套用；未向此R2控制接口开放component参数，也不生成模型摘要。

独立运行器新增显式plan_variant=r2_compatible，保留旧component/row_structure供已冻结实验复现。主线入口不变，历史包不改。新选项的执行器是当前代码，不能冒称与旧8a执行库完全相同；方法标识r2-recorded-messages-cpu-v1绑定消息资产与当前执行边界。

## 证据

恢复后的100条首轮规划消息、91条成功准备后的QA消息均与历史记录逐字一致，9个历史上游失败保留。数据/任务保护添加后又重新核对全部消息，post-scope-guard-recheck.json记录102个历史输入文件SHA。24项相关测试通过，覆盖显式ID、参考隔离、单任务读出、真实执行状态及未声明component拒绝。

verification.json中的asset_hashes是规范JSON摘要，不是原始文本字节SHA；代码文件另列SHA256。证据目录runs/r2-interface-restoration-20261119包含核验、当前源码身份及测试日志。

本轮没有新LLM/GPU调用、训练或新答案分数。恢复的是已知较好接口，不能据逐字核对本身声称提分；后续先做训练侧真实tokenizer预算与完整闭环，再准备基于完整R2的改进，避免继续在退化原型上叠加功能。

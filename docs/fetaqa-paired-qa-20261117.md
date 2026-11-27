# FeTaQA 双视图 QA 数据候选

## 2026-11-17 当前状态（优先于下文历史）

- 已构造 FeTaQA 双视图官方答案 QA 候选，未训练：`runs/fetaqa-paired-qa-20261117/`。沿用已验收4096道官方train来源，8192条记录：4096完整原表、4090标注行保留全部列、6仅表头标注题显式重复完整原表。347对输入恰好相同（包含原本已选全行），不把重复视图算新来源。早期严格构造因6道表头标注题失败的记录保留在20261116目录，未静默丢题。
- 新模块`tableqa/qa_views.py`、入口`python -m scripts.prepare_paired_qa`。官方答案只进target，标注只决定训练视图；拒绝dev/test、空标注、越界和不匹配anchor。保留同一来源id、两视图同method hash，禁止旧模型摘要与教师链监督。训练候选1epoch×8192，对照2epoch×4096，均每来源2次曝光；仍需真实tokenizer、实际监督token、损失／步数和泄露复验，不能凭记录数宣布公平性已验收。
- 来源hash=a3c51547245e694c71e03dd14ab2ed91c304484d7f251b9ca4d1ce09c2bd6e25；原anchor记录hash=1bc694974eaf52332300e42822db116e8afa14b590e9c217c4807dca89e3436a；候选records hash=a7ee3ec7d297437b964bbedee6b35b2142de4e344210697da4ea702eb05c92a3；训练方法hash=93046dbfb219986603395fac9b96be723b34d58c28368bc6af11ea591c9dbe0f。配置为train-config.candidate.json，不是冻结训练完成凭证。
- 本地338项334通过4可选跳过，日志runs/qa-views-tests-20261117.log。下一步做服务器真实tokenizer预算、排除表复验及独立源码冻结，之后才试训；评测仍用模型选的证据，无标注行、无参考答案选路。旧模型分数不变，暂无新QA模型分数，目标仍active。


这项对照检验QA训练输入与关键行推理的差异，不是FeTaQA操作链监督，也不把官方训练标注用于推理。主要同来源、同曝光对照固定为原4096来源两轮完整原表与同来源一轮双视图，最终优化步数应同为512；不据已见确认集或test选择权重。先完成预检再独立冻结训练与评测方案。


## 真实预检与试训启动

双视图候选已通过服务器真实tokenizer与全局已用评测表隔离复验：最长输入3512、目标158；8192记录、4096来源各曝光2次，总监督token等于原完整原表2epoch，均512优化步。复用8a19a66b冻结训练库（不含工作树not_contains改动），新构造器／预检／训练入口独立绑定摘要。训练已实际启动，GPU14目录/memory/tableqa/runs/fetaqa-paired-qa-20261117，原PID1383808，已实查1/512步、GPU0约22GB占用；不是训练或评测完成。协议SHA=d51bf27c19e1547ce149a3e8c0b648d78f8f88a7d6b81d01694e076fdd761cbc，主对照预先固定最终checkpoint-512接回原R2教师准备，与旧完整原表训练checkpoint-512同提示比较原开发100题，不选中间检查点、不运行test/旧确认调参。12文件冻结证据归档已本地逐一核验，runs/fetaqa-paired-qa-20261117/freeze-evidence.zip SHA=9534d99b8ad480e1ec30fe7a40b033f56de9b11500d700f7a3ca6bb6485fcc3b。继续先查原PID／training-status／日志，不重复启动；训练结束后还需实际曝光、损失边界、权重有限性和消息重放、配对指标验收，暂无新分数。


## 独立评测冻结与接续

独立评测已冻结并实际核对100题样本／原R2准备／旧baseline的逐题哈希绑定。入口scripts/evaluate_paired_qa.py SHA=7e359db8094d8436cddcd6ae444178bf47991af22ab58a8849bb86df96a5cfd1，独立复制评测助手SHA=747f33221c818d5964fbe80a7256a7ef41ec94bbb85cdd878c6381289a593cff，未改8a训练库。首轮因助手不在旧库而导入失败，发生在freeze前且未调用模型，补齐独立依赖后实际freeze通过。等待器PID1387129已启动且存活，绑定训练PID1383808及/proc启动时钟1059180590；仅训练真实完成、GPU0空闲后验证512步／1epoch、实际曝光、损失与权重有限性并接续固定R2的100题QA及200条预测重放。当前waiting_for_original_training，最新训练55/512，暂无新分数，不重复启动。9文件评测冻结归档已本地逐一核验，runs/fetaqa-paired-qa-20261117/evaluation-freeze.zip SHA=60a262c467a50fe8b3d3e89bba965db078cf4ed2d2d2908f3e8fb52ed2142200。最新本地340项336通过4可选跳过，runs/paired-qa-evaluation-tests-20261117.log；训练仍用旧已验收库，不混报测试数量。


## 最终验收结果

双视图试训及独立评测均已真实完成，原训练1383808／等待器1387129均退出，evaluation_verified，两卡空闲。512步／1epoch／4096来源曝光、504张量59867136元素有限性验收通过；新权重SHA=f631b370c01c5983ae5d75d5eebebaca6918eae243c6e17ef371f7c57b77a877。同R2教师准备和同QA提示下，原开发FeTaQA标准BLEU26.4432→25.6132，差-0.8300、95%CI[-3.1321,+1.5466]；200条基线与候选预测逐字重放通过，失败均9/100。没有改善，不采用新适配器，不据结果追加epoch或重选检查点。469文件完整源码／预测／训练与验收归档已本地逐一核验：runs/fetaqa-paired-qa-20261117/final-verified.zip SHA=1f47e72da53af7e5e061e10a1122f915e8021854779419b24c9ac2b32921473a；权重留GPU14。当前三集原开发最高观测仍WikiTQ R3 61%、TabFact R2 77%、FeTaQA R4标准BLEU26.6523，均为32B教师操作链＋独立3B QA LoRA，不是单个3B链学生或正式test结论。最高观测不等于可靠增益，FeTaQA人类事实审核仍空。最后426步之后的SSH查询曾因自动审批额度失败而未执行，本次正常审批恢复并核查终态成功，旧运行中快照均已过时。主动目标仍未完成，不能继续等待已退出任务或自动重复启动。

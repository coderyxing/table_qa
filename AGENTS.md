# Table-understanding 项目指南

## 2026-11-27 标题v2进入后半程（最新实际观察，无新分数）

原PID1747863/start1149686885持续实际存活，baseline100已重放，title50/100，仍run/title。当前有界只读观察session89873（最多10分钟，原进程终态即结束）尚在运行，可先write_stdin继续；观察器到期不代表实验终态，不重启模型。方案/源码/预算/输入均冻结未改，未开额外GPU任务。

当前只能报告处理进度，不报中途命中作新成绩。完整生成后仍需title真实重放、两组官方按表配对报告、完整下载SHA及本地独立verify-page-title-pair-v2-local-20261127.py。HTML旁路覆盖审计未加入当前输入；四集独立成绩不变，整体目标未达。

## 2026-11-27 标题组持续运行；训练池HTML只读覆盖审计完成

原1747863/start1149686885持续实际存活，最新baseline100已重放/title33，仍run/title。当前不修改冻结源码、元数据或预算，不开新GPU任务，先等两组终态和独立验收。四集独立成绩及默认不变。

scripts/audit_wikitq_html_flag_pool.py对既有官方train4096来源全部1126独立表执行严格读取规则，既不按题面/答案/分数挑表，也不给提取器传参考或模型输出。固定官方Git tree注册表在runs/wiki-html-flag-pool-audit-20261127/registry.json；Windows检出CRLF导致初次blob校验正确失败，随后git cat-file --batch导出原始对象字节到raw/并逐SHA验签，未放宽哈希、未覆盖旧检出文件。

results/verification.json和cases.jsonl：1126原始HTML全验签；427表严格文本对齐，其中67表含2052条可识别旗标注释、对应池中277来源题（不一定问国籍，非可改对数量）。699不支持全部保留：合并261、alt缺失163、非空白文本差异152、形状不同122、嵌套1。此为结构提取覆盖率，不是语义链合格率、主评测或模型收益，不代替70%门槛、不自动扩大采集/训练。无模型生成、无默认接入；当前标题对照完全未变。

原JSON缓存后来额外检出了这些train HTML供本次只读审计，先前只检出JSON的working-tree-verification是历史时点证据不覆盖。734回归727通过7可选跳过，runs/html-flag-pool-full-tests-20261127.log。docs/wikitq-html-flag-source-audit-20261127.md追加全池覆盖和限制。后续如研究图标输入需独立方案/冻结对照，不能把源审计当提分或直接注入现有运行。

## 2026-11-27 原标题组继续；HTML图标严格只读工具完成CPU验收

原1747863/start1149686885实际持续存活，最新基线100已重放/title4（以最新服务器观察为准），模型配置和输入仍原冻结标题v2。没有旁路HTML信息加入当前试跑，未产生新统计差值。

新增独立tableqa/wikitq_html_flags.py，固定官方Gitblob/单个矩形无合并无嵌套表/全部CSV单元格文本空白归一化一致后才返回Flag_of_图像alt旁路注释。表头row_id=None、数据r/c保真，不访问链接，不改CSV，不映射国家别名；不声称覆盖任意图标或合并表。提取失败仅为该可选能力不支持，不硬拦截复杂合法模型计划。没有任何推理入口或public白名单调用该模块，inference_enabled/training_approved均false。

4项新边界测试及全回归734项727通过7可选跳过，runs/html-flag-source-full-tests-20261127.log。实际已知train csv203/439原表blob670e63ffc427ac75b4ff8249ad96e9d3b18ef8ab及19x6全部文本对齐，工具复现17注释，runs/wiki-html-flag-audit-20261127/strict-parser-verification.json。只读源审计，无答案注入/模型生成/语义批准，不是全量覆盖率或提分证据。docs/wikitq-html-flag-source-audit-20261127.md追加能力和限制。当前先继续原标题队列及最终验收；四集独立成绩不变，目标未达。

## 2026-11-27 标题v2原队列已接续标题组（最新运行状态）

原PID1747863/start1149686885持续实际存活。基线100已全部生成，原队列verify阶段完成并于unix1795751872.388607切至run/title；最新title0（刚进入加载/检查阶段），不是完成或准确率。原观察session65431已按“切title即退出”条件正常结束，不能再对其write_stdin；下一次直接核查原PID、queue-status、title结果数及terminal，不重启模型。

全部仍原固定100train/94表、模型/预算/官方标题不变；无额外训练/扩采/确认test/默认切换。标题组完成后还有真实重放、官方配对统计、完整归档SHA及本地verify-page-title-pair-v2-local-20261127.py独立复核，不能仅据基线阶段进度宣布提分。当前四集独立成绩不变，整体目标未达。

## 2026-11-27 原标题队列运行中，另完成单表HTML图标来源审计

原1747863/start1149686885仍持续存活，最近baseline73/title0，当前有界观察session65431（最多10分钟，切title或原进程退出即结束）可继续write_stdin；观察器结束不等于实验结束。标题v2配置、源码、数据未改，无本轮成绩。

另只读核查已知train表csv/203-csv/439.html，官方固定提交7d455a5a707b96341ef72aff9428749d443d8aa9/blob670e63ffc427ac75b4ff8249ad96e9d3b18ef8ab原字节验签成功。HTML有17个国旗alt，CSV无国籍字段；HTML/CSV同19×6（含表头），无非1合并跨度，全部114单元格仅空白归一化后逐格文本一致，17图标已映射规范r/c坐标。runs/wiki-html-flag-audit-20261127及docs/wikitq-html-flag-source-audit-20261127.md。仅一个表的公开信息差异，不是全量频率/模型提分/解析器漏列或唯一低分原因；不按参考答案映射国家名称，不给链批准。

图标未加入任何推理或训练，尤其未混入运行中的标题对照。未来若研究须独立、可推广规则/来源和新输入条件，保留CSV原值，不只挑此见证题。当前继续原标题试跑及终态验收；默认和四集独立成绩不变，目标未达。

## 2026-11-27 标题原队列继续；目标图原始指标来源已复核（最新）

原1747863/start1149686885实际持续存活，最近基线40/100、title0；只读观察session59518已按10分钟上限正常结束，最后快照baseline55/title0；观察器结束不代表模型队列结束，恢复需直接核查原1747863进程，勿再轮询已关闭的session59518，不开新模型、不改冻结配置。尚无本轮两组差值或新准确率；标题v2完整运行/验收沿原队列。

等待期间核查目标图primary来源，docs/accuracy-goal-gap-audit-20261119.md新增2026-11-27部分及runs/benchmark-protocol-source-audit-20261127/verification.json：arxiv2409.19700v3表3的Hi68.19/Fe65.70是MiniCPM-2B-SFT主实验，图的Llama3-8B标签不对应；论文Llama3-8B表6为71.39/67.31，且从TableInstruct按结构和MiniCPM4096长度筛题。官方eval_fetaqa.py固定commit68c741a419ca1b37794d87ca6733b621b045a85d/blob e343e25b97a6e02ddeec33a62d4064ba56bc954a，main未分词并交换labels/preds，函数逐句sentence_bleu method1再均值，与项目标准语料BLEU不同。不能据公开脚本证明论文数字一定由该提交产生，也不能因论文任务名称Highlighted Cells QA直接断言具体gold输入。只记录可比性限制，不换评分/不选低分制造达标，不读新确认test。目标和四集独立成绩仍未变。

## 2026-11-27 标题v2已通过服务器预检并启动（最新）

GPU14独立目录/memory/tableqa/runs/page-title-pair-v2-20261127，原队列PID1747863/start1149686885，已实际写launch-observation；恢复先核查此原进程/queue/terminal，不重复启动或改冻结源码。首次启动时基线阶段开始，尚无新分数，不能把启动当成功。旧title原版仅CPU错误绑定未启动，旧relative1356529已完整结束不重启。

v2服务器CPU实际通过100官方train重建、94 CSV和模型全文件/原Wiki适配器身份、两组首次计划消息和input_ids逐字一致，以及测试替身QA消息一致；protocol_hash现在是正确字符串f64e5a9eeed5ecceb1a7c60b5f7dc0b160e8e4af88e7031aa40cb3edb4d4dc51。两组最高3277/3284，均0超3584。528部署payload逐SHA核验，418源码配置；zip54bc320dd2ec88af9c8af8c8d00d780b5d8c604b4d1f80710e186c3c82fea57d，launcher3caae2437fba8cda98ffce495b2b069738132b8647cb4cfb5659940ffe54018c。

本地runs/page-title-pair-v2-execution-20261127保存authorization、server-preflight、server-deployment-verification、launch-observation。torch2.5.1+cu124/transformers4.57.5/peft0.13.2/safetensors0.7.0。新100train/94表、原32B+原Wiki3B、共享一次修复，每臂300总600尝试；无warmup/训练权重/扩采/dev确认test，默认不改。先baseline run/verify→title run/verify→标题配对统计，验收器正确使用records_replayed等实际字段。输入只增官方title，四类操作/提示/原表保持，不混relative。

后续需两组完整真实token/解码/消息/状态重放、官方配对按表CI，完整下载SHA及本地独立复核。runs/verify-page-title-pair-v2-local-20261127.py已准备并语法检查，未执行，不当完成；其base指向v2目录，要求原terminal page_title_pair_verified/exit0，不借用旧relative统计修复状态。新成绩尚无，四集独立成绩仍不变，整体目标未达。

## 2026-11-27 标题对照重新冻结v2，尚未启动GPU（最新）

原page-title-pair-20261127仅部署并完成CPU来源/模型/token检查，无GPU启动；预检结果protocol_hash被循环局部expected字典覆盖，不能视为合法启动凭证，原报告与目录保留、不覆盖。源码preflight_relative_row_pair已改为独立expected_protocol_hash；新v2源码仅此一个文件改变，题目/注册表/模型/推理配置逐项保持，不能重跑旧目录或手改原报告冒充通过。

新本地runs/page-title-pair-v2-ready-20261127及page-title-pair-v2-execution-20261127。protocol f64e5a9eeed5ecceb1a7c60b5f7dc0b160e8e4af88e7031aa40cb3edb4d4dc51；418源码配置/528payload zip全SHA核验，zip54bc320dd2ec88af9c8af8c8d00d780b5d8c604b4d1f80710e186c3c82fea57d，launcher3caae2437fba8cda98ffce495b2b069738132b8647cb4cfb5659940ffe54018c。samples_hash290395631898b5d98aaf877c7c536b01befd77c8d6dea1f8e1edd7d953b7025f，仍新100题/94表，最高3277/3284，均预算内。新v2尚未上传/服务器预检/启动；下一步独立目录/memory/tableqa/runs/page-title-pair-v2-20261127先查不存在再部署，重做CPU预检并确认protocol_hash是上面的字符串后才可启动。

旧title原版protocol7d55ebbc...、zip29e80eeb...仅历史失败的预检绑定版本，不拿旧server-preflight.json授权新运行。runs/verify-page-title-pair-local-20261127.py仅准备且base仍原版，后续复制为v2路径后用，不误用原路径。没有新模型输出或成绩，四集独立成绩不变，目标未达。

## 2026-11-27 标题候选真实运行/重放接口CPU验收完成（最新，尚无新GPU）

run_r2_training_pilot.pipeline新增显式wikitq-page-title-train-pilot-v1分派，必须提供本组冻结root与metadata_root/registry/registry_sha256，拒绝路径越界；inputs在加载权重前逐条验证元数据。注册表每次调用复核，raw Gitblob由wikitq_context在prepare/QA各自复核；不依赖运行外部可变共享缓存。两组仍原four-types-v2，不混relative，不改默认。

新增tests/test_page_title_runtime.py验证真实批量入口规划/QA、注册表和元数据执行中变化拒绝、路径隔离/缺少root拒绝。verify新增标题公共上下文/来源和方法hash重放比对。report_page_title_pair.py复用已修正真实records_replayed/recorded_attempts/groups统计契约，报告函数支持明确title候选且保留原relative默认行为；补充title目录分派测试，旧归档使用自身冻结源码不变。

runs/page-title-pair-cpu-v2-20261127/runtime-cpu-verification.json实际通过100来源的新批量pipeline闭环，全部计划消息与QA消息hash逐字等于原CPU预检，context identity各自一致。200测试替身响应、真实生成0，不是准确率或教师轨迹。730全回归723通过7可选跳过，runs/page-title-runtime-full-tests-20261127.log；随后新增标题统计分派分支相关6项再次通过。

下一步完成本候选source/proposal/模型/元数据冻结、服务器CPU官方来源/模型身份/实际token检查及新启动器，再运行已说明最多600次尝试的同来源对照。当前尚未冻结部署/启动GPU，不把接口完成当成绩；原队列全部结束勿重启。四集独立成绩及默认不变，整体目标未达。

## 2026-11-27 官方标题新来源CPU配对验收完成（最新，无新GPU）

新入口scripts/prepare_page_title_pair.py完成。复用已验官方Wiki4096池，排除原百题/currentQA512/既有评测表及刚结束relative新百题整表，1012条Wiki来源身份参与隔离，剩1710。seed official-page-title-new-train-pair-20261127按身份hash固定新100题/94表，不按题型/答案/分数/长度选题。题ID/表ID/结构/cell-bag均无重叠。

最新候选runs/page-title-pair-cpu-v2-20261127，samples_hash与初版CPU完全相同；94份官方标题元数据原字节/固定提交Gitblob验签，registry和metadata打包在候选目录。两组仍原R2/four-types-v2，不混relative；原32B首轮输入max3277/title3284，均0超3584，未来实际修复/QA超限仍须保留。200计划+200QA测试替身闭环，只做真实入口消息及token计数，真实模型生成0。严格逐条验证规划/QA系统指令与证据不变，仅title/table_title字段值不同。初次加强检查误把QA字段也当title而失败，已按真实QA table_title修正并补回归，不改源码输入或放宽差异范围；v2完整CPU再次实际通过。

标题候选尚未GPU冻结/部署/服务器预检/运行，不把CPU闭环当新准确率。下一步补齐独立运行与统计入口，使用真实records_replayed等验收契约，完成冻结和服务器官方来源/模型/token核验后才启动。最多两组600尝试，无权重训练/扩采/dev确认test/默认切换；不恢复旧已结束队列，不使用相邻模式。四集独立成绩不变，目标未达。

## 2026-11-27 相邻行配对已完整归档及本地独立验收（最新终态）

原1356529/start1141866996已退出，两组100均生成并真实重放；原末尾统计因误读passed而exit1，原terminal/log原字节保留。已按预置driver完成独立统计v2，postprocess-status phase relative_row_pair_statistics_v2_verified/exit0，零新生成，冻结推理源码未改。不要重启原队列或将原terminal改为成功；下文运行中快照均过时。

新Wiki train100/94表，基线45%→relative47%，+2pp按表CI[-6.86,+10.89]pp，官方12改对/10改错，不采用、不扩采、不在同百题叠提示。准备93→87，16题成功执行relative，其中6命中、5改对/0改错，属候选自选子组不能当因果增益；新增准备失败9/恢复3，净多6。弱命中上限47%不达70%，无语义/训练批准。

实际410尝试/409响应，基线207、候选203（含1上下文超限）；原总分母均100。基线token223753/11339，候选账本因异常未知故null；模型后端1552.7115/1419.2941秒，非含加载的端到端，不能因候选失败多而更快就称效率改善。

本地runs/relative-row-pair-execution-20261126/final-verified，656payload逐SHA一致，zip SHA81669d24fa059af41ce51dbae0deb641e2b1feb0a5022d248c3bb6ec1cd9e830。local-independent-replay.json证实200计划+200QA实际token/解码/消息/执行及官方配对报告全复现，原字节保持；不冒充本地权重审计。paired-answer-diagnostic.json及docs/relative-row-pair-results-20261127.md。默认与四集独立成绩不变，目标未达。下一步转官方标题输入候选，在另行固定、排除当前研究表及QA训练表的train来源上做独立对照，不混相邻、不运行旧确认/test。

## 2026-11-26 原配对已进入候选；末尾统计契约错误已准备独立修复（最新）

原1356529/start1141866996仍存活，baseline100完成且服务器真实重放完成（records_replayed100、recorded_attempts207），已切relative，最新relative25/100，其中2条prepared计划实际执行relative模式，仅能力使用证据非正确率。注意旧verify输出没有passed字段，不能用v['passed']观察。尚无两组最终差值，本地独立重放未开始，原推理队列不可重启。

发现新冻结report_relative_row_pair错误要求verification.passed，真实旧验收器写records_replayed/recorded_attempts/groups。模型推理和两组原verify不受影响；冻结source/launcher不改，末尾旧统计入口预计报字段契约错误，但必须观察实际终态，不能提前当已失败。当前本地统计入口已修正，按实际100覆盖/尝试数/准备数/官方总分比对，保留失败分母、模型身份/调用上限和新v2文件名；测试补拒绝虚构passed-only及错尝试数。不要为此重跑模型或改原验收json。

独立统计包在runs/relative-row-pair-execution-20261126：report_v2.py（SHAf7ae04e26ae12f8277e7a8aba243d56e5fb0b23dfbcb9caec8568503757e7cbe）、finish_statistics_v2.py与statistics-v2-package.json。已暂存到远程postprocess/并核对两脚本SHA，尚未执行；411冻结源码文件核验未变。724回归717通过7可选跳过，runs/relative-row-statistics-v2-full-tests-20261126.log。driver只有原队列退出、两组原verify100完成、实际terminal exit1和log确认旧报告字段错误后才允许运行，写paired-report-v2.json与postprocess-status.json；保留原terminal/log字节及SHA，零新生成，所有冻结推理源码不动。若实际是其他错误，不能用这个driver掩盖，需先诊断。

本地verify-relative-row-pair-local-20261126.py已随真实契约更新，等待完整归档：同时要求保留原统计错误终态、v2状态通过及代码/报告/原日志SHA，副本重放两组200计划+200QA并独立重算v2报告，不冒充原terminal成功或本地权重核验。将来归档要检查postprocess-status而非要求原terminal exit0。标题候选仍仅CPU、未混入原运行；四集独立成绩不变，目标未达。

## 2026-11-26 旁路官方标题审计完成；原配对队列继续（最新）

原GPU14相邻协议配对PID1356529/start1141866996仍实际存活，最新baseline91/100、relative0；先核查此原进程/queue/terminal，不重启或修改冻结源码。新标题工作仅本地CPU，完全没有混入本轮空标题输入或源码，原四集独立成绩和默认不变。

查到Wiki公开上下文缺口：官方README说明page/*/*.json含页面标题，但当前adapt只读四字段题目TSV+CSV，Wiki4096训练来源全部空title；R2规则却允许依标题识别主题。不是CSV单元格丢失。固定官方ppasupat/WikiTableQuestions提交7d455a5a707b96341ef72aff9428749d443d8aa9，经GitHub5文件blob及稀疏Git tree/原字节核验，已缓存且只检出训练池1126表的页面JSON，无问题数据/HTML检出。runs/wiki-page-title-cache-20261126/registry.json及working-tree-verification.json，Git HEAD逐字等于固定提交；5例来源在runs/wiki-page-title-source-audit-20261126。一次重复API传输失败，用此前已成功取得的原内容和官方SHA恢复并通过对象校验，不称失败请求成功。

新增tableqa/wikitq_context.py为显式新候选wikitq-official-page-title-v1：只转发title，严格Gitblob/路径/版本/标题冲突检查，表/题/参考保持；R2 prepare/answer绑定公开上下文和元数据来源，拒绝旧方法/跨题准备，拒绝顺便混相邻协议，仍原four-types-v2/四操作/无摘要/无链批准。旧adapt及默认未改；当前远程运行不含新文件。

scripts/audit_wikitq_page_titles.py实际CPU审计4096来源/1126元数据：全部补非空标题，原/新首轮最大3949/3952，均6超3584，新增超限0，前5条真实prepare测试替身与审计消息逐字相同。报告runs/wiki-page-title-pool-audit-20261126/verification.json及cases.jsonl；真实生成/训练0，不是模型改善证据，不能靠title补国籍或改标签歧义。724回归717通过7可选跳过（runs/wikitq-page-title-final-full-tests-20261126.log）。docs/wikitq-page-title-audit-20261126.md。标题候选尚无GPU冻结/队列/成绩，后续需另外固定隔离train来源的基线对照，不在旧百题叠提示；先完成原相邻配对终态/归档/独立重放。

## 2026-11-26 新训练来源相邻协议配对已启动（最新）

GPU14唯一新目录/memory/tableqa/runs/relative-row-pair-20261126，原队列PID1356529/start1141866996；最新实际baseline1/100，进程/启动ticks一致，子进程1356536双A40约37498/33134MiB，relative尚未生成，无新分数。先查原进程、queue-status及terminal，不重启或改冻结运行源码；旧语义复核1342472已结束。

固定新Wiki100官方train/94表：从已验收4096池排除原100/currentWikiQA512/既有评测来源共912条Wiki身份，按题ID/表ID/结构/无表头cell-bag指纹隔离；剩2056，以seed relative-row-fresh-train-pair-20261126身份hash取100，不按题型/答案/分数/长度选。与当前QA训练及本轮提示研究表不重叠，不证明32B预训练未见。基线R2对独立relative协议，两组同原32B+原Wiki3B/checkpoint32，原共享一次修复，每组300/总600次尝试，无warmup/权重训练/扩采/dev确认test/默认切换。首轮baseline最大3494/0超限，relative3646/1超限，保留该题和全部失败，不重选截断。

服务器CPU已实际通过模型/适配器全文件身份、官方train TSV及94 CSV SHA/100来源重建、两组消息和input_ids与本地逐字一致；预检无生成。本地runs/relative-row-pair-ready-20261126，protocol429e65fb04ef8cfcc7d65f55e9099111828e6a3751568eb5a6fc157e810e999b，411源码配置/425部署payload全SHA；zip e8eed3e5002277ba7b6b16403bb17af89ab68be4662b08a8ca9b2b4c60287db9，launcher02a17139f49f75f5b85f9321651ea1bca133d421f835a60502f7a88170c44e3c。凭证execution目录authorization/launch-observation/server-preflight/server-deployment-verification。716回归709通过7可选跳过，runs/relative-row-pair-full-tests-20261126.log；随后预检隔离检查已在服务器真实通过。

入口run_r2_training_pilot新增显式relative分派，依次baseline run/verify→relative run/verify→report_relative_row_pair。后续需两组200计划+200QA实际重放/官方评分/按表配对，完整下载SHA和本地独立重放；runs/verify-relative-row-pair-local-20261126.py仅准备，未验收，不冒充完成。报告比较同模型/适配器/解码/调用上限，实际成本可不同。相邻使用量单列，弱命中不等于批准；不自动采用/训练/扩采，70%门槛不变，未改善不在同百题叠提示。docs/relative-row-pair-protocol-20261126.md。四集独立成绩不变，整体目标未达。

## 2026-11-26 相邻行选择独立候选（最新 CPU 工作，无新分数）

已完成 four-types-relative-rows-v1，仍四个公开操作，仅 Select_key_rows 增加 mode=relative、column/value/offset。程序在当前域唯一文本锚点上按当前顺序偏移；缺失/歧义报错、越界空集，不复活已删行、不猜排名或跳空值、不增加derive。旧v2/row-ids提示和默认配置保持，第四章不改。tableqa/relative_rows.py提供独立R2 prepare/answer，原QA提示不变，无模型摘要/链批准；新旧方法hash不混用。thesis条件声明按实际row协议显示相应schema，避免新协议落到v1终止答案schema。

全回归710项703通过7可选跳过（runs/relative-row-full-tests-final-20261126.log）。runs/relative-row-cpu-20261126/verification.json记录两条手写研究者CPU能力见证nt6844/nt2998，真实程序能选Julia Stowers/Austin Kearns，但不是模型预测或准确率。docs/relative-row-selection-20261126.md记录语义、边界和未完成项。没有新GPU任务/训练；下一步应固定未用于当前提示研究的官方train来源，作答案无关同来源基线/候选及token预算检查，不继续原百题叠提示，不只挑见证题。原语义复核队列已全部结束，不重启；四集独立成绩和默认均不变，整体目标未达。

## 2026-11-26 计划语义复核已结束（最新终态，优先于下文）

原 GPU14 PID1342472/start1141610926 已退出，terminal semantic_plan_revision_verified、exit0；不要重启。原 Wiki100 train 命中51→52%，+1pp，按96原表配对95%CI[-2.04,+4.85]pp，非独立泛化/开发提分，其中14来源曾用于QA训练。79新32B复核+84原3B QA=163次新生成；原缓存121教师/84QA，不称实际成本匹配。24替换、50原样、5失败回滚、16原失败保留、5用完原预算跳过。弱命中上限52%仍低于70%语义扩采门槛；不采用、不扩采、不训练、不改默认或旧审核。

服务器与本地100复核/100QA实际token/解码/消息/执行及官方统计全部重放一致，629原payload逐SHA保持；归档SHA747d23d84222bf89facfdd8a71818b674fadc582f5be16d77e066b04a28dce8c，本地runs/semantic-plan-revision-execution-20261126/final-verified、local-independent-replay.json。官方2改对/1改错/2仍错，5回答变化。nt14137聚合最大值→全列求和8、nt630去掉错误名称字面筛选→3；nt2688原15行歌曲/5个不同专辑，新5却官方15，单列歧义而不改评分；nt6844仍把“下一名”变成排除本人后取第一，nt7048仍混淆比分与净胜差。仅单AI诊断，无人工或链批准。docs/semantic-plan-revision-results-20261126.md及paired-answer-changes/diagnostic已保存。

不在同百题继续叠提示，不把通用复核扩到其他集；下一步离线检查关系选择与充分证据，以及被requires_feedback拦下的两条链，不能静默删边界提高执行率。独立Wiki45/Tab66/Hi49/FeBLEU26.7498不变，整体目标未达。下文运行中/尚未判分均为历史。 两条反馈边界CPU反事实已检查：仅诊断副本去掉标记后，nt2998仍在已锁定Ryan单行上筛Pick>6而空，nt3608只剩最小增长率18.2%且与表头时间跨度无关；无依据自动放行。feedback-boundary-diagnostic.json在execution目录，原运行/评分未改。

## 2026-11-26 计划语义复核试跑（最新，优先于下文）

当前新队列已真实启动，原`/memory/tableqa/runs/semantic-plan-revision-20261126` PID1342472/start1141610926；最新实际revision1/100、新复核1，32B子进程1342477占双A40约31184/33124MiB，尚无新QA/分数。继续核查这个原PID和start_ticks、queue-status/progress/terminal，禁止重启或修改冻结运行源码；旧1326940已结束，不再等待。

新独立模块`tableqa/semantic_plan_revision.py`与入口`scripts/run_semantic_plan_revision.py`：只复核原R2已准备且剩一次修复的计划，读完整原表/题目/原方案/程序结果形状，仍只输出四类操作，替换从完整原表重新执行。一次复核无论不变或失败都消耗原唯一修复名额；非法输出/执行失败保留原已提交有效计划并显式记录复核失败，不声称语义通过；原失败/用完预算/输入超限跳过。没有参考、highlight、旧QA答案或AI审核标签进入模型/路由，不改默认或第四章，不生成摘要，不批准链。

原Wiki百题train CPU路由：79可复核（最长3079tokens）、5已有修复、16原失败保留；最多79新32B复核+84新原3B QA=163新生成，含缓存首轮的全管线最多284调用、每题<=3。上限相同不代表实际计算成本相同；不训练权重、不扩采、不跑dev/确认/test。当前QA权重仍原Wiki512/checkpoint32；其中14/100源题曾用于QA训练，所以只是训练侧验收，不是泛化成绩。

冻结`runs/semantic-plan-revision-ready-20261126`，protocol87b93f204c5064dbade0485517e1f6ab5981fdd400b64d46045c42290d699134，396源码/4数据文件；405部署payload全SHA核验，zip SHA04401882783ee8c56f14cf437d1ac0e828ab0c531d4baa441a8bb53e38224f7b，launcherSHAbb8fca307bdb3e104282774438cb6fa4349a86132a479a504ff044513a85bce7。范围依用户总体提分授权并已说明，authorization/launch-observation/server-preflight在`runs/semantic-plan-revision-execution-20261126`。服务器CPU模型身份/100来源/输入路由均实际通过后才启动；依赖torch2.5.1+cu124/transformers4.57.5/peft0.13.2/safetensors0.7.0。

700项回归693通过7可选跳过；原百题100模拟闭环（79假复核+84假QA）在CPU synthetic-only目录，通过失败保留/共享预算/回滚，但绝不当真实结果上传或计分。真实来源nt3161研究者手写替换链的CPU见证证明能从原表恢复两个比较对象，仅程序能力证据，不是模型已改对。原R2 51/100训练弱分不改，新真实分数尚无。

后续必须100复核/100QA实际token/消息/状态重放、官方弱筛、完整下载SHA及本地独立重放；`runs/verify-semantic-plan-revision-local-20261126.py`已准备但未运行。新链仍需逐题条件/范围审核，弱命中不等于合格、模板裁决空白，70%门槛不因本轮改写旧报告。原四集独立45/66/BLEU26.7498/Hi49及默认不变，整体目标未达。

## 2026-11-26 最新执行状态（优先于全部下文快照）

### 最新终态：执行后QA配对已完整结束并本地独立核验，两组不采用

原1326940/start1141336044已实际退出，终态executed_qa_pair_verified、exit0，GPU空闲；不要重启。两臂原开发Wiki100均57→56%，各差-1pp、按表95%名义CI[-3,0]pp；候选对控制0pp/CI[0,0]。两组100条回答/状态完全相同，相对旧基线只有nt4642一题变化：任期January1993–December12,1995，旧2years→新2years11months，官方2years。属于时长精度/标签粒度差异，起始日缺失，不能只据此认定明显事实退化或改善；官方56%保持、不软评分替换、不按此题改回答。0官方改对/1改错，故均不采用，不追加epoch或扩采此QA课程。

实际172新QA/0修复/0教师，43262输入/1310输出token、125.5911秒新增QA后端时间（不含加载、训练、复用教师，非端到端）；两组均86ok/14原上游失败，全部100总分母保留。服务器及本地200新预测实际tokenID/解码/消息/执行与官方配对报告重放一致；旧100缓存只复核消息与计数、没有历史输出ID，未冒充张量重放。本地独立报告execution/local-independent-replay.json；677原payload逐SHA保持，archive SHA e14f88997e1a79809d7132106b33816d31c896d89fb65d105ae07a630d0aed4e，目录runs/executed-qa-pair-execution-20261126/final-verified。两新适配器权重仍在服务器，有限性与相对初始变化均已真实审计，不冒充本地权重再审。

results-summary.json、paired-answer-changes.jsonl、paired-answer-diagnostic.json已保存；独立指标Wiki45/Tab66/FeBLEU26.7498/Hi49与默认均不变，整体目标仍未达。下一步优先已有30条教师计划/证据问题，而非继续当前QA-only配方：teacher-error-priorities.json对30条单AI拒绝全部一次覆盖，范围/顺序选择8、参数字面语义7、错误列3、聚合实体/归属4、汇总或缺失边界3、缺少国籍信息2、日期类型1、并列末项1、关键词代理1。只作离线优先级，尚未增加推理硬规则/新提示/GPU任务；不把AI标签当人工或新基准成绩。

以下训练进度、尚未判分及待本地核验段落均为历史，恢复时先看本终态，不等待或重启旧队列。

最新实查：两组36步训练均结束且审计通过，原1326940/start1141336044仍存活、已切infer。候选executed_evidence实际576曝光/5573监督token/553来源、504张量59867136元素有限，504张量及252个B相对初始均变化，L2delta0.347272/最大0.000166559；权重SHA508ce1b59f10441d3ba252a5e141bc411aee98d3ecf27693a0c366064b014343，joint7ea51e316d906683006d7ba526627a08e160ef702df2546122da1d1e2434fd27，loss首0.1874末0.1668。candidate-training-audit.json已本地保存。尚无新准确率，继续原开发两组200记录与官方verify，勿把训练完成当目标完成或重启队列。

最新实查：控制full_table已完成36/36、epoch1，576曝光/5573监督token/553来源实际审计通过；504张量59867136元素有限，504均相对原权重变化、252个B均变化，L2delta0.355978/最大0.000167256。权重SHAb8805c88220f67b337c4b5ee0b5a1f5d9b9b632089c308de7da0c24653eb2579，joint4a16780763716f7a8227e62ba4c802db7299259b37854a4aa098565d04746033，loss首0.1951末0.1779。原队列已切train/executed_evidence，初始日志尾36/36仍是控制组，不能误写候选完成。控制审计另存execution/control-training-audit.json；尚无新QA分数，继续原1326940/start1141336044，不重启。

两组继续训练已真实启动，当前不是新成绩。独立GPU14目录`/memory/tableqa/runs/executed-qa-pair-20261126`，原队列PID1326940/start1141336044；启动凭证已下载`runs/executed-qa-pair-execution-20261126/launch-observation.json`。最新实查控制full_table5/36、实际训练子进程1326945/GPU30150MiB；继续先核查原PID与start_ticks、queue-status/terminal，禁止重复启动或修改运行源码。两组依次train→实际曝光/有限性及相对原适配器权重变化审计→固定开发QA→真实token/官方配对verify。

本轮冻结`runs/executed-qa-pair-ready-20261126`，protocol897c087f30ca4720a90e1dd84232aacbe8cc9ef1f740fd7753f4bb2de857665a；392源码/14数据文件，部署411payload逐SHA核验，zip SHA bfef2cb67f7d4c1e503837c790e28cecf880c4c2b5b1e5d31064e730327ad16e，launcher SHA4a9b84fc3a968e5a07bf40949c10d91ca52156d830acd42b20d141a19a9c8309。新入口`scripts/run_executed_qa_pair.py`及测试已完成，全回归689项682通过7可选跳过。服务器CPU预检真实通过1152编码/100train来源/49审核QA/100缓存重放，未调用模型；完整preflight与部署凭证在execution目录。原缓存无输出tokenID，只认证消息与计数；新200预测必须实际ID，拒绝合成验收。

范围依用户总体提分授权及已说明设计登记：相同保留Wiki3B适配器的两个独立副本、lr1e-5/新优化器，各576曝光/5573监督token/553来源/1epoch/最终36步；共同512+同49已审train来源+共同15重复，控制全表QA、候选执行后QA。仅原Wiki100开发固定R2计划各跑一次，共最多334新QA（各14上游失败保留），无教师/合成探针/确认/test，不改默认，不声称单3B链学生或新独立增益。初始适配器joint4f0bceb3e010b83e711f58837f99ad4a1cc33d59dc48a4dcfebd8213480786a6。

本地独立验收入口`runs/verify-executed-qa-pair-local-20261126.py`已准备但未运行，必须等待终态verified及完整下载SHA核验，重放200新预测/100缓存并在副本重算官方配对，不冒充本地权重审核。当前目标仍未达、原独立Wiki45/Tab66/FeBLEU26.7498/Hi49不变。下段“新入口未冻结/尚未训练”均已过时；旧已结束队列不重启。

## 2026-11-24 最新核验（优先于下方所有运行中快照）

### 最新：原Wiki百题语义审核完成，49个QA来源与同来源配对CPU候选就绪

原百题train已全部root单AI审查（非人审/独立双审、可能有历史接触）：84 prepared/16原失败；49仅QA接受、30计划/证据拒绝、3标签冲突/歧义拒绝、2语义不确定。旧链合格率/70%扩采报告完全不改、0链批准、未扩大教师采集。审核与逐题理由在`runs/executed-qa-review-20261124/full100-bound-reviews.jsonl`及四个remaining80-phase1分片；每片先保存计划/证据判断后再打开本轮目标。nt11947有26个不同球员、官方25，连同此前nt8466/nt8203均不入训练，不改官方标签。

`runs/executed-qa-full100-cpu-20261124`真实导出49条QA，全部消息与旧QA逐字相同；其中6条旧官方失败，已逐条核对为语义QA错误：nt9372漏一位跑者、nt10139连续胜场1→应4、nt12877日期11→应12、nt12690连续电影4→应2、nt10264平均分above→应below、nt10480四季答2→应4。这里只构造监督目标，不是模型已纠错。nt10480回到百题时只计一次，不额外加上已知见证。43条旧命中不冒充43纠错。

复杂合法证据CPU见证保存在information-witnesses.json：电影原IDr5/r8/r10/r11支持最长连续2；赢球周1/2/3/4/7/12/14/15/16支持连续4；保留五档评分比例可重算2008约2.8022、2013约2.9241的below关系。原先nt12690预审uncertain保留历史，新QA审核在核实原ID密集且稳定的契约后仅批准QA视图；没有给旧链补通过。不能推广为所有稀疏ID都足够或自动解析题意。

`scripts/prepare_executed_qa_pair.py`最新v2候选`runs/executed-qa-pair-cpu-v2-20261124`：共同原512官方QA，再追加同49来源；控制追加全表，候选追加已审执行证据；两组均补共同前15条，共576记录/553独立题/442表，每epoch5573监督token、1epoch/36步预选最终检查点。49来源与原512有8题重叠，原表/题面/标签一致；真实每次来源与监督token逐项相同，不是仅总token近似。输入token707742/667317，不称计算量匹配。两组均从保留Wiki checkpoint32的独立权重副本起步、lr1e-5、新优化器，不是从底座重训或恢复旧优化器；初始适配器joint hash4f0bceb3e010b83e711f58837f99ad4a1cc33d59dc48a4dcfebd8213480786a6。初版CPU从底座/lr1e-4仅历史，未启动，后续只用v2。

本地两组1152条真实tokenizer编码/损失边界/曝光审计通过，原Wiki100开发与全部训练源表ID/置换不变内容指纹零重叠；未读确认/test。候选开发范围拟两臂各100固定原R2计划QA（各14原失败保留）、最多334新QA，无教师；尚无独立GPU运行入口冻结、服务器CPU验收或新训练。readiness.json明确这些未完成项。后续完成入口/冻结/server预检，审计从初始权重实际变化，不能把非零LoRA或CPU编码当训练完成。

最新全回归685项678通过7可选跳过，`runs/executed-qa-pair-full-tests-20261124.log`；新增稳定原ID保留测试的初版fixture误写mode=sort已改为真实协议sortby，没有修改算子接口。当前0新模型调用/无GPU队列，默认和独立45/66/BLEU26.7498/Hi49不变，目标仍未达。下段“剩余80尚未审核”等快照已过时。

### 最新：执行后QA训练入口及真实train数据验收已完成，尚未训练

新增`tableqa/executed_qa_training.py`与`scripts/build_executed_qa_records.py`：只支持Wiki/Tab的train，真实重放公开链/trace/证据后复用原R2逐字QA；目标用官方训练答案，计划语义/证据充分性/目标支持均需hash绑定的显式审核。旧QA错误不再阻止正确证据进入**仅QA**监督；不导出链目标、不批准教师链、不改变旧弱筛或70%扩采gate。Fe仍禁止从此入口绕过真人审核。批量缺失审核直接报错，失败和拒绝完整保留，明确AI/human类型。

`runs/executed-qa-review-20261124`固定从原Wiki100 train按seed `executed-qa-review-original-pilot-20261124`哈希取20，不按答案/分数/成功挑题；先审源表/计划/QA视图，再核对官方目标。单root AI，非人审/独立双审，可能有历史接触。20题含4原失败、8计划/证据拒绝、2标签冲突/歧义拒绝、6仅QA接受；六条旧QA原本均答对，不冒充六纠错。nt8466官方2与三名21/33/33岁球员冲突；nt8203官方仅1000未覆盖同名600容量，保留原标签，不用于训练。只有部分语义审查，不外推总体。

真实数据导出`runs/executed-qa-records-cpu-v2-20261124`六条（前版记录/结果逐字相同），重放消息与原QA完全一致。另已知nt10480四季11/10/11/16、旧QA2→官方监督4的目标化见证单独归档在前版目录，不混入20题率，不声称模型已改对。六条加一见证真实tokenizer输入178–493/监督7–16，全预算内；原预测未改、0新模型调用、0新训练、0链批准、不扩采。全回归684项677通过7可选跳过，`runs/executed-qa-training-full-tests-20261124.log`。

剩余80个同原百题来源已生成完整原表/实际QA空白审核包，68 prepared重放通过、12原失败保留，语义审核尚未完成；这是审查既有来源而非扩采。下一步继续查这些来源中证据正确但QA读错的样本，形成可靠训练数据后再冻结有代表性的对照，不能直接拿六条正确旧答案启动训练。详细`docs/executed-qa-training-20261124.md`。当前无GPU队列，默认/独立成绩不变，整体目标仍未达。

### WikiTQ读出配对训练已结束，两组均不采用

原PID236648/start1119354750已退出，`/memory/tableqa/runs/readout-pair-20261123`终态`readout_pair_verified`、exit0。官方回放控制与合成课程候选均完成768次曝光、48步、7134监督token；服务器有限权重/损失验收通过。本地未下载权重，不冒充本地张量审核。实际460次新QA、0修复、0教师；488新预测（含28条原失败）服务器及本地token/解码/消息/执行/统计重放一致。

原Wiki100开发57%；官方回放53%（差-4pp、按表95%CI[-9,0]pp）；合成课程53%（-4pp、CI[-8,-1]pp），候选对控制0pp、CI[-5,5]pp。96同模板合成探针原适配器63/96、控制58/96、候选96/96；不能把探针100%当真实题改善。两组不采用、不扩大或补轮数。真实编码/损失函数与原训练入口AST相同，数据、采样、调度存在差异，尚无唯一退分因果结论。

完整归档`runs/readout-pair-execution-20261123/final-verified`共826 payload逐SHA通过；原zip SHA `835f3dd7a6da04eb21b001aa097409fee8b1f27c868018267862b85aafd605d6`。`local-independent-replay.json`记录488条跨机重放和原始826文件字节保持；不要重启队列或修改冻结运行源码。当前无运行GPU，默认及独立确认Wiki45%/Tab66%/Fe BLEU26.7498/Hi49%不变，整体目标未达。

### 合成可见证据审核缺口已修正，历史分数不改

此前“256条可见输入充分”的表述过宽：43条filtered_scalar训练样本和16条同类探针只显示count，无法独立核对Measure阈值。构造程序正确不代表QA可见证据可复查。`tableqa/readout_audit.py`现拒绝缺少完整条件列的该类样本；只用于离线合成验收，不硬拦截真实推理。历史256/96记录、分母、冻结审核和主报告原样保留，事后复核另存，不删除16条重算主分数。

CPU反例`runs/readout-domain-gap-20261123/counterexample.json`证明：真值3与0的两张虚构表，经正确/遗漏筛选两种计划可生成逐字相同的count=3 QA输入。这是研究者构造的不可辨识见证，不是模型真实错误频率，也不能认定其是本轮退分唯一原因。

新`tableqa/evidence_visibility.py`及`scripts/audit_evidence_visibility.py`仅检查已归档原开发轨迹的列域/聚合边界，不判断题意、不给训练批准、不调用模型。`runs/evidence-visibility-audit-20261123`保留全部400题及352合成记录的逐题审计与输入SHA：Wiki/Tab/Fe/Hi成功准备86/96/91/76；条件列消失9/2/5/2；空最终证据9/24/8/11。列消失不等于执行错误，空证据也可能是正确空集；不能把这些计数当低准确率的全部原因。全回归676项669通过、7可选依赖跳过，`runs/evidence-visibility-full-tests-20261124.log`。

下一步先审计官方全表S0训练与执行后QA的输入分布及条件来源保留，再设计训练/推理共用的有限上下文方案；已有执行收据和完整原表并列均未取得Wiki增益，不换名字重复运行。没有修正数据语义审核前，不继续合成扩量/重复epoch，不在同批提示上盲叠，不运行旧确认/test。用户总体提分授权仍有效，可继续合理有边界工作，不反复请求相同许可。


### 训练／推理输入分布审计已完成（CPU）

`runs/qa-input-distribution-audit-20261124`核对实际保留适配器的Wiki512/Tab4096/Fe4096/Hi512共9216条官方train来源身份、监督类型及完整原行ID域；全部训练QA为原始行域，没有派生分组行。原开发实际QA输入分别86/96/91/76，其中派生分组28/11/2/1、空证据9/24/8/11；训练证据行数中位数13/11/12/16，开发均为1。只核对行域与形状，不声称重新认证全部单元格，也不以该相关性证明退分因果。未读取确认/test或新增模型调用。

入口`scripts/audit_qa_input_distribution.py`重新生成report及输入SHA清单完全一致，复现目录后缀`-reproduced`。下一步优先设计与真实执行证据同格式的训练侧QA数据：条件/候选总体必须可审核，计划与答案分别验收，不用命中标签替代正确链，也不把未审核Fe链混入。现有合成课程没有泛化收益，不直接扩大；现有错误链不因QA答对获准训练。原默认、全部冻结产物及独立成绩保持。

## 2026-11-23 当前状态（优先于下文历史）

### 最新实查：读出控制组48步审计通过，原队列已接续合成课程组

原236648/start1119354750仍实际存活，queue-status已切train/synthetic_readout。控制组official_replay已完成48/48、epoch1，实际曝光768/7134监督token及512独立来源符合冻结记录（重复曝光不冒充新来源）；504张量59867136元素全有限、252个LoRA B非零。权重SHA7b966c35ac2d139823109a3a33fa2f59e0ca819b50a6df350775ccbb560ac9de，适配器两文件identity4fc7e7b191e1281c1988c055b31d27402ea88fada09f1615857bb09b393ef67f，loss首0.5683末0.235；control-training-audit.json已同步本地。仅训练健康/曝光验收，不是分数。候选刚接续时worker.log末尾的48/48仍是控制组，不能据其称候选完成；需结合当前阶段、第二个训练进度段和候选审计文件。继续查原队列，不重启，不改冻结源码/数据/最终48选择。

已准备本地独立复核入口runs/verify-readout-pair-local-20261123.py，要求原队列verified终态和完整下载SHA清单，复制后重算488条新预测及官方/探针统计，原报告字节保持不动。尚未执行（结果未齐），不声称已独立验收；权重仍仅服务器张量审计，本地工具不冒充重新审权重。复核原训练侧见证nt-10480：Win列11/10/11/16确实四季，官方训练答案4，原QA答2；支持考察QA读出能力，但一个案例不能证明课程泛化。当前没有新QA分数，独立45/66/BLEU26.7498/Hi49与默认不变。目标仍未达；后续候选完成后还有两组开发+三套探针及488条重放/归档，不能停在控制组健康检查。

### 最新：读出课程两组48步训练已真实启动，继续检查原队列

独立GPU14目录/memory/tableqa/runs/readout-pair-20261123，原PID236648/start1119354750，最新实际official_replay控制组5/48步、GPU0约15810MiB/100%计算，非完成/分数。依赖torch2.5.1+cu124/transformers4.57.5/peft0.13.2/safetensors0.7.0。继续先查该原PID、queue-status、worker.log及terminal-status，禁止重启。完整队列控制train→audit→候选train→audit→infer→verify；失败停止保留现场。原适配器和默认不改，未达整体目标。

范围已按用户总体提分指令并事先说明登记：原3B，两套独立S0 QA适配器各768记录/1epoch/48步，最终checkpoint48固定；两组原R2开发各100固定计划QA，原86可准备/14失败保留；96未用合成探针在原适配器及两套新适配器上单次QA无修复。最多622次新QA（288探针+最多334开发），无预热、无教师、无链监督、无确认/test/扩采。必须报告探针为同模板规范读出，不能当官方泛化；主评判仍原开发官方WikiTQ，且与官方回放控制及原57%基线分别比较。

源码/输入已独立冻结runs/readout-pair-ready-20261123，protocol47d7b4a5d3effe4b3720aa7f90b61cb8401dda595798861f44ffe28582a05c21，256源码/15数据文件；274部署payload全SHA核验，zip SHA0df13fe0e8eb95d2cacef5d674dc1b7c790645991e00ebf6c6537de009fb234f。入口scripts/run_readout_pair.py，launcher SHA743c69d793a97d454df3550acc15fd163369852513154eba1f0c896eb3c89746；authorization及启动凭证在runs/readout-pair-execution-20261123。

服务器CPU preflight已通过：两组1536记录全input_ids/labels与本地完全一致、各7134监督token；256合成只读可见输入审计通过；512官方源及目标重新构造一致；原开发100缓存QA逐字重放；训练/开发/探针源表及消息隔离通过。控制编码hash935bfccbd8865c64553ee3e4a7c124dd18b5ba6dfd0d5790da26aa4948dc2b73，候选4e4a82f7897b0d646f530220dc36940013b97b3ba3892e19b8ee29743f9d9dbb。不是训练曝光验收，后续必须真实逐来源曝光/损失/权重有限性审计，再完成488新预测记录（288探针+200开发，其中失败记录仍保留）token/解码/状态重放及官方配对报告。当前无新检查点或准确率，不能把5步当最终验收。

本地全回归670项663通过7可选跳过，runs/readout-pair-runtime-full-tests-20261123.log。原开发baseline和scope课程不变，不恢复失败的原表并列QA、同5题Fe或13题Hi提示。旧227337/224102/160852等全部已结束。下文CPU/尚未训练快照均为历史。

### 最新：QA读出课程的独立可见输入审核及步数/token配对CPU方案已完成

新增tableqa/readout_audit.py只从实际QA问题和row_text算出答案，不读取构造源表、reference或oracle；256条全部与监督目标一致，错误target/缺少差值操作数会拒绝。它仅为离线合成数据验收，不参与真实题推理、不批准教师链。训练来源与合成来源身份仍明确，不复用开发答案。

防遗忘配对候选runs/readout-paired-cpu-20261123：共同原Wiki512官方QA记录前缀逐字相同；控制额外256官方回放，候选额外256合成QA，各768记录、拟1epoch/48步/7134监督token。回放仅按seed2241公开ID顺序与目标token长度位集DP选取，非按准确率挑题。新组method hash独立、保留origin_training_method_hash，真实来源ID不改；控制512独立来源（其中256多曝光一次）、候选768来源，**不是同来源曝光对照**。输入token957678对696520，计算量并不匹配，必须如实报告。两个train-config.candidate.json仅CPU候选，不是训练冻结/完成凭证。当前方法不修改QA提示，不接失败的原表并列视图，未来接回保留R2准备/原模板QA。

已冻结96条未用合成机制探针runs/readout-heldout-probe-20261123（seed4671，每类16），消息与课程重叠0、源表与课程及原官方512重叠0，split=validation/probe_only，不得入训。仍为同6模板，仅数据未见，**不代表改写/超范围泛化或官方成绩**。probe records hash9b5e686232bba93dc0bc64e583be89e8d50600f02bad78f8aab1046e54ae6398。课程模板空间有限，新生成器限制最多512并设尝试上限，避免未来请求无限去重卡死；仅增加边界守卫后，当前生成器重建原256记录hash完全一致（acceptance.json记录新源码SHA），未改历史CPU产物。

本地全回归666项659通过7可选跳过，runs/readout-paired-full-tests-20261123.log。没有新GPU、没有新权重或分数。下一步实现并冻结两组48步训练/真实曝光及权重验收/固定R2原开发QA和未用探针评测完整闭环，再做服务器真实编码核对；届时按已说明有边界范围运行，不需重复询问许可。不能跳过server验收或把CPU方案当提分。继续保留原适配器/四集主线，不扩大教师采集、不跑旧确认/test、不恢复已结束队列；整体目标仍未达。

### 最新CPU诊断：Wiki全部16个得分变化已做单AI复核，转QA读出学习候选

已逐一复核原表上下文开发Wiki全部12回退/4恢复，reviews及hash绑定在runs/source-context-development-execution-20261123/offline-readout-review。不是人审或训练批准。回退包括计数2、分组/标量计数读出2、跨列计数1、差值1、阈值/时间/地理限定各1；另有单位格式1、时长精度争议1、Series与Notes源冲突1。不能把全部官方零分等同事实错误：30pts与30数值一致；2years11months不必然比2years错；800-829与800-830在原证据内就有冲突。nt-4535旧空证据答0碰巧命中，原错误计划不获批准。恢复2例补回错误计划删除的证据，另2例原证据已充分，仅改善否定/实体原样读出。新增完整原表、范围指令、紧凑JSON是联合干预，不能据这16例单独证明某一输入因素的因果机制。

CPU新增tableqa/readout_curriculum.py与tests/test_readout_curriculum.py：纯虚构、程序可核验的QA答案监督，6类（保留行计数/分组计数合计/筛选后标量/跨列计数/差值/实体逐字复制）。只使用原R2 QA提示，不把构造操作或参考字段放入模型输入/target，不伪装模型教师轨迹，不新增公开操作，不绕过真实链70%门槛。records明确synthetic/teacher_chain_supervision=False/training_approved=False。首版去重后group_sum只剩11个、分布失衡，保留其CPU产物作历史；已在v2用不同虚构分组名并按实际消息去重/类别配额修正。

最新候选runs/readout-curriculum-cpu-v2-20261123有256条独特QA消息，类别43/43/43/43/42/42，真实3B tokenizer预算及训练边界预检通过；详细hash/tokens见verification.json。全回归662项655通过7可选跳过，readout-curriculum-full-tests-20261123.log。没有GPU、没有新权重/分数、没有训练批准。仅6模板合成数据，不能声称覆盖真实题泛化。下一步先独立CPU审查目标/渲染语义、设计原官方QA回放对照及真实曝光/监督token公平性、防遗忘，并冻结未用能力探针后才考虑有边界训练。候选若试训应接回保留的R2/原模板QA，**不继续失败的完整原表并列提示**。目标仍是原四集整体提分，当前独立45/66/BLEU26.7498/Hi49不变，无运行GPU，不重复旧队列。

### 最新：同方法原开发验证已结束，训练侧改善未泛化，不采用完整原表并列QA

原开发队列227337/start1119178123已退出，终态source_context_qa_verified、run/verify全0。原Wiki/Tab各100题固定R2准备与原各自3B适配器，仅182新QA/0修复/0教师，原14/4计划失败保留。Wiki57→49%，-8pp按表95%CI[-16,-1]pp，4改对/12改错；Tab77→78%，+1pp CI[-4,+6]pp，4改对/3改错。不能据先前训练侧54/77宣称泛化提分。两集均不自动采用，不继续在本批原开发题叠上下文提示，不更换默认权重，不运行旧确认/test；整体目标未达。

服务器及本地200条QA input/output token ID、解码、消息、执行/成本及官方配对统计完整重放相同；477原payload SHA全部保持。runs/source-context-development-execution-20261123/final-verified，原zip SHA79a27db62839620d0e0ff985edac81f79e501b14d3a82d04ca0b55a445679b35；local-independent-replay.json另存。部署261payload zip SHAac807b8a366ff26f98636dc66efbd59025fec46ee3cf4774454cea63594d0661，proposal730c0c0e44b122dba569814e0e6c7ab3cd1daa829b72cb86767f20ef043ec16d，launcher SHA33659d9077dfe67c9a21e5407c2714864efbfd38c1e2be0e442b5964f0bc2e67。候选tableqa/evidence_context.py与训练版本逐字未变；仅runner显式登记train/validation阶段和由原准备推导的调用预算，旧冻结库未改。

原开发预检最大2346/1808、零超限，182可QA/18失败；200合成闭环与真实QA均通过。当前全回归659项652通过7可选跳过，source-context-development-full-tests-20261123.log。已导出paired-changes.jsonl及change-summary.json：Wiki34条答案变化（12回退/4恢复），Tab7条（3回退/4恢复）；语义原因全部pending_review，不将变化等同纠错。下一步优先离线复核Wiki12个回退及4个恢复，分清计算结果被原表干扰、原计划证据不足、答案格式等因素；不直接启动又一轮同批提示实验。当前无GPU队列，勿重启227337/224102/160852等。独立45/66/BLEU26.7498/Hi49保持不变。

### 最新终态：原表上下文训练侧QA对照已完整结束并跨机复核

原224102/start1119123315退出，终态source_context_qa_verified、run/verify全0。原200训练题、固定原计划/各自原3B适配器，仅172新QA/0修复/0教师；28上游失败保留。Wiki51→54%，+3pp按表CI[-4.95,+11.11]pp；Tab72→77%，+5pp CI[0,+10.10]pp。均不能主张可靠独立增益：这是训练侧诊断，当前QA训练来源重叠Wiki14/100、Tab100/100。默认不改、错误计划不获批准、不扩采、不继续在同训练批叠上下文提示。

服务器和本地200记录真实input/output token ID、解码、原消息、执行状态与成本重放通过；本地副本重算官方Wiki及两集配对bootstrap报告与服务器逐字数值相同。完整475payload归档全SHA保持，runs/source-context-pilot-execution-20261123/final-verified，zip SHA c7cf00cb03d613e59d5779ae72ac1aea03d9e86efec10cc7e93bf8c27ffae086，local-independent-replay.json另存。执行部署259payload zip SHA2f57bcf7dbcbeb94c236ef338da40d5981ad9ffcb07715b285878a1de205d01d，launcher SHA5fa1a2c7d78c67d6d85da10a8c0a801a165873d09312b582ac48557e2b6f933f。协议35c844a6...及tableqa/evidence_context.py未改，旧默认/独立45/66/BLEU26.7498/Hi49不变，整体目标未达。

下一步：将**逐字冻结的同一原表上下文方法**做原Wiki/Tab开发各100题固定计划QA验证（不是旧确认/test），先检查预算、绑定原R2准备与原适配器、保留原14/4计划失败，再独立冻结/部署。不复用本轮剩余161调用上限，不重启224102或更改旧冻结文件。当前没有运行中GPU队列，也尚未冻结/启动这轮开发对照。可依用户总体提分授权继续，不必再次询问GPU许可；无开发改善则不推广、不在同批继续叠提示。

### 原表上下文固定计划QA：独立入口及CPU冻结完成，尚未启动GPU

本目标回合属实质进展：新增scripts/run_source_context_pilot.py（run/verify），逐字绑定原200 train样本、原R2准备及各自QA权重；只新增QA，无教师生成/权重训练/扩采/确认/test。服务器运行前验实际底座9文件SHA与两适配器联合hash；验证全200记录输入/输出token ID、解码、消息、重放状态和共享一次修复，按官方WikiTQ/Tab标签及按表配对报告。原失败28保留，最多172首轮/333QA尝试，不能据新QA正确给原错误计划训练批准。

已冻结runs/source-context-pilot-ready-20261123，proposal 35c844a68d0f9ad60a9f6188dec27da442233ed648848404b84bd70efcda4f5d，252源码文件manifest，baseline-records.json绑定原全部记录。原CPU真实token预检输入最大2414/2241、无超限；200合成闭环172模拟QA/28失败通过，明确synthetic_only，真实新生成0。16相关测试通过，runs/source-context-entry-tests-20261123.log。还未制作上传部署包/authorization/launcher，尚无该轮GPU队列或分数；依用户总体提分指令可继续完成独立部署并执行该已说明范围，不必重复请求许可。后续先核查远程GPU及原终态，绝不重启已结束143729/160852等。下一步完成部署、真实172QA、服务器/本地重放和官方统计；无改善不采用，不在同训练批反复叠提示。独立确认成绩及默认模型保持不变，整体目标未达。

### 最新终态：比较范围及HiTab4096均已结束，不再等待或重启

已恢复SSH查询；此前一次自动审批用量额度失败导致只读查询未执行，不是服务器/实验失败，本次正常审批已成功。原143729/start1117540251、Hi等待器152193及实际Hi队列160852/start1117857264均已退出。范围试采终态comparison_scope_train_pilot_verified，200计划/QA、406次尝试服务器及本地真实token/解码/消息/执行重放通过：Wiki47/100（原51）、prepared84；Tab74/100（原72）、prepared89。仅训练弱筛，Wiki不采用，Tab未完成语义审查，不自动采用/扩采；不继续同批盲叠范围提示。

HiTab4096终态qa_scale_development_verified：真实4096来源/8192微批/87778监督token/512步/2epoch验收通过；两检查点各504张量59867136元素有限、252个LoRA B均非零，最终512权重SHA618613bf39da5d368967188f3f5057da13d7b15decfd0b6bc0daee4496a95b06，权重仍在服务器。51项loss首0.5913末0.0918。100候选QA+100原适配器缓存QA服务器及本地重放通过，实际76新QA/0教师、24原失败保留。原开发47→49%，+2pp按表CI[-3,+8]pp，仅初步改善，不改默认，不据该结果重选epoch或追加训练；此49是原开发候选，与此前独立确认49是不同样本，不能混为独立提分。原独立45/66/BLEU26.7498/Hi49不变，整体目标未达。

完整归档已本地逐SHA核验：runs/comparison-scope-pilot-execution-20261123/final-verified 469payload、zip SHA e1706f9909837f0cfca2f08822375e5029e6aacefaf1445d4c7039e2a7ce000f；runs/hitab-qa-scale-4096-execution-20261123/final-verified 413payload、zip SHA1c8edaa1c0e9c2487aaff63f6a215bc3522e3a3d57a768e1229b2c353d9153bd。archive排除.zip导致Hi原始tables.zip未随包；本地仅从既有官方缓存补回与protocol.files完全相同SHA的依赖，记录local-dependency-restoration.json，未伪造新源或改原始报告。两目录local-independent-replay.json均通过，Hi Linux原report字节在本地验证后完整恢复，413哈希再次通过。新训练权重没有本地重复张量审计，有限性结论来自服务器原审计。

下一步优先此前已过CPU的固定计划原表上下文诊断（172QA、最多333尝试、原200 train，非独立评测），当前**仅CPU，尚无新GPU队列**；必须独立冻结、绑定原准备与各自权重、真实QA重放，不可将其答对当原错误计划合格。不重启上述结束队列，不重跑已看确认/test，不恢复同5题Fe提示或同13题Hi提示。下文所有运行/等待快照均过时。

### 最新：原训练试采与行ID对照已结束；比较范围训练侧试采已启动

HiTab4096服务器CPU preflight已实际通过，不再等待重建：4096来源/全官方dev表零重叠、原512前缀、全部input_ids/labels与CPU逐字一致，100缓存基线QA重放通过。已依用户总体提分指令和已说明的2epoch/512步/原100开发最多152QA范围启动等待器PID152193/start1117688081，绑定范围试采原143729/start1117540251；当前waiting_for_verified_scope_pilot，**尚未训练**。只有原200题试采全部验收、原进程退出且GPU空闲后才接续train→audit→infer→verify；训练实际PID会另写launch-observation.json，不可把等待器当训练。launch SHA c3bb010b839b027a032ef4a73a4ecf2b3af57e6e01c292e6f591af11ac086cc2、waiter SHA 86bcd575795ca796771d8d3923599cae8f50e1606890d8275aecb0f913d5ab59，authorization在runs/hitab-qa-scale-4096-execution-20261123。最新范围试采实查104/200（Wiki100结束、Tab4），仅进度无新分数。下段“CPU preflight进行/尚未排队”已经过时；继续先核查两个原队列，不重复启动。

后续CPU工作（仍无HiTab新训练/分数）：`runs/hitab-qa-scale-4096-candidate-20261123`已构造4096个官方train来源/1709表，原512样本及记录逐字为前缀；固定原seed2081顺序尝试4926，接受4096、输入预算排除778、全官方dev表ID/结构/单元格袋指纹排除52，不按模型分数选题。首100为89预算/格式合格、11超限，**不是教师链70%语义门槛**。S0官方答案监督与未经审核链监督分开。最大输入3583/target84，每epoch43889监督token，2epoch预期87778、512步，事先固定最终512，不选中间检查点。独立入口scripts/run_hitab_qa_scale.py已准备train/audit/infer/verify全闭环；只复用原Hi100开发计划，76可准备、最多152QA尝试，无新教师/确认/test，默认及原适配器保留。当前仅服务器CPU preflight进行中，/memory/tableqa/runs/hitab-qa-scale-4096-20261123，尚未排队或启动训练。冻结protocol 0467693a6044b80894d2301fb4426e6c6c01f2db153cc5fd5acc7fda49ad3dc0，272文件zip SHA 1d0c1f99516b1fa285671292d0beef34ca37a952a3849121d6153673c4ad8b8c；全部编码/labels hash f2fff88dde4f5f658d1fb40933f350f9e79ebc27eb96d450fcc309ad0b636d44。新训练须先查实际CPU结果，不把这条快照当完成。

CPU原表上下文候选tableqa/evidence_context.py与preflight_source_context.py：原200 train固定R2计划（已核对真实QA训练来源：Wiki当前512适配器见过其中14/100，Tab当前4096适配器见过100/100；这是训练侧采集验收，不是独立泛化评测），仅给QA并列完整原表与执行结果，不把原行称为命中、不恢复失败计划。172可QA/28上游失败保留，最大输入Wiki2414/Tab2241，无超限，若未来运行最多333QA尝试。14相关测试通过；仅CPU，未冻结或启动该候选GPU，不设默认。主要用途检验教师删证据的瓶颈，不能因完整原表答对就批准原错误计划训练。

另修复FeTaQA离线指标曾把列表拼成文本的问题：reporting.freeform_texts现在只接受非空字符串，列表/数字/空串等均空预测计入分母，invalid单列；新metric_protocol显式freeform-auto-v3，不改旧冻结源码/报告。原R2开发100中9失败/91合法字符串，历史hypotheses改变0。服务器独立CPU使用真实BLEU/ROUGE依赖6项全过（无GPU/改运行源码），strict-freeform-cpu-20261123/verification.json。最新全回归657项650通过7可选跳过，runs/hitab-scale-full-regression-20261123.log；新增报告/训练入口尚无准确率结论。

原108707/start1116857372及后续125439/start1117181113均已退出，原等待器122705也退出；两轮终态分别r2_training_pilot_verified和explicit_rows_train_pilot_verified。服务器及本地用各自冻结源码/真实tokenizer完成200+100条计划与QA逐字、解码、执行、成本重放，411+207实际尝试；不是新基准分数。原Wiki100 train命中51、84 prepared；行ID同100命中46、80 prepared，差-5pp按表CI[-13.33,+3.09]pp，不采用、不扩大。Tab100 train命中72、88 prepared；已发现3条“标签碰巧正确但比较证据被删除”的单AI反例，故按这些拒绝计算合格率上界69%，仍不允许扩采。只审了反例，非全量审核或人审；原始空白审核模板不补填、不篡改服务器gate报告。详见collection-decision.json和tabfact-semantic-counterexamples.jsonl。

两轮全部归档逐SHA核验：本地runs/r2-training-pilot-execution-20261123/final-verified（472payload，zip SHA af79c6ecb9113e1ffb5b4c20bf4915b5470b9f2857d46bbd0b4ab24759b63e4b）、runs/explicit-rows-wiki-pilot-execution-20261123/final-verified（371payload，zip SHA 784debb7bedd2656a2b3d3c4129e93bb9c431e506eb3c39eecc985017bd5492e），local-independent-replay.json均在各execution目录。旧采集/行ID队列不要重启。

修复推荐入口真实配置问题：旧README入口默认active_method.json是11月12日原生3B，无数据集LoRA。新默认configs/retained_method_20261123.json和scripts/run_selected_representation.py按Wiki/Tab/Fe/Hi加载已保留S0适配器并校验两文件联合hash；Wiki/Tab/Fe用R2，Hi用原层级管线。旧active_method.json保持历史可显式使用，不将Hi52%探索、行ID候选、原生32B QA设成默认。独立服务器代码目录/memory/tableqa/runs/retained-pipeline-runtime-20261123，254文件zip SHA f8846681c7eca04482c52cb79f90c4fd7d957af0df79793657a4705122fa7d4a，四适配器CPU身份核对通过，模型调用0；不是新准确率。仍是32B规划+3B回答，不是已训练单3B链学生。历史独立45/66/BLEU26.7498/Hi49不变。

针对训练轨迹比较总体错误，独立tableqa/comparison_scope.py保留完整R2，只增加固定合成范围教学（全局极值前不先锁主体、双对象用in而不是连续eq、保留分母/序列），无硬拦截/自动改计划/新函数/QA变化。反事实CPU验收说明错误链会使两个真值不同的表得到相同证据；不等于模型已学会。全回归647项640通过7可选跳过，runs/comparison-scope-full-regression-20261123.log。

新比较范围试采已依用户“想尽办法…”指令及已说明范围启动：/memory/tableqa/runs/comparison-scope-pilot-20261123，原PID143729/start1117540251；先查该原进程和terminal-status，不重启。冻结runs/comparison-scope-pilot-ready-20261123，proposal 941671f3252eb20b1b2525f69f5d01305401d2b32263f49cd5fb9851bc50f550；同200官方train来源逐字相同，原32B+原各自3B，最多600次生成/全题共享一次修复，无训练权重/扩采/dev/确认/test。真实token首轮Wiki最大3500、Tab3237，无超限；200合成CPU闭环非提分证据。254部署文件全SHA核验，zip SHA bb1e25d16e782f64b1b257bf998314433c190b7adc82cd556ced57b9531250fc。完成后需全量真实重放、官方弱筛、语义审核及配对分析；当前无新分数。未达70%不能扩大，未改善不采用，不继续同批盲叠提示。此前所有“原108707仍在采集/行ID仅CPU”文字均为历史。

### 用户要求继续尽力提分：HiTab预算救援已结束，转R2训练侧百题采集

当前原采集PID108707/start1116857372已实际确认存活，最新92/200 WikiTQ（仅进度，不是正确率）；新core/codec开发仅在本地，运行中的源快照没有改。已开始隐藏gold的逐题root AI语义预审，`semantic-ai-preliminary.jsonl`目前6题，明确AI/非人工/未获训练批准/待官方弱筛和全量重放；1接受、5拒绝仅这6条，不能外推总体合格率。分别记录plan/QA判断，例nt-10480计划正确保留4季但QA答2，不能因此误判过滤计划不合法；nt-12949错误把同时间比较范围缩至本人；nt-1818把缺失年份组当真实年份计数最大。当前不填写人为人审字段、不自动补通过。

独立新能力仅CPU：`four-types-row-ids-v1`扩展Select_key_rows的mode=rows/row_ids，仍只有四个公开操作名，拒绝重复/未知ID，保持当前表序及原值/lineage/回滚；旧v2继续拒绝该模式，默认配置未改，新schema只在显式新协议显示。`tableqa/explicit_rows.py`为原三集隔离试验入口，QA保持原R2提示、无摘要；R2蒸馏器明确拒绝混入新协议。涉及core/operation_language/inference/row_abstracts/quality的版本分派已做全回归633项626通过7可选跳过（row-selection-full-regression-20261123.log），后续新增入口24项集成通过。新入口及新模式没有GPU分数，没有覆盖旧冻结源码。`runs/explicit-row-selection-preflight-20261123`对同200train来源核查旧v2长度逐一与冻结相同；新协议Wiki最大3477/Tab3214，均<=3584，新增98token开销，不能宣称提分或更高效。

已启动原计划的WikiTQ/TabFact各100官方train题小规模验收采集，仅采集/重放/弱筛/审核模板，不训练权重或自动扩大。冻结`runs/r2-training-pilot-ready-20261123`，proposal `186daaa7626fdf7094642161f87804c7b82352865e0a95f434acc4acef018015`；原32B+各自原3B适配器，共享一次修复、最多600次生成、无warmup，不运行dev/确认/test。源来自既有隔离4096官方train池，先排除原400开发表ID/指纹，再按seed字符串`r2-real-train-pilot-20261123`的[digest(seed,dataset,id)]排序取100，不按答案/分数/长度选题。Wiki96表/最大3379、Tab99表/最大3116，初始全部3584内；即便后续失败也保留100总分母。200条合成CPU闭环通过，不是实际质量。

GPU14唯一新目录`/memory/tableqa/runs/r2-training-pilot-20261123`，原PID108707已启动（start_ticks看first-progress-observation.json），249部署文件SHA核验，部署zip SHA `5ada3facf0c576cd586701650144addd389b9b68466fee28ffc01600bb78f18b`。入口`scripts/run_r2_training_pilot.py`，完成后会做200计划/QA真实token重放、Wiki官方弱筛和Tab标签弱筛，输出**空白**条件审核模板；只有审核合格>=70/100且重放通过才允许扩采，不能把弱答案命中直接当合格。不启动Fe链监督（仍须两位真人），不混旧摘要。继续先查原PID/终态，不重启；目标仍未达。

新增必要训练衔接`tableqa/r2_distillation.py`：旧make_records仅支持AB/ABC，不能直接喂当前R2。新S0/S1/S2使用当前R2真实入口编译计划监督及逐字QA提示，S2保护abstract结束边界/相同最终证据；修复链须能重编译为首轮可执行目标，否则拒绝。保留train-only、官方弱筛+条件审核、Fe两位真人门槛；实际trace/evidence重放、候选hash绑定，方法hash额外绑定操作系统提示，不能混旧协议/模型摘要。37相关测试通过，`runs/r2-distillation-tests-20261123.log`。仅接口完成，未训练任何新学生。

13题小视图GPU试跑已全部结束，原102430/start1116744074退出、preview_pilot_verified，实际27次尝试（16教师/11QA），13计划/QA服务器及本地真实token/解码/执行重放通过，270原下载文件SHA全部保持。原Hi100开发策略重建47%→52%，+5pp CI[1,10]pp；这是13新+87已验证缓存，探索研究无多重比较校正，不是新独立确认。与此前仅可逆救援50%相比新增2题，勿在同13题继续调提示。原独立Hi49%不变，默认未改。全部原始归档SHA `1f9a8703cf7a505d95885702453cd3a4d22e5a84b639fb776435de2f7f4a6ddd`，本地`runs/schema-preview-execution-20261123/final-verified`及local-independent-replay.json。旧13题队列和32B固定证据队列均不得重启。

13题新小视图试跑已启动：`/memory/tableqa/runs/schema-preview-20261123`，原PID102430/start1116744074（依赖仍torch2.5.1+cu124/transformers4.57.5/peft0.13.2/safetensors0.7.0），尚无新答案分数。只选原Hi100开发中原提示和可逆短表示均>3584的13题，按CPU预算定路由，不看答案；其它87题不新生成，最终只作13新+87缓存的开发策略重建，不是全新独立评测。原32B+原Hi3B checkpoint64，共享一次修复，最多39次生成、无warmup；不训练扩采/确认/test，不动默认及第四章。入口`scripts/run_schema_preview_pilot.py`，冻结`runs/schema-preview-ready-20261123`，proposal `899a690f84b34ee1d6c0ed0504d4cf9e79c13b05caff257b9d779a47cb1720ef`；13条合成计划/QA CPU闭环和首轮消息逐字绑定通过。248部署文件逐SHA核验，部署zip SHA `64dbc584b491ed937b6019c1001be201dce5e4007c1f16f6f72dbc1c5d4c3029`；本轮依用户最新总体提分指令推进，已说明有边界范围，未重复要求许可。继续先查原PID及terminal-status，勿重启；结束后还需13计划/QA真实token重放、官方判分、下载逐SHA验收。

固定证据32B诊断已全部真实完成，原92793退出、fixed_evidence_verified，349新QA/无新计划/修复/训练，400记录真实token/消息/解码重放通过。原开发3B→原生32B：Wiki57→53%（差-4pp CI[-11,+3]），Tab77→75%（-2pp CI[-8,+4]），Fe标准语料BLEU26.4432→23.1190（-3.3242 CI[-7.6484,+1.0758]），Hi47→44%（-3pp CI[-10,+3]）。全部不采用，保留3B；不能从规模与适配混杂的负对照断言唯一瓶颈。初版CPU统计前三集通过后Hi官方源路径不同而失败，依冻结Hi训练协议定位`/memory/tableqa/runs/hitab-development-20261118/raw`，v2统计明确参数/官方Git blob验签通过，未重跑模型。701文件完整归档本地逐SHA核验，原zip SHA `c0227874418b4716f02601aa8a9f9aa9262e6554dd6f1cfd27a6bcdbbcb04d9d`；本地`runs/fixed-evidence-teacher-execution-20261123/final-verified`，最终`statistics-v2/report.json`，summary单独保存。独立确认45/66/BLEU26.7498/Hi49不变，目标未达，勿等或重启92793。

新增CPU小视图候选`tableqa/schema_preview.py`，仍四操作，模型只看固定头尾样例或仅表头，执行器保留完整原表；明确标为preview而非无损编码，禁止按展示行数推断全表。20项相关测试通过，重点验证预览1行时全表count仍正确及gold不改变视图。`runs/schema-preview-preflight-20261123`核对原Hi100开发及固定哈希train100（96表），与原开发表ID/指纹无重叠：开发79原输入预算内/8可逆压缩恢复/13小视图预算内；train82/16/2。无新推理/训练或正确率证据，不自动采用；候选未混入运行中的固定证据32B队列。随后若试跑应仅救援原始和无损短表示都超限的13开发题，其他87题不重生成、不按分数选路。

用户最新明确要求“想尽办法把这几个数据集的分数提上去”。已说明并启动有边界的四集原开发固定证据诊断，不再为该合理范围重复询问许可：Wiki/Tab/Fe/Hi各100，实际可QA86/96/91/76，共349单次QA，上游51失败保留；无教师新计划、修复、训练、确认/test，也不替换默认3B。原生32B与各数据集适配3B的差异包含规模与适配，不能作纯参数量因果归因。43项相关测试通过，`runs/fixed-evidence-teacher-tests-20261123.log`；CPU真实tokenizer全部预算内，最大1525/624/867/952。

冻结`runs/fixed-evidence-teacher-ready-20261123`，proposal `9564db599906a55336c66594563c2bc1fd052b94e130b4a5de6f83eed5ff7b5e`，部署243文件全SHA核验，上传包SHA `62e57196db836a978d4cdbf17377029621010587f74ed0761709b0178756be49`。GPU14唯一目录`/memory/tableqa/runs/fixed-evidence-teacher-20261123`，原PID92793/start1116578469，实际32B子进程92797占双A40约31/33GB；最近快照70/400 Wiki，尚无分数。运行前全部32B权重/运行文件SHA及大小核对；原模型/数据/四操作不改。继续先查原PID/终态，不因快照旧重启。完成后还需400记录真实token/解码重放、全量下载SHA及四集官方/标准口径配对报告。统计入口`scripts/report_fixed_evidence_teacher.py`独立，不修改运行源码。目标仍未完成，不把运行状态或开发探索当独立达标。

### HiTab仅超预算时救援的CPU缓存策略分析：47%到50%，非新独立成绩

新增`tableqa/budget_rescue.py`：首轮前只按真实token长度选路，原提示<=3584严格沿原路径；仅原提示>3584且既有短表示<=3584才整链切换，两个都超限保留失败。不读取gold/分数，不加操作或修复。原100开发的8题切短/92保留，通过既有两组真实计划和QA完整重放得47%→50%，+3pp CI[0,7]pp，仅探索性改善，自动采用0；独立Hi49%不变。

结果`runs/hitab-budget-rescue-v2-20261123`，100计划/100QA缓存重放、新调用0，21相关测试20通过1可选跳过。初次当前树重放遇到core错误文字set→sorted list的版本差异，未篡改异常去伪装通过；新增`scripts/replay_hitab_budget_rescue.py`校验并导入旧HiTab冻结依赖，只叠加新路由/审计模块，随后逐字重放通过；未修改历史源码。新路线仍需训练侧/未来未见开发验证，不能用已看独立确认继续调参。

### WikiTQ/TabFact执行范围QA对照已结束：Wiki不采用，Tab仅初步改善

最终本地`runs/execution-receipt-execution-20261123/final-verified.zip`已486payload逐SHA核验，SHA `2468d42e5d8195ca0b0071bfae9a96e86b097d9b424e74efe47ce7bb017a0b6b`。本轮GPU范围已执行完，不复用剩余调用额度；没有运行中的队列，继续不要重启。

本轮已真实全部结束，下文启动/待答/网络快照均过时：原76612/start1116265159退出，terminal qa_replay_verified、run/verify全0，GPU空闲。实际182新QA/0修复/0教师，115685入/1231出token、119.5866秒QA后端时间（不含加载/复用教师，非端到端）；14+4原准备失败保留，无新增执行/格式失败。服务器及本地200记录真实token/消息/解码逐字重放通过。445文件下载逐SHA核验，原服务器归档SHA `27c9ff1be1961d1b45c224fdf1a8fa0bb20e028eec30f6ce6479c4bc8d45ed03`，实际目录`runs/execution-receipt-execution-20261123/final-verified`，最终统计`statistics-v2/report.json`。

原开发Wiki57%→51%，-6pp按表95%CI[-12,-1]pp，1改对/7改错/16答案变化，不采用，按承诺不继续同批叠提示。Tab77%→79%，+2pp CI[-3,+7]pp，4改对/2改错/6变化，仅探索性初步改善，不能称可靠增益，不自动采用/训练/扩大/新确认。两组100题均100表，10k paired table bootstrap seed2078；不是新的独立确认成绩，独立45%/66%/Fe BLEU26.7498/Hi49%不变，目标未达到。已导出summary及paired-answer-diagnostic，语义归因未独立审核，禁止将文字变化计作改对。

本地复核发现旧验收器重新保存报告会把Linux LF变为Windows CRLF，原记录内容相同但SHA改变；仅independent-replay.json受影响。已从原zip恢复下载原字节，全部445SHA再次通过，本地报告另存；独立统计器新增finally恢复原字节保护，成功/失败均测试，未更改运行中或冻结推理源码。真实CPU重放/官方判分再运行得到完全相同结果；最终55项相关测试通过，post-experiment-tests.log。不得把此归档换行问题归因为模型提分/退分，也不重跑已结束GPU。

VPN已恢复，旧网络/待答阻塞均过时。已用fzus实际登录GPU14，双卡空闲后部署236文件全SHA核验，预检200题/max353通过；唯一队列已启动，目录`/memory/tableqa/runs/execution-receipt-20261123`，原PID76612/start_ticks1116265159，实际QA子进程76616/GPU约6930MiB，最近快照WikiTQ10/100。运行依赖torch2.5.1+cu124/transformers4.57.5/peft0.13.2/safetensors0.7.0，原proposal未变。仅启动及进度，不是新分数。后续先查原PID/terminal-status，禁止因快照陈旧重复启动；完成后仍需200真实QA逐字/token重放、下载逐SHA验收及官方/按表配对统计。不扩大范围或修改运行中源码。

用户已明确回复“允许这轮两集固定计划QA对照（推荐）”，覆盖下文待答状态；不再要求重复授权。授权保存`runs/execution-receipt-execution-20261123/authorization.json`，绑定原proposal `2eecdc39d330b8bb729701bbb323b4919bb0efe3652e4dca0ff6f8fbdffe8174`。部署包236payload逐SHA验证，deployment.zip SHA `17cf4e57c15acb774397b7cd6ce781b4e22e0c54f695072e52cb85afe0361931`，仅冻结源码/原输入/新授权，不混入合成输出。新SSH连接超时；CIM查询不可用，原生ipconfig确认aTrustVNIC断开、route print无内网路由；记录network-observation.json，尚未上传/启动，真实调用0。已请求连接运行Codex本机VPN，恢复后沿原包继续，目标未完成，不将连接失败当实验失败。新阻塞审计从本次恢复重新计数，不复用旧等待授权三回合。独立launch.sh准备好但尚未上传，flock/原启动观察防重复，运行后接CPU真实token重放，终态还需下载逐SHA验收和官方配对统计。

同一个新GPU范围选择连续三个目标回合仍未回复，必要CPU工作已完成；本次再次验证proposal/cases、232源码文件及ready-evidence归档SHA全部一致，authorization/results/queue-status均不存在，未启动任何新GPU任务。复核`runs/execution-receipt-ready-20261123/pending-scope-audit.json`。目标按等待用户输入的门槛标blocked（非完成、非用户要求暂停）；用户选定后沿原proposal继续，不重复冻结/重启旧实验，不重复询问同一问题。

统计入口已补齐，GPU范围选择仍未回复，未启动新GPU。独立`scripts/report_execution_receipt.py`不改变冻结候选/原proposal；真实统计会先重新做全部token/消息重放，Wiki使用冻结官方包装器及已核对SHA的evaluator/targetCanon，两集均按原表bootstrap并保留失败分母、单列QA成本，不把复用教师成本当新端到端。`runs/execution-receipt-statistics-preflight-v2-20261123/report.json`已原样复现旧开发Wiki57%/Tab77%，基线自比差值/CI全0；明确baseline_self_check_only，不是新候选/独立确认成绩。初版统计子进程受Windows导入路径/代码页影响在评测前失败，已改固定冻结cwd以模块启动并显式UTF-8，旧失败目录保留。相关53项通过，日志`runs/execution-receipt-statistics-tests-20261123.log`。截至本次授权文件/真实results仍无，继续等待同一个待答范围问题，不重复提问、不运行新数据集或GPU来替代。

独立入口`scripts/run_execution_receipt.py`支持freeze/run/smoke/verify，冻结目录`runs/execution-receipt-ready-20261123`。原Wiki/Tab各100道开发题，86/96可准备、14/4原失败保留；原R2计划和各自原3B适配器不变，仅增加实际执行范围字段，不调用32B、不训练、不涉及FeTaQA/确认/test。首轮182QA，剩余共享修复预算合计最大353次生成（Wiki167/Tab186），无预热额外调用。proposal hash `2eecdc39d330b8bb729701bbb323b4919bb0efe3652e4dca0ff6f8fbdffe8174`，源码完整独立快照及3B九运行文件SHA/原适配器hash绑定，原8a库不覆盖。

48项相关测试通过，日志`runs/execution-receipt-entry-tests-20261123.log`；冻结快照在CPU上200条完整合成重放/182模拟QA通过，报告明确synthetic_only，不是新模型分数。synthetic-results和真实results严格分目录；真实验收拒绝合成标识。run要求匹配新proposal的授权文件，原5题授权不可复用；已有results禁止自动重启。ready-evidence.zip 439payload逐SHA核验，SHA `50e3d0333aa15bad1996bb4c9bb0a7f45b7cf1449a385a3f221a631bebddc644`。授权/真实results均不存在，真实新调用0，无GPU队列；等待用户范围选择，目标未完成。若原开发主指标不改善，对应数据集不采用，不继续同队列叠提示；不自动训练/扩大/运行新确认。

### 原开发300题CPU读取与执行范围审计完成，未新增GPU

后续CPU验收：新增独立`execution_receipt.answer`复用answer_arm真实问答/修复入口，原计划失败零新QA、已用教师修复则不额外重试；新增prepared伪装未完成边界拒绝、QA修复保留收据及共享预算测试。相关43项通过，`runs/execution-receipt-runtime-tests-20261123.log`。`scripts/audit_receipt_training.py`逐条重建实际选中Wiki512/Tab4096条官方train输入及target，全部一致，全部未包含execution_receipt；结果`runs/receipt-training-audit-20261123/verification.json`绑定来源SHA和候选源码SHA。此候选给旧QA权重引入未训练字段，模型是否利用尚未知，不据CPU验收声称改善或自动重训。尚无新GPU授权/调用，后续先完成可重放的固定计划对照入口再明确范围，不恢复同五题提示实验。

`runs/input-execution-audit-20261123/verification.json`及逐题`cases.json`、输入SHA清单已保存。原R2 WikiTQ/TabFact/FeTaQA分别86/96/91条prepared真实重放一致，14/4/9原失败保留；不是新的准确率。WikiTQ和TabFact各100条引用原CSV与冻结规范矩阵一致，不能据此宣称独立官方解析器等价。WikiTQ原样本标题全部为空，不能把86条“标题相同”写成标题完整；TabFact/FeTaQA准备成功样本96/91标题非空且QA原样保留。未读取新确认/test，Fe仅使用旧100题规范数据。

新增独立实验模块`tableqa/execution_receipt.py`，把实际四类操作、步骤前后行数及全原表/筛选子集/派生分组范围传为QA数据字段，系统提示与主证据不变，不替模型判断题意或直接决定标签。Wiki86/Tab96条新增视图全部真实tokenizer预算内，最大1975/1303输入token；默认管线未启用，没有新模型调用或提分证据。7项新增测试及相关回归共31项通过，日志`runs/execution-receipt-tests-20261123.log`。反例测试证明：若教师已删除必要比较对象，两个真值不同的问题仍可能具有完全相同QA输入，执行范围记录也不能补回丢失证据。不能把这一视图当已解决错误计划，不能据单例自动扩大GPU。

### 5题回答完整性QA配对已结束：不采用，停止同5题叠提示

最终本地完整归档final-verified.zip及final-archive-verification.json已保存并逐payload核验；公开factual-review/reviewer-package.zip SHAa426a3c12990ad50685e8c62e3746f3adae1b0f92e4542b496ee742a5f57645c，10原记录hash映射与5公开case hash全核对，签认字段全空。完整归档含私有映射，不当公开人审包分享。

用户已明确允许本轮5题最多9QA，覆盖下文待回复/blocked；已完整执行并结束，不复用剩余上限。GPU14 /memory/tableqa/runs/scope-qa-20261123，原4180560/start1114506529退出、run/verify全0、fixed_context_qa_replay_verified，GPU空闲。仅5新QA/0修复/0教师，5600入/171出token、16.7919后端秒(不含加载/非端到端)；13旧QA逐字复用、2失败保留，非新教师端到端准确率。80冻结输入/85上传文件全SHA核验，上传zip SHAcfe0aae1e424ab830f47cae44fd20da451a9ab33ea4e2658351cfe548857640d。proposale533ae2a.../manifest0176eca1...未改。

服务器及本地20记录/5真实QA全token/解码/消息/状态重放通过；5配对输入body及操作/执行状态逐字相同，仅QA约束不同，实际3B/适配器身份与基线相同、models.py字节同，依赖torch2.5.1+cu124/transformers4.57.5/peft0.13.2/safetensors0.7.0复核一致。114文件下载逐SHA核验，final-artifacts.zip SHAae15aedadc77fb22eddd575df1212aeeb522c5737ae7d77e6a047e445735d20c。本地runs/scope-qa-execution-20261123完整数据/summary/配对诊断/单AI笔记，模型输出4文字变化不等于4纠错。

单AI公开证据：18924仍只答Oakland227–162，生涯部分未答；19094缩写保持5季20–114，无额外改善；13686空证据仍编造Oklahoma1968–1972/19–13；13391编造158–165，实际两组53/87+36/76应为89/163，年份也变化；15694补回六季但仍漏胜率。没有足够整体改善证据，不采用QA_CONTRACT，不自动扩采训练。按用户确认和analysis-plan，停止在同5题继续叠加提示，后续转更广泛证据/范围/QA依据诊断。原独立45%/49%/66%/Fe BLEU26.7498不变，目标未达；未跑dev/确认/test。人审全空/训练批准0，5题方法名隐藏审核包在factual-review，private映射包外，不把单AI观察当人审。

## 2026-11-20 当前状态（优先于下文历史）

### 回答完整性约束的严格配对QA包已冻结，未启动新GPU

新的5题/最多9新QA范围选择连续三个目标回合未回复。最新复核80冻结输入与manifest完整、CPU重放通过、authorization/真实results均不存在；必要CPU准备已完成，无已授权新GPU工作，目标标blocked等待该选择（非完成/暂停）。收到回复后按proposale533ae2a.../manifest0176eca1...继续，不重复提问、不重启旧2945130或复用剩余上限。

scripts/run_fixed_context_qa.py显式支持r2_scope_contract，绑定最近fixed-context-qa实际20条结果作QA基线，仍从原教师24尝试选首条可执行计划；不按答案对错选路。当前5个新QA均有最近成功回答可配对，19094不再混成无基线恢复例。13字节相同QA复用/2计划失败保留，教师0/最多9新QA，无训练扩采/dev确认test；本轮仅测QA_CONTRACT，新的规划范围例不测试，不能称新端到端准确率。85项相关测试及20记录(5合成/13复用/2失败)完整token/解码/状态重放通过，5QA首轮max1445、修复1453，均预算内。

独立runs/scope-qa-ready-20261120冻结80输入，proposale533ae2a803e4133233ae7fc02c57e83531a0409af28e9ea45feeac297e5e8ce，manifest0176eca14867b7cdb32721a51a91a7e923f76ea86e2d53bce0f9abb899ed5e51；readiness/analysis-plan均已保存，真实调用0，无authorization/真实results/新队列。analysis-plan明确以题意覆盖、跨组总计、胜率与空证据事实为诊断，不以格式/文字变化当成功，不自动采用扩大；如无改善不继续在同5题叠提示。之前5题QA授权已执行完，后续GPU需要新范围选择；原默认与独立成绩不变，总目标未达。

### 分组范围与回答覆盖约束候选已完成CPU输入检查，未新增GPU

检查确认四类现有算子已能用groupby.by=[]得到跨组总计；未添加ratio/derive或把第五种操作藏入旧类型。新增scope_contract独立提示候选：继承完整R2/显式ID/mixed-v2，合成例区分合并总计与逐组；仅分量QA加“每个分问均覆盖/百分比分母不明确不猜”合成例。首轮JSON仅紧凑编码，4096train全部payload规范hash与原policy版完全相同，不删表或字符串内空白；不自动修改计划。83项相关测试通过，原fixedQA默认方法身份保持不变，非分量QA仍原样。

4096官方训练源首轮预算：原R2 max4088/8超3584，policy max4409/18超限，新contract max4377/11超限。相比上一实验协议少7超限、仍比主R2多3，不能宣称整体提分或无预算代价，超限不换题不截断。固定20题及240计划修复/36QA修复均预算内，18可准备QA中仅5提示变化/13原样，QA首轮max1445。原13391离线只改学校分组by[c1]为by[]即可算89/163并保留9根行年份；这是研究者CPU见证，不是模型新预测。方法3a0be6a45b1a79ddd01970d022563c6bc3451449ff59a2cd6eb4e10e87f68a37。证据runs/scope-contract-cpu-20261120、日志runs/scope-contract-tests-20261120.log，本轮真实调用/训练/人审0，无新GPU授权或队列；旧2945130已结束不重启，独立成绩和默认方案不变，目标未达。

### 固定计划5题QA已完整结束：局部事实改善，未采用视图/未证明整体提分

原2945130已退出，run/verify全0、fixed_context_qa_replay_verified、GPU空闲。仅5新QA/0修复/0教师调用，4785入/200出token、19.5767后端秒(不含加载/非端到端)；13逐字旧QA复用、2原计划失败保留。服务器及本地跨机20记录/5真实QA全token/解码/消息/状态重放通过，110文件下载逐SHA核验，final-artifacts.zip SHAec97819b2f34bd15d1e891f867521c64ad3b5d11188c8ee853f8f809b994c0ee。scope为4固定QA视图配对+1未配对误拒恢复，不是新教师端到端准确率；本轮授权已结束，不复用剩余4次上限。

单AI公开证据：18924答227–162并去掉无据1984–1992，但仍漏完整生涯总计；19094新答5季20胜114负与当前选中行一致，之前无QA不是纯视图配对；13391年份改为1988–1993/1993–1997匹配来源，但总体仍错用Detroit53–87而非两校89–163；15694保留147–32并加入2008–2014但仍漏胜率/未直接答季数；13686空证据仍编Kentucky1968–1972/20–20，无改善证据。source_rows视图不默认采用，不扩大，误拒修复仅此例数值结果有支持，原独立成绩不变，目标未达。

完整本地runs/fixed-context-qa-execution-20261120含final-verified、summary.json、local-independent-replay(本地新增调用0)、单AI笔记及5题方法名隐藏审核包。公开factual-review/reviewer-package.zip SHA56a1c16fcab4f49cd98742b2901bcacf8737798b1ed0215ac0138b6b71d08521，10原record hash映射逐项核验、private映射包外，actual source_context保留在人审清单，人审全空/训练批准0。勿把5个格式完成或18固定计划可准备当正确率；后续优先CPU检查整体/分组聚合范围与回答完整性。

### 固定计划5题QA已获授权并启动

用户已明确允许5题固定计划QA验证，覆盖下文未授权条件。仅原3B+原cp512，5题最多9新QA；13旧QA逐字复用、2失败保留，教师调用0/无训练扩采/dev确认test。77冻结输入与81上传文件逐SHA通过，原2724712已退出run/verify全0、GPU空闲、新目录不存在已查实。GPU14 /memory/tableqa/runs/fixed-context-qa-20261120，唯一队列2945130/start1089549477已实查存活，9条记录/2新QA快照，GPU0 6876MiB，仅加载原3B。上传zip SHAc0fb3a56ee05026f1d6bbc1a49476705cd68540093af5af2dc12ebf135f30d35，proposal5c0e8f5e.../manifestc351ae5f...不变。本地runs/fixed-context-qa-execution-20261120；继续先查本队列及终态，自动接全量QA重放，不重启或追加教师，不以固定历史计划诊断冒充新端到端准确率；整体目标未达。

### 修复后的固定计划QA包已冻结，尚未启动GPU

新增fixed_context_qa及scripts/run_fixed_context_qa.py：仅QA算新调用，计划由归档输入重放，不冒充新教师推理；沿用原已消耗修复预算。按原回复可执行性和QA提示逐字一致路由，不看答案对错。原20train中5题需新QA(18924/19094/13686/13391/15694)，13逐字相同QA复用、2计划失败保留；其中4新QA有旧回答可配对，19094是新协议恢复的一题无旧QA，不能混成纯视图因果。13686教师已用一次修复，最多1QA，其余各2，全批最多9新QA，教师调用0/无训练扩采/dev确认test。

独立runs/fixed-context-qa-ready-20261120冻结77文件，proposal5c0e8f5e263e3363e94b97c7947f537d2360fc92b5f9085161128d5e10a18fa8，manifestc351ae5f19f3d97e7181b49f57a82c929d96503b02f64bac8d6a76c40898b1d6。77项相关测试通过，20记录含5合成QA/13复用/2保留失败已全量token/解码/消息/状态重放，真实调用0。原3B及cp512绑定，后续仅核验加载QA角色，不加载32B。没有authorization/真实results/新队列，下一步新GPU范围须明确；此前20题混合分量41调用已执行完，勿复用剩余上限。明细见readiness.json，整体准确率目标未达。

### 用户要求目标未达继续；已完成过严拦截及来源上下文的CPU修复

当前独立确认仍WikiTQ45%、HiTab49%、TabFact66%、FeTaQA BLEU26.7498，未达图参考均值57.68/60.8767/71.575；FeTaQA口径未对齐不可直接作差。用户最新要求未达继续，当前继续代码与CPU验证，尚未新增GPU。

新增component_policy的独立mixed-v2：仅对始终存在分量的冗余missing_value:0告警，不误拒；脏值/未知字段/非法类型/真正缺失未声明仍拒绝，旧mixed-v1不改。原24次教师尝试CPU重放，17原成功状态全一致，仅19094首候选由拒绝恢复5季20/114；这是旧回复离线见证，不是新QA或18题准确率。证据runs/component-policy-cpu-20261120/verification.json。

新增component_context与r2_policy_messages；结果单视图r2_policy及同来源视图r2_policy_context分开身份、相同规划提示，仅显式选项使用mixed-v2。QA原始行只从最终结果的根lineage选取，补回年份/描述字段，不用累计扫描证据，不恢复后续排除分组，不用参考/高亮；空结果不回退全表。原始行不得重复加到计算总计。69项相关测试通过，含误拒、脏值、回滚、旧版本隔离、后筛分组排除、隐私隔离及超限不裁剪。20题录制计划CPU清单18可准备、17原结果QA逐字不变，规划max2969/修复2774、同来源QAmax1282，无超限；来源范围正确和新答案改善均未验证。证据runs/component-policy-context-cpu-20261120/verification.json，日志runs/component-policy-context-tests-20261120.log。本轮真实调用/新QA/训练/人审0，服务器旧2724712已结束，勿重启；目标未完成，下一步验证新视图的QA效果，不把CPU恢复当提分。

### 混合分量20题GPU验证已结束，不采用/扩大

最终完整本地final-verified.zip含127项payload逐SHA核验，SHA39f00ee653545e398676771d9bd7f435453ce5f2096d66594531f80e6eb5070e；服务器原队列无待完成阶段。

原2724712已退出、run/verify全0、r2_mixed_pilot_replay_verified_semantics_pending、GPU空闲。20题17QA完成3失败，相比R2基线20/0退化；共同17题8文字变化不是纠错。41真实生成(24规划/17QA)、4修复、61083入/3392出token、444.0414后端秒，非隔离时间比较；零输入超限/输出上限命中。4题执行分量，其中13686为空，仅3非空，均固定两段，真实补零0，无混合长度成功采用证据。不采用/扩大，原R2默认及主三集/HiTab独立分数不变。

单AI公开证据：18924正确227/162但加无据年份并漏生涯总计；15694正确6季147/32但漏胜率；13391正确Detroit53/87及Northwestern36/76却QA只读首组并编年份，聚合丢年份；13686空证据仍答82/62。14309修复后文本sum失败，17903非法Count_rows后修复丢分量声明。19094首轮因始终存在index1冗余missing_value:0被严格拒绝；离线仅删此键CPU恢复5季20/114，是过严拦截见证，不是新模型答案，原记录不改。需CPU改进冗余声明规则/精确反馈及聚合后信息保留，不能全归模型。

服务器及本地跨机20/41真实tokenizer重放通过，108文件下载逐SHA核验，final-artifacts.zip SHA f9f83b3eab96475feff21715a54eb45576ff28767819a8d573f77eca8c23dac0。本地runs/r2-mixed-train-execution-20261120完整归档、诊断/CPU见证、人审包；公开reviewer-package.zip SHA3e98cba741296912882fe95ee9baa0cbb8b15acff9594f256d513c9275f26226，40原hash映射核验、私有映射包外，人审全空/训练批准0。详情docs/r2-mixed-train-execution-20261120.md。本轮授权已执行完，勿重启/追加GPU或复用剩余上限，整体目标未完成。

用户已明确允许20题混合分量GPU验证，覆盖下文待回复/blocked。原20train/原32B+3B/模型自行选参/共享一次修复/最多60新生成，无基线重跑/预热/训练/扩采/dev确认test。GPU空闲、前2708092退出run/verify全0、新目录不存在已实际核验；74冻结输入与78上传文件全部SHA通过。GPU14 /memory/tableqa/runs/r2-mixed-train-20261120，唯一队列2724712/start1085122844已实查存活/verifying_r2_mixed_model_identity，暂无新分数。上传zip SHA3381a53023f90176a55d7faed4de857b549d29d12c5290286cea4e0bab271ea2，proposal03779c8e...、manifest25ce734f...不变。自动生成→CPU重放，本地runs/r2-mixed-train-execution-20261120；详情docs/r2-mixed-train-execution-20261120.md。继续先查本PID/进程启动时钟/状态，不重复启动旧队列，不把训练题执行成功当答对；整体目标未完成。

混合分量GPU范围选择连续三个目标回合仍待回复。最新复核74冻结输入及manifest全部匹配，20题CPU重放及分析预览通过，authorization与真实results均不存在；必要准备与验收已完成，继续真实验证需要该范围选择，目标标blocked（非完成/暂停）。收到回复后按proposal03779c8e...及manifest25ce734f...恢复，仅同20train/最多60新生成，不重复提问或重启旧任务。

混合分量结果验收工具已准备：scripts/analyze_r2_mixed_pilot.py核验双方冻结字节/真实授权/基线报告SHA/20原记录hash、来源和反馈版本，拒绝重放后篡改及漏失败，未知成本为null；报告实际执行分量计划及声明补零事件，不计算答案准确率。真实运行可导出方法名隐藏A/B清单、原hash私有映射，人审/补零语义/计算引用待填；合成模式不产生人审包。16项相关测试通过，真实R2+20合成候选仅作CPU预览，runs/r2-mixed-analysis-cpu-v2-20261120，详情docs/r2-mixed-analysis-20261120.md。此前新20题60生成范围问题仍待回复，不重复提问、无新GPU/真实候选结果；原74输入冻结不改，整体目标未达。

完整R2＋mixed-v1的独立20题准备完成，未启动新GPU。新freeze目录runs/r2-mixed-train-ready-20261120，74输入、proposal03779c8e1d79eaf19cebf805f0d07807cba8e50b3f443988ad97271171720db0、manifest25ce734fc954713344621dc72cb36f89742f18b5673093786158bd80b02a5498。原20train/原32B+3B/seed42/3584+512/共享一次修复/最多60生成，无预热训练扩采或dev确认test；复用已验收R2对照，不重跑基线，原基线源码与20结果hash逐项再核验。通用runner仅freeze时显式选择r2_mixed，run从绑定proposal取版本，旧冻结runner不改。55项相关测试通过，20题40合成调用全消息/解码/token/trace/预算重放通过，含10计算探针+10原表，最大规划输出334/512、QA输入1651/3584，初始/修复规划max2938/2743。真实调用0、人审0、训练0，无authorization/真实results/队列。待新范围选择，不复用已结束R2的40调用授权，不把合成参数当模型选择能力或准确率。详情docs/r2-mixed-train-ready-20261120.md，整体目标未达成。

## 2026-11-19 当前状态（优先于下文历史）

### 混合战绩的显式协议及CPU闭环通过，尚无模型选择证据

新增mixed_component与r2_mixed_messages，独立mixed-v1/schema及r2_mixed选项。allowed_parts显式列2/3长度；仅完整元组缺第三项且显式missing_value:0才补零，脏值/空字段不补。声明零审计无跨度/copy_verified=false，与原值0分开，QA可见采用缺失声明的行。旧parts/R2控制/默认入口不升级、四公开操作不变；共用事务执行骨架仍回滚。54项相关测试通过，原20实际非分量QA消息/执行trace全一致。规划max2938、12码step7修复max2743，零超限。10合成参数探针通过(原7+新3)，16660/15951/17903当前行域分别144/85/1、134/95/15、115/24/7，最大探针QA911token；参数由CPU构造，非教师生成，不是10答对，行域/标签/补零假设仍未审核，19019仍为不该求和的反例。方法dabbc61f25f73537ec58f216d4c6897819b4814ca01fae3efd7ce54ee4c5fcfe，证据runs/mixed-component-cpu-20261119、详情docs/mixed-component-cpu-20261119.md。本轮真实调用/训练/人审0，没有新GPU授权或队列，旧40调用任务已结束，不重启。整体准确率目标未完成。

### 完整R2下显式分量候选仅完成CPU验证

新增tableqa/r2_component_messages.py及component_runtime显式r2_component选项，继承完整R2状态/规则/单任务QA，仅追加既有严格component参数；旧R2仍拒绝component、无参数QA逐字不变，四公开类型/默认入口/冻结服务器不改。44项相关测试通过。20原实际QA逐字匹配，新规划max2877、12码step7修复max2682，零超限。7个表面形状探针程序计算及合成闭环通过，10不满足多行Overall前提、3混合元组(16660/15951/17903)未探针、不补零跳脏值。19019求和虽可算但题意应逐季回答，明确是自动求和反例，不能把7探针当7答对或自动注入QA。方法hash5d1e7df3ee6ac527c1f296c5a55a974b93a446132b15f96db4adee76a5386ba2；证据runs/r2-component-cpu-20261119，详情docs/r2-component-cpu-20261119.md。真实调用/训练/人审均0，未新增GPU队列或授权，整体提分目标未完成。

### 恢复版R2的20题真实试跑已完成，不能当准确率达标

最终本地完整归档final-verified.zip含119项payload逐SHA验证，SHA25e52e6def2bd66888397d44b63d08b312b9509428dba6a87dd86abd4970d97d；20题逐题证据与所有阶段记录已保存，无待运行旧队列。

v2原2708092已退出、run/verify全0、restored_r2_pilot_replay_verified_semantics_pending、GPU空闲。20题20QA完成0失败，40真实生成/0修复、49154入/2163出token、275.4350后端秒。前普通组13完成7失败，新增完成7、共同13题11文字变化；空证据仍3，非准确率或隔离速度结论，不作单因素因果。服务器及本地跨机20/40真实tokenizer逐字重放通过；109文件下载逐SHA核验，final-artifacts.zip SHAee5a230fbc16781ceacb739e8d8ecd65adbe9421a4c421c7a3cc6cd5dc05ade4。完整本地runs/r2-restored-train-execution-20261119/final-verified，详情docs/r2-restored-train-execution-20261119.md。

单AI公开证据诊断：14327原0–4与参数0-4字面不等；13686同列连续eq两队导致空；11837筛选Home Record174-54不匹配2015–16行12-4。15694可见六行147–32却回答101–25；15951可见134–95及15平却104–34–1；17903可见115–24及7平却108–22–1；19019证据已有NIT Third Round但漏答；17758只选章节标题count1后答134–156。非人审/盲审/整体正确率，行域仍待核实，训练批准0。本轮授权已执行完，不重启、不扩采训练或自动新GPU；原主三集/HiTab独立成绩不变，提分总目标未完成。

### 恢复版R2的20题GPU验证已获授权并启动

启动命名问题已修复：2706931在transformers导入前exit1（queue.py遮蔽标准库），无results/runtime-preflight/GPU进程，真实调用0，旧目录保留。启动文件改launch_restored_pilot.py，冻结70输入manifest逐字不变；新目录/memory/tableqa/runs/r2-restored-train-v2-20261119，原队列2708092/start1084808954已实查存活/核验身份。v2上传74文件全核验，zip SHA07b0a7e3b5ba923f278edd914ee1ddc0b670202663a97599c7037bcabf54e359。继续查2708092/v2，不等或重启2706931；同一20题60生成授权未扩张。

用户明确回复允许本轮20train/原32B+3B/共享一次修复/最多60生成，不训练扩采或运行dev确认test，覆盖下文待选择与blocked。GPU14双卡空闲、旧2681964已退出且exit全0、新目录不存在已查实；新74文件上传逐项核验通过。服务器/memory/tableqa/runs/r2-restored-train-20261119，唯一队列2706931/start1084796201，已实查存活/verifying_restored_r2_model_identity，尚无新分数。上传zip SHA274d0b7e84f0f8d4f467ba26ef3c0f74c5c48eeaf2733512e11c219a6f63c895；proposal675e1f...、manifestafce6f...不变。新授权及队列本地runs/r2-restored-train-execution-20261119，详情docs/r2-restored-train-execution-20261119.md。自动接真实tokenizer重放，继续先查原进程/终态，不重复启动，不把训练题可执行率当准确率或自动批准训练。目标未达成。

### 恢复版R2独立20题包完成CPU验收，未启动新GPU

新增GPU范围选择连续三个目标回合仍未回复；最新复核70冻结输入及manifest完整、20题CPU重放完成，authorization与真实results均不存在。必要CPU准备已完成，无已授权新GPU工作可继续，目标标blocked等待该选择（非完成/暂停）。收到回复后按绑定proposal恢复，不重复提问、扩采或重启旧队列。

补充失败边界验收24项通过（runs/r2-restored-failure-gates-20261119.log）：初始超限不调用、QA超限保留计划不回退、后端异常保留调用且未知token为null。仅新增测试/说明，冻结70输入身份不变，未新增GPU。cpu-ready-evidence.zip SHA da553da1b8079d2d2edab60dd3d17b37aac1ee09d7455d9f2ba1669af3aa08b0，包内70输入哈希核验通过。新增60次上限GPU选择已发出，尚待回复，不重复询问或复用旧授权。

新增scripts/run_r2_restored_train_pilot.py，独立冻结70输入；proposal675e1f7006c38cb9efe77db0dd5e30a2af32a2831d3d8c21b3d6bb98bfbe6c5b、manifestafce6f3b3aac12ea6e85cbd51311b64b99fc52263516b7d3e103b43cde35f11e。原20train/原32B+3B/反馈v2/共享一次修复/最多60生成，不训练扩采或运行dev确认test。20题40合成调用逐字重放通过，真实调用0；21项入口/消息/反馈/运行时测试通过。目录runs/r2-restored-train-ready-20261119，详情docs/r2-restored-train-ready-20261119.md。没有authorization、真实results或新队列；此前双组授权83调用已执行结束，不复用剩余预算。需新范围选择后才可GPU试跑；恢复接口不等于准确率改善，总目标未达成。

### 恢复R2接口的真实token预算与CPU闭环通过

4096官方train完整表QA消息与既有QA训练记录逐字全匹配（仅完整表条件，不代表选行分布/链学生）；source_sample_hash逐题核对。固定32B/3B tokenizer：教师首轮max4088/8预检超限、12码step7修复max3947/5超限且均属首轮超限集合；QA首轮max3512/零超限、三码修复max3317/零超限。原20题全部预算内，教师2648/2453、完整表QA2192/1923。20条/40合成调用全消息/trace/预算/解码重放通过；27项相关测试通过，含跨阶段一次修复及显式状态不丢失。证据runs/r2-runtime-budget-20261119、详情docs/r2-runtime-budget-20261119.md。无真实LLM/GPU/训练/新成绩，8预检超限不裁剪/换题，旧库/已结束结果不改。后续需独立冻结再验证完整R2，不能把CPU恢复称为提分或自动扩采。

### 新候选未完整继承R2的偏差已定位并恢复接口

实际20题component控制均缺显式cN/rN映射、未保留完整R2教师规则，QA退回三任务通用提示；这是新增原型接口偏差，非旧主线被改或已证实低分因果。新增r2_legacy_prompts资产（由100历史R2规划/91QA唯一系统原文提取，无参考或真实题示例）及r2_messages；显式ID/无损数组、单任务QA恢复，FeTaQA/freeform限定，不开放component。运行器显式r2_compatible选项，旧原型留作冻结复现，主线/8a不改。当前代码100规划/91QA逐字一致，9失败保留，102输入SHA记录；24项相关测试通过，无新LLM/GPU/训练/分数。证据runs/r2-interface-restoration-20261119，详情docs/r2-interface-restoration-20261119.md。后续先真tokenizer预算/闭环，不把消息兼容当执行库相同或提分，整体目标未完成。

### 最新终态：双组20题已结束，无整体提分证据，不采用/扩大

原2681964已退出，run/verify/analysis均0，paired_pilot_replay_verified_semantics_pending，GPU无计算进程。40记录/83真实生成：普通13QA完成7失败、候选11完成9失败；QA空证据3→0。双完成9/双失败5/仅控制4/仅候选2，5个双完成答案文字变更不当纠错。控制29教师+13QA、9修复、48044入/3904出、507.5664后端秒；候选30+11、10修复、42193/3605、467.2008秒，非隔离速度比较。无输入超限/输出上限命中/QA格式失败，两组无成功分量计划。

14327有补回Auburn地点的单例支持；13391/17903新增完成却数值错误；15951只答单季范围未解；11837题面174–54与源表177–54冲突。均为单AI公开证据观察，非人审/准确率。human标签空、训练批准0，候选不默认采用、不扩采/训练/新增GPU；主三集/HiTab成绩不变、总体目标未达。服务器与本地跨机40/83重放，90237入ID/7509出ID和来源/消息/trace/账目全一致；本地还重建配对报告及A/B清单。133文件服务器zip SHA d515a56adb72fa86391a9e38e5fb2afed2797d3e97fd69437cf29649ff811537；77文件冻结zip SHA54d9cbd0187b357b1e8de5054daa3301484db53133160d18e0385b41789d2ba1。公开reviewer包20题SHAcf823cd3afcdb69f26b8bb12f5b6af2115ebff4a08f1e65d25b310f8bd6b9b82，私有映射在包外。完整本地runs/row-structure-pair-execution-20261119/final-verified，详情docs/row-structure-pair-execution-20261119.md。下文运行及待选择均为历史，不等/不重启旧队列。

### 双组GPU范围已获选择，唯一队列已启动

用户已回复“允许20题双组GPU对照（推荐）”，覆盖下文待选择条件。仅同20train/20表两组、原32B＋原3B cp512/反馈v2/当前core，最多120生成、无预热/训练/扩采/dev确认test。双A40空闲/新目录不存在已核验；72文件上传包SHA25892ca9ec3ad11fd496fb63c9c94a551677e49cf2a436fb02fe84228a6ca7e6、68输入manifestc9a77...服务器核验通过。GPU14目录/memory/tableqa/runs/row-structure-pair-20261119，原队列2681964/start1084318977，最近实查存活/verifying_pair_model_identity，两组0记录/0调用；不是生成完成或新成绩。继续查本PID/queue-status/exit-status/results，不重启旧2611502。自动接CPU逐组重放及分析，40记录失败保留、真人标签仍空。详情docs/row-structure-pair-execution-20261119.md，本地runs/row-structure-pair-execution-20261119含新授权。旧等待选择条件已解决，整体提分仍未完成。

### 配对准备终检完成：等待已发出的GPU范围选择

53项相关测试通过，含实际篡改重放后答案即拒绝出报告、失败null保留且人审不自动通过；v3冻结68输入再次逐项核验一致。范围694983.../manifestc9a77...未改，无authorization/真实results/新队列。新增GPU选择已连续三个目标回合待回复，所有必要CPU准备完成，目标按门槛blocked等用户选择；不是暂停或完成，不重复提问、擅自启动或重启旧任务。收到同20题双组/最多120生成的新范围选择后再继续；旧单组授权已执行完，不可复用。详情docs/row-pair-readiness-audit-20261119.md，证据runs/row-pair-readiness-audit-20261119。总体准确率目标未达到，旧成绩不变，无新LLM/训练/确认test。

### 配对离线诊断工具准备完毕，仍待原GPU范围选择

analyze_row_structure_pair只读重放绑定数据，区分prepared/QA调用/空证据/失败与文字变化，不计算答案准确率；未知成本不记0。独立重放报告增加proposal及逐条record_hashes，后改数据拒绝分析。方法隐藏清单原ID/方法/摘要在包外，失败null保留、人审默认空，合成模式不制正式假答案审阅包。51项相关测试通过，40条/80合成调用回放与分析预览通过。最新冻结runs/row-structure-pair-ready-v3-20261119，68输入manifestc9a77e9c7d51972910f98ef9ccf3d9e8034aa75ecd32b373655b0c30da6b56a8；proposal694983...及20题双组/120上限范围未改。详情docs/row-structure-pair-analysis-20261119.md。上次已询问新增GPU范围，尚未答复，勿重复询问或擅自启动；当前无授权文件/真实results/队列，无新LLM/训练/成绩。

### 同20题行结构配对方案已冻结，未启动GPU

新入口run_row_structure_pair_pilot对同20train每题component控制/row_structure候选，两组共用当前core/反馈v2/原32B＋原3B cp512/QA/预算，仅改变规划输入；交替组别顺序。最多120生成、无预热/训练/扩采/dev确认test，不能把旧反馈v1的11/20直接当本次控制。最新runs/row-structure-pair-ready-v2-20261119，proposal694983581c3c968fbdcad2d047043e3f9e89a6087c24cf788d5ebf18eb8e4c5b，68输入manifest33dd42b7cdca952adc25e35204bdf7cf7de645e881e4559f90528405fce639bc。47项测试通过，40记录/80合成后端调用双组重放，40消息/480修复载荷预检；控制2005/2020token、候选1629/1644。真实启动前还需服务器源/19权重/LoRA/实际tokenizer预检；结果逐组方法校验，不准混组。当前无authorization/results/GPU队列，待用户新范围选择，旧单组20题授权不覆盖120调用。详情docs/row-structure-pair-proposal-20261119.md；没有新模型成绩，总体目标未完成。

### 行结构候选独立运行接口及修复预算验收

component_runtime新增显式plan_variant=row_structure，默认component不启用新候选；method_spec及plan_source_audit区分方法/原表/压缩位置。规划编码，执行与QA绑定原矩阵，修复保留同一载荷。41项相关测试通过。4096train×12码/step7，32B tokenizer首轮最大3444、修复3459、零超限；新证据runs/row-structure-runtime-cpu-20261119，详情docs/row-structure-runtime-cpu-20261119.md。无新真实LLM/GPU/训练/dev确认test或新分数。未来若GPU比较须控制/候选同时用错误码v2与新定位校验，不能把相对旧20题v1的差异都归给行结构；仍需独立冻结范围及新增授权，不自动运行。旧v4/8a/旧结果不改，总体目标未完成。

### 行结构无损候选完成训练侧CPU预检

row_structure.py独立提供字面repeat_text/total_label/colon_label坐标线索和完全同字符串行的repeat无损编码，不自动删行或证明语义。4096train/3977表全部有序内容还原一致；1111输入添线索/编码，2985无模式消息完全不变。唯一表命中669重复文本/544总计标签/126冒号（重叠，非精度）。32B tokenizer最长3555→3444、零超限，但总输入增加63637，不能称整体效率提升。9项相关测试通过。证据runs/row-structure-cpu-20261119、详情docs/row-structure-cpu-20261119.md。模型能否读懂编码/选对范围及提分未验证，默认推理未接入；无新GPU/训练/dev确认test，旧20题/库/分数不改。

### 工作树错误定位/反馈v2修复（无新增GPU）

20题投影失败18924/13733均为真实非法删列，未放宽拦截。core静态投影/不可用列/提前终止现统一operation_index，投影错误列稳定排序；core SHA339e78dc0e52bf7128e1d4dcea32d4353da69ce2e29c6fce9ec3cf1bccbadbfd。component-coded-feedback-v2新增NUMERIC_VALUE/COMPONENT_DELIMITER，避免真实数值/分隔符错误均落PARAMETER，保留一次修复和短码。78项测试通过；实际29教师候选接受11/拒18结论全同，816历史prepared完整trace/证据全同；4096train×12码/step7修复预算最大3570、零超限。新证据runs/component-feedback-v2-cpu-20261119、详情docs/component-feedback-v2-cpu-20261119.md；旧20题v4冻结源/服务器8a/旧分数未改，不重启实验，无新QA/LLM/GPU/训练。仅反馈清晰度和定位修复，尚无修复率或提分证据；总体目标未完成。

### 最新终态：20题GPU试跑已结束，无提分证据，不扩大

原2611502/子2611504已退出、run/verify均0、pilot_replay_verified_semantics_pending，GPU无计算进程。20train全覆盖：11完成QA/9计划失败，非55%答案准确率。40真实生成=29教师+11QA、9修复，47470输入/3855输出、502.9348秒后端调用时间（非隔离速度比较）。失败6数值/2投影依赖/1不支持分量参数，修复未恢复；分量仅2题3尝试，无成功分量计划。3个QA证据空仍生成；16660/15951/18835有公开数值矛盾，另5例可见值支持不等于人审。human标签空、训练批准0，不推广、不扩采/训练/新增GPU。

服务器及本地跨机对20记录40真实调用token IDs/原始解码/消息/trace/失败/账目全重放通过。100文件服务器final-artifacts.zip SHA22872365f3b1e2579c8ef0d0ea715cbae8c06e3564989e46b1019ad50b0cf6aa，99载荷逐项核验；71文件冻结包SHA222333c81414e59eb643bb3dd80c25526b4cec45e3a683829010ef364e1ad1d2亦核验。本地runs/component-train-pilot-execution-20261119/final-verified、local-independent-replay.json、diagnostic。单AI观察非人审/盲审，非训练监督；详情docs/component-train-pilot-execution-20261119.md。不要等待或重启本轮，三集/HiTab旧分数不变，整体目标未完成。下文运行快照均被本终态覆盖。

### 已批准并启动唯一20题train GPU试跑

用户已回复“允许这20题GPU可行性试跑（推荐）”，覆盖下文待选择；仅20train/20表、32B＋原3B cp512、最多60生成、无预热/训练/扩采/dev确认test。VPN恢复后实查双A40空闲/目标不存在，68文件上传包SHA d9d0d8853761f7df48e09979b7501097ea38f2463ee17b189c188b0888784eaa及65冻结输入服务器校验通过。GPU14目录/memory/tableqa/runs/component-train-pilot-20261119，原队列2611502/start1082919767、子2611504，最近实查存活/verifying_model_identity，GPU仍14MiB；是核对19权重分片阶段，不是生成完成或新分数。torch2.5.1+cu124/transformers4.57.5/peft0.13.2/safetensors0.7.0。继续先核原PID/queue-status/exit-status/results，不重启；需20题全覆盖、实际token/消息/trace/调用独立重放及语义诊断。详情docs/component-train-pilot-execution-20261119.md，本地runs/component-train-pilot-execution-20261119含授权；原旧GPU队列仍不得重启，总体目标未完成。

### 20题真实模型试跑的独立冻结入口准备完毕，待范围选择

scripts/run_component_train_pilot.py已提供freeze/run/verify/smoke；最新只用runs/component-train-pilot-ready-v4-20261119，65输入manifest cc9492154325c9bfed61f0f594f694bfc8d8f770b641ee73bba65e179f8fc075。范围proposal仍5028b4c...。33项相关测试通过，独立进程对20冻结train题用合成后端40次回放，消息/token IDs/解码/trace/账目全重放；非真实LLM或答案评分。run要求授权绑定范围及manifest，源字节先验再import；核对19权重分片及运行文件/LoRA、GPU空闲，真实token钩子不改生成，失败不跳过、results存在不重启。当前无authorization/results/GPU队列，之前ready/v2/v3均未真实运行，旧包保留。详情docs/component-train-pilot-ready-20261119.md。待用户选择仅20train/20表、32B＋原3B、至多60生成、无预热/训练/扩采/dev确认test；之前固定计划QA授权不覆盖新增教师调用。总体目标未完成。

### QA预算压力检查及下一轮train小试跑草案

component_runtime已在首轮/修复后端调用前按真实tokenizer检查3584，真实后端须512生成上限；超限保存长度和失败、不裁剪、不调用后端、不再修复超限本身，budget_checks单列。30项相关测试通过。4096train完整表交QA的研究者压力路径，3B tokenizer首轮最大3295／三种QA修复最大3303、均零超限；非教师轨迹/默认回退，未来模型状态仍逐次检查。证据runs/component-qa-budget-20261119，详情docs/component-qa-budget-20261119.md。

已准备但未批准20train/20表小试跑草案：49题48表候选按seed2090身份hash选20，保留32B＋原3B cp512、不训练，最多60生成调用、无预热，所选规划首轮2005/修复2020。proposal hash5028b4c163a9c50cdba3f8c3b881e8b0cfae36480a3eb59a201973b8e05a097d；runs/component-train-pilot-proposal-20261119保存仅公开样本及绑定。不是准确率确认，执行尚未批准、独立冻结入口尚需补齐，无GPU队列，不自动启动。

### 修复输入预算及候选提示矛盾已修正

旧候选修复默认JSON空格＋长原因使最长train样本3563→3742超3584，已复现；改component_feedback固定10码/可选步骤号、紧凑序列化、完整异常仅留审计。候选继承ROW_SYSTEM误称后续行描述，现独立替换为直接表格QA，消息版本cpu-v2，旧ROW_SYSTEM/旧包不改。32B真实tokenizer检查4096train×10码/固定step7共40960修复输入，首轮最大3555、修复3570、零超限；最长样本另外90个有无step/0..7边界同3570。27项测试通过。证据runs/component-repair-budget-20261119，详情docs/component-repair-budget-20261119.md。未来模型QA/QA修复预算未穷尽验证，真实修复率/效果未测；无真实LLM/GPU/训练/开发确认test。本次方法改变后旧消息身份验证应失败，历史复现用旧归档，不放宽断言。总体目标未完成。

### 分量候选回放闭环及32B tokenizer补验

component_runtime独立入口已补计划→严格JSON→四类执行→QA，freeform限定、全题共享一次修复、失败不回退；重复键/NaN/Inf/尾随文本拒绝，列表不转自由文本。25项相关测试通过，全部ReplayModel，非真实LLM推理/提分。既有32B官方tokenizer固定5ede1c...与3B aa8e725...四文件大小/SHA/Git blob复核，两实例实际编码4096train规划消息token IDs全同，最大3563；研究者示例计划JSON144token，不证明未来输出都合512。修复反馈输入预算仍未验收。产物runs/component-runtime-cpu-20261119，详情docs/component-runtime-cpu-20261119.md。默认管线/旧库不改，无真实模型调用/训练/确认/test。下文“尚未验收32B tokenizer”现由本条补验覆盖，真实模型生成仍未做。

### 分量候选消息与3B tokenizer预算验收

component_messages独立共享plan/QA构造器已实现；QA从原表重放，保留分量角色、来源表头、输入行ID和实际结果，隐藏参考/高亮/公式/人审不影响消息。20项相关测试通过。全部4096train规划输入以官方3B tokenizer预检，首版3818/3超限，精简重复提示及无关身份后最终3563/零超限，原表未裁剪/题目未丢；单个训练表QA演示396。预算报告及中间版保留runs/component-messages-cpu-20261119，详情docs/component-messages-cpu-20261119.md。不是32B真实tokenizer验收，不是实际模型生成或训练/推理对齐证明；512计划输出预算亦未验证。默认管线/旧库/分数不变，无新模型调用/训练/确认/test。后续先协议/真实生成闭环门槛，不自动启动GPU。

### 分量候选完整CPU链验收通过

新增独立component_chain.run_component_chain，仍四类/最多8步/必须abstract交QA，全链依赖先验，禁止静默绕过requires_feedback=true；默认推理/训练未接入。24项相关测试通过。真实官方train Ralph Graham表上研究者四步链筛Team=Wichita取r1/r3/r4，显式Overall分量求和17–13，与未参与计算的r5小计一致；lineage仅三个赛季数值格、原表不变、完整trace重复一致。不是模型计划/监督或提分，不能宣称选行能力已验证。方法explicit-component-chain-cpu-v1，证据runs/component-chain-cpu-20261119、详情docs/component-chain-cpu-20261119.md；无模型调用/训练/开发确认test读取，旧库/分数不改。

### 显式分量聚合独立CPU候选已实现

tableqa/component_aggregation.py提供execute_component_groupby，原Groupby类型显式component声明delimiter/parts/index/label，不加第五类操作。完整非负2/3整数元组严格解析，来源跨度/lineage/输入行域可审计，内部数值缓冲列不暴露；失败原状态不变。17项相关测试通过。训练侧1872格核对原表坐标后1801可解析／3602跨度通过、71明确拒绝；非语义准确率。Total重复累计反例已验证，算子不自动猜测删汇总行，语义/范围始终not_proven。默认协议/提示/推理/训练未接入，旧four-types-v2仍拒绝component字段，旧core/服务器8a本轮不改；无模型调用/训练/确认/test。方法explicit-component-groupby-cpu-v1，证据runs/component-aggregation-cpu-20261119，详情docs/component-aggregation-cpu-20261119.md。后续先训练侧完整链/范围验收，不自动启动GPU。

### 训练侧复合值能力盘点完成（无训练）

原4096train／3977表内固定数值对形状10105格／782表；Overall/Record/Conference线索1872格／81表，非战绩语义标注，Season形状3361格提示自动拆解风险。合成8–3、11–4实际四类sum拒绝歧义且原状态不变；底层extract能复制分量但四类协议拒绝derive，不能称现管线已有分量聚合。scripts/audit_training_computation_capacity.py、runs/training-computation-capacity-20261119/audit.json、docs/training-computation-capacity-20261119.md记录源hash和坐标。未扩展操作/协议，未新增训练记录/模型调用，无开发/确认/test读取。下一候选若在原Groupby类型中扩参数，须显式分量声明、来源、范围、协议版本与CPU边界验收，不能自动认定左侧为胜场或增加第五操作。

### 本轮计算范围诊断：原开发100题已建待审队列

scripts/audit_fetaqa_computation_requests逐题绑定原R2及fresh基线，100题91prepared，仅2计划含程序聚合；数量未聚合11／多分问44／时间范围11均为重叠词语复核线索，不是错误数。2项误判边界测试通过。单AI公开证据观察：21038五季战绩应分量和127–34但答108–35；21338将胜者8002票误作领先数（原表119）；21592排序只留Turnout/Majority而丢真实候选；12128只留章节行；8119/11605空证据仍生成数字。不能据数量关键词统一求和，11350已有Total行、7864有区间，9967统计范围仍需核实。产物runs/fetaqa-computation-review-20261119，详情docs/fetaqa-computation-review-20261119.md；无新模型调用、无训练/确认/test，不更改默认方法或旧分数。下一方向训练侧指标角色/范围/计算来源验收，不能按这些开发ID写在线特例。

### 当前工作树补充：空结果校验修复已通过CPU验收

core现将聚合参数及极值方向校验前移，修复空分组静默接受median／缺列sum、空极值接受middle；保留合法空组、零计数、空数值报错和原状态回滚，静态前瞻保留真实步骤号。59项相关测试通过，原开发R2/R3/R4三集900记录中的816个prepared完整trace与证据重放一致；失败记录未冒充通过。旧归档源码对照复现3例，产物runs/aggregate-validation-fix-20261119、详情docs/aggregate-validation-fix-20261119.md。当前core SHA b9d70df24aedc4b79ca7ba94346ccbaeb8e5d4179016355a3d870c01e7bc8ad0，已不同于此前CPU/GPU冻结源；不要放宽旧verify_header_structure_cpu的管线未改断言，历史复现使用对应归档。本项是底层边界缺陷修复，非已证实的主要低分原因，无新答案或提分证据，无模型调用/训练/确认/test，服务器8a库及旧实验包未改。

### 最新终态：本轮GPU QA对照已全部结束

用户批准的FeTaQA原开发一次双组QA对照已完成，原队列2495520／start1080614235、GPU子进程2495656、CPU验收2499321均退出，exit0、development_verified；最终GPU检查无计算进程。不要等待或重启，不自动追加训练、其他变体、确认/test。

同原R2计划与原3B checkpoint512：fresh基线严格复现历史100题答案/状态/消息/输入token。BLEU26.44322398→26.77462223，差+0.33139825、原表配对10000次seed2086的95%CI[+0.01032571,+0.87013240]。仅本次开发名义区间，未作全研究多重比较校正，幅度小，非独立确认或事实正确证明。ROUGE略升但区间均跨零。两组均91合法QA／9共享上游失败，8输入变更对应5答案变化，未改输入无答案漂移；变化不自动叫改善。

200题记录（182实际QA生成＋18上游失败）完成真实token ID/消息重放，本地跨机62549输入ID／6401输出ID及原始解码再核验通过。新增QA调用91＋91，无QA修复；输入31023＋31526，输出3192＋3209，后端耗时296.659＋299.064秒（含分词/审计，不是隔离CUDA或端到端）。另1次预热22输入/5输出；预热单独耗时未记录，留空不编造，不为补测重跑。基座9文件、LoRA ef8d158...、8a库身份重查通过。

475文件server-final.zip本地逐项核验，SHA4a18933136b13ba763a3856f5bc25ad0915c050096343a724469d913ca404c4f。最终本地合并包final-verified.zip及SHA记录见runs/header-qa-development-execution-20261119/final-archive-verification.json。原库/候选/tokenizer/预测齐全，权重留GPU14。报告规范JSON摘要a48c0c373e45805999f5ae364c2bca212669e37bca1ba066a95fcf707a5878a6。详情docs/fetaqa-header-context-qa-20261119.md。

100题事实盲审包factual-review/reviewer-package.zip已生成且隔离测试通过，SHA884534e552e6be866fa7f9c4e1b80357c723262e048d4c16a90980a819fb9e67；隐藏方法/原ID/参考/分数，私有映射绑定预测hash，human_labels全空/未签认，事实一致性未验证。保留研究候选，不默认推广；原三集独立确认45%／66%／BLEU26.7498与HiTab49%不变，总体目标未完成。下文运行中或待选择段落均为历史，不能推翻本终态。

### 本轮离线补充：5个变化并非5次纠错

同一AI助手已对5个变更答案作方法已知的公开证据观察，非人审/盲审，不改原指标。17620补充SuperLiga、20870补充Série C均有可见支持，但旧核心答案不因此为假；12081补赛季但后续球队证据仍被上游删掉；14175主要措辞变化，仍漏可见Leyton2005–06；11878从17场5球改17场0球，仍缺聚合，可见两赛季各7球已构成矛盾下界。

研究者CPU诊断链只用原四类操作、4步，对同14行算出League217/35、Total224/36，不是新模型答案/提分/训练批准。球队改名/赛事口径仍未确定，不能把子总计当官方正确答案。后续优先方向是统计对象/范围绑定和多分问证据，而不是仅据小幅BLEU扩大表头训练；本补充未启动新变体/模型。产物posthoc-ai-analysis，报告docs/header-qa-five-change-analysis-20261119.md；原490文件实验包SHA f247d498258ff84fad5248b3f78666297ff244f37587a5afe03994b5c467c256及盲审包未改，人审0。

### 历史授权：这一轮GPU QA对照现已结束

用户明确回复“允许这一轮GPU QA对照，不训练”，覆盖此前等待GPU选择/禁止本轮启动状态；只授权FeTaQA原开发100题的fresh R2基线QA与列上下文QA，原3B checkpoint512、复用教师计划、无训练/新教师/确认/test，不自动扩大。2026-11-19实查GPU14可连、两A40均14MiB且无计算进程，目标目录此前不存在；这是启动前快照，不是实验已启动或完成。

独立运行入口scripts/run_header_qa_development.py已准备，旧8a库不改，以外部addons加载候选；实际GPU输入/输出token ID单独留存，先严格复现旧基线才执行候选。已建本地上传包runs/header-qa-development-execution-20261119/upload.zip及授权记录。后续先核对目录/队列实际状态，不重复启动；完成需200QA逐字/逐token重放、配对报告与本地完整归档。前述proposal中的execution_approved=false是创建时历史状态，不撤销最新用户授权。

### 最新准备：FeTaQA一次QA对照待用户选择（未启动GPU）

训练侧CPU阶段已完成。为使下一步可审阅，已准备原FeTaQA开发100题的QA上下文候选与CPU预检；本阶段读的是已使用原开发轨迹，不是确认/test，未按其结果改训练规则。100题/100表计划与旧基线绑定通过，91旧QA消息及token精确复现，候选最长949、零超限。8题加上下文、82结构弃权、1聚合坐标不适用保持输入、9原计划失败保留。默认方法和分数不变。

待选择方案：同一原3B checkpoint512（adapter ef8d158...）先fresh R2基线再候选，复用32B R2计划，无训练/下载/新教师/确认/test。两组182首轮QA，最多178额外修复、共360 QA尝试（另至多1预热），每方法每题仍共享一次修复。旧基线BLEU26.4432为开发锚点；新基线不复现则停，不把漂移算收益。实际启动仍需检查远程状态及源/权重/消息身份。用户“不启动GPU”限制仍有效，execution_approved=false，无队列，无新模型输出。

候选模块tableqa/header_qa_candidate.py、只做CPU的scripts/prepare_header_qa_development.py；40相关检查通过。方案docs/header-qa-development-proposal-20261119.md，产物runs/header-qa-development-proposal-20261119，候选proposal hash70ab0252b8bcb2386157c9d66aefabaa913fd4b2823e5b3ed6b29ac073c20b1a，双组execution plan hash5440eeb3f2388ec95b82adac6ec67467306e9ee8d74c7225eb34315039b3b375。后续只能在用户选择后运行这一范围，不自动扩大。

### 最新授权与完成：训练侧结构规则及CPU修复（不训练、不GPU）

用户已明确选择继续训练侧结构规则与CPU修复，覆盖此前等待范围选择状态。本轮针对FeTaQA表头问题：读取旧4096官方train来源（3977表），规则仅用公开矩阵，题目/答案/标注不参与识别；训练题面只用于原消息对应检查。3221制定表/756结构审阅表按内容指纹隔离，最早看过18表全部在制定区。本阶段未打开基准dev/确认/test，未访问服务器、训练或调用生成模型。

冻结header-structure-candidate-v1在3977表中标出478结构候选（385制定/93审阅），对应492来源问题。478原坐标原值回读、4096全文与固定末行CPU夹具上下文一致通过。结构抽查仅同一AI助手60例（非独立盲审、人审或总体precision/recall）：命中24例均看似子表头；重复父表头弃权24例中15普通数据、8漏识子表头、1对齐不确定；其余12弃权为普通数据。保留漏识，不据审阅改规则，不能称通用识别完成。

直接附加完整证明导致3来源超3584，失败报告保留。新compact_column_context仅改无损表示：表头行可见则引用行ID，不可见则原坐标矩阵，证明字段留审计侧。同4096来源全部保留，最长4486降到3512、超限3降0；末行夹具最长982，零超限。原输入总计4084154与历史训练曝光匹配，新候选输入合计4099843是CPU统计，不是新训练。固定官方3B tokenizer四文件核验，未改512生成预留。91项针对性检查通过。新模块默认未启用，不删除表头数据行或改count；聚合/派生/文本证据仍不支持，没新准确率。

冻结方法：结构/完整证明07d8352ad3433f17df80c0bb46b14ee38b9ab9517a5f5eab168e828abf321724；无损表示6a8bdd1b8603d0622f5f61ed8a41a51b811fc1a72c18bd61a35a46917804a8ec。代码tableqa/header_structure.py、compact_column_context.py，配置configs/header_structure_candidate_v1.json；产物runs/header-structure-cpu-20261119，报告docs/header-structure-cpu-20261119.md。原三集和HiTab成绩不变，后续训练/GPU仍需另定范围。

### 最新CPU候选：显式列上下文保留（未部署）

在保持本轮不启动GPU的范围下，已将表头保留建议做成独立CPU候选tableqa/column_context.py：只接受绑定有序原矩阵的显式rN声明，保留原cN／单元格／父表头及原值；不猜首行、不修改执行器或默认QA、不批准训练。当前只支持原始行列的table证据；文本和聚合上下文明确拒绝。12项新边界测试通过，连同相关回归共38项通过。

scripts/preflight_column_context.py已在原开发11878／17620／1773回读3个明确r0夹具，原QA其余字段／系统提示及矩阵不变，移除监督字段后提示逐字相同。3例不是自动识别规则或正式方法；原100题18题重复父表头仅审阅信号，不作错误率或增益。无新模型／训练／确认/test，未访问服务器。后续已发现并复用runs/hitab-tokenizer-runtime已有独立依赖（此前只是默认Python路径缺依赖，不是本机完全没有），无需下载／安装。官方固定3B tokenizer四文件重新核验；旧91条实际QA首次token计数全部一致，三例候选600／1293／714 token均低于3584，预算结论仅三例。新4项预算审计＋12项候选测试共16项通过，补充产物runs/column-context-tokenizer-20261119、docs/column-context-tokenizer-20261119.md，原候选归档不改写。识别来源、训练／推理对齐和聚合列来源映射仍未完成，不可默认推广。产物runs/column-context-candidate-20261119，详情docs/column-context-candidate-20261119.md；旧诊断及成绩不重写，新增GPU需另定范围。

### 最新授权与完成情况：三集原开发离线诊断

用户已重新选择“先做三集原开发轨迹的离线错误诊断，提出有证据的修复，不启动GPU”，覆盖此前仅整理结果的选择。本轮已经完成原300题机械归因及R3/R4同题历史对照，共900条记录；930项输入SHA和样本／计划／QA摘要绑定检查通过，816条prepared计划按当前执行器重放全部前后状态与来源证据相同。84条失败不冒充空计划重放。未连接服务器或调用模型，未读确认/test，不改默认推理、旧分数或冻结库。

R2原开发：WikiTQ14准备失败＋29完成后答错（57%）；TabFact4＋19（77%）；FeTaQA9失败／91完成（语料BLEU26.4432，不造逐题准确率）。27准备失败中19数值／类型、5反馈边界、另3协议；没有准备成功后QA格式失败。本结论不能外推为执行器所有路径均无bug。16精选案例仅单AI观察、不是人工或双审；300主记录124待核实，不强行语义归因。

新增证据：FeTaQA11878／17620／1773原r0含Apps/Goals、Season/Club/League、Actual Votes/Percentage等二级表头，经筛选丢失，QA只剩重复父表头＋cID。建议优先设计不可变、有原坐标的列上下文保留，再做训练侧识别与CPU验收；当前仅提出方案，不能把所有首行盲认作表头，未接入推理、无新提分证据。11878参考275包含改名后Jubilo总计，筛Yamaha实际league和217，范围需复核，不能用参考选路。详细报告docs/development-offline-diagnosis-20261119.md，产物runs/development-offline-diagnosis-20261119。8个CPU演示不是模型新预测，不进入训练／分数；58项针对性检查通过。新增GPU或训练仍需另行确定范围。

### 目标与边界

目标仍未完成。保留WikiTQ、TabFact、FeTaQA三集主线；HiTab是用户明确授权的独立扩展，第四章DataBench不变。第三章公开操作只限四类，模型按需组合；不恢复模型摘要。当前管线仍是32B教师生成操作链、程序执行、独立3B QA，不是单3B操作链学生。

原三集独立确认保留方案为45%／66%／FeTaQA BLEU26.7498。开发最高61%／77%／7B BLEU27.7339不是独立达标；7B确认未改善，保留3B，不自动扩大7B训练。不据已看过的确认集继续调参，无正式test、多种子或FeTaQA人工事实审核通过。

### HiTab已完成的证据

- 官方microsoft/HiTab固定commit d179602662b490249baf068a76fbe4137029126e，8项来源Git blob／大小全部核验。train7417题／2519表、dev1671题／540表；3059个train/dev引用raw成员逐一可逆还原通过，未读test题答案或未引用表成员。原矩阵坐标、上下轴树和合并范围保留，不能按header计数删行。51个dev表ID与train内容重叠已排除，在485个隔离内容组按seed2080冻结开发100题、确认100题，不按答案或长度抽题。
- 官方hmt_score五个原函数体封装，列表保序保重复、绝对数值容差严格小于1e-5；不得套WikiTQ集合指标。7417个官方train答案自反检查通过，仅评价器健全性检查。
- 零样本原开发100题：32B链＋原生3B为13%，原生3B原表为1%。100计划和200QA逐字重放，独立100计划完整前后状态重放通过。计划76 prepared、21超限、3执行失败。原队列2225191已退出，development_verified，勿重启。592文件归档runs/hitab-development-20261118/final-verified.zip本地逐一核验，SHA99f2c6b08220251fd0716c48c1cebb39d428f581ccdb54d34001882667c0f073。
- 原始3B常输出单对象数组，离线去外壳首轮诊断31%／38%不是新正式成绩，不自动转型、不修补非法JSON。S0训练和所有正式评测仍坚持原JSON对象协议。

### HiTab S0试训与开发评测已结束

- 官方答案S0：599次尝试获得512来源／415表ID，81超限、6dev内容重叠排除；全部官方dev表按ID／结构／内容排除。前100次89条预算可用，不是教师链语义合格率。QA提示与推理逐字相同，答案只写target，无教师链监督批准，不复用原三集LoRA。
- 独立3B新LoRA，seed42、rank32/alpha64、lr1e-4、2epoch／64步。实际成功反向微批1024，512来源各2次，实际11022目标token。6条loss／梯度有限，loss0.5314→0.1467；两检查点各504张量／59867136元素有限，252个B张量非零。cp64权重SHA16dc192d08c1e7827d1e4edcad005e43a840882e94b3206f661e9049998bb50a，adapter identity0a395262c77c006d041d4b3b426893f838efbc97f0ed71ede7486755fd6168d4。
- 训练前登记仅按原开发chain官方准确率选，平分取更早；direct仅诊断，不参与选检查点或在线回退。checkpoint32：chain45%、direct59%；checkpoint64：chain47%、direct60%。选择64，chain相对零样本13%为+34pp，按表95%CI[24,44]pp，仅开发及检查点选择结果，不能冒充独立确认。
- 400条新QA全部真实tokenizer精确重放通过。chain76个prepared均合法返回、无新QA格式失败，剩余24个上游失败保留；direct92合法、8初始超限。原训练2238009／2238012及评测2242544均退出、training_verified／development_verified，勿再等待或重启。
- 884文件最终归档runs/hitab-official-qa-candidate-20261118/final-verified.zip已本地逐一核验，SHAc9c07051f299000314f6b0005206ca6da156757ec4c875e3f71444647fcaccc3。权重／优化器保留GPU14。训练冻结库/memory/tableqa/runs/hitab-official-qa-candidate-20261118/source-training-v1的source hash为4ca7d61d44f5c5e642717c42fb63ad8e4ba6216520612bd1b3b3ce905681f4b4，不得修改。

### HiTab教师上下文对照已结束，不采用

- 新方法hitab-teacher-coordinate-context-v3同时修正旧行描述交接说明和可逆压缩公开结构值，QA固定S0 checkpoint64。原100开发题准确率47%→40%，差-7pp、按表95%CI[-16,1]pp。区间跨零，不宣称显著下降；点估计未改善，拒绝候选，保留原v2教师＋S0 cp64，不把原表60%当默认路径。
- 100新计划和100QA均真实tokenizer精确重放，包括完整前后状态。prepared76→85；候选13初始超限、1重试超限、1执行失败。QA85合法、15上游失败保留，无新QA格式失败。可执行更多不等于答对更多，不据预算改善宣称效率／准确率收益。
- 原队列2257823／启动时钟1075880197及子进程2257826已退出、development_verified，勿继续等待或重启。该次查询无GPU计算进程。独立库/memory/tableqa/runs/hitab-teacher-context-v3-20261118/source的hash a5e5f055c3a1646968611b70ca6d6881d59a30bd5ff5000dca99fcc9f350dde4；原4ca训练库未修改。
- 476文件final-verified.zip已本地逐项核验，SHAd0bd4fd0b4bc53fdcbd7964c52b043a9027df5a9d8b3183c9642c844e30bdd3c；candidate-decision.json明确不采用。此前8文件freeze-verified.zip SHAf9b5ba66b37de78ba1d1626eb2fe71a72ba031beef56639e18cfb287af2d47d0仅启动证据，不是最终分数。详见docs/hitab-teacher-context-results-20261118.md。
- hitab_integer_text.py只是未采用CPU原型，没有进入活跃教师／QA管线。所有旧方法记录不重写，新候选不自动推广。该候选未用于独立确认，正式test仍未调用。

### FeTaQA仅完成新的CPU准备，没有新增模型／训练

- tableqa/full_context_study.py与scripts/preflight_full_context_study.py准备“教师与QA均新增官方section_title”的独立对照，固定原32B和原3B checkpoint512；不改执行器、其他提示、预算或权重，不恢复摘要。旧QA-only 26.4432→26.2982未改善，不据新CPU预检自动采用或追加训练。
- 在原8a19a66b冻结库外独立加载模块，100个原开发样本、原教师首次消息和旧QA全部逐字核对，新增提示只多公开section_title，99题非空。teacher最大3092／3584、零初始超限；QA长度只基于旧准备，不保证新计划也不超限。无新BLEU或事实一致性分数。
- 官方dev Git blob4408edee95173a1270e0367a9c6e67388c734084，原dev容器1001记录按固定100个ID核对，其他dev答案不用于选择或推理，未读test文件，无确认／test模型调用。当前有效产物runs/fetaqa-plan-section-preflight-v2-20261118；240文件CPU包逐项回读、入口hash匹配报告，SHA0a2dc2cb85034991447f70c5e721cf97d5b27e08f883d19448c98fb8a3514c09。旧v1仅范围字段修正前历史，不作后续冻结。详见docs/fetaqa-plan-section-preflight-20261118.md。

### 本轮唯一授权任务已完成：HiTab一次独立确认

用户选择“仅做HiTab47%方案的一次独立确认”。本轮已完成，仅使用原v2教师＋预选S0 checkpoint64，与同教师下原生3B作配对基线；未新训练、未运行压缩候选或FeTaQA新对照，未调用test。完成交付后不自动扩展实验，不据确认调参。

- 固定100题／100表与最早CPU封存逐字匹配；samples字节SHA af9dc167e3fe733b2d1c70dee58ac8e26b13c04b0c3d40637edd732f50811434。全部从固定官方dev重建，对全部官方train及原开发按ID／结构／内容复验零重叠。32B／3B基座24／9运行文件SHA重新核验，cp64身份与开发预选一致。
- 官方hmt_score：原生3B基线23%，S0 cp64为49%，差+26pp，按原表配对bootstrap 10000次、seed2083，95%CI[17,35]pp。区间支持本固定确认中的收益；不是单3B操作链学生、正式test或多种子结论。开发47%与确认49%来自不同题，不作+2pp提升解释。
- 100计划、200QA全部通过真实tokenizer逐字重放及完整执行状态核验。74 prepared、26失败（20初始超限、1修复超限、5执行错误），失败全部计入100题分母。原生3B另47个QA失败，S0全部74个prepared合法完成；合法完成不等于答对。
- GPU14 /memory/tableqa/runs/hitab-independent-confirmation-20261118，原队列2277247及子进程2277250均已退出，终态independent_confirmation_verified，该次GPU检查无计算进程。不要重启。只加载4ca7d61d冻结库，入口SHA d46894fa1365bc77c00599c79e2758b852ea436dd37a32167a186a2180f6ef48，报告规范JSON摘要 eac4e0555c4f545490d4cf384b7d6aec5b06487364e4e67fb4793af55a0c04a0。
- 只读成本审计已完成，无新模型调用：共享教师88次生成、217232输入／6927输出token、1029.54秒；基线QA118次、74362／1251token、55.52秒；S0 QA74次、42039／719token、68.25秒。计时不含加载／预热，不是隔离CUDA时间；阶段时间加总不是新在线端到端测试，不主张加速。
- final-verified.zip共506文件（505内容文件＋清单），已本地逐项哈希核验及安全解包，SHA20cf8665adc0a71dd2be4b53efc257935e15d39b11c0ee787c22fb39e81da6dd；local-final-verification.json记录回读。完整冻结源码和tokenizer包含在包中，权重留GPU14。详见docs/hitab-independent-confirmation-20261118.md。

原三集保留方案仍为45%／66%／BLEU26.7498，整体目标未达成。当前授权的这一次HiTab确认及归档已完成，无需继续等待旧队列；不自动启动其他实验或修改全局默认配置。

### 诊断、测试与恢复

离线HiTab公式引用覆盖：76 prepared中55题全部标注引用原格在初始QA载荷可见，21题部分缺失；缺失不自动判错，最终字段lineage不冒充原值直接可见。报告runs/hitab-development-20261118/evidence-coverage-audit.json，不用于模型提示或在线选路。

最新本地398项392通过6可选依赖跳过，runs/hitab-confirmation-report-tests-20261118.log；服务器真实训练依赖6项梯度／曝光测试通过。新方法及训练源必须各自绑定方法hash，旧记录不改写。启动后先核查原进程／终态和GPU，勿重启已完成队列。详见docs/hitab-development-results-20261118.md和docs/accuracy-status-20261117.md。此前2026-11-18的运行中快照已完整保留在docs/history/agents-20261118-before-s0-results.md，仅用于追溯。

## 2026-11-17 当前状态（优先于下文历史）

FeTaQA一次确认已结束，原1707200退出、independent_confirmation_verified：100共同计划93 prepared／7执行失败，100计划200QA逐字重放。3B BLEU26.7498对7B26.3698，差-0.3799、按表95%CI[-4.7423,+3.1087]；ROUGE小升但均跨零，不改主指标选法。开发7B增益未复现，保留3B、不自动扩大7B候选训练，不据这批确认调参。546文件完整归档本地逐一核验，runs/fetaqa-independent-confirmation-20261117/final-verified.zip SHA826a2752fe787cf0593d5adc031298a79c098c37c2d63479b5b15046f7e728b3。100题事实盲审公开包factual-review/reviewer-package.zip SHA1f7639418b55c1772981a008b16e595cd5d6a3daff5e806e4c341e69f9b8b011，隐藏方法／规模／参考／分数，私有映射绑定原始hash；human_labels全空，不是审核通过。三集本轮保留方案确认点估计45%／66%／BLEU26.7498，非开发最高61%／77%／27.7339，目标未达成。没有运行中的旧GPU队列，继续不要重启已结束实验。

用户已明确回复“纳入HiTab，保留三集主线”。官方microsoft/HiTab固定commit d179602662b490249baf068a76fbe4137029126e，脚本scripts/download_hitab.py白名单下载8项train/dev、表包、说明／许可和评价源代码，Git blob／大小全核验，runs/hitab-extension-20261117/source-verification.json。train7417题/2519表、dev1671题/540表，表ID无重叠，内容指纹隔离尚未做。只打开train表tables/raw/0_totto74-1.json；原矩阵7x16、声明top_header_rows_num=3但left_root从row_index2开始，切勿按计数盲删行。适配必须保留原矩阵坐标、上下轴树和合并关系；sub_sentence/aggregation/linked_cells/answer_formulas/reference_cells_map不得入模型。官方hmt_score列表有序、绝对数值容差1e-5，不能套WikiTQ集合评价。已缓存官方函数源，但适配器／评价封装／预算预检／教师轨迹采集训练推理均未完成，无HiTab分数；不复用其他数据集LoRA、不改原三集和第四章。仅质量说明metadata提到2025 test修订，未读test题答案或未引用表成员。本地364项359通过5可选依赖跳过，runs/hitab-source-preparation-tests-20261117.log，仅源下载与既有回归，非适配器／模型验收。后续从CPU可还原性与官方评测封装开始，见docs/hitab-extension-20261117.md，目标仍active。

7B对照及两集独立确认已真实全部结束：原1620014／1606967／1616936均退出。7B512步/2epoch、实际曝光与有限权重验收通过，392张量80740352元素，最终权重SHA33754083f21305308f721a54a9990fd66e5f0b51c704aa227b91ace3c37e6804。200 QA重放；原开发FeTaQA BLEU26.4432→27.7339，+1.2907 CI[-1.0609,+3.7089]，仅初步改善，3B基线保留。377文件final-verified.zip本地逐一核验，SHA105d1afbb2bcfb8928406c0f197bb14398e37799722cce4b3a4e71a2d5855678。旧训练260等均过时，不再等待或重启。

Wiki／Tab独立确认independent_confirmation_verified、300计划400QA重放。Wiki100题/38表R2 45%对R3 43%，-2pp CI[-9.09,+4.50]pp，R3不采用、保留R2；Tab100题/95表512epoch2 64%对4096epoch1 66%，+2pp CI[-1.96,+6.06]pp，仅初步改善。不能再用开发61%／77%称独立达标，不据本批确认调参。机械统计WikiR2/R3准备失败24/28（各10超限），Tab共享计划失败16；无QA格式失败。962文件最终归档已本地逐一核验，SHA0076f77bfb6eb4e88ec86bdab93bbb5b68f58348dcc33a319f12fb89409eff9e；新增post-confirmation-failure-audit.json仅机械归因。详情docs/independent-confirmation-20261117.md。

当前运行FeTaQA一次独立确认：/memory/tableqa/runs/fetaqa-independent-confirmation-20261117，队列1707200／计划1707215，实际双A40 plan R2 20/100。固定原未见100题/100表，开发点估计预选7B，对照原3B，同一R2计划及QA提示，最终checkpoint512；不混入新章节标题／not_contains，不看确认调参。CPU最长3127、零超限，3B身份ef8d15882d232c4aecf2e0ec6a367df2226db8bb29164b7bf0a74a05b6154f32再次匹配旧对照。6文件冻结包本地逐一核验，SHA7efa05fcec013622a076d635cb6a10591d494579e7d78798d604c6569e85b6b3；入口SHAa384be3a2cd5d19ecfaa7157e5383b42ad909a8e9b73e929b003c4dc870967fd。本地362项357通过5可选跳过。完成后仍需100计划200QA重放和按表配对报告；无FeTa新确认分数、无test／多种子／人工事实审核，目标未完成。详情docs/fetaqa-independent-confirmation-20261117.md。继续先查原进程，不重复启动。

7B半程检查点256/512、epoch1已真实保存并只读验收：392个LoRA张量／80740352元素全有限，196个LoRA B张量均非零；25条loss及grad_norm记录全有限，首条0.9179、末条0.5112。权重SHAa3d6c2357e031471d51e3d255bc6ca3fbfd36dbe2e597272bd115df06ac2129d，实际底座／冻结输入字节也重新核对通过。证据runs/fetaqa-model-scale-7b-20261117/half-checkpoint-audit.json已同步本地。仅半程健康检查，不是最终曝光验收或QA成绩，不改变最终checkpoint512选择。原1620014仍存活并进入第二轮，最近实查260/512；队列1606967和确认等待1616936均存活。继续查原进程，不重启或新增变体，目标未完成。

7B最新实查145/512步，原训练PID1620014／启动时钟1063538840存活，GPU0 39744MiB，队列仍training_then_fixed_development_evaluation。已保存runs/fetaqa-model-scale-7b-20261117/quarter-progress-observation.json。日志尚未刷出可解析的loss条目，losses_finite=null，不等于非有限或训练失败，也不能称已验收。仅训练进度，不是答案分数；保持原队列，完成后仍需权重、实际曝光、消息重放和判分。确认等待器仍等待前序验收；目标未完成。

章节标题QA对照已完整结束，1627339退出、development_verified；100新QA逐字重放，实际提示只新增section_title，题711无章节且答案不变；42答案文字变化不能称42题改善。两组9准备失败／91QA完成。标准BLEU26.4432→26.2982，差-0.1450、95%CI[-2.0019,+1.4861]；ROUGE轻微变化亦均跨零。无主指标提分证据，不采用此QA提示、不自动追加训练；保留公开上下文完整性代码修复，本项未测教师端上下文或重训。新增91QA、31779输入／3221输出token、297.75秒模型时间，主机共享／教师成本复用非端到端。350文件完整归档本地逐一核验，runs/fetaqa-section-context-20261117/final-verified.zip SHA4330d6def2bc8ace93c860e05ee29745c141cbcca1788a8a2730f09860b34814。7B原训练1620014仍存活、实查120/512步，原队列1606967与确认等待1616936存活；不要再等或重启已结束的章节QA。无7B新分数、无新确认成绩，目标仍active未完成。

新增确定的数据遗漏及修复：FeTaQA官方章节标题table_section_title被旧适配器／public／QA丢弃。官方train7326中7250非空，当前4096训练来源中4050非空但旧规范样本保留0；官方dev1001中999、原开发100题中99非空。已核对固定官方提交bbc441be807212d736c8c35a18146b530dde11d0，dev Git blob4408edee95173a1270e0367a9c6e67388c734084／SHA94ec2dcc2eaec580f4127958cb8847022c6db68ed58cf2c7c16222416d2f117e，未访问test。根源码data／OfficialTrain／public／计划与QA提示已保留section_title，FeTaQA训练／答案绑定fetaqa-page-section-v1新method hash，表指纹不变，参考／标注仍隔离；不改运行中的8a库或训练记录，不恢复模型摘要。新适配器不能假装与旧无章节锚点逐字相同，未来须新协议重建记录。

独立3B固定链章节标题QA对照已运行：/memory/tableqa/runs/fetaqa-section-context-20261117，PID1627339，GPU1，QA24/100快照；旧8a库＋独立context_study模块，只给QA新增公开section_title，原R2计划／原3B checkpoint512不变，9准备失败保留。91个旧QA提示逐字重建、新提示最大875无超限。7B原1620014在GPU0同时94/512步快照；共享主机下训练时间非隔离，不能据此主张训练速度差异。无新答案分数，完成后需全新QA重放及配对判分。11文件冻结包已本地逐一核验，runs/fetaqa-section-context-20261117/freeze-evidence.zip SHAaad7aef34cfcbea581247b44b062b8e07ddaa3ca6eaff6ecc7284e5b8ce9b83c；入口SHA8e6308781a606381e3a6fda8f9d1f52645e2b24d1854d839d9e99d1544f402b5／模块SHAd2ce5b76275f3a231e151d8fac2226081f60734516bba0747eba6ff120fbfd18。本地360项355通过5可选跳过，runs/fetaqa-section-context-tests-20261117.log。详情docs/fetaqa-section-context-20261117.md。遗漏不等于错误题数，修复尚无提分证据；独立确认仍1616936等待7B队列验收。

7B已真正开始训练，不再等待下载：官方固定快照11个运行文件（4权重分片）全校验通过，真实tokenizer证实7B／3B训练编码与曝光预算完全一致，最大输入3512／目标158。原队列1606967存活，训练子进程1620014，已观测5/512步，GPU0 30920MiB。14文件训练冻结归档已本地逐一核验，runs/fetaqa-model-scale-7b-20261117/training-freeze.zip SHAad55957ccc586ad8f007403eee9bd0409659c5c9a8850c4a4d40490902698fa1；training-start-observation.json为启动证据，不是当前步数／完成／准确率。训练结束仍需实际曝光、损失、权重有限性、固定QA重放及判分；没有7B新分数。后续独立确认1616936继续等待原7B队列验收。继续先查原PID和终态，不重复启动或修改冻结输入。

WikiTQ／TabFact独立确认已完成CPU冻结并排队等待：实际目录/memory/tableqa/runs/independent-confirmation-v2-20261117，PID1616936，waiting_for_verified_7b_development，绑定前序7B队列1606967／启动时钟1063384743。Wiki比较R2／R3教师＋同512epoch1 QA；Tab比较512epoch2与4096epoch1各自最佳R2配置（开发73%／77%，不是纯训练量因果）。100题分别38／95表。Wiki两教师各10题超3584，最大5485／5503，保留失败不换题；Tab无超限。尚无确认模型调用或新分数，FeTaQA确认仍未冻结候选／未评测。新增按表bootstrap tableqa/clustered.py保持同表题目整簇和按题主指标；服务器真实BLEU/ROUGE 3项回归通过。本地354项349通过5可选跳过，runs/independent-confirmation-tests-20261117.log。

发现原等待器的官方判分相对路径依赖SSH cwd：原1615584仅等待且无子进程／模型调用时已保留superseded记录，替换为显式冻结库cwd的v2等待器，模型／题目协议不变、不影响7B。旧开发R3官方评测真实复现61%及4项自检，只是旧开发冒烟验证，不是新确认。13文件冻结归档已本地逐一核验，runs/independent-confirmation-v2-20261117/freeze-evidence.zip SHAb05f6d47165a95e55e4c640127f0e12733765d6050b0b2656ce47e82e5aeef17。详情docs/independent-confirmation-20261117.md。最新7B实查前三分片校验完成、最后分片75.5%，原下载1600338与接续1606967存活，仍未训练；继续查实际状态，不以本快照当完成。

用户已明确授权“允许增加7B对照，保留3B基线”，覆盖下文未答复状态。已启动FeTaQA独立QA规模对照的下载及接续队列：下载目录/memory/tableqa/runs/model-7b-20261117，PID1600338、启动时钟1063325756；对照目录/memory/tableqa/runs/fetaqa-model-scale-7b-20261117，队列PID1606967。最近实查前2/4权重分片完成并校验、第三分片开始，队列waiting_for_verified_model；尚无7B训练或分数。继续先查原PID及状态，不重复启动。服务器HF直连超时，改用已有ModelScope下载器，固定官方HF版本a09a35458c702b33eeacc393d103063234e8bc28并交叉核验全部权重SHA和小文件Git blob。

7B与原3B使用同4096道FeTaQA官方train QA记录、seed42、rank32/alpha64、lr1e-4、2epoch/512步，预先固定最终checkpoint-512，随后同R2教师准备和QA提示评价原开发100题；不重选epoch、不运行新确认/test、不恢复模型摘要。下载完整校验、真实tokenizer编码／曝光完全一致与预算预检通过后才训练；失败停止保留现场。3B基线、32B教师、四类操作和第四章保留。新入口run_qa_model_scale SHA4738c27664e023239918613f58fbf22f655b7a8b424fd6a7f97860f2188a1b41；等待器SHAe1458f6d5fda063439da945a7b0be7d7ccd95d19fdb79218e36ca1946a632b6e；复用8a冻结库不改旧源码。8文件队列证据归档已本地逐一核验，freeze-evidence.zip SHA481729a68a938cb25c2fb1cfda4896bd6f305d1da0fad7ffab19773b77685c71；训练协议待CPU预检。349项345通过4可选跳过，runs/qa-model-scale-tests-20261117.log。详情docs/fetaqa-model-scale-7b-20261117.md。目标仍未完成，未取得7B效果证据。

已更正独立确认可用性判断：原用户计划每集100题，不要求100张不同表。旧select_confirmation每表一题是额外限制，保持旧实现供历史复现；新tableqa/confirmation.py按题公开身份哈希seed2078抽样，不读答案、分数或输入长度，排除全官方训练表和900道已用评测表ID及指纹，同表标点／空白重复题不充数。实际WikiTQ45张未用表有356题，已冻结100题来自38张表；TabFact100题来自95表，FeTaQA100题来自100表。是300题／233张表，不是300张独立表；后续必须按表配对bootstrap，不可独立按题bootstrap。

独立CPU重建排除集验证零表ID／指纹重叠、题目覆盖和哈希，尚无模型调用或分数。8文件归档已本地逐一校验，runs/confirmation-questions-20261117/frozen-questions.zip SHA=680e0af0b04d1a9efedb0992f18a9ffcf3806b3060dd59727173b6e5b052613e。346项342通过4可选跳过，runs/confirmation-question-tests-20261117.log。下一步先冻结对照配置、模型身份与按表统计再只比较基线／预选候选一次，不能据确认结果调参；7B可选询问未答前仍按原3B。早前只能45题的判断已被实际题数核查纠正，不能继续据它宣称100题确认不可行。


FeTaQA一次预算教师复查已完成，原PID1581418退出、development_verified，两卡空闲。100个准备及200条QA通过真实tokenizer精确重放；实际复查89次，操作JSON变化12题，新增1个JSON格式失败，失败9→10。标准BLEU26.4432→25.4246，差-1.0186，本次配对95%CI[-2.0706,-0.2142]（探索对照，未做全研究多重比较校正）；ROUGE亦下降，不采用、不扩大此方案。新增复查115058输入token、6821输出token、936.33秒模型生成（不含加载／预热；原首阶段成本复用，不冒充端到端）。449文件归档已本地逐一校验，runs/fetaqa-plan-review-20261117/final-verified.zip SHA=be127606c06c85a8983557aa359fca4744b3dc55346ea204f1f9e919c28475e1。此前运行快照过时，不重复启动。

已异步询问是否允许新增7B QA独立规模对照并保留3B；原用户要求32B＋3B，未答复前不更换规模、不下载或启动7B。默认配置不变；原开发最高观测仍61%／77%／标准BLEU26.6523，不能称单3B链学生、正式test或可靠达到图片水平。目标active，当前汇总docs/accuracy-status-20261117.md。


已启动独立FeTaQA一次预算教师复查对照。GPU14 /memory/tableqa/runs/fetaqa-plan-review-20261117，原队列PID1581418，最新实查review5/100且双A40实际推理。复用原R2的100个固定准备：89个prepared且repairs=0的候选用剩余一次预算复查，11个失败或已用预算者保持原准备，不删题。32B只看公开原表、候选四类操作和执行后行列ID／派生值，无参考答案或标注行；可原样返回或修订，失败不回退旧候选。新增复查消耗唯一共享预算，3B QA无额外修复；每个最终提交候选最多8操作，原候选与修订的实际执行／调用成本分别留存，原首轮成本复用不当作新测端到端延迟。metrics.repairs在这里包含复查预算消耗，不等于实际改对次数，后续另报计划JSON变更与复查新增失败。

模块tableqa/plan_review.py SHA=0cc7e9c170ee81a87e9b8b12fed5c2b29c94184912a30b2ec27bc43c1643124e；入口scripts/run_fetaqa_plan_review.py SHA=d22ac4bc3530121c97b41fd1f4bf8cd254ff3018f91e008dd07c769b7f90aad6。服务器继续用8a冻结库及原4096题FeTaQA QA权重，未带入新not_contains或双视图失败适配器。真实tokenizer89个提示最长2745/3584，生成512；预算预检与实际首次消息逐字一致的回归通过。本地343项339通过4可选跳过，日志runs/teacher-plan-review-tests-20261117.log。8文件冻结归档已本地逐一核验，runs/fetaqa-plan-review-20261117/freeze-evidence.zip SHA=d64cc9938ea8d515e5cd1229da16d7a9d80c1e939aa50e426d79fa523a95149c。队列顺序复查→固定3B QA→全量CPU重放与配对判分，无新训练／确认／test或新分数；继续先查原PID不重启，不改运行中冻结代码。


双视图试训及独立评测均已真实完成，原训练1383808／等待器1387129均退出，evaluation_verified，两卡空闲。512步／1epoch／4096来源曝光、504张量59867136元素有限性验收通过；新权重SHA=f631b370c01c5983ae5d75d5eebebaca6918eae243c6e17ef371f7c57b77a877。同R2教师准备和同QA提示下，原开发FeTaQA标准BLEU26.4432→25.6132，差-0.8300、95%CI[-3.1321,+1.5466]；200条基线与候选预测逐字重放通过，失败均9/100。没有改善，不采用新适配器，不据结果追加epoch或重选检查点。469文件完整源码／预测／训练与验收归档已本地逐一核验：runs/fetaqa-paired-qa-20261117/final-verified.zip SHA=1f47e72da53af7e5e061e10a1122f915e8021854779419b24c9ac2b32921473a；权重留GPU14。当前三集原开发最高观测仍WikiTQ R3 61%、TabFact R2 77%、FeTaQA R4标准BLEU26.6523，均为32B教师操作链＋独立3B QA LoRA，不是单个3B链学生或正式test结论。最高观测不等于可靠增益，FeTaQA人类事实审核仍空。最后426步之后的SSH查询曾因自动审批额度失败而未执行，本次正常审批恢复并核查终态成功，旧运行中快照均已过时。主动目标仍未完成，不能继续等待已退出任务或自动重复启动。


双视图训练最新实查已过半：259/512步，最新记录loss0.5501，原训练PID1383808及等待器1387129均存活，仍training／waiting_for_original_training。仅运行快照，不是完成或效果；记录runs/fetaqa-paired-qa-20261117/training-halfway-observation.json。继续先核对原进程，不根据旧55步快照重复启动。


独立评测已冻结并实际核对100题样本／原R2准备／旧baseline的逐题哈希绑定。入口scripts/evaluate_paired_qa.py SHA=7e359db8094d8436cddcd6ae444178bf47991af22ab58a8849bb86df96a5cfd1，独立复制评测助手SHA=747f33221c818d5964fbe80a7256a7ef41ec94bbb85cdd878c6381289a593cff，未改8a训练库。首轮因助手不在旧库而导入失败，发生在freeze前且未调用模型，补齐独立依赖后实际freeze通过。等待器PID1387129已启动且存活，绑定训练PID1383808及/proc启动时钟1059180590；仅训练真实完成、GPU0空闲后验证512步／1epoch、实际曝光、损失与权重有限性并接续固定R2的100题QA及200条预测重放。当前waiting_for_original_training，最新训练55/512，暂无新分数，不重复启动。9文件评测冻结归档已本地逐一核验，runs/fetaqa-paired-qa-20261117/evaluation-freeze.zip SHA=60a262c467a50fe8b3d3e89bba965db078cf4ed2d2d2908f3e8fb52ed2142200。最新本地340项336通过4可选跳过，runs/paired-qa-evaluation-tests-20261117.log；训练仍用旧已验收库，不混报测试数量。


双视图候选已通过服务器真实tokenizer与全局已用评测表隔离复验：最长输入3512、目标158；8192记录、4096来源各曝光2次，总监督token等于原完整原表2epoch，均512优化步。复用8a19a66b冻结训练库（不含工作树not_contains改动），新构造器／预检／训练入口独立绑定摘要。训练已实际启动，GPU14目录/memory/tableqa/runs/fetaqa-paired-qa-20261117，原PID1383808，已实查1/512步、GPU0约22GB占用；不是训练或评测完成。协议SHA=d51bf27c19e1547ce149a3e8c0b648d78f8f88a7d6b81d01694e076fdd761cbc，主对照预先固定最终checkpoint-512接回原R2教师准备，与旧完整原表训练checkpoint-512同提示比较原开发100题，不选中间检查点、不运行test/旧确认调参。12文件冻结证据归档已本地逐一核验，runs/fetaqa-paired-qa-20261117/freeze-evidence.zip SHA=9534d99b8ad480e1ec30fe7a40b033f56de9b11500d700f7a3ca6bb6485fcc3b。继续先查原PID／training-status／日志，不重复启动；训练结束后还需实际曝光、损失边界、权重有限性和消息重放、配对指标验收，暂无新分数。


- 已构造 FeTaQA 双视图官方答案 QA 候选，未训练：`runs/fetaqa-paired-qa-20261117/`。沿用已验收4096道官方train来源，8192条记录：4096完整原表、4090标注行保留全部列、6仅表头标注题显式重复完整原表。347对输入恰好相同（包含原本已选全行），不把重复视图算新来源。早期严格构造因6道表头标注题失败的记录保留在20261116目录，未静默丢题。
- 新模块`tableqa/qa_views.py`、入口`python -m scripts.prepare_paired_qa`。官方答案只进target，标注只决定训练视图；拒绝dev/test、空标注、越界和不匹配anchor。保留同一来源id、两视图同method hash，禁止旧模型摘要与教师链监督。训练候选1epoch×8192，对照2epoch×4096，均每来源2次曝光；仍需真实tokenizer、实际监督token、损失／步数和泄露复验，不能凭记录数宣布公平性已验收。
- 来源hash=a3c51547245e694c71e03dd14ab2ed91c304484d7f251b9ca4d1ce09c2bd6e25；原anchor记录hash=1bc694974eaf52332300e42822db116e8afa14b590e9c217c4807dca89e3436a；候选records hash=a7ee3ec7d297437b964bbedee6b35b2142de4e344210697da4ea702eb05c92a3；训练方法hash=93046dbfb219986603395fac9b96be723b34d58c28368bc6af11ea591c9dbe0f。配置为train-config.candidate.json，不是冻结训练完成凭证。
- 本地338项334通过4可选跳过，日志runs/qa-views-tests-20261117.log。下一步做服务器真实tokenizer预算、排除表复验及独立源码冻结，之后才试训；评测仍用模型选的证据，无标注行、无参考答案选路。旧模型分数不变，暂无新QA模型分数，目标仍active。



## 2026-11-16 当前状态（优先于下文历史快照）

工作树补充Select_key_rows文本比较符not_contains（casefold字面子串否定，与旧contains的字符串化规则互补；仅text），公开操作仍四类。另修复真实漏洞：未知比较符原本空表不扫描时可静默通过，现扫描前拒绝；未放宽数值解析、预算、反馈分块规则。新增tests/test_text_negation_filter.py验证真实执行、互补、null/空串/零、字面匹配、来源、原状态不变及空表校验。335项331通过4可选跳过，日志runs/text-negation-filter-tests-20261116.log。对旧R3/R4首候选离线执行，2条记录均恢复可执行，但仅来自同一WikiTQ题nt-7161，不能写成2道新题或准确率提升；结果runs/text-negation-filter-20261116/fixed-candidate-replay.json。未产生新QA、未覆盖服务器8a冻结库、旧335前分数不重写；新模型预检和端到端对照仍需独立冻结源码及新方法标识。主要FeTaQA证据保留瓶颈仍未解决，不能用这个小修复替代整体目标。


已对同一FeTaQA checkpoint-512核对样本哈希和适配器路径，离线复算原表／关键行分组BLEU。原表31.9093；R2全部26.4432，其中all_visible32题25.3780对原表24.9897、some_missing_completed59题31.5282对35.8475、failed9题0对29.8641。R4全部26.6523，all_visible35题26.6136对26.5443、some_missing_completed56题31.9736对34.5590、failed9题0对35.9044。报告runs/fetaqa-evidence-audit-20261116/matched-qa-report.json。只为事后诊断，各组题目难度和答案长度不同，BLEU不可按组数加权相加、不能证明因果，不能据参考答案选择在线原表／关键行路径。证据保留和执行失败值得优先检查；完整证据组也有QA局限，不能称QA已解决。未新训练或新推理，保持目标active。


新增离线诊断scripts/audit_fetaqa_evidence.py，按原table_array坐标扣除表头偏移，核对QA实际直接可见单元格，不用累计read证据冒充最终可见，不把聚合lineage当原值仍在。FeTaQA原开发100题的全部标注数据单元格直接可见数：R2 32、R3 25、R4 35；其余不能直接判错，可能有合理计算或标注边界问题。逐题产物runs/fetaqa-evidence-audit-20261116/{R2,R3,R4}.json。只用离线标注诊断，不将highlight或reference注入推理；未改旧模型、分数或运行配置。新增坐标偏移／重复／缺失／越界测试。本地333项329通过4可选跳过，日志runs/fetaqa-evidence-audit-tests-20261116.log。后续需分析标注证据丢失与QA理解两项因素；QA训练目前官方完整原表，推理为选择后证据，输入分布差异是待验证原因，不能仅据覆盖数证明因果。


R4已完整结束并通过300题计划与QA真实tokenizer逐字重放、固定权重字节绑定和正式口径判分；原PID1345844已退出，development_verified。原开发R2→R4：WikiTQ57%→52%，差-5pp CI[-12,+2]pp；TabFact77%→75%，差-2pp CI[-8,+3]pp；FeTaQA标准BLEU26.4432→26.6523，差+0.2091 CI[-2.9194,+3.4596]。均跨零，没有可靠增益。637文件最终归档已本地逐一核验，runs/teacher-contract-v4-20261116/final-verified.zip SHA256=6661170d2de70b87d212d6c347c217a40d61d3428ddb15a873ea7a78a042075e。两条已知计划案例恢复未带来整体可靠提升，不能据少数案例称有效。停止继续盲目叠加教师提示，下一步分析完整失败与QA证据／训练输入差异。默认配置未改，WikiTQ R3 61%、TabFact R2 77%、FeTaQA R4 26.6523仅为原开发探索最优观测，非独立确认，未运行test或新种子。目标仍未完成。下文R4运行中快照均为历史。


R4三集300条计划均已完成并通过CPU真实tokenizer逐字重放，WikiTQ86/14、TabFact91/9、FeTaQA91/9（prepared/failed），报告均已本地同步。原队列已从generating_teacher_plans切换answering_fixed_qa，最近查验WikiTQ QA85/100。仅计划验收完成，最终QA分数与全量CPU判分未完成，不能称R4已提分或采用。


R4 TabFact全部100条计划已通过CPU真实tokenizer逐字重放，包括91 prepared与9 failed；报告runs/teacher-contract-v4-20261116/tabfact-plan-independent-replay.json已本地核验。WikiTQ与TabFact计划重放均通过，不代表QA或答案正确。原PID1345844存活，已进入FeTaQA计划8/100；尚无R4分数。


R4 TabFact100题计划已全部落盘，100个不同ID，91 prepared、9 failed；仅机械执行诊断，无QA或准确率。汇总runs/teacher-contract-v4-20261116/tabfact-plan-mechanical-audit.json。原队列仍在generating_teacher_plans，等待FeTaQA及后续固定QA，不改当前规则。


R4 WikiTQ100条计划已额外通过CPU真实tokenizer逐字重放：输入／输出、操作链、状态、证据、条件告警与阶段成本一致，86 prepared、14 failed全部覆盖。报告runs/teacher-contract-v4-20261116/wikitq-plan-independent-replay.json；仅计划阶段验收，不是QA／准确率或全实验终态。原队列1345844仍存活，最近进度TabFact计划47/100，未重启。


R4已完成WikiTQ100题计划并推进TabFact2/100，原PID1345844仍存活。WikiTQ prepared86、failed14；8个数值解析失败，另有聚合参数、预算、not_contains、非法Count、已删列引用、反馈分块边界各1。与R2相同执行成功数、低于R3的91，但不是答案准确率或语义结论。汇总为runs/teacher-contract-v4-20261116/wikitq-plan-mechanical-audit.json。继续等待原队列全量QA与CPU重放，不以部分执行状态提前选方案或改正在运行规则。


R4原PID1345844已复查存活，WikiTQ计划4/100；只是运行快照，无新准确率。冻结输入12文件均已本地核验，runs/teacher-contract-v4-20261116/frozen-inputs.zip SHA256=4cdec54041ab734eb49ec1442553c70794589d82eb3bfc50a7152680788f7f1e，入口与本地逐字一致。R2→R3已完成QA中的空证据数：WikiTQ9→5，TabFact24→26，FeTaQA8→12；完整清单为runs/teacher-contract-v3b-20261116/empty-evidence-audit.json。空证据不自动等于语义错误，尤其TabFact存在合法空筛选，不能直接硬拒或计错。待R4全量结束后按同口径复核，运行中不改规则。


R4独立开发对照已启动，目录/memory/tableqa/runs/teacher-contract-v4-20261116，队列PID1345844；入口scripts/run_accuracy_teacher_contract_v4.py SHA256=dc4c474c4b0bd1dccfa4306a95630984d2ab354dd3b338d861f1f7af4003ef36。R3未完整继承R2提示，FeTaQA实例21208、20973分别连续eq不同年份导致空表，10539在Role搜索主体Rain导致空表，随后QA幻觉；这是实际轨迹诊断，不是执行器错误。R4保留完整R2规则及其合成示例再叠加R3，其他预算／操作／QA权重不变，不更改旧冻结源码。独立方法哈希绑定完整R2与新增规则。真实tokenizer300题无超限，最大3015／3091／3362；本地332项328通过4可选跳过。启动不等于完成，继续先查原PID／progress／report，不重启。暂无R4分数，不运行test。


连接已恢复，R3已完成并同步验收；此前VPN阻塞及运行中快照均为历史。原PID1121993已退出，终态development_verified，两卡空闲。三个数据集各100条新计划与QA经冻结真实tokenizer逐字重放；635文件归档本地逐一核验，runs/teacher-contract-v3b-20261116/final-verified.zip SHA256=2d63ea3223742c99038ff3e88ee8b1676452d7ee3cff85cd539a3f0af4fb8051，入口摘要仍dc311807。

原开发R2→R3：WikiTQ57%→61%，差+4pp、95%区间[-5,+13]pp；TabFact77%→75%，差-2pp、[-8,+4]pp；FeTaQA标准BLEU26.4432→23.5107，差-2.9325、[-6.7916,+0.7503]。三者区间均跨零，不能称可靠提升。WikiTQ R3仅保留探索候选，TabFact与FeTaQA保留R2。默认配置未改，未跑新确认或test，目标未完成。

逐题诊断已导出paired-answer-diagnostic.jsonl及summary。WikiTQ执行恢复7题、新失败2题；TabFact恢复1题、新失败3题；FeTaQA恢复4题、新失败5题。三集答案变化28／8／43题，语义归因待审核，变化与执行成功不等于答对。后续重点诊断FeTaQA证据选择与回答，禁止按参考答案在线择路。


- 同一VPN阻塞已连续三个目标回合复核：原生路由仍无内网路由、aTrustVNIC仍断开、最新SSH仍exit255连接超时，目标按阻塞门槛标为blocked，未标完成。证据为 `runs/teacher-contract-v3b-20261116/network-blocked-audit.json`。等待本机实际接入后恢复目标并先查原PID及终态，不能把观察失败当作实验失败或重启理由。

- **最新远程状态待复核：** 用户回复VPN已连接后，重新SSH仍连接超时；本机原生路由表没有服务器内网路由，`ipconfig`显示aTrustVNIC媒体已断开。已请求确认运行Codex的本机实际接入。未重启或终止原实验。断线前最后成功查验为PID1121993存活、`generating_teacher_plans`，WikiTQ与TabFact各100题计划完成、FeTaQA76/100；这只是最后成功快照，不是当前进度或答案成绩。恢复连接后先读取原进程、queue-status及report再作结论，下文32/100等均为更早快照。

- R3已完整生成WikiTQ100题计划并推进TabFact。WikiTQ机械执行：R2 prepared86／failed14，R3 prepared91／failed9；历史中的全局count使用4→24次。只是执行与操作使用诊断，不是答案准确率或语义正确证明，不能据此采用。剩余9失败中6数值解析、1超操作预算、1聚合参数、1未支持not_contains。只读汇总在 `runs/teacher-contract-v3b-20261116/wikitq-plan-mechanical-audit.json`；不修改当前冻结执行器或运行中的规则。

- R3当前最近一次实查：1121993存活，generating_teacher_plans，WikiTQ32/100；双A40正在32B推理。冻结输入12文件已本地核验，`runs/teacher-contract-v3b-20261116/frozen-inputs.zip` SHA256=`9bed346a5a4e0270061b7e3df6a4dfc53c70af7682a31eb198a6323fdb4ec0e8`。继续时先看真实进度，不能将32/100或预检当准确率。

- **旧任务已全部结束，勿重启：** 4096规模PID884929、完整网格919697／919698均终态成功且已退出。观察会话75994已正常结束。旧902199已在未推理时被完整网格替换；其原目录有superseded记录。两个epoch×两训练量×两教师×三集共2400条网格预测重放通过，不是确认／test。
- 最终管线按完整原开发网格选：WikiTQ512题epoch1＋R2为57%；TabFact4096题epoch1＋R2为77%；FeTaQA4096题epoch2＋R2标准BLEU26.4432。512单独最优为57%／73%／26.3103；4096单独为53%／77%／26.4432。原表QA的58%／86%／31.9093仅为诊断，不能替代管线。原raw-QA选epoch记录保留，选择目标修正已在新4096分数读取前登记。历史ABC TabFact77%持平，不称超过所有历史版本。
- 三份最终归档共4197文件已本地逐一核验：规模1672文件SHA114f9fe822e2b7e1cb5484693ff1fd8bc775a24fa76ae02553baba0d077c229c；网格512的1262文件SHA9aa4abe894ca594798953e52b737fa7883d395d474bc451858a26bdcadbd597d；网格4096的1263文件SHAc03c282e965fdcb079dd88efd7e54a0ba111431cd79abd9d11e35e7e21e547ce。分别位于对应runs目录的final-verified.zip。权重仍在GPU14，实际曝光、512步及有限性已验收。
- **当前实际运行R3教师提示单因素：** `/memory/tableqa/runs/teacher-contract-v3b-20261116`，队列PID1121993，入口 `scripts/run_accuracy_teacher_contract.py` 冻结SHA256=`dc311807d36a0ea933a6f3a0e9417de0431fec540fcadcca4a81c452ecdf2116`。已查真实双A40生成WikiTQ计划8/100；继续工作须查PID／进度，不按这个启动快照当完成。QA固定为上面57／77／26.4432的已验收权重，只改教师提示：全局by=[]计数、比较总体、自由文本证据保留。原四类操作、8操作和一次全题修复预算不变，无模型摘要、无新增语义硬拦截、无新训练。
- R3预检300题均未超3584，最大2705／2781／3052。原 `teacher-contract-v3-20261116` 的8c4b8c版本只有预检、无模型调用；不改写该冻结代码，实际v3b补齐每阶段权重字节检查。新QA身份明确teacher_variant=R3、qa_preset=R2，避免误标教师仍为R2。没有R3准确率结论。
- 仅CPU容量profile已结束：WikiTQ11321尝试中10124预算／结构可用，对齐批次上限10112；FeTaQA7326中7306可用，上限7296。原4096前缀完整核验，不是新训练或合格教师轨迹数。10文件归档 `runs/accuracy-training-capacity-20261115/capacity-profile-verified.zip` SHAc1e4c88f7af29eb8bfd1c9fd7af44078a7dee55ac66eaf521a0f089fef6a15e0已本地核验。停止盲目扩量，先看教师提示与证据保留的实际改善。
- 最新本地331项：327通过、4可选依赖跳过，`runs/accuracy-teacher-contract-tests-20261116.log`。服务器依赖源码仍原228文件／299项版本，独立新入口单独绑定SHA，不混报。正式test、seed43／44、人工事实审核、S1／S2链学生均未完成，不能宣称达到目标平均或完成全论文实验。详细结果见 `docs/accuracy-pipeline-results-20261116.md`。

## 2026-11-15 历史状态

- **512题计划因素已全部结束并验收：** 原PID899408已退出，终态development_factors_verified，600条预测逐字重放通过。R1/R2开发分数：WikiTQ55%／57%（+2pp，CI[-5,+9]）、TabFact63%／73%（+10pp，CI[+2,+18]）、FeTaQA标准BLEU21.2877／26.3103（+5.0226，CI[+1.9283,+8.3266]）。三个数据集开发选择均为R2；没有新确认或test，尤其不能把旧WikiTQ R1确认38%当作新R2的独立成绩。
- 638文件最终因素归档已同步本地并逐一核验，`runs/teacher-plan-factor-512-20261115/final-factor-512-verified.zip` SHA256=`bf417fb9ae155c27677978c58806e0a92b12605fab9b3bb4a5681a744148c609`。各100题样本／预测身份完全一致。归档的combined-development-comparison.json描述综合旧基线37%／67%／BLEU15.2075到57%／73%／BLEU26.3103，明确属于同一原开发集上的选择结果，不是独立增益证明。


- **512题计划因素首批已验收：** 同一微调3B＋R2 QA提示，WikiTQ R1/R2为55%／57%，差+2pp区间[-5,+9]pp；TabFact为63%／73%，差+10pp区间[+2,+18]pp。各200条预测通过逐字重放，仅属原开发；FeTaQA最后一组仍在运行，以完整report为准。不能把新选教师方案引用旧确认集成绩当作独立证据。
- **4096题同样的完整因素对照已部署等待：** `/memory/tableqa/runs/teacher-plan-factor-4096-20261115`，队列PID902199，冻结入口SHA256=`93fa7af59909d49b4134180229a35030caa9986555583df902a087cdc0873e85`，绑定规模队列884929及/proc启动时钟。只有三个规模数据集的训练、原表QA和固定链QA都CPU验收通过、GPU1空闲后，才加载4096题模型。当前waiting_for_scale_verified，不得称为已推理。它复用原512冻结训练助手，不伪造512验收状态来接受4096模型；不改GPU0训练或原GPU1的ec5版本。
- 最新本地323项：319通过、4项可选依赖跳过，日志 `runs/accuracy-plan-factor-v2-tests-20261115.log`；仅终态标志或某个数据集CPU未验收时均拒绝启动。历史服务器冻结源码仍是299项版本。


- **补做原开发计划因素对照：** 新目录 `/memory/tableqa/runs/teacher-plan-factor-512-20261115`，队列PID899408，冻结入口SHA256=`ec5e25ab9b8d163069e39dc318d9345e76d00b47bc3398ef0f49aeb65f4d251c`，GPU1运行。每集以同一512题微调3B、相同R2 QA提示分别回答既有R1／R2教师准备；不重采教师链、不看确认答案或分数、仅按完整开发集比较，计划600条QA记录及逐字CPU重放。原GPU0的4096训练保持不变；此因素对照没有新确认或test结论。
- 4096题训练冻结输入24文件已同步本地并逐一核验，`runs/accuracy-qa-scale-4096-20261115/frozen-inputs.zip` SHA256=`e22b201ec5c940a48d555a59b39d360db16d95df78ff6f1f182d8ee94804b918`。依赖源码为已归档5674文件快照，不改正在运行的代码。
- 最新本地321项：317通过、4项可选依赖跳过，日志 `runs/accuracy-plan-factor-tests-20261115.log`。后续候选比较与独立评价口径已记录在 `docs/accuracy-candidate-selection-20261115.md`；未完成对照不按零计入、不按旧确认调参。


- 用户已回复VPN「已连接」，GPU14连接恢复。原PID4034055／4041078／4049392／4089915均已退出；实际终态分别为repair_screen_and_confirmation_complete、official_qa_complete、verified、fixed_teacher_qa_verified，两卡原任务释放。不能继续沿用下文「等待／网络受阻」作为当前状态。
- 原修复、512题官方答案3B微调和接回教师链均完成。5674个源码、预测、训练及验收文件已同步本地逐一校验，`runs/accuracy-repair-goal-20261113/completed-512-artifacts-20261115.zip` SHA256=`00b16eb076d0280a7d12b7f83ceae55b8dd497a27653008bb993620a45d83994`。适配器实际权重保留GPU14，已检查有限张量、权重摘要、训练曝光及每集64步／2 epoch。
- 同教师链、同R2 QA提示的512题微调：原开发WikiTQ33%→55%、TabFact70%→73%、FeTaQA BLEU18.0422→26.3103；新保留集分别23%→38%、74%→74%、18.2132→23.9038。WikiTQ确认增益+15pp区间[+8,+22]pp，FeTaQA+5.6906区间[+2.5276,+10.7312]，TabFact无增益。没有正式test或多种子结论，事实一致性仍未人工审核。
- WikiTQ新保留集新增15正确中10来自原本失败恢复、5来自已完成但答错；开发新增22中17／5。原表QA的未适配R2基线0%主要是格式问题，不能吹成理解能力从零提升。原表QA微调后确认39%／75%／BLEU27.9023，只是诊断，不作默认回退。
- **4096题规模对照已实际启动：** `/memory/tableqa/runs/accuracy-qa-scale-4096-20261115`，队列PID884929，编排器 `scripts/run_accuracy_qa_scale.py` SHA256=`bc562ebf32040d070eb7b0c3f689feb4219bd7dbb55cf2c0b69641fdda24334f`。已确认真实训练5/512优化步、GPU0占用约22GiB；这是启动快照，继续时查实际PID／queue-status／日志。source依赖继续使用原228文件冻结包，不改旧源码、原512题或旧运行。
- 新试验只增加训练量512→4096，保留原512前缀；各集独立3B LoRA、seed42、lr1e-4、2epoch、rank32／alpha64、有效批次16、3584输入＋512生成。先只评价原开发原表QA以选epoch，再固定回接同教师链，CPU重放曝光、权重与消息。**不再次用旧保留集调参、不运行test、没有训练S1／S2链学生。** 每集预计512优化步，不能用冻结protocol的training_complete=false或队列已启动猜训练完成。
- 已核实排除既用300表及官方train后，WikiTQ只剩45张未见验证表，不得缩成45题后称为本方案的100表确认；TabFact／FeTaQA各仍可取100表但尚未冻结。下一轮独立评价须待方法及检查点冻结后安排。
- 本地最新319项检查：315通过、4可选依赖跳过，`runs/accuracy-scale-tests-20261115.log`；服务器冻结包仍是299项版本，不能混报。详细结果和后续口径见 `docs/accuracy-results-20261115.md`。

## 2026-11-13 历史状态与代码审计

- **主动目标已标记blocked，等待用户恢复校园VPN：** 同一网络阻塞连续三个目标回合复核，SSH均超时且本机缺少服务器内网路由；当前无法读取新确认集、训练及回接评测结果。没有终止或重启服务器任务，也没有将目标标成完成。用户回复连接恢复后，按新的阻塞审计周期先核对原进程及实际终态，再下载验收产物继续提分。审计记录 `runs/accuracy-repair-goal-20261113/network-blocked-audit.json`。

- **当前远程状态未能核实：** 最后成功查验时PID4034055仍存活，WikiTQ新保留集R1 QA100/100已完成，日志推进至TabFact R2计划89/100；B0等待器4041078、CPU验收等待器4049392及回接等待器4089915均存活。随后远程查询先遇自动授权审核超时，重试后两次SSH连接超时；本机原生IPv4路由仅剩本地／默认路由，aTrust无服务器内网路由。已请用户恢复校园VPN。不能将这些上次状态当作最新完成情况，不能推断远程训练已停或已完成，更不能重复启动。连接恢复后优先查原PID、全部状态与已生成报告。事实记录为 `runs/accuracy-repair-goal-20261113/remote-observation-unavailable.json`。

- **盲审导出追加修复（不改旧分数）：** 当前 `scripts/run_accuracy_study.py:blind_packet`原来遗漏标题且按行号直接取答案；现保留table_title／task／匿名生成状态，强制逐题顺序和覆盖完整，私有映射绑定样本／预测／准备哈希，并拒绝覆盖既有审核标签。100题FeTaQA开发审核包已生成在 `runs/accuracy-repair-goal-20261113/fetaqa-development-blind-review/reviewer/`，方法映射与来源单独放private。公开包SHA256=`7516b97b20c23f37fe4991762ffc6e7dc51a8bd660f7ce5280363d6bb51afd7d`，human_labels全为null，尚未完成人工事实审核。不能把材料就绪称为事实一致性通过。
- 最新本地316项：312通过、4项可选依赖跳过，日志 `runs/accuracy-blind-review-tests-20261113.log`。该改动只在工作树，不修改正在运行的228文件冻结源码或独立冻结入口。

- **4096题／集的CPU候选池已完成并独立验收，不是训练完成：** `official-qa-pool-4096-v2`共12288道来源，原512前缀逐字一致，三集分别1126／3471／3977张表。通过原 `data.adapt` 从完整官方11321／92283／7326条train重建比对，并重新核对全局评测隔离、真实tokenizer、监督目标和标签平衡。每epoch监督token为38526／28672／162203，最大输入3574／3569／3512。CPU准备PID4086294及验收PID4087758均已结束。16文件最终归档已同步本地核验，SHA256=`d4680f8cee33d86276ed99f2e7916804c6aff41881c9ee72cc4983a3d05a3089`。是否扩量仍需先看512题实际结果，不自动启动4096题训练。
- **3B适配器回接原教师链的对照已部署等待：** `pipeline-qa-sft`等待进程PID4089915，入口 `scripts/evaluate_accuracy_qa_pipeline.py` 的冻结SHA256=`747f33221c818d5964fbe80a7256a7ef41ec94bbb85cdd878c6381289a593cff`。绑定B0 CPU验收PID4049392及启动时钟，只在B0训练、完整验收、GPU空闲后执行。两组共享相同冻结教师准备和R2 QA提示，仅更换3B适配器；沿用B0原开发集已选epoch，不看管线或新保留集分数重选。计划1200条QA预测，全量保留失败，实际消息重放及官方判分；教师阶段成本复用，不能称新测端到端延迟。当前waiting_for_verified_b0，未评测、无新分数。
- 本地最新313项：309通过、4项可选依赖跳过，日志 `runs/accuracy-qa-pipeline-tests-20261113.log`。冻结推理包仍为299项版本，后续独立入口分别绑定自身SHA，不改运行中的source。

- **开发修复三集已完成，现跑新保留集：** FeTaQA baseline/R1/R2标准BLEU为15.2075/17.1639/18.0422；R2增益2.8347，95%区间[-1.1533,+7.1498]，跨0。R2完成QA91/100、9准备失败；R1为76完成、13准备失败、11QA失败。第三集200条新预测通过冻结源码重放，本地409文件归档SHA256=`5936433216c7e55fa1d4a15cd77e32126b67f58b77e563832b7c53bc7aa25845`。全600条逐题失败阶段汇总在 `runs/accuracy-repair-goal-20261113/development-all-three-failure-audit.json`。
- 新保留集候选已事前登记WikiTQ R1、TabFact R2、FeTaQA R2；前序队列PID4034055处于fresh_confirmation，不能据旧开发结果宣称采用。B0仍等待，未生成训练权重。
- 新增CPU候选池工具 `scripts/prepare_accuracy_qa_pool.py`，将原512官方训练来源逐字保留为前缀，按seed2058从完整train补到4096／集，排除三集所有900道已用评测题原表ID／指纹，真实tokenizer分别预检3584／512预算。仅准备数据，未决定或启动扩量训练。入口SHA256=`fc6dd5aeffc59ccfeb6676e620a2d0fcb29862abda2ffeea982c6769207ee400`。
- CPU首轮PID4083974已因服务器缺TabFact完整原始文件退出，保留 `official-qa-pool-4096` 部分产物及原日志。已从本地同步官方train原始文件13184个并逐一核对摘要，原始ZIP SHA256=`8e12a1b465013ece3a3e6944961098b4df52d954f32755427474364a845b227a`。新目录 `official-qa-pool-4096-v2` 的CPU进程PID4086294已启动，不混用首轮部分结果。不要改写推理source或512题B0冻结配置。
- 最新本地310项检查：306通过、4项可选依赖跳过；池工具的嵌套顺序、不同ID／重排表隔离、三种官方格式与既有适配器完全一致均通过。日志 `runs/accuracy-qa-pool-tests-20261113.log`。

- **最新已完成开发对照（不是确认或采用结果）：** 新修复队列WikiTQ baseline/R1/R2为37%/39%/33%，TabFact为67%/62%/70%；R1 WikiTQ相对旧基线+2pp区间[-4,+8]，R2 TabFact+3pp区间[-5,+11]，均跨0。400条新预测通过冻结源码独立重放，821文件已同步核验，归档 `runs/accuracy-repair-goal-20261113/development-first-two-verified.zip`，SHA256=`755540f04795feac70bbf3bf9b64e2c8414104c21d3ec6c71960de289b1575c6`。不要称为超过所有历史版本；先前ABC在同一开发集为41%/77%，旧确认才为28%/68%。
- WikiTQ R2的40个失败中，14个准备失败、26个QA失败（22个Expected JSON object、4个JSON解析错误）；不把格式转换当作正确答案。新400题失败来源复核在 `runs/accuracy-repair-goal-20261113/development-failure-audit.json`。当前工作树新增failure_stage/upstream_failure保留上游错误，避免Common preparation did not finish掩盖原始原因；未改运行中的冻结源码和旧计分。
- 当前本地307项检查：303通过、4项可选依赖跳过，日志 `runs/accuracy-failure-origin-tests-20261113.log`。服务器推理冻结版本仍为299项全通过。B0独立CPU验收等待PID4049392，冻结入口SHA256=`ae17bbca73466d9a22d03a4ee25fb70638fd76e43181f4d86f9db34cbc6ec579`；状态waiting_for_official_qa，尚未实际验收训练结果。B0冻结来源38文件归档已本地核验，`official-qa-sft/freeze-evidence.zip` SHA256=`fd688a1adb3c525dcdc498a0e888c4163c0b7e74055a5cfacf247e54cc016710`。

- **新任务已实际启动：** GPU14 `/memory/tableqa/runs/accuracy-repair-goal-20261113`，推理队列PID4034055，冻结源码228文件，上传ZIP SHA256=`e95f5ca1373b4c2e7306421a7a459ee85dd610c7087f98d7fbca7ea94d267e2a`。服务器299项检查全部通过。三个数据集各100张新保留表已冻结，排除本轮旧开发／旧确认和官方训练表。开发三集均已完成并独立重放，最新查验处于fresh_confirmation；全组新保留集与B0训练尚未完成。后续先看实际PID／progress／报告，不重复启动或改写source。
- **官方答案B0已就绪、尚未训练：** 新根目录下 `official-qa-sft/` 冻结每集512题，共1536道官方train来源；WikiTQ/TabFact/FeTaQA分别412/502/510张表，每epoch监督token为4972/3584/20281。它是完整原表QA容量对照，不是未经审核的教师链监督，也不是S1/S2。LoRA学习率1e-4、2 epoch、seed42，各集独立适配器，原开发集选两个epoch检查点，新保留集不参与选权重。
- B0等待进程PID4041078，状态为waiting_for_repair_inference，绑定前序PID4034055及/proc启动时钟1028686358。只有修复推理成功结束且GPU空闲后，才以CUDA_VISIBLE_DEVICES=0单卡启动训练。入口为 `official-qa-sft/entry/train_accuracy_qa.py`，SHA256=`4292ad068826e96c190b1cafdae3da73f8bf0cc203f76ecc9b53b7d5b53ff2e9`；入口及协议均冻结，不得覆盖。继续工作同时核对推理queue-status和B0 workflow-status。
- 当前本地全套307项：303通过、4项可选依赖跳过；新推理冻结包是299项服务器全通过版本，后续独立B0入口另外以自身SHA绑定。不能说已经训练或达标。B0结束后仍需独立重放QA实际消息、复算官方／标准指标、核对训练曝光与权重选择，再评估是否达到目标；仅workflow终态成功不足以完成主动目标。

- 用户已设主动目标：修复代码后尽量达到所给图片的平均水平。先优化WikiTQ、TabFact、FeTaQA并保持3B读出；已异步询问是否纳入HiTab和7B/8B，未答前按现有三集、3B优先推进。目标仍未达成，不得提前标记完成。
- 旧GPU14队列 `/memory/tableqa/runs/chapter3-accuracy-20261112` 已正常结束，PID3725541已退出，终态为 `inference_complete_training_gated`。确认集baseline/ABC：WikiTQ29%/28%，TabFact66%/68%，FeTaQA BLEU15.5779/16.1118；三项增益区间均跨0。没有新学生训练。最终4080文件归档已同步本地并核验，SHA256=`c10c544908074d87f1267d5b1f329a972c39b7d78d3048866f2977beadd3f784`。
- 原试采“0合格”是缺失审核的旧呈现，不能称实际质量0%。复算TabFact为14失败＋25答案错＋61待审（最多61%，达不到70%）；FeTaQA为26失败＋74待双人人工审核。当前根目录已区分失败／不匹配／待审，待审时qualified_rate=null并报告上下界，不自动批准训练。
- 已修复core.number的盲目删逗号及明确空格千分位／Unicode负号解析；保留单位、范围、脚注拒绝。固定候选执行反事实1579条恢复7条计划、涉及3题，未测新答案准确率。新增同列互斥等值筛选告警，仅告警，不硬拒绝或自动OR；旧冻结源码及旧分数未改。
- 代码与低分成因详见 `docs/accuracy-code-audit-20261113.md`，审计产物为 `runs/accuracy-code-audit-20261113-v3/`。确认集WikiTQ ABC100题：21输入超限、12其它准备失败、3QA格式失败、10空结果答错、26非空但答错、28正确。
- 图中2D-TPE65.70的模型标注与论文主表不符，且公开BLEU脚本使用字符序列并交换预测／参考。相同原表直答标准SacreBLEU25.18、兼容诊断51.09；这不是提分，不可用兼容分数冒充达标。
- 新提分入口 `scripts/run_accuracy_repair.py` 与 `tableqa/accuracy_repair.py`：R1数值修复＋保真数组；R2再改保守选行和单任务QA；新确认R0为修复后原提示。转换在CallLedger之前，保存真实可见数组。另冻结100表／集的新保留集，排除本轮旧开发、旧确认及官方训练表，不能再用已看过的旧确认集选择新方法。新队列计划目录 `/memory/tableqa/runs/accuracy-repair-goal-20261113`，启动状态须查实际PID与产物，不能将代码就绪当作已运行。

## 当前采用方案（优先于下文历史摘要设计）

- 2026-11-12 用户授权执行准确率提升计划，协议见 `docs/chapter3-accuracy-improvement.md`。新研究入口 `scripts/run_accuracy_study.py` 与 `scripts/run_accuracy_training.py`；A任务提示、AB加计划条件绑定、ABC再加错误码修复；direct仅诊断，不按答案选择回退。当前分数仍是旧开发基线，新增代码或队列启动不能当成提分证据。
- 本轮A与direct已实际完成并通过900条预测独立重放（含300条旧基线）：WikiTQ 37%/40%/33%，TabFact 67%/65%/60%，FeTaQA BLEU 15.2075/17.4554/25.1826，顺序为baseline/A/direct。仍属开发集；确认、学生训练和人类事实审核未完成。GPU14队列根目录为 `/memory/tableqa/runs/chapter3-accuracy-20261112`，冻结推理源码为该目录的 `source`，不得改写；完整说明见 `docs/chapter3-accuracy-progress.md`。
- 该队列本轮启动PID为3725541，继续工作先核对 `queue.pid`、实际进程和 `queue-status.json`，不要在模型切换的空闲间隔重复启动GPU任务。首阶段351文件归档已同步本地并核验；最新训练验证副本位于服务器 `validation-training-hardened`，287项检查全部通过，但不能据此称学生已经训练。

- 2026-11-12 用户决定暂不采用模型摘要版本。当前入口是 `scripts/run_selected_representation.py`，配置是 `configs/active_method.json`，明确禁止 `model` 表示。
- 按本轮冻结开发对照选择：WikiTQ、TabFact 使用程序模板文本（准确率 37%、67%），FeTaQA 使用关键行表格（BLEU 15.2075）。这是当前对照的观测选择，不代表跨历史模型的全局最高分，也不是正式 test 结论。
- 保留四类操作名称；本入口在公共表格准备完成后停止计划阶段，直接用模板或表格进入 QA，不进行模型摘要调用。prepare 使用原对照 32B，answer 使用原对照未微调 3B；不能称为学生蒸馏已经完成。
- 样本、策略和推理配置通过哈希绑定，准备失败保留在回答结果中；旧摘要源码、CLI 默认及运行产物保留用于复现。第四章不变。复现命令见 `docs/current-selected-method.md`。

更新日期：2026-11-12。本文记录项目定位、代码事实、用户最新设计意图与已核验产物。**最新设计意图和当前实现必须分开，不得把计划、回放测试或开发结果写成正式实验结论。**

## 一、项目定位与阅读顺序

本项目是单表结构化文本问答研究工程，Python 包名为 `tableqa`，发行包名为 `evidence-tableqa`。论文包含两章独立实验，两章分别采集教师轨迹、训练学生适配器和评测；可共用公开底座与执行基础设施，不混用两章监督数据或检查点。

| 章节 | 研究问题 | 数据与实验 |
|---|---|---|
| 第三章：条件校验与操作链蒸馏 | 教师能否生成题意完整、行域正确且可追溯的操作链；学生能否自主选择操作、生成参数并利用执行反馈 | WikiTQ 为主，TabFact、FeTaQA 为扩展；3.1 教师质量与误拒，3.2 学生蒸馏，3.3 分块与上下文管理 |
| 第四章：长表视图感知与代码化蒸馏 | 学生仅见局部样例时，能否按题意确定候选范围，在完整原表上执行查询，并按需探查与修订 | 独立使用 DataBench SemEval 完整表任务；4.1 长表主实验，4.2 探查与修复消融，4.3 候选范围配对诊断 |

阅读入口是[双章方案的复现章节](docs/thesis-method-experiment-plan.md#修订版实验入口与复现顺序)。随后核对实际 CLI、配置、根目录源码及产物元数据。README、早期实验文档和 `runs/` 冻结副本描述各自版本；命名或状态有冲突时，先结合最新用户要求与实际实现判断，不能直接沿用旧结论。

## 二、用户最新说明：行级摘要后再做 QA

### 2.1 已明确的设计意图

- 第三章公开操作池限定为 `Delete_unrelated_column`、`Groupby_or_sortby_column`、`Select_key_rows`、`Generate_key_rows_abstract` 四类。模型按需组合，可省略不必要类型或重复同一类型，不要求每类恰好执行一次。`fixed` 是另设的固定模板实验对照。
- 第四章继续使用现有长表查询计划，不统一替换为上述四类接口。
- 用户对 `Generate_key_rows_abstract` 的原意是：**以问题、表头及某一关键行的对应值为输入，生成该行的文本描述；保留各关键行的描述，供后续 QA 模块回答。** 它不应仅等同于最终答案读出或把最后答案润色一遍。
- 预期流程为：问题与原表 → 按需执行删列、分组／排序和关键行选择 → 逐行描述关键证据 → 问题与行级描述交给 QA → 最终答案。摘要阶段与回答阶段需要明确区分；后续 QA 不必定义成第五种表格操作。
- 用户的研究动机是通过文本显式表达表头和值的对应关系，降低模型理解表结构的负担。**信息保留更完整、回答更准确仍是待检验假设，不是现有实验已经证明的事实。**

### 2.2 当前实现：four-types-v2

| 环节 | 当前代码事实 | 验证边界 |
|---|---|---|
| 四类接口 | `operation_language.py` 严格解析四类名称与白名单参数；`Generate_key_rows_abstract` 映射内部 `abstract` 请求 | 旧 `four-types-v1` 终止读出显式保留，不得混训或改名迁移 |
| 表格准备 | `core.py` 执行删列、分组／排序与选行；`abstracts_ready` 与 `answered` 分离 | 准备结束后不能继续修改表格，尚无最终答案 |
| 行级摘要 | `row_abstracts.py` 默认每次只传问题、表头及一行值，覆盖全部关键行并保存来源 | 检查行完整性和字段／数值表面覆盖；不证明文字关系或单位语义正确 |
| 独立 QA | 输入只含问题、任务、标题及行级文本，不含原表结构化字段或参考答案 | QA 不属于第五种表格操作；最终答案仍需独立判分 |
| 监督与审计 | 全部阶段原输入／回复进入 `generation_trace`；编译 plan、row_abstracts、qa 三类阶段并精确重放 | 新版需要完整预测；失败回复不作为正确目标，成功修复保留实际反馈 |

详见[四类接口](docs/chapter3-four-operation-types.md)和[行级摘要与 QA](docs/chapter3-row-abstract-qa.md)。默认一行一摘要调用，`max_summary_calls=64` 包含摘要修复尝试，超限明确失败，不截断或漏行；所有阶段共享修复预算并计入调用、token 和耗时。空关键行跳过描述生成，再把显式空结果交给 QA。

### 2.3 已实现的约束与待检验假设

- 保存当前行 ID、列 ID、字段值、聚合语义和原单元格来源；null、空串、零和布尔值分别保留。摘要不传审计标签或未来答案。
- 单行描述禁止自行计算或作最高／唯一等跨行结论；统计仍由程序执行。字段覆盖只能作机械检查，自然语言事实一致性仍需审核。
- 在同一批关键行、同一 QA 底座及相同预算下，比较关键行表格、程序模板逐行陈述、模型生成的行级描述。首轮100表dev对照已完成，表格／模板／模型摘要准确率为35%／37%／18%；摘要完整的42题中模型与表格均为42.86%，未取得提分证据。详见[开发结果](docs/chapter3-representation-development-results.md)。
- 上述对照作为第三章已有实验中的模块消融，不增加独立实验大组；“转成文本”本身不能直接声称为原创贡献。

## 三、代码导航

下表未写目录的 Python 文件均位于 `tableqa/`。修改当前实现时编辑根目录源码，不修改历史运行的冻结代码。

| 位置 | 职责 |
|---|---|
| `cli.py`、`thesis.py`、`experiments.py` | 通用 CLI、双章专用 CLI、实验规格和推理设置；`manifest` 只生成规格，不自动开跑 |
| `operation_language.py` | 第三章 v2／v1 四类协议、参数白名单与原子执行表示之间的转换 |
| `row_abstracts.py` | v2 逐行文本、独立 QA、阶段成本、失败留存、字段检查及后处理精确重放；preparation_only 返回 prepared，不能当完整轨迹入池 |
| `representation.py` | 开发集三组表示消融、公共关键行、独立摘要／QA成本与盲审输入 |
| `core.py` | 表状态、稳定坐标、数值解析、算子执行、读写依赖与证据来源 |
| `inference.py`、`models.py` | 模型可见输入、生成—检查—执行—修复循环；本地、API、回放及缓存后端 |
| `contracts.py`、`chapter3.py` | 条件绑定、输入行域校验、教师对照、二阶复核、过程审核和分块比较 |
| `distillation.py`、`optimization.py` | 轨迹重放、保守压缩、反馈边界、固定分块与状态成本分块、监督记录 |
| `training.py`、`curriculum.py` | 单卡 LoRA、损失掩码、梯度累积、实际曝光与冻结训练预算／课程记录 |
| `data.py`、`serialization.py`、`tuning.py` | 数据适配、表指纹、划分与泄露检查、无损表示候选、开发队列选择 |
| `longtable.py`、`chapter4.py` | 局部视图、完整表 SQLite 查询、探查、修复、监督重放、长短表与配对报告 |
| `evaluation.py`、`analysis.py`、`reporting.py` | 诊断与正式分数对齐、失败保留、配对分析、评测导出及报告 |
| `review.py`、`quality.py`、`mechanisms.py`、`protocols.py` | 双人审核及哈希绑定、轨迹质量筛选、错误机制、训练预算和扰动协议 |
| `quantities.py`、`semantic_columns.py` | 历史实验的数量转换与来源字符跨度抽取；不得作为新版第五种操作混入 |
| `recovery.py`、`chain_of_table.py` | 失败后答案回退、固定上游 Chain-of-Table 的适配与核验；均有独立研究边界 |
| `configs/`、`scripts/`、`tests/` | 模型／训练配置、部署与历史实验脚本、标准库 unittest 测试 |
| `docs/`、`runs/` | 方法与协议文档、开发记录；原始产物、配置、日志及冻结代码副本 |

## 四、运行、配置与验证

Python 要求 3.10+。核心执行与回放使用标准库；训练安装 `.[train]`，自由文本指标安装 `.[metrics]`，DataBench 数据与官方判分安装 `.[databench]`。正式 GPU 环境另存实际依赖锁定记录。

```bash
python -m unittest discover -s tests -v
python -m unittest discover -s tests -p test_operation_language.py -v
python -m unittest discover -s tests -p test_row_abstract_qa.py -v
python -m unittest discover -s tests -p test_thesis_experiments.py -v
python -m tableqa demo --output runs/新的独立目录
python -m tableqa --help
python -m tableqa.thesis --help
```

- `demo` 使用合成表和 `ReplayModel`，不代表模型学习或真实问答准确率。输出使用独立目录，保留既有运行。
- 通用流程为 `adapt → audit → predict → build-records → train → predict → report`；双章专用入口为 `python -m tableqa.thesis`。
- 通用 `predict` 配置包含 `model_config`、`mode`、`settings`；双章专用 `--config` 直接接受模型后端参数。配置说明见 [configs/README.md](configs/README.md)。
- 第三章 `declare3`、`predict3`、通用 `predict` 和 `build-records` CLI 默认使用 `four-types-v2`，样例教师与学生预测配置也已登记。旧原子回放显式选择 `atomic-v6`。
- 为兼容历史脚本，低层库 `Settings`、`system_prompt`、`build_records`、`state_cost_partition` 仍保留原子缺省；直接调用库启动新版实验时必须显式传 `operation_protocol="four-types-v2"`。`teacher_prediction` 默认四类协议。
- 配置中的适配器路径必须指向实际训练产物。更改协议配置不会使旧适配器自动学会新接口。
- 最新本地全量检查267项：263通过、4项可选依赖跳过；GPU14修订审计源码267项：265通过、2跳过；原主实验冻结源码266项：264通过、2跳过。24项v2行摘要和19项v1历史回归保留，新增6项表示消融检查及1项后续成本核对检查。当前日志为 `runs/chapter3-representation-dev-20261112/full-suite-with-analysis.log` 与服务器 `server-tests-fidelity-v2.log`。此前260项为行级QA工程验收、236项为v1，均保留。

## 五、数据、执行与训练约定

- 规范样本保留 `dataset`、`id`、`split`、`table_id`、`task`、`question`、`reference`、`table`。原表为 `headers` 和二维 `rows`。跨任务按 `(dataset, id)` 对齐；DataBench 发布的 dev 在本地记为 `validation`。
- 使用稳定的 `c0`、`r0` 等内部 ID，重复表头保留不同列 ID。保留原始值和来源坐标，区分空值、零与解析失败。
- 模型选择操作、顺序和参数；程序校验并执行白名单 JSON。当前第三章 `operation_chain` 保存公开四类名称；`operations`、trace 和 `candidate_hash` 绑定底层实际执行算子。准备操作的映射逐项一一对应；v2 的摘要请求不含最终答案，行级文本与 QA 保存在完整预测和独立阶段记录中。
- `derive` 不属于当前四类接口；迁移旧轨迹时不得改名混入，也不得先删除不支持动作再冒充兼容。CLI 将拒绝原因写入 `.filter.json` 的 `protocol_rejections`，记录保存源协议和候选哈希。
- 块执行成功后提交，失败保留原状态，并使用有限修复预算；修复反馈有长度上限，不反复追加完整失败输出。探查使用独立 `probe_1` 等 ID。
- 参考答案仅在判分与监督侧使用；人工标签和教师未来步骤不得进入推理输入。行级摘要输入也不得包含参考答案。生成答案正确不等于过程正确。
- 教师训练轨迹来自 train；dev 用于开发、选择与冻结；test 用于正式评测。跨划分同时检查表 ID、表指纹和规范化题面，配对变体同样检查。
- FeTaQA 操作链监督要求独立双人审核，并绑定样本、预测与操作哈希。AI 双审不冒充真人审核，不自动绕过训练批准条件；普通官方答案监督和事实审核分开。
- 训练、推理共用提示与操作版本；检查 prompt、padding、EOS 的损失边界及超长样本。v2 目标不得与 v1、旧原子目标或协议不明记录混训；第四章保持独立查询记录。
- 沿用修复后的单卡梯度累积实现，登记真实监督 token、来源覆盖、重复曝光、有效批次及优化步数。同来源和近似监督 token 是两种控制，分别报告。历史问题见[梯度累积修复](docs/gradient-accumulation-fix.md)。

## 六、第三章实验口径

| 实验 | 对照与入口 | 关键判据 |
|---|---|---|
| 3.1 教师质量与误拒 | `declare3`；`predict3 fixed/dynamic/conditions/row_domains/no_repair`；`audit3`；触发后二阶 `llm_review` | 答案准确率、条件遗漏、行域错误、证据支持、误拒；审核覆盖完整，合法复杂解法进入分母 |
| 3.2 学生蒸馏 | B0 答案、B2 完整逐步、B3 条件保留压缩；共同来源与近似监督 token 两类对照；`student3` | 在未见题目检查答案、操作选择、参数和条件保留；摘要语义调整后重新编译监督 |
| 3.3 分块与上下文 | 同一压缩链下比较 B3 逐步、B5 固定与状态成本分块；`partition3`、`student3` | 先确认标签边界有意义地不同，再测准确度、调用、延迟、截断与错误传播 |

- 条件声明按题面引文、绑定操作和实际输入行域检查，未解析部分保留 `unverified`，不把校验通过等同于完整理解题意。
- `audit3` 以审核确认合法的首候选为误拒率分母。开发误拒率严格大于 5% 时启动二阶复核对照；5% 是触发阈值，不是自动达标或正确性的保证。仅复核题意／行域拦截且仍可执行的计划，比较误拒、错误放行和额外成本，正式测试前冻结配置。
- 缺失审核、没有生成候选和执行失败分别报告；不静默删掉困难样本来提高指标。
- 历史 192 条弱筛选轨迹中状态分块代理成本仅降低约 0.23%。该值不是实际 GPU 提速；准确率保持、截断减少与错误传播减少各自由对应指标支持。
- A2 固定四步和 A3 动态链是适配基线，不冒充原版 Chain-of-Table。上游版本与差异见[复现核验](docs/chain-of-table-reproduction-audit.md)。

## 七、第四章协议与实验口径

- `prepare4` 固定 DataBench 版本和完整表指纹；`predict4` 采集／推理，`records4` 按学生可见状态重放，`repair4` 从训练题的真实学生失败生成修订。
- 视图标记 `coverage: sample`，最多 8 列、16 行、2048 token。视图外没有出现的类别不代表原表不存在。模型仅输出受限计划，执行器编译参数化查询，在完整原表上计算。
- L0 为固定视图答案监督，L1 为原始 3B 计划生成且不训练；L2 增加计划与读出蒸馏，L3 学习视图，L4 增加按需探查与修复。L4 最多五次模型调用，探查结果不赋予缩小开放候选范围的权限。
- 当前结果读出支持 scalar/list、exists/empty 及受限数值断言；计数结果可与结构常数 0/1 比较。MIN/MAX 保留布尔类型，SUM/MEAN(bool) 返回计数／比例。范围规则保持独立校验。

| 实验 | 报告要求 |
|---|---|
| 4.1 长表主实验 `main4` | L0–L4 单表报告全量、短表、长表准确率与各子组样本数；按统一 tokenizer／模板，完整输入超过 3584 token 归入长表（4096 总预算预留 512 生成）。以 L2 为参照，按原表配对 bootstrap 估计 L3/L4 的“长表增益减短表增益”，95% 区间下界大于零才主张长表收益更大 |
| 4.2 探查与修复 `cost4` | 分别关闭探查、替换通用反馈、移除修复训练，保持相同重试预算；单列 CPU SQLite 导入、探查扫描、查询执行、模型推理与端到端 P50/P95，注明行数和缓存状态；Parquet 读取与库内计时分开解释 |
| 4.3 配对诊断 `diagnose4` | `view_swap`、`hidden_answer`、`scope_swap`；仅 dev 试构造并冻结规则，仅 test 正式报告；排查与 train/dev 的表 ID、指纹及重复题，审核答案和合法范围；对同一首次计划离线开关范围规则，区分学生计划与执行器拦截的贡献 |

## 八、已核验进度与结果边界

### 8.1 第三章开发审核

- 用户授权的两名独立 AI 审核员已审完 94 个不同首候选、55 道不同题；四个布尔字段完整。79 个候选四字段一致，15 个分歧经复核裁决；合法性一致率 97.87%。指定提交表 `review-template.jsonl` 已填，原空白表另存。
- 冻结旧原子协议下，conditions 和 row_domains 都有 17/20 个合法候选被误拒，即 85%。该分母来自合并三任务的 AI 开发审核，不能当作 WikiTQ 正式分数或真人误拒率。**9/60 和 39/60 是执行成功数，不是答案准确率。**
- 已修复执行默认参数未规范化导致的指纹差异。同首候选离线重执行中，conditions 误拒由 17/20 降至 8/20，错误放行由 6/31 增至 10/31；row_domains 因声明问题仍为 17/20。声明仍有实体绑定错误、严格匹配误伤等价解法、筛选前后行域混淆。
- 另一次独立真实 32B 二阶复核只检查旧 row_domains 的 27 个可执行语义拦截候选，恢复 10 个合法计划并新增 2 个错误放行：误拒 17/20 → 7/20（35%），错放 6/31 → 8/31（25.81%）。共 20090 输入 token、135 输出 token、28.60 秒生成耗时，不含加载。
- 默认参数修复与二阶复核是独立对照，组合效果尚未测量；真实二阶结果 `fixture_only=false`，全放行／全拒绝 fixture 只验证连接。以上均非新版行级摘要系统或新一轮端到端测试成绩。

### 8.2 第三章 v2 行级摘要接线（2026-11-12）

- 已实现表格准备、逐行文本证据与独立QA；完整本地检查260项，256通过、4可选依赖跳过。新默认four-types-v2，旧v1显式保留。
- 真实32B、双A40、BF16、无响应缓存，在两道合成题上做三轮独立冻结试跑：首轮0/2（数值句末标点被误拒），第二轮1/2（QA裸数组格式失败），第三轮2/2。前两轮源码和全部失败保留；仅修正数值token边界与QA格式提示，没有放宽行覆盖或答案格式校验。
- 第三轮7次调用，输入2764、输出348 token，模型调用46.04秒，不含加载；不是性能基准。14条合成监督按plan=9、row_abstracts=3、qa=2分阶段，真实3B tokenizer前缀一致、最长完整序列904 token。不能加入正式训练池，也不作为正式数据集分数。
- 三轮均按各自冻结源码完成独立CPU重放与监督精确重建。该阶段归档142个文件已逐一核对摘要，归档时本地源码与第三轮一致。后续加入preparation_only及表示消融，答案实验以source-complete冻结，随后修订的离线审计以source-fidelity-v2冻结。100表dev对照已完成，新版学生训练和正式test仍未开展。

### 8.3 第三章开发表示消融（已完成）

- 用户本轮目标是固定关键行的table／template／model三组dev对照。已完成100题、三组各100条预测、官方判分、区间、成本、AI事实诊断和独立验收。详细数据与限定见[开发结果](docs/chapter3-representation-development-results.md)，冻结设计见[协议](docs/chapter3-representation-development.md)。
- 官方WikiTQ提交7d455a5a707b96341ef72aff9428749d443d8aa9的split-1 dev共2810题、346张表；seed=2052每表哈希选一题，294张表符合初始3584输入预算、52张超限，从中冻结100张不同内容表。samples摘要c59e636c4875dd6d0827cc006194ab78d53414e24da2174b9bcf6c064345c6b5。选题不用答案，所有失败保留。
- 32B BF16生成公共准备及模型摘要，同一未适配3B执行三组QA。准备成功81题；表格35/100、模板37/100、模型摘要18/100。模型减表格为−17个百分点，原表配对95%区间[−26,−8]；减模板为−19个百分点，区间[−28,−11]。模板减表格为+2个百分点，补充区间[−3,+8]，不能说模板已证明更准。
- 模型摘要完整42题中三组分别18/42、20/42、18/42。模型减表格区间[−11.90,+11.90]个百分点；该条件子组不替代全部100题。61题最终只有一条关键行，多行收益仍缺证据。
- 80次摘要拒绝均为SUMMARY_FIELD，涵盖逐字表头、换行、大小写、值改写等。66个不同被拒行级文本候选的主助手AI复核为53个基本保留字段事实、4个缺少字段支持／空值区别问题、9个不确定，涉及42题；这不是人工计划误拒率，不可据此改分或声称恢复准确率。
- 170条源行、366个字段中，通过逐行检查的摘要有53条／125字段，含最终失败题的2条前缀；真正进入QA为51条／121字段。模型完整42题含8题空结果。机械100%表面覆盖不证明语义忠实。
- 平均阶段耗时合计为18.406／18.413／24.317秒，平均调用2.05／2.06／2.96；该量排除加载、模型切换和调度，是阶段求和，不是连续在线端到端时延。推理实际只计算一次公共前缀，共465次调用、289511输入、19373输出token，2482.49秒生成耗时。
- 原AI审计223项虽然8/8合成校准通过，却把单行不能回答全题误当作忠实性错误，模板56/170、模型16/53的原告警不作事实错误率使用。已修复根目录审计器：完全隔离题面，允许保真改写，拒绝占位问题理由；旧源码／回复保留。
- 独立source-fidelity-v2重审同一批223条文本，模板0/170告警、模型2/53缺少字段支持告警；17项校准16通过，漏检空串写null，所以AI_metric_use_qualified=false，不能称验证过的事实错误率。全部223+17项CPU重放通过，原300条预测及分数未改。
- 主助手另复核全部53条已接受模型文本：46条字段事实保留、2条缺少给定字段支持、5条不确定；这次已见旧审计问题，不能称独立双盲／真人标签。两条明确来源支持问题是新增2011及唯一性、新增last team的跨行时序判断。
- 主实验冻结source-complete，包摘要0bc3576632d96cdf179b65baa742bdbe804b6f6fc2eb329c1e956e8f25c4236c；主归档1297文件摘要a5a8584b310437ebf5a1106555141cff19ab8388f1d15f23784564b57c8db469。修订审计source-fidelity-v2，包摘要1abc63ac0e6a88b09afe47547495e8c8a64f20c2a6fdc8dad5d8357578df96a7；修订归档416文件摘要39a0d67e5ced96b73fc075d39c8e9a7a6cd5ff37f553d0e0a8fb1fd7df901c16。两包均下载本地逐文件核验。
- 已独立恢复100题准备、300条预测、465次推理调用，并重算官方评分与报告；修订审计另核对240项可见输入及回复。当前tableqa模块与修订审计冻结模块一致；推理函数与原答案实验相同，仅离线审计更改。
- 主队列3627082、等待验收3630030、修订审计3648926均已退出，GPU已释放。继续时先查本地 `runs/chapter3-representation-dev-20261112/` 完整产物，不重复加载模型。
- 开发采用门槛未通过，当前决定是保留表格／模板基线，先修订逐字校验的等价判定再冻结验证；本轮没有启动大规模训练，也不表示所有行级文本化方法无效。

### 8.4 第四章教师扩大采集

| 冻结版本 | 尝试题数 | 执行且一致重放 | 全部尝试可重放率 | 官方答案合格的不同来源题 | 监督记录 |
|---|---:|---:|---:|---:|---:|
| v4 | 200 | 114 | 57.0% | 77 | 233 |
| v5 | 200 | 133 | 66.5% | 92 | 276 |
| v6 | 200 | 158 | 79.0% | 114 | 346 |

- 三版是同一批 200 道 train 题、20 张原表上的开发修订，不是 600 道不同题；不能把多版本来源数相加。完整候选清单为 500 道 train 题、49 张表。
- v6 全部 200 题已经独立 CPU 重验来源、表指纹、每步可见消息、状态重放、官方答案和监督记录；执行成功子集重放一致率为 100%，全部尝试分母上的可重放率为 79%。
- 114 道合格来源题产生 346 条记录：view=114、plan=118、read=114。仅 4 道合格题使用探查，2 道包含成功修复，不能据此认为探查与修复监督已经充分。
- 用固定真实 3B tokenizer 检查全部记录，最长完整序列为 2463 token，提示前缀一致，无截断。合格依据是受限执行、官方答案匹配与精确重放，尚无真人语义审核。
- v6 达到本轮采集数量与重放率门槛，尚不等于 L0–L4 学生主实验完成。学生数据需按各组在线可见状态分别编译／采集，核对共同来源与阶段覆盖；不能仅给 L4 记录改组名。

## 九、证据与产物索引

`runs/` 被 Git 忽略。下表路径在本地项目中保存；服务器运行目录通常位于 `/memory/tableqa/runs/`。按产物中的版本解释结果。

| 路径 | 用途 |
|---|---|
| `runs/chapter3-four-types-20261112/implementation-verification.json` | 四类接口源码摘要、236 项检查与实现范围 |
| `runs/chapter3-four-types-20261112/full-suite-verified.log` | v1 历史测试日志 |
| `runs/chapter3-row-qa-20261112/full-suite-final.log` | 行级QA工程阶段260项历史检查日志 |
| `runs/chapter3-representation-dev-20261112/completion-report.md` | 100表开发对照完整结果与采用决策 |
| 同目录 `final-representation-verified.zip`、`final-fidelity-v2-verified.zip` | 1297文件主归档与416文件审计修订归档，均已逐文件校验 |
| 同目录 `final-study-summary.json`、`completion-audit.json` | 汇总、实验范围、代价与逐项完成验收 |
| 同目录 `accepted-summary-primary-AI-review.jsonl`、`rejected-summary-primary-AI-review.jsonl` | 全部53条已接受行文本及66个被拒候选的AI定性复核 |
| `runs/chapter3-row-qa-20261112/completion-report.md` | v2 实现、三轮真实接线、失败原因及能力边界 |
| `runs/chapter3-row-qa-20261112/final-rowqa-verified.zip` | 三轮冻结源码和原始运行；142个文件，SHA256=e79c946de1f95869bf55c4f35aacb73bd65de434e4eed3091bb670d000684aad |
| 对应解压目录的 `cpu-verification.json`、`smoke-3/report.json` | 分版本CPU重放与最终两题真实合成接线结果 |
| `runs/chapter3-four-types-20261112/demo/`、`operation-examples.json` | 合成闭环及五个真实执行器示例；模型输出为回放 |
| `runs/thesis-20261111-acceptance/chapter3-review/` | 94 个候选原题材料、两份独立 AI 判断、裁决、误拒与分任务报告 |
| 上述目录的 `default-normalization-summary.json` | 默认参数修复的同候选离线对照 |
| `runs/chapter3-second-stage-20261111/real-review/` | 真实二阶复核回复、成本、完整覆盖率重算及报告 |
| `runs/chapter3-second-stage-20261111/final-second-stage-verified.zip` | 105 个经逐文件摘要校验的二阶源码与运行文件 |
| `runs/chapter4-scale-20261111/scale-progress.md` | v4–v6 汇总与协议修订依据 |
| `runs/chapter4-scale-20261111/final-v4-verified.zip` | v4 完整源码与结果，404 个已校验文件 |
| `runs/chapter4-scale-v5-20261111/final-v5-verified.zip` | v5 完整源码与结果，406 个已校验文件 |
| `runs/chapter4-scale-v6-20261111/final-v6-verified.zip` | v6 完整源码与结果，415 个已校验文件 |
| v6 解压目录 `final-v6-verified/run/` | 合格轨迹、346 条记录、`training-record-budget.json` 及 `verification-1794392382438133649/report.json` |
| `runs/thesis-20261111-acceptance/goal-completion-report.md`、`goal-completion-audit.json` | 本轮扩大采集与 AI 双审的汇总和 34 项验收 |
| `runs/thesis-20261111-acceptance/final-completion-evidence.zip` | 完成时审核、报告与代码快照；与随后修改的根目录区分 |

## 十、服务器与版本管理

- GPU12 是历史试跑环境；双章方案使用 GPU14，账户 `fzus`，项目工作盘 `/memory/tableqa`。教师为两张 A40 上的 Qwen2.5-32B BF16，学生为单张 A40 上的独立 3B LoRA。开跑前执行 `bash scripts/preflight.sh`，检查 GPU、互联、内存、磁盘、BF16 和依赖。
- 固定模型路径为 `/memory/tableqa/models/Qwen2.5-32B-Instruct-5ede1c97` 与 `/memory/tableqa/models/Qwen2.5-3B-Instruct-aa8e7253`；完整模型提交以运行配置为准。模型、数据、缓存、临时文件与检查点放在有权限的项目目录。
- v6 服务器运行目录为 `/memory/tableqa/runs/chapter4-scale-v6-20261111`，冻结源码为 `/memory/tableqa/runs/20261111-acceptance/source-plan-v6`；完整源码摘要为 `dd70ccdb0885f6df24f501dc617377ec7a0579892d339cf0a8e0c3e1374ed89e`。根目录新增第三章协议后，不再与该完整包摘要相同。
- 已归档 GPU14 环境为 Python 3.10.19、torch 2.5.1+cu124、transformers 4.57.5、peft 0.13.2、accelerate 1.12.0、databench-eval 4.0.1。`requirements-server.txt` 是较早候选版本，不是该运行的实际锁定文件。
- `scripts/server/`、早期 source-v2/source-v3 和 [源码同步记录](docs/github-server-source-sync.md) 各有固定历史路径，不能直接视为最新协议启动器。历史队列的进程、锁、进度与日志须结合检查，不能因脚本存在就认为任务在运行。
- 2026-11-11 归档时采集、CPU 验收和二阶复核已经退出；再次开跑先核对实际 PID、启动时钟与 GPU 状态，不以旧状态推断当前空闲。服务器 Conda 曾缺少 `os.pidfd_open`，历史等待脚本使用 PID 与 `/proc` 启动时钟联合判断。
- GitHub 仓库为 [coderyxing/table_qa](https://github.com/coderyxing/table_qa)。最近一次已核实推送为 main 上的 `617a54e`；随后四类接口及v2行级摘要修改仍是本地未提交内容，继续操作前重新检查 Git 状态，不能把旧推送当作新版已发布。
- `data/`、`runs/`、`models/`、`.env` 被忽略。API 密钥从 `TABLEQA_API_KEY` 或配置指定的环境变量读取，不写入源码、文档、日志和 Git。

## 十一、判分与结论使用

- 所有冻结评测题都进入分母，包含解析失败、上下文超限和执行失败；不能靠快速失败或过滤困难样本宣称准确率／速度提升。
- WikiTQ 内置匹配只用于诊断；正式使用 `scripts/evaluate_wtq_official.py` 和作者 v1.0.2 算法的 Python3 语法端口，保存原评测器、输入及分数哈希。TabFact 用标签准确率，DataBench 用 `databench-eval`。
- FeTaQA 的 BLEU、ROUGE、token-F1 与人工事实一致性分开，不把文本相似度当作事实正确。详见[分析与审核协议](docs/analysis-protocol.md)。
- 公平计时固定硬件、精度、上下文、后端和种子，预热后禁用响应缓存，保存 token、调用、失败及 P50/P95；各项耗时不重复累计修复成本。
- 正式核心对照按多个种子运行，样本／原表重采样区间与训练种子方差分别报告。长表收益更大是待检验假设，按实际效应和区间陈述。
- 明确区分工程回放、预实验、开发诊断与正式测试；历史 GPU12 模型和旧成绩不能作为本版双章正式训练已完成的证据。

## 十二、当前优先后续工作

1. 100表dev表示消融已经完成，当前不支持模型摘要提分。后续修订摘要的表头／值等价判定，保留空值区别、来源绑定和新增事实检查；另立开发配置复测，再决定扩大采集和训练。不能将本轮AI复核直接当作恢复后的端到端成绩。
2. 修订第三章条件声明的实体绑定与输入行域；在 dev 上复测误拒、错误放行及成本，再冻结正式配置。
3. 第四章按 L0/L2/L3/L4 各自可见状态构建学生记录，核对共同来源和预算；L1 不训练。先单种子验证训练、适配器加载和 dev 推理闭环。
4. 用初版第四章学生在 train 上采集真实失败，经教师同状态修订后补充修复监督；核查探查场景覆盖，再开展消融。
5. 配置稳定后再完成第三章蒸馏与分块对照、第四章主实验和配对诊断，并按冻结方案开展正式多种子测试。

本轮已完成v2工程、两题真实合成接线及100表真实dev表示对照；新版学生训练、正式test及未执行的后续实验继续按实际产物登记。

## 2026-11-12 TabFact／FeTaQA扩展（已完成）

- 用户要求在另两个数据集复跑相同表示对照。两套均冻结100道validation题、100张不同内容表，排除官方train表ID与内容指纹，不使用标签或分数选题；种子2052、3584输入＋512生成、1次修复、四类操作及严格摘要校验均沿用WikiTQ。
- TabFact固定提交2ab782ba42b5808076ac91fec846473aa5315a79，12792道dev题／1696表，1658张表通过排重与预算检查。FeTaQA固定提交bbc441be807212d736c8c35a18146b530dde11d0，1001道dev题／992表，921表通过。各取哈希排序前100表。
- 32B公共计划／摘要与同一3B三组QA，按数据集和阶段顺序运行。TabFact用标签准确率和10000次配对bootstrap；FeTaQA用语料SacreBLEU、宏平均ROUGE及1000次重新计算语料BLEU的配对bootstrap。FeTaQA未有人类事实标签，不把相似度称事实正确率，不批准为训练监督。
- 运行根目录/memory/tableqa/runs/chapter3-representation-extensions-20261112，冻结源码source；主队列PID3679092，初始TabFact教师子进程3679099。两者已确认运行，进度以后续真实进程及各dataset/progress.json为准，不据此条推断完成。
- 独立.venv继承已有PyTorch／Transformers，新增sacrebleu2.4.3和rouge-score0.1.2。初次全检出现MKL符号加载错误，旧日志保留；进程环境MKL_THREADING_LAYER=GNU后完整检查通过，不修改旧实验环境。
- 入口scripts/run_representation_extensions.py；teacher、qa、report、verify各阶段绑定样本、源码、原数据摘要和配置。after-exit.py按PID启动时钟等待队列，验证两套verification.json后生成comparison-summary.md及final-extensions-verified.zip。
- 本地runs/chapter3-representation-extensions-20261112/progress-local.json和两套protocol.json保存续查入口。完成后必须核对全部600条预测、失败分母、评分／区间、CPU重放和归档摘要，再报告实际效果。两套已完成并验收，各300条预测完整重放、报告重算通过；主队列和归档进程已退出，GPU已释放。

- 扩展最终结果：TabFact表格／模板／模型准确率64%／67%／46%；FeTaQA BLEU15.21／14.43／0.15，ROUGE-L0.3276／0.3206／0.0744。FeTaQA模型组81题失败，不能把BLEU当事实正确率；没有事实标注金标准。
- TabFact摘要完整61题中三组为77.05%／80.33%／75.41%；FeTaQA摘要完整33题中BLEU9.38／8.76／10.04但ROUGE-L模型更低，未取得一致收益证据。
- 完整结论见[扩展结果](docs/chapter3-representation-extension-results.md)。归档1030个文件已下载逐一校验，SHA256=5d5ce00bbe3d028e2e9d3b21ee543dd0ea1a59a07846f76c9bd178c77aa371a8。沿用全部100题失败分母，未通过重新选择题目或事后放行摘要改分。

## TabFact 范围检查、析因和新样本验证收口（2026-12-10）

`tableqa/evidence_scope.py` 在独立证据交付入口按显式声明的原表行列逐单元格校验，缺失标记 insufficient_scope 并回退，支持可选范围元数据。六组范围敏感合成对、并列、子域和错误值等 5 项测试通过。八道既有开发题全部正确识别范围不足，补全后均覆盖声明范围。五组真实析因为原证据 5/8、只补行 3/8、只补列 5/8、行列都补 3/8、全表 3/8，共九次新增模型调用。只有列的提示与原证据在这八题逐字相同，列效应无可辨识对照。报告 `runs/clause-collection-server-ready-20261203/prefix100-training-handoff-20261208/seed42-scope-factorial-report.json`。

对官方验证集按不使用标签的预设规则选出 7 份新表题，审阅题面和表头后冻结 6 份适用范围及 1 份不触发对照，再运行相同 B0 检查点。触发 5/7，原方案和回退均为 3/7，1 道转对、1 道转错，配对 95% CI [−42.9, +42.9] 个百分点。未达到析因正信号及新样本净增门槛，按计划收口。保留独立入口的回退安全网、合成数据和失败档案（23 个真实案例、27 条观察）。归档 `runs/clause-collection-server-ready-20261203/prefix100-training-handoff-20261208/seed42-scope-holdout/verified.json` 和 `runs/clause-collection-server-ready-20261203/prefix100-training-handoff-20261208/tabfact-failure-library.json`。原两条管线保持冻结。

## TabFact 全表比较证据对照完成（2026-12-10）

先按原开发题面和表头人工锁定 10 道全表比较题。其中 8 道准备失败或交付时缺少原始比较行，2 道已覆盖全体原行。其余 92 题沿用原结果。使用已归档的同一 B0 第 15 步全表回答，对 8 道逐条核对 QA 提示与 token、重放评分，无新增模型调用。合成反例中，仅改变对手速度即可翻转命题真假；只保留目标行会得到相同证据，恢复比较行可保留区别。开发对照中 8 道由 5/8 变为 3/8，1 道转对、3 道转错；100 道由 69/100 变为 67/100，配对区间为 −6 至 +2 个百分点。全表输入恢复了比较范围，也增加了其他列和单元格，无法独立估计补行的影响。本轮未达到净收益，保留诊断结论。入口 `scripts/audit_tabfact_comparison_evidence.py`，归档 `runs/clause-collection-server-ready-20261203/prefix100-training-handoff-20261208/seed42-comparison-evidence-audit.json`。

## TabFact 数值规划定向重试完成（2026-12-10）

独立试验入口 `scripts/run_tabfact_numeric_retry.py` 复用冻结 B0 第 15 步，对原开发准备失败且首轮数值歧义的 3 题重放原首轮，新增 3 次规划重试与 1 次问答。准备成功由 0/3 变为 1/3，答案答对仍 0/3，原开发合成分仍 69/100。成功执行的一题只筛显示值 92.209 mph，所得证据缺少判断全表最低速的比较范围；其余两题仍遇到比赛记号和 par 数值歧义。逐题轨迹重放通过，数值相关现有测试 17/17 通过。归档 `runs/clause-collection-server-ready-20261203/prefix100-training-handoff-20261208/seed42-numeric-retry-pilot-report.json`。该试验以失败题为诊断样本，未采用定向提示作为新默认。

## TabFact 规划失败和回退复盘（2026-12-10）

以原预测复算，只在操作链准备失败时采用冻结的纯答案预测，原开发由 69/100 升至 71/100，独立确认样本上的事后回放由 53/100 升至 56/100，同批纯答案为 59/100。确认集 7 次准备失败中，5 次为数值歧义、1 次上下文超限、1 次操作预算超限，纯答案在其中答对 3 题。其余 93 题上，操作链和纯答案分别答对 53 和 56 题。开发 4 次失败中 3 次为数值歧义、1 次为比较符错误。回退为完成正式确认之后的离线分析。逐题报告 `runs/clause-collection-server-ready-20261203/prefix100-training-handoff-20261208/seed42-tabfact-failure-fallback-audit.json`。

## TabFact 独立确认完成并归档（2026-12-10）

原单卡队列 3708852 exit0，chain、answer_only、verify 三阶段齐全。100 张新验证表各一题，纯答案 59/100，操作链＋答案 53/100，差 −6 个百分点（操作链减纯答案），按表配对 bootstrap 95% CI [−18, +6] 个百分点；操作链独有答对 17 题，纯答案独有答对 23 题。操作链准备失败 7/100，全部留在 100 题主分母；纯答案端到端输出失败 0/100。本地复算表级配对区间、样本／协议摘要和逐题配对通过。预设继续门槛为区间下界大于零，本轮停止扩采，保留两条管线及交叉对照。归档 `runs/clause-collection-server-ready-20261203/prefix100-training-handoff-20261208/seed42-independent-confirmation/verified.json`，SHA256 C1C28F51A544AB2D7E8A2E1C1E4E5CDABCFF3E95C30BF80631F7B4422A35A0DF。

## TabFact 独立确认队列已启动（2026-12-10）

用户要求执行独立确认。按固定哈希顺序，从官方验证集抽取 100 张表各一题，筛除本地 142 份历史样本文件中已出现的表 ID、结构及单元格集合指纹。远端启动前复核与共同训练 71 题及原开发 100 题的隔离。样本摘要 f1d424dfbd6ea4d069236c7f24a85e4101c6030534f7e6b72221190aa1a974b8。两个冻结 seed42 第 15 步权重，使用原管线。GPU0 队列 PID 3708852 / start_ticks 1261862632，协议 SHA256 b48b1d2b752621fb36dfa5a26eeb9c71c1a9e74d0ac4a1766d68d2d5d683d2ab。目录 `/memory/tableqa/runs/prefix100-training-handoff-20261208/seed42-independent-confirmation/`。以 100 题作分母，报告配对准确率差和按表 bootstrap 95% 区间，操作链增益区间下界大于零才继续训练监督消融。等待终态及归档。

## TabFact 相同证据交叉对照完成（2026-12-10）

复用 seed42 第 15 步的两个冻结适配器，GPU0 单卡新跑两格交叉预测，复用原有两格。每一格的配对提示逐字核对，196 条新逐题预测全部通过记录重放。全表 100 题，操作链＋答案模型 58/100、纯答案模型 67/100，配对差（纯答案减操作链）+9 个百分点，描述性区间 −3 至 +21。B0 成功生成证据的 96 题，固定 B0 证据下为 69/96 对 65/96，配对差 −4.17 个百分点，区间 −14.58 至 +5.21。该共同 96 题上改用 B0 执行证据，操作链模型从 57/96 到 69/96，纯答案模型两种输入均为 65/96。另 4 题缺原执行证据，全表对照仍保留。结果为单种子、原开发诊断；B0证据由B0生成，不能把差异单独归因于训练。远端 `/memory/tableqa/runs/prefix100-training-handoff-20261208/seed42-evidence-crossover/`，worker PID 3699708 / start_ticks 1261692939，终态 exit0。逐题归档 `runs/clause-collection-server-ready-20261203/prefix100-training-handoff-20261208/seed42-evidence-crossover-verified.json`，SHA256 2B4D09B314F4EF287F79DAC82211C236BC7659A85AD713F481740880F70CD959。

## TabFact 纯答案对照完成并验收（2026-12-10）

GPU0 单卡纯答案监督队列 PID 3503098 / start_ticks 1257771275 已成功退出。使用同一 3B 基座、seed42、71 条共同训练来源，完成 3 轮、15 优化步、240 次微批曝光。原开发 100 题的第 5、10、15 步分别为 49%、64%、67%，三点 300 条结果、权重身份和分数均通过复算。按同一开发选点规则，纯答案选第 15 步 67%，B0 操作链＋答案为 69%。与 B0 配对，纯答案救回 13 题、丢失 15 题、净差 −2 个百分点，开发集描述性配对区间为 −12 至 +8 个百分点。纯答案推理直接读取全表，B0 则用生成的操作链构建证据，比较反映两条端到端管线的差异，不能单独归因于训练监督。归档 `runs/clause-collection-server-ready-20261203/prefix100-training-handoff-20261208/seed42-answer-only-71-verified.json`，SHA256 F3FA7FE09C3DA37CDE1428635BDDAE67A07F578B42ADB8612C18977E3036DE0D。未使用确认集或正式 test。

## TabFact 固定证据诊断完成，纯答案对照已启动（2026-12-09）

同一 B2 第 10 步检查点的 8 个假命题中，原证据答对 2/8，换核验过的原表证据答对 3/8，2 题转对、1 题转错、5 题不变。16 个 QA 逐题及输入 token 全量复算通过。结果仅用于诊断，不推断全体 TabFact。归档 `runs/clause-collection-server-ready-20261203/prefix100-training-handoff-20261208/seed42-fixed-evidence-verified.json`。下一阶段入口 `scripts/run_matched_tabfact_answer_control.py` 与冻结日程均通过 CPU 复核并登记 SHA。纯答案队列 GPU0 单卡 PID 3503098 / start_ticks 1257771275，远端 `/memory/tableqa/runs/prefix100-training-handoff-20261208/seed42-answer-only-71/`。后续通过该目录 launch、worker.log、terminal、三个 evaluation 子目录核对同一进程；不得重复开训或使用第二张卡。

## TabFact 8 题固定证据对照已启动（2026-12-09）

23:41 自动检查发现 GPU14 的 GPU0 空闲，从冻结包启动 8 题、16 次 QA。GPU0 单卡 worker PID 3501313 / start_ticks 1257748509，启动记录在 `/memory/tableqa/runs/prefix100-training-handoff-20261208/seed42-fixed-evidence-diagnostic/launch.json`。检查同目录下 `results/report.json`、逐题结果和 worker 日志，避免重复启动。纯答案对照等待验收。

## TabFact 固定证据对照已冻结，等待单卡空闲（2026-12-09）

按用户批准的新计划，已对原开发集 100 题和 B0–B4 各组所选检查点做 500 条 CPU 轨迹复核。确认原验证凭证、实际操作重放、QA 提示逐字重建和 500 个逐题分数。B0/B2 有 69 题的 QA 提示逐字相同，其中 10 题得分不同；另有 11 题在提示不同的情况下得分不同，3 题在至少一组未生成 QA 提示时得分不同。B2 95 条告警中，73 条在类型引用、取值池、步数或列列表结构检查处失败，22 条走到了与实际执行见证比对后才失配。CPU 重放仅验证机械一致性，证据是否覆盖题意另从原表核验。逐题归档位于 `runs/clause-collection-server-ready-20261203/prefix100-training-handoff-20261208/seed42-trajectory-audit.json`。

固定证据对照使用同一个 B2 seed42 checkpoint-10，冻结原开发零基序号 8、14、15、21、25、26、50、95，逐题只替换证据和空结果标志，单卡最多 16 次首轮 QA，参考仅用于评分。候选为从原表人工核对的行列下标，沿用原始证据序列化，不把人工推理或答案写进提示。16 个提示均通过实际 tokenizer 检查，最长 1065 token。冻结后核对发现这 8 题官方标签均为假，因此该对照仅用于诊断假命题的证据变化，不能代表 TabFact 整体准确率或标签偏置。入口 `scripts/diagnose_tabfact_fixed_evidence.py`，本地 manifest 为同目录手册下的 `seed42-fixed-evidence-manifest.json`，远端为 `/memory/tableqa/runs/prefix100-training-handoff-20261208/seed42-fixed-evidence-diagnostic/`。已检查两卡均有其他计算进程，进程和模型均未启动。自动续查 9a257267-bba3-4885-bd37-5dba97e27ee0 已启用，先等待原 GPU0 可独占单卡。

纯答案对照 CPU 封存已通过，远端 `/memory/tableqa/runs/prefix100-training-handoff-20261208/seed42-answer-only-71/`。71 个相同且已批准的来源保持不变，seed42 固定日程每轮对齐成 80 次曝光、5 个优化步（3 轮共 15 步），每轮 560 个答案目标 token；开发 100 题全表提示全过，最长 2742 token。训练数据摘要 2c258a87ec73852f5f92283dad8678163f87e59d6631d494e7a1b25a8b5f942e。待固定证据对照验收后，再启动此单卡训练并用原开发集选点。此次没有启动新 GPU 任务、确认集或正式 test。

## Seed42 TabFact 开发集单卡评估完成（2026-12-09）

GPU14 接续进程已退出，远端终态 complete；15/15 个检查点均有 100 题独立重放凭证和五组选择文件。按第 5／10／15 步，B0 为 67／60／69%，B1 为 57／58／63%，B2 为 23／61／52%，B3 为 22／53／56%，B4 为 36／57／50%。各组最佳为 69／63／61／56／57%，B1–B4 均低于 B0 6–13 个百分点。对同 100 题重新核验摘要、预测、样本和权重 SHA，归档到 `runs/clause-collection-server-ready-20261203/prefix100-training-handoff-20261208/seed42-development-verified.json`（SHA256 8aacF6dabe05197b8ac472e02ea60d3c03bd8e8ac7d6553a26b74c1a0ee7074f），包含15点分数、五组所选点逐题成败及配对差。配对区间用于开发诊断，因在同批题选点，不作为独立确认。保留本轮原件；无开发收益的候选不扩采，未启动新种子、确认集或正式 test。

## Seed42 已重放验收 14 个开发检查点（2026-12-09）

20:58 自动复查，GPU14 接续 PID 3220167 / start_ticks 1252631982 存活，尚无终态。B4 第 10 步为 57/100，已通过独立重放；最后一个检查点 B4 第 15 步已评 29/100，TabFact 仍仅使用 GPU0。21:28 同一队列仍运行，最后一项推进至 78/100。全队列已验收 14/15，待最后一个检查点和 B4 组内选择。

## Seed42 已重放验收 13 个开发检查点（2026-12-09）

19:58 自动复查，GPU14 原接续进程 PID 3220167 / start_ticks 1252631982 存活，无终态，TabFact 仍只用 GPU0。B4 第 5 步为 36/100，已通过独立重放；第 10 步推进到 37/100。20:28 原队列依旧单卡运行，B4 第 10 步增至 86/100。全队列验收 13/15，B4 尚未完成组内选择。

## Seed42 B3 三个开发检查点已验收（2026-12-09）

17:58 自动复查，GPU14 原接续 worker PID 3220167 / start_ticks 1252631982 存活，无终态。B3 三点为 22%、53%、56%，均已通过独立重放，组内选第 15 步。全队列已验收 12/15；B4 第 5 步已评 8/100，在 GPU0 上运行。GPU0 同时可见另一进程，父进程不同；下一个检查点前仍由原脚本检查 GPU0 占用。18:28 复查，原进程仍运行，B4 第 5 步推进到 35/100。18:58 原进程仍存活，进度为 67/100。19:28 仍在同一 GPU0 单卡队列，B4 第 5 步为 95/100，无报告或终态。

## Seed42 已重放验收 11 个开发检查点（2026-12-09）

16:58 自动复查，GPU14 原接续 worker PID 3220167 / start_ticks 1252631982 存活、无终态，TabFact 仅用 GPU0。B3 第 10 步为 53/100，已通过独立重放；第 15 步已评 5/100。17:28 查询，同一接续进程仍运行，B3 第 15 步推进到 62/100。全队列已验收 11/15，B3 尚未完成组内选择。

## Seed42 已重放验收 10 个开发检查点（2026-12-09）

16:28 自动复查，GPU14 原接续 worker PID 3220167 / start_ticks 1252631982 仍运行、无终态，TabFact 仅用 GPU0。B3 第 5 步为 22/100，已通过独立重放；第 10 步已评 44/100。全队列已验收 10/15，B3 尚未完成组内选择。

## Seed42 B2 三个开发检查点已验收（2026-12-09）

14:28 自动复查，GPU14 接续 worker PID 3220167 / start_ticks 1252631982 仍运行、无终态，TabFact 仅用 GPU0。B2 三点为 23%、61%、52%，均已通过独立重放，组内选第 10 步。B3 第 5 步已评 20/100。14:58 再查，原进程仍存活，该检查点已评 43/100。15:28 单卡队列仍运行，B3 第 5 步已评 73/100。15:58 原进程继续运行，该检查点已评 93/100，尚无分数。全队列已验收 9/15。

## Seed42 已重放验收 8 个开发检查点（2026-12-09）

13:28 自动复查，GPU14 接续 worker PID 3220167 / start_ticks 1252631982 正常运行，无终态，TabFact 仅用 GPU0。B2 checkpoint-5 和 checkpoint-10 分别为 23/100、61/100，均已通过独立重放。B2 checkpoint-15 已评 26/100。13:58 复查原进程继续单卡运行，该检查点已至 86/100，尚无分数，B2 还未做组内选择。全队列已验收 8/15。

## Seed42 B2 首个开发检查点继续运行（2026-12-09）

11:22 自动复查，接续队列 PID 3220167 / start_ticks 1252631982 存活且无终态，只有 GPU0 有计算进程。B2 checkpoint-5 从 20/100 增至 46/100。11:52 同一进程仍运行，B2 checkpoint-5 已至 72/100。12:22 原接续队列仍存活，无终态，B2 checkpoint-5 为 95/100，尚无分数；该评估仍在 GPU0，GPU1 另有计算进程。全队列仍有 6/15 个检查点通过独立重放。

## Seed42 B1 三个开发检查点已验收（2026-12-09）

GPU14 接续队列仍运行，PID 3220167 / start_ticks 1252631982 一致，无终态，只有 GPU0 有计算进程。B1 三点为 57%、58%、63%，均已通过独立重放，组内选 checkpoint-15。B2 checkpoint-5 已评 20/100，尚无分数。全队列已验收 6/15，继续核对该进程。

## Seed42 已重放验收 5 个开发检查点（2026-12-09）

自动复查队列仍存活（PID 3220167 / start_ticks 1252631982），无终态，仅 GPU0 有计算进程。B0 三个检查点及第 15 步组内选择已验收。B1 checkpoint-5、checkpoint-10 评估为 57%、58%，均通过独立重放；checkpoint-15 为 54/100，尚无分数，未选定 B1。全队列已验收 5/15，继续核对原接续进程。

## Seed42 B0 三个开发检查点已验收（2026-12-09）

09:52 本地自动复查，GPU14 接续 worker PID 3220167 / start_ticks 1252631982 存活，未生成队列终态，只有 GPU0 有计算进程。B0 的 checkpoint-5、checkpoint-10、checkpoint-15 原开发 100 题准确率分别为 67%、60%、69%，均通过独立重放，组内选择 checkpoint-15。B1 checkpoint-5 为 56/100，尚无分数。继续检查接续 worker，整个五组队列尚未完成。

## Seed42 原开发评估已接续（2026-12-09）

用户确认接续。GPU14 原 GPU0 单卡新 worker PID 3220167、start_ticks 1252631982。启动前核验原退出进程及失败终态，复算 B0 checkpoint-5、checkpoint-10 的报告、评估协议、预测与权重身份；复用这两项，无重复生成。新启动及终态文件位于 `/memory/tableqa/runs/prefix100-training-handoff-20261208/seed42-original-development/resume-after-b0-checkpoint-10/`。新结果沿用原批次评估目录，仅创建未运行检查点和组选择文件。首次复查进程仍运行、无终态，B0 checkpoint-15 为 2/100，仅 GPU0 有计算进程。还需接续 13 个检查点、逐个 CPU 独立重放，并完成 B0–B4 组内选择。下次先查新 worker 和该子目录的终态，原失败终态留存。

## Seed42 原开发评估在第三个检查点前中止（2026-12-09）

已重新连通 GPU14，并按原 PID 与启动时间核验远端终态。原队列 `terminal.json` 为 failed，已完成并通过独立重放的两个检查点为 B0 checkpoint-5 67/100 和 checkpoint-10 60/100。启动 checkpoint-15 前，原 worker 检测到分配的 GPU0 有计算进程，抛出 Assigned card is occupied，第三个检查点未开始；未选定最佳点。复查时 GPU0 与 GPU1 均无计算进程。此次状态复查没有重启队列。后续仅需接续未完成的 13 个检查点，保留原队列和两份已重放结果，继续单卡串行。

## GPU14 开发评估待恢复 VPN 后复核终态（2026-12-09）

自动检查 `2026-12-09 09:21`（本地）访问 GPU14 SSH 超时，Windows `route print 10.*` 无活动路由。远端原评估 PID `3056808`、start_ticks `1249506490` 当前状态未知；未启动重复队列，不以连接超时推断停止。VPN 恢复后先核 `seed42-original-development/terminal.json`、已存进度与独立重放，再继续后处理。

## Seed42 原开发集评估首个检查点完成（2026-12-09）

远端 unix `1796750198.674391` 原评估 worker `3056808`、start_ticks `1249506490` 仍存活，无全队列终态。B0 checkpoint-5 已落盘 100/100、报告和独立重放凭证；checkpoint-10 为 69/100，无报告或重放。未重复启动或提前选检查点。

## Seed42 五组训练均已验收，原开发集评估已启动（2026-12-09）

原 B1–B4 worker `3038279` 已退出，终态 complete（unix `1796747317.6691775`）。B0–B4 各 exit0、15 步，五组 `checkpoint-5/10/15` 和 `final` 的配置与权重均逐个复算 SHA，损失和梯度范数有限。训练损失分别 0.259434、0.340974、0.922101、1.005153、1.067499，目标不同，不用这些损失作准确率比较。已获审批用 GPU0 启动原 TabFact 开发100题的15检查点串行评估队列，worker `3056808`、start_ticks `1249506490`、启动 unix `1796748499.6600916`。远端 `/memory/tableqa/runs/prefix100-training-handoff-20261208/seed42-original-development/launch.json`；逐检查点评估后 CPU 独立重放，同组全部完成后按开发准确率选点。后续核原 PID/start 与 `terminal.json`、各 `B?-checkpoint-?.log` 及 `evaluations/B*/checkpoint-*/progress.json`，勿重复启动。样本规范摘要 `f0e5660593bfcd3c33d3db6147ca1e8668337121b6d0e56f17ee7dc3fdb557a6`，没有正式确认/test。评估尚未有分数，seed43/44 未启动。

## B0–B2 已完成，B3 正在运行（2026-12-09）

远端只读复核 unix `1796746605.329199`，B1 和 B2 都已 exit0、通过 `verification.json`，各 15 步，`checkpoint-5/10/15` 和 `final` 均已登记。原串行 worker PID `3038279`、start_ticks `1249143184` 一致存活，无全队列终态；B3 无终态，GPU0 上训练进程 PID `3043622`，GPU1 无计算进程。B4 待串行接续。继续核原 worker，不重启或再开设备。开发集评估尚未启动。

## B0 seed42 已正常结束，B1–B4 已接续串行训练（2026-12-08）

B0 原 PID `3026597` 已退出，`seed42-B0-terminal.json` 为 exit0（unix `1796743613.2032223`）；完成 3 epoch、15 步，训练损失 0.259434，所有 loss 和梯度范数有限。`checkpoint-5/10/15` 与 `final` 的权重和配置逐文件 SHA 复核通过，未评估开发集。获得审批后用空闲 GPU0 启动 B1→B2→B3→B4 的单卡 seed42 串行 worker，PID `3038279`、start_ticks `1249143184`、启动 unix `1796744866.599348`。`/memory/tableqa/runs/prefix100-training-handoff-20261208/seed42-B1-B4-launch.json` 已在远端落盘，后续先核原 PID/start、`seed42-B1-B4-terminal.json`、各组 `seed42-B?-terminal.json` 和同名训练日志。只有上一组 exit0 且 verification.passed 才运行下一组；失败或卡被占用时保留记录并停队列，不重跑。B1–B4 未宣称完成；seed43/44、开发评估尚未启动。

## GPU14 单卡 seed42 的 B0 已启动（2026-12-08）

用户确认 A、B 独立审核后，携 71/100 最新训练端通过证据重新提交审批并获准。GPU14 `/memory/tableqa/runs/prefix100-training-handoff-20261208/` 唯一 B0 seed42 worker PID `3026597`、start_ticks `1248978173`，启动 unix `1796743216.4940732`。仅 GPU0，CUDA_VISIBLE_DEVICES 绑定 UUID，B0 预计 3 epoch／15 个优化步骤。`seed42-B0-launch.json` 及 `seed42-B0-train.log` 在远端根目录，监控实际 `seed42-B0-terminal.json` 和 `payload/training-data/models/B0/seed-42/`。启动后 22 秒复查 worker 存活、无终态，尚无训练日志或可确认的显存占用；不可称已完成优化步骤。后续按 PID/start 跟原队列，成功后核对损失与检查点，再串行其余组，不重复启动 B0。

## 用户确认合并批次由两名真人独立审核（2026-12-08）

用户回复「确认」，明确确认后来合并的修复题和补充对照也由两名真人分别独立判断。当前训练程序逐条核验后共同合格 71/100，超过 70 门槛，官方开发／测试隔离及真实 tokenizer 预算均已核验。上一轮自动审批引用的 33/100 是合并前历史快照。按用户已授权的单卡 B0 seed42 计划，携最新证据重新申请启动；启动前重新核对任务和卡状态。

## GPU14 已有空闲卡，B0 启动被自动审批拦截（2026-12-08）

本轮只读查卡时两张 A40 均为 14 MiB、0% 且无计算进程，原 B0 启动、日志、模型目录均不存在。尝试在其中单卡启动 B0 seed42 时，自动审批以历史 33/100 尚未达到 70 为由拒绝；命令未执行。重新核对当前磁盘正式训练协议与本地训练端预检：原分母 100、通过双审记录及真实共同预算 71、`common_source_gate_passed=true`、`training_ready=true`。33/100 是原链在修复批次合并前的历史审核数。正式协议 SHA256 `4ebd2f29eaefde59f59c6cdae6d72b25ce742258561543d6f6441b6b38f5662a`，训练端预检 SHA256 `aef0d1649a5eb9025120035e47b7b262ad71a02e5dc0f808d2e83ab5b13daf0c`。新增审核身份按用户提交标签入档，独立性以用户声明为准，等待当前合并批次的独立审核确认及审批允许后再启动。训练未启动。

## GPU14 远端 CPU 预检已过，等待空闲单卡（2026-12-08）

已在 `/memory/tableqa/runs/prefix100-training-handoff-20261208/payload/` 解包并实核 400 文件。使用原服务器 Python 环境屏蔽 GPU 跑正式 B0 seed42 预检，共同来源 71、每轮 5 次优化；`server-cpu-preflight.json` 已写。原 3B 的 tokenizer、配置、权重索引及两片权重 SHA 核对通过。第二次查卡仍分别被 PID 3016186、3016187 占用，未创建训练租约或训练输出。接下来先查新卡状态及 `seed42-B0-launch.json`、`seed42-B0-train.log`、`payload/training-data/models/B0/seed-42` 等启动证据，空闲时只暴露一张卡启动 B0 seed42，已有则先核原 PID/start。远端预检已完成，无需重复解包或预检。此轮本地记录 `prefix100-training-handoff-20261208/server-readiness.json`。

## 五组训练包已上传并在 GPU14 核验（2026-12-08）

压缩包已上传至 `/memory/tableqa/runs/prefix100-training-handoff-20261208/training-handoff.zip`。远端复算 ZIP SHA256 `56e64d5cb32b397d2664db871a32a91697c2949df311c46df104290df592f4b7`，与本地一致，内部 400 文件逐项核对。凭证为 `prefix100-training-handoff-20261208/server-upload.json`。本次任务仅上传与核验，未解包或启动训练。

## 五组训练数据与程序的服务器接续包已冻结（2026-12-08）

已用训练入口 `checked()` 重读五组各 71 条、完整隔离注册 25571 题。`prefix100-training-handoff-20261208/training-handoff.zip` 含 390 个冻结源码文件与 10 个配置、数据及预检文件，另附逐文件哈希。读取 ZIP 核验所有 400 文件，归档 SHA256 `56e64d5cb32b397d2664db871a32a91697c2949df311c46df104290df592f4b7`。首轮 seed42。尚未上传、核验服务器或启动训练。

## 五组训练数据已生成并通过训练入口校验（2026-12-08）

`scripts/build_checked_tabfact_training.py` 已在 `prefix100-training-data-71-20261208/` 冻结 B0–B4，每组同一批 71 条，共 355 条。老题沿用 `approve()`，补充审核由 `tableqa/domain_supplemental.py` 核对原题、正负链、双方审核身份与指纹、完整官方隔离，并真实重放交付证据；训练端 `validate_record()` 逐条重建。重建完整开发和测试注册表 25571 题，原 3B tokenizer 核验后五组共同合格 71，`prepare_data` 五组均通过。另用正式 CLI 从已保存文件重跑 B4 seed42 的 CPU 预检，确认 71 来源、每轮 5 个优化步骤，正目标 18512／负目标 4423 token。依据在 `training-data-preflight.json` 与 `preflight-B4-42.json`。五组数据完成里程碑已达成，未加载模型权重或启动 GPU 训练；两个审核身份按用户声明归档，不表述为盲审。

## 71 条通过共同预检的来源已合并核对（2026-12-08）

`scripts/index_checked_tabfact_sources.py` 已合并五批预检输入，核对冻结 100 题、官方隔离、原题包指纹、批次累计数以及可用的正负链绑定文件。`prefix100-combined-source-index-20261208/sources.jsonl` 收录 71 个不同训练来源并保留各批次定位，`summary.json` 锁定输入 SHA256。下一步接入五组真实训练记录的生成和训练端重验；索引不等同正式训练记录或训练启动。

## R5 六条负例共同判错，共同预检达 71/100（2026-12-08）

A、B 各完成 6/6，Q36、Q37、Q39、Q46、Q49、Q64 的 R5/N1 均共同判错。`prefix100-r5-tabfact-negatives-20261208/reviewer-AB-batch-20261208.json` 留存依据，`pairs.jsonl` 绑定原题及正负链与双审。`joint-preflight.json` 核对已通过的真实 tokenizer 预算指纹、官方数据隔离与前 65 条去重，新增 6 条，达到 71/100，高于 70 门槛。审核者身份按用户声明记录，未独立验证盲审。下一步需将跨批次的原链与修复链统一构建为可重放的五组正式训练记录，旧 `approve()` 路径绑定原题包生出的负例，不能直接用当前汇总替代正式训练验收。尚未启动训练。

## R5 预先完成真实 token 检查，6/6 合格（2026-12-08）

`prefix100-r5-tabfact-negatives-20261208/budget-preflight-pending-reviews.json` 用原 3B tokenizer 对 R5 六条正负候选真实计算五组和 QA 长度，6/6 均合格，已绑定正负候选指纹。A、B 的负例审核仍为 0/6，各自判断提交后才能核验正式计数。目前 65/100；至少 5 道双审同判错误即可使共同预检达到 70。未启动 GPU 或训练。

## R5 正链双审已入档，6 条错误对照待审（2026-12-08）

A、B 各提交 7/7。Q23-R5 的证据充分性和参考支持均为不确定，因 r8 的观众数为 N/A。其余 6 题（Q36、Q37、Q39、Q46、Q49、Q64）两方五项均过，依据存 `prefix100-r5-tabfact-repairs-20261208/reviewer-AB-batch-20261208.json`。`scripts/export_next_tabfact_negatives.py --followup` 已实际 CPU 重放六条 N1，对照均有不同且非空的交付证据。`prefix100-r5-tabfact-negatives-20261208/` 提供复审材料与空表。当前 65/100，仍需负例双审及共同预算。

## R5 批次 7 道新修复题已完成 CPU 重放（2026-12-08）

`scripts/export_next_tabfact_repairs.py --followup` 从预检 65 条之外选择 Q23、Q36、Q37、Q39、Q46、Q49、Q64，各自官方隔离通过。实际重放 7/7 产生不同的非空证据，覆盖全局比较范围、季标题和季内编号、场馆原文及比分证据等。`prefix100-r5-tabfact-repairs-20261208/` 包含完整原表、原链与候选执行见证、两份独立空表和回填模板。尚待正负例双审与预算，共同预检仍为 65/100。原队列成功终态保持，未启动新队列或训练。

## 7 道原链补充负例通过双审与预算，共同预检 65/100（2026-12-08）

A、B 分别完成 7/7，Q1、Q2、Q3、Q4、Q7、Q9、Q10 的 N3 均共同判错。`prefix100-original-negative-followup-20261208/reviewer-AB-batch-20261208.json` 保存逐条依据，`pairs.jsonl` 绑定原题、原链和新负例及双审。真实 3B tokenizer 预算 7/7 合格，原有完整官方隔离报告 7/7 合格，与前 58 条无重复。`joint-preflight.json` 记录 65/100，离 70 门槛差 5 条，未生成正式训练记录和启动训练。

## 7 道通过双审的原题已补做错误对照（2026-12-08）

`scripts/export_original_tabfact_negatives.py` 确认 Q1、Q2、Q3、Q4、Q7、Q9、Q10 的原链五项均已由 A、B 判通过，既无共同判错的旧负例，也不在已预检 58 条中。7 条新 N3 均在 CPU 重放成功，交付与原链不同的非空证据。待审包位于 `prefix100-original-negative-followup-20261208/`，A/B 仅需复审新 N3。共同预检仍为 58/100，若本批双审及预算全通过可达 65/100。

## R4 的 10 道修复题通过双审与预算，共同预检 58/100（2026-12-08）

A、B 分别完成 10/10 条 N1，均判错误，无负例标签分歧。`prefix100-next-tabfact-negatives-20261208/reviewer-AB-batch-20261208.json` 留存逐题依据，`pairs.jsonl` 绑定原题包、R4 正负链及两组审核。`joint-preflight.json` 核实 10 条均无开发及测试集重叠，与前 48 条无来源重复，并用 SHA 核验的原 3B tokenizer 通过 B0–B4 正目标、B3/B4 负目标与 QA 预算。合计 58/100，差 12 条达到 70 门槛。正式训练记录和 GPU 训练均未启动。

## 第二批 10 道 TabFact 修复题的正链双审已入档，负例待审（2026-12-08）

A、B 分别提交 10/10，10 条五项均共同通过。`prefix100-next-tabfact-repairs-20261208/reviewer-AB-batch-20261208.json` 保留依据，写入前已核对题包、候选指纹和真实行域重放。`scripts/export_next_tabfact_negatives.py` 已为这 10 条各生成一条 N1 并实际 CPU 重放，均交付不同的非空证据。待审材料位于 `prefix100-next-tabfact-negatives-20261208/`，含两份空表与回复模板。身份按用户声明记录。共同预检仍为 48/100，需新负例双审及五组预算复核。

## 下一批 10 道 TabFact 修复候选已完成 CPU 重放（2026-12-08）

`scripts/export_next_tabfact_repairs.py` 对未纳入前 48 条且官方来源隔离通过的 Q8、Q22、Q25、Q29、Q31、Q43、Q44、Q55、Q75、Q80 重放新候选，10 条均可执行并交付不同的非空证据。Q43 排除汇总行，Q55 保留所有导演计数，Q75 先独立核对两场比赛再检查合并行域没有混入其他对阵。完整原表、逐步见证及两份空白审核表位于 `runs/clause-collection-server-ready-20261203/prefix100-next-tabfact-repairs-20261208/`。这些是待审正链，尚无双审、负例和预算结果，共同预检仍为 48/100。原队列成功终态保持，未启动训练。

## 第二轮 N3 双审已入档，共同预检 48/100（2026-12-08）

A、B 分别提交 8/8，逐条依据与候选绑定存 `prefix100-repair-negative-followup-v2-20261208/reviewer-AB-batch-20261208.json`。共同判错 6 条：Q14-2、Q18-2、Q40-2、Q45-2、Q54-2、Q73-2 的 N3。Q42-2/N3 为 A 合法、B 错误；Q51-2/N3 为 A 不确定、B 合法，保留分歧。6 条均复核正负链与双审绑定，继承对应官方训练源隔离结论，并用原 3B tokenizer 通过 B0–B4 正目标、B3/B4 负目标和 QA 预算检查。`joint-preflight.json` 核验与前 42 条来源不重叠，现为 48/100，距 70 门槛差 22 条。未构建正式训练记录或启动训练；审核身份按用户声明记录。

## 剩余 8 条修复链的第二轮错误对照已导出（2026-12-08）

`scripts/export_followup_repair_negatives.py` 依据首轮双审找出 8 条仍无共同判错负例的修复链，各导出一条 N3。7 条移除关键字段及可能的替代证据，Q42-2 在积分筛选后只保留首条再分组。8 条均实际 CPU 执行成功，交付结果与正链及 N1/N2 均不同。正式复审材料用 `prefix100-repair-negative-followup-v2-20261208/`；初版仅为本地检查，未发给审核者。两份 N3 审核表待填，已有共同预检仍为 42/100。

## 完整 TabFact 隔离核验完成，共同预检 42/100（2026-12-08）

`scripts/audit_tabfact_repair_isolation.py` 用官方固定提交 `948b5560e2f7f8c9139bd91c7f093346a2bb56a8` 的 ZIP（SHA256 `4f0bffb6e53b59760173dac82979a0e5272c2d97514659ac3f4b44c7a008df4a`）核对开发集 1696 表/12792 题及测试集 1695 表/12779 题。100 条冻结样本的题文、标签和原表与官方训练原件一致。按题目 ID、表 ID、结构指纹及单元格集合指纹，100 条均无重叠；只作数据查重，未跑 test 推理。`prefix100-repair-pair-bindings-20261208/official-tabfact-isolation.json` 保存逐题结果。`joint-preflight.json` 再按原 `approve()` 绑定的实际负例和既有预算核验 33 条原链，并合入 9 条无重叠修复链，42/100 达到当前共同预检条件。修复训练记录尚未构建，离 70/100 门槛仍差 28 条，不启动训练。后续优先为剩余 8 条修复链构造新负例，并处理其他失败来源。官方大 ZIP 保存在 runs 历史产物目录。

## 9 条修复链已绑定负例并通过真实 token 预检（2026-12-08）

`scripts/bind_repair_review_pairs.py` 核对双人审核与候选指纹并重放实际行域，已绑定 9 条修复链及 10 条双方判错的对照。产物位于 `prefix100-repair-pair-bindings-20261208/pairs.jsonl`。`budget-preflight.json` 使用 SHA 核验的原 3B tokenizer，复核每条的 B0–B4 正目标、B3/B4 双审负目标与 QA，9/9 均满足 3584 输入、512 目标和 4096 总预算，且通过目标 token 编码与推理前缀对齐。完整开发集、测试集隔离仍待证实，尚未生成正式训练记录，原审核准入仍为 33/100。未调用模型或训练。

## A、B 的 34 条错误对照复审已入档（2026-12-08）

B 判错误 13、合法 20、不确定 1，逐项依据和口径存 `prefix100-repair-negative-review-20261208/human-B-batch-20261208.json`。B 表 SHA256 `cf6edcf028dbcc84a9eb4a4b73c3ab27138156ceb12a61026cb5071d8d8c9da2`，A 表与候选文件逐字不变。按负例指纹复算，双方共同判错 10 条，覆盖 9/17 条修复链，标签分歧 6 条。其余 8 条为 Q14-2、Q18-2、Q40-2、Q42-2、Q45-2、Q51-2、Q54-2、Q73-2。明细见同目录 `reviewer-AB-completion.json`。这 9 条达到修复链的语义与负例审核条件，下一步建立训练记录绑定并核验共同 token 预算及完整来源隔离。正式原审核准入仍为 33/100。

## 真人 A 的 34 条错误对照判断已入档（2026-12-08）

A 对 34 条错误对照判为错误 11、合法 21、不确定 2，覆盖至少一条判错的修复链 10/17。只写 `prefix100-repair-negative-review-20261208/reviewer-A.jsonl`，保留空表备份及 `human-A-batch-20261208.json` 的原始判断、审核口径和逐条绑定，B 表 0/34。A 表 SHA256 `d88bce6b24146091ab9844ac64061f99f801d87af6802174985032b7d4e27dce`。另外七条修复链的本批候选未获 A 判错，可另构造并复审负例。当前无双方共同判错的新负例，正式原审核准入仍为 33/100。

## 17 条共同通过的修复链已生成错误对照复审材料（2026-12-08）

`scripts/export_repair_negative_review.py` 核对 A、B 的正链标签和候选指纹，用 CPU 执行原链及移除比较对象或交付字段的变体，保留可执行且交付证据不同的候选。实际得到 17 题各 2 条，共 34 条。产物在 `runs/clause-collection-server-ready-20261203/prefix100-repair-negative-review-20261208/`，含逐步见证、回填模板及两份独立空白记录。当前错误负例批准 0。此材料使用独立候选指纹，后续需针对修复正链及对应负例建立训练准入绑定，再核验五组共同预算及完整数据隔离。正式原审核准入仍 33/100，无新模型调用或训练。

## A 与 B 的 24 条修复候选复审已入档（2026-12-08）

用户以审核者 A 身份提交的 24 条结论和原始逐题依据已录入，保留空表备份和 `human-A-events/`。A 表 SHA256 `a316ca251766f39b255845ebb26bff7b42a489b8edd70d9b0dcf0ae96bff16fc`，B 表与原始训练审核输入未变。对照 `prefix100-repair-human-review-20261208/reviewer-AB-completion.json`，两方各有 18 条五项全过，17 条共同全过，3 题各一项分歧：Q30-1 条件、Q11-2 是否支持参考、Q62-2 语义。A 报告 Q6-2、Q11-2、Q41-2 的参考冲突或解释差异，官方标签保持原样。身份按使用者声明记载，同一聊天中提交的记录不表述为盲审。17 条共同通过候选与原 33 条无来源重叠，仍须匹配各候选自己的双审无效负例和共同预算，正式原审核准入 33/100。完整数据隔离仍待补齐。

## 真人 B 已完成全部 24 条修复候选复审（2026-12-08）

Q79-2 五项均通过，r11 的篮板数为 3，支持参考 0，逐项依据存 `prefix100-repair-human-review-20261208/human-B-events/Q79-2.json`。24 条 B 记录、逐题事件和原题包及候选指纹已逐一核对。五项全通过 18 条，至少一项不通过 5 条，Q30-1 条件完整性不确定且其余通过。汇总在同目录 `reviewer-B-completion.json`，B 表 SHA256 为 `7b29eb612e8e112c652361a947cd383e45ddaec666d417e03f85404fc50dcf6a`。同批修复候选 A 表 0/24，等待独立复审。正式审核准入 33/100，候选负例、来源隔离和共同 token 预算仍待核对。

## 修复候选 Q77-2 已由真人 B 复审（2026-12-08）

B 判五项均通过。候选交付全部六行，按两个主客方向均无两队同场记录，支持参考 0。只写修复候选 B 表 Q77-2，逐项依据存 `prefix100-repair-human-review-20261208/human-B-events/Q77-2.json`，旧表已备份。B 修复候选进度 23/24，下一条 Q79-2。正式审核准入 33/100。

## 修复候选 Q76-2 已由真人 B 复审（2026-12-08）

B 判五项均通过。候选四条 GNR 记录建于 1870、1893、1898、1899，任一反例足以支持官方参考 0。只写修复候选 B 表 Q76-2，逐项依据存 `prefix100-repair-human-review-20261208/human-B-events/Q76-2.json`，旧表已备份。B 修复候选进度 22/24，下一条 Q77-2。正式审核准入 33/100。

## 修复候选 Q73-2 已由真人 B 复审（2026-12-08）

B 判五项均通过。r8 保留第 30 集、萨摩亚板球棒标题和来源地 Samoa，支持官方参考 0。只写修复候选 B 表 Q73-2，逐项依据存 `prefix100-repair-human-review-20261208/human-B-events/Q73-2.json`，旧表已备份。B 修复候选进度 21/24，下一条 Q76-2。正式审核准入 33/100。

## 修复候选 Q69-2 已由真人 B 复审（2026-12-08）

B 判五项均通过。原表标题对应 2008 年夏季奥运会，r5 的名次为 6，支持官方参考 0。只写修复候选 B 表 Q69-2，逐项依据存 `prefix100-repair-human-review-20261208/human-B-events/Q69-2.json`，旧表已备份。B 修复候选进度 20/24，下一条 Q73-2。正式审核准入 33/100。

## 修复候选 Q62-2 已由真人 B 复审（2026-12-08）

B 判操作语义、行域及来源见证通过，其余三项不通过。候选只保留第 1 组，缺少第 2 组 Brigitte Foster-Hylton 的 r6。B 对 after heat 1 的组别与时间含义以及 reaction 是否为平均值的说明已存入事件。只写修复候选 B 表 Q62-2，依据存 `prefix100-repair-human-review-20261208/human-B-events/Q62-2.json`，旧表已备份。B 修复候选进度 19/24，下一条 Q69-2。正式审核准入 33/100。

## 修复候选 Q54-2 已由真人 B 复审（2026-12-08）

B 判五项均通过。r2 最高分为 120，平均分恰为 49.76，严格小于 49.76 为假，支持参考 0。只写修复候选 B 表 Q54-2，逐项依据存 `prefix100-repair-human-review-20261208/human-B-events/Q54-2.json`，旧表已备份。B 修复候选进度 18/24，下一条 Q62-2。正式审核准入 33/100。

## 修复候选 Q51-2 已由真人 B 复审（2026-12-08）

B 判五项均通过。r18 的 1987–88 赛季积分恰为 31，严格小于 31 为假，支持参考 0。只写修复候选 B 表 Q51-2，逐项依据存 `prefix100-repair-human-review-20261208/human-B-events/Q51-2.json`，旧表已备份。B 修复候选进度 17/24，下一条 Q54-2。正式审核准入 33/100。

## 修复候选 Q48-2 已由真人 B 复审（2026-12-08）

B 判五项均通过。r8 的距离 c2 为 10.8，累计距离 c3 为 36.2，前者支持参考 0。只写修复候选 B 表 Q48-2，逐项依据存 `prefix100-repair-human-review-20261208/human-B-events/Q48-2.json`，旧表已备份。B 修复候选进度 16/24，下一条 Q51-2。正式审核准入 33/100。

## 修复候选 Q47-2 已由真人 B 复审（2026-12-08）

B 判五项均通过。第 8 场 r2 的比分 `2 - 1 ot` 表示加时获胜，支持官方参考 0。只写修复候选 B 表 Q47-2，逐项依据存 `prefix100-repair-human-review-20261208/human-B-events/Q47-2.json`，旧表已备份。B 修复候选进度 15/24，下一条 Q48-2。正式审核准入 33/100。

## 修复候选 Q45-2 已由真人 B 复审（2026-12-08）

B 判五项均通过。候选保留全表，Edmonton 的 12.41 对应小型、11.07 对应中型，原表无同时满足题面条件的行，支持参考 0。只写修复候选 B 表 Q45-2，逐项依据存 `prefix100-repair-human-review-20261208/human-B-events/Q45-2.json`，旧表已备份。B 修复候选进度 14/24，下一条 Q47-2。正式审核准入 33/100。

## 修复候选 Q43-2 已由真人 B 复审（2026-12-08）

B 仅判行域及来源见证通过。候选将 Total 纳入极值范围且只交付该汇总行，缺少实际生态区证据。原表排除汇总行后 r2 的 39.3% 最高，支持官方参考 1。只写修复候选 B 表 Q43-2，逐项依据存 `prefix100-repair-human-review-20261208/human-B-events/Q43-2.json`，旧表已备份。B 修复候选进度 13/24，下一条 Q45-2。正式审核准入 33/100。

## 修复候选 Q42-2 已由真人 B 复审（2026-12-08）

B 判五项均通过。积分筛选保留 r7、r8，分组后为两个组合，各自组内计数为 1。审核者通过原表与筛选见证核验积分 317 和 315。只写修复候选 B 表 Q42-2，逐项依据存 `prefix100-repair-human-review-20261208/human-B-events/Q42-2.json`，旧表已备份。B 修复候选进度 12/24，下一条 Q43-2。正式审核准入 33/100。

## 修复候选 Q41-2 已由真人 B 复审（2026-12-08）

B 判操作语义、行域及来源见证通过，其余三项不通过，并指出 r22 和 r23 是不同对阵，与参考 1 不一致。该疑点以审核者意见入档，官方参考保持原值。只写修复候选 B 表 Q41-2，逐项依据存 `prefix100-repair-human-review-20261208/human-B-events/Q41-2.json`，旧表已备份。B 修复候选进度 11/24，下一条 Q42-2。正式审核准入 33/100。

## 修复候选 Q40-2 已由真人 B 复审（2026-12-08）

B 判五项均通过。候选保留六行，唯一 Western Oval 记录 r0 的主队为 Footscray、客队为 Hawthorn，支持参考 0。只写修复候选 B 表 Q40-2，逐项依据存 `prefix100-repair-human-review-20261208/human-B-events/Q40-2.json`，旧表已备份。B 修复候选进度 10/24，下一条 Q41-2。正式审核准入 33/100。

## 修复候选 Q18-2 已由真人 B 复审（2026-12-08）

B 判五项均通过。r25 位置 back、顺位 327，均与题面不符，支持参考 0。只写修复候选 B 表 Q18-2，逐项依据存 `prefix100-repair-human-review-20261208/human-B-events/Q18-2.json`，旧表已备份。B 修复候选进度 9/24，下一条 Q40-2。正式审核准入 33/100。

## 修复候选 Q14-2 已由真人 B 复审（2026-12-08）

B 判五项均通过。r4 党派为共和党，结果表明 Del Latta 退休、共和党保住席位，支持参考 0。只写修复候选 B 表 Q14-2，逐项依据存 `prefix100-repair-human-review-20261208/human-B-events/Q14-2.json`，旧表已备份。B 修复候选进度 8/24，下一条 Q18-2。正式审核准入 33/100。

## 修复候选 Q11-2 已由真人 B 复审（2026-12-08）

B 判五项均通过，采用 c2（score）作为比分列，r5 同时满足赛事、日期和比分，支持官方参考 1。只写修复候选 B 表 Q11-2，逐项依据存 `prefix100-repair-human-review-20261208/human-B-events/Q11-2.json`，旧表已备份。B 修复候选进度 7/24，下一条 Q14-2。正式审核准入 33/100。

## 修复候选 Q6-2 已由真人 B 复审（2026-12-08）

B 判操作语义、行域及来源见证通过，其余三项不通过。候选只交付 St Kilda 的 r0，缺少 Melbourne 的得分，无法判断两队分差。只写修复候选 B 表 Q6-2，逐项依据存 `prefix100-repair-human-review-20261208/human-B-events/Q6-2.json`，旧表已备份。B 修复候选进度 6/24，下一条 Q11-2。正式审核准入 33/100。

## 修复候选 Q5-2 已由真人 B 复审（2026-12-08）

B 将五项均判通过。候选保留 r2 建筑与名次 3，严格小于或大于 3 均为假，支持官方参考 0。只写修复候选 B 表 Q5-2，逐项依据存 `prefix100-repair-human-review-20261208/human-B-events/Q5-2.json`，旧表已备份。B 修复候选进度 5/24，下一条 Q6-2。正式审核准入 33/100。

## 修复候选 Q56-1 已由真人 B 复审（2026-12-08）

B 将五项均判通过。候选保留 r0–r7，2 月 5 条、4 月 3 条，重复轮次标签按实际出赛记录分别计数，支持参考 1。仅写修复候选 B 表 Q56-1，依据存 `prefix100-repair-human-review-20261208/human-B-events/Q56-1.json`，旧表已备份。B 修复候选进度 4/24，下一条 Q5-2。正式审核准入 33/100。

## 修复候选 Q30-2 已由真人 B 复审（2026-12-08）

B 将条件完整性判为不通过，其余四项通过。候选只保留 Lavín 的 r18，未覆盖 Junqueira 积分和时间关系，r18 的 0 分足以否定整句。只写修复候选 B 表 Q30-2，逐项依据在 `prefix100-repair-human-review-20261208/human-B-events/Q30-2.json`。B 修复候选进度 3/24，下一条 Q56-1。正式审核准入 33/100。

## 修复候选 Q30-1 已由真人 B 复审（2026-12-08）

B 将条件完整性判为不确定，其余四项通过。时间差参照不明，Lavín 积分 0 已足以反驳 24 分并支持参考 0。仅写修复候选 B 表 Q30-1（`960e5d447b3c8b2b333d5f1e88cc02aec936b9143605398ac8e0dcd617379e65`），事件为 `prefix100-repair-human-review-20261208/human-B-events/Q30-1.json`。不确定以 `null` 存储，并在已签记录与事件中明确注明。B 修复候选进度 2/24，下一条 Q30-2。正式审核准入 33/100。

## 修复候选 Q13-1 已由真人 B 复审（2026-12-08）

B 对 Q13-1 五项均判通过，依据为 `c1 in [...]` 保留 r2、r9，`c3` 分别记录 138 和 140，支持参考 0。已绑定候选 `46eda257da330e1fa4b47f0cce6e7b4faab093d7e6e33567a1261d6759dcb4aa`，只写修复候选 B 表首条，事件在 `prefix100-repair-human-review-20261208/human-B-events/Q13-1.json`，旧 B 表有备份。修复候选 B 进度 1/24，A 待审。下一条 Q30-1，之后 Q30-2。正式训练审核准入 33/100。

## 修复候选复审材料已导出（2026-12-08）

`scripts/export_repair_review.py` 重新核对全部 81 份原题包与 v3 的逐题 CPU 重放结果，导出 23 题、24 条候选（Q30 有两版）。`runs/clause-collection-server-ready-20261203/prefix100-repair-human-review-20261208/` 含完整原表、原链与候选见证、候选指纹、官方参考及两份空白审核表。顺序优先 Q13-1、Q30-1/Q30-2、Q56-1。第 5 项核查候选保留的证据能否支持官方参考，候选没有新生成答案。本批仅复审候选证据，错误负例和正式训练准入另行核对。当前无新增批准，准入 33/100。

## 真人审核者 B 的 Q1 复核已入档（2026-12-08）

B 根据更正后的表格将 Q1 五项都判通过、N1 判合法、N2 判错误。仅更新 `prefix100-human-review/reviewer-B-human.jsonl` 首条，新 SHA256 为 `1d559d1ee5a75267e0bc831b4f7ea2de3723ffde35209759956538f698a95e33`。`human-B-events/001-recheck-20261208.json` 保存用户理由、新旧记录、输入哈希和复算结果，原 B 表存 `reviewer-B-human.before-q1-recheck-20261208.jsonl`。用正式 `approve()` 复算，双方五项均通过增至 40/81，负例标签分歧降至 42/161。A 将 Q1 两条变异均判合法，因此 Q1 无双方共同判错的负例，审核准入仍为 33/100。下方旧进度的 Q1 待办已结，完整来源隔离和共同 token 预算仍待完成。

## 同列跨实体证据候选完成 CPU 重放（2026-12-08）

`scripts/inspect_review_repairs.py` 新增同列比较候选。原链逐次筛选不同文本并删空时，分别在共同输入域重放两个已在题面出现的条件。两边各有匹配且行域不交叠后，用现有 `in` 过滤保留并集，并验证候选行域等于两边的原行集合。后续聚合或筛选列为待审，复审需判断证据能否覆盖整题。81 包重放得到 3 份这类候选，Q13 Nicklaus r9 与 Pate r2，Q30 Lavín r18 与 Junqueira r1，Q56 February r3–r7 与 April r0–r2。完整输出在 `runs/clause-collection-server-ready-20261203/prefix100-review-repairs-v3-20261208/`。不同列的成对条件和非相邻过滤待后续处理。审核文件及题包 SHA 一致，正式准入仍为 33/100，Q1 真人 B 复核和正式训练条件待完成。

## 空结果证据修复候选完成 CPU 重放（2026-12-08）

`scripts/inspect_review_repairs.py` 通过原题包重放 81 条操作链并核验行域见证。21 条空终态产生保留删空前行的候选，证据按稳定列 ID 显示，延后比较的操作另列供复审。7 题触发极值范围告警，其中包含 Q8、Q55、Q81。161 条原变异中 92 条可见值和有序行域相同、56 条有变化、13 条执行失败；这些统计只说明重放结果，语义判断仍由人工给出。正式产物位于 `runs/clause-collection-server-ready-20261203/prefix100-review-repairs-v2-20261208/`，先前关键词较窄的初版保留供对比。原队列归档终态 exit0，未启动新队列。A、真人 B 和原题包 SHA 均一致，审核准入 33/100，Q1 仍待真人 B 复核。跨实体比较计划修复、候选语义双审、完整来源隔离和共同 token 预算仍待完成。

## 真人审核者B Q1–Q81已完成转录（2026-12-07）

用户确认自己是审核者B，并提交Q1–Q10的逐题结论及理由；Q11–Q81标签按用户提供的审核者B记录转录。真人B表为 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-B-human.jsonl`，81/81条均绑定原题包。Q1、Q8曾发生录入顺序错误，已按用户原始五项顺序更正，并在对应事件中注明；Q1–Q10的逐题理由保存在 `human-B-events/001.json` 至 `010.json`，Q11–Q81标签事件保存在 `human-B-events/011.json` 至 `081.json`。未改A表、独立AI-B表或原始题包。B真人表SHA256=`92e4608c273829b63ac689eab0b09780514566a95b86eb2a32d8ca4477cf6ef5`；原空白模板备份和更正前备份均保留。

按正式 `approve` 规则复算：81题中，A/B五项正链检查均通过且至少一条相同负候选均被双方判为错误的有 **33/100** 次尝试；其余19次失败仍计入100题分母。正链标签一致78/81；负候选标签有43处不同，保留分歧、不自动合并。33/100低于70/100门槛，且完整来源隔离和五组真实token共同预算尚待通过，故不训练、不扩采、不启动GPU。用户身份与独立性按其声明登记，程序不能独立验证审核者身份或盲审过程。

## 人工审核门槛CPU离线诊断完成（2026-12-07）

按 `tableqa/domain_supervision.py::approve` 的核心准入条件，只读核对A/B审核、题包和coverage：100次中81 candidate_complete、19 failed（条件6、计划13）；两位真人各审81份。两人五项正链检查全部通过39/81；至少共同判一条负候选无效72/81；同时满足者33/100，低于70门槛。48条未联合批准中39条为正链未全过但有共同无效负例，6条正链全过但无共同无效负例，3条两项均不满足。161条负候选有43个标签分歧（40个删步骤、3个反转排序）；正链标签差异涉及Q1、Q5、Q8共4个检查字段。各正链项至少一位审核者未通过：条件完整性15、操作语义24、行域见证11、证据完整39、答案支持39（类别重叠，不可相加）。

### Q1审核材料展示错误更正

助手此前展示Q1时将c2/c3表格值错移，误显示r2的general classification为Evgeni Berzin；原表实际r2、r3的c2均为moreno argentin，Evgeni Berzin在c3 points classification。冻结teacher trace和题包均确认筛c2后输出r4–r23，再筛winner后为r21。Q1真人B已保存的行域/负例判断可能受助手错误展示影响；保留原记录，不自行改签，等待B按更正材料重新判断。更正说明保存在`review-gate-diagnosis-20261207/q1-reviewer-b-recheck-note.json`。其他统计按已签标签计算，当前仍33/100；没有模型调用或训练。
诊断报告和48条未批准逐题清单位于 `runs/clause-collection-server-ready-20261203/review-gate-diagnosis-20261207/`。报告提出的CPU优先修复方向为：实际执行重放校验行域见证；保持全局最值与跨实体比较的比较域；给否定命题保留反证行而非单靠空结果；仅把重放确认确实缺失关键条件/证据的变异作为待审负例。以上均是待验证方向，不是已实现或已提分的结论。原审核标签、AI-B记录和题包未改动；未调用模型、训练或启动GPU。正式训练仍需至少70/100、完整来源隔离和五组共同token预算全部通过。
## AI审核者B第1–81题已填完（2026-12-07，当前状态）

用户明确指定助手担任AI审核者B。已依据81份原题包逐条填写 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-B.jsonl`，全部标记 `reviewer_id=reviewer_B`、`reviewer_type=ai`；逐题事件记录在 `ai-B-events/001.json` 至 `081.json`，分批修改前备份为 `reviewer-B.before-ai-*.jsonl`。本次未修改A真人审核记录或原始 `packets.jsonl`；A文件SHA256=`6a1dd5ca6bed18c4a22d5ace6c4ddc3379e63a67041984bca666ada1bb3cf29e`，题包SHA256=`3500e185c1ae34363a5ef3dadeebf0108037ddae0995eec13639a434faf2b9a6`，B完成版SHA256=`9046c3f050b89b0a6a677619adb0a86870272c2cd1e9452f8ae570eb760af0d5`。AI审核并非盲审：本对话中已出现A的判断，B事件记录了这一限制。

B的正链逐项通过数：条件完整72/81、语义57/81、行域见证80/81、证据充分43/81、答案支持43/81；160条可比负候选中，68条判为无效、93条判为有效（另有1题只有一条候选）。与A逐项对比后，正链分歧为：条件11题、语义2题、行域9题、证据2题、答案支持2题；160条可比负候选中有69条结论不同，需保留分歧供后续裁决，不能将AI判定自动覆盖A。

AI审核不等同第二位真人签审；当前不构成双人真人批准，不批准训练或自动扩采。不得把81条AI记录标成human，也不得据此声称盲审或双盲完成。

## 历史快照：审核者A第81题已按用户明确判断保存（2026-12-07，B审核开始前）

用户第81题条件完整性、原链语义、最终证据及答案支持判不通过，行域/来源见证通过；N1错误、N2合法。已仅更新 `prefix100-human-review/reviewer-A.jsonl` 第81条，绑定 `e4debcdf0a269522a899ea648657feae15b3ac816dec5ab1f4272ee5b22a3e67`、样本 `2-12126919-1.html.csv:8`；`human-A-events/081.json` 保存判断映射与理由，`reviewer-A.before-081.jsonl` 保存修改前副本。该记录是B审核开始前的快照：当时A已审81/81、B0/81。现已由AI B完成81/81；AI身份不等同真人双审，双人真人批准仍为0，仍不得批准训练。

## 审核者A第71题已按用户明确判断保存（最新人工进度）

用户第71题五项检查均通过，N1/N2均判错误。已仅更新 `prefix100-human-review/reviewer-A.jsonl` 第71条，绑定 `746b8b9141dc66491367398aa7295a7cce669542c4353b648437015c18acd0ce`、样本 `2-14342592-3.html.csv:0`；`human-A-events/071.json` 保存判断映射与理由，`reviewer-A.before-071.jsonl` 保存修改前副本。Reviewer B 与 `packets.jsonl` SHA256保持不变。A已审71/81、B0/81，双人批准仍0，未批准训练。当前待展示第72题 `568cc472684d884e03349f04a439c8264f10cba896f390aeb53de45e7ded483a`，待用户独立判断。

## 审核者A第70题已按用户明确判断保存（最新人工进度）

用户第70题五项正链检查均通过，N1/N2均错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第70条，样本 `2-10775890-12.html.csv:1`；r0满足Junction Oval、16 July 1960、24700。`human-A-events/070.json` 保存判断，`reviewer-A.before-070.jsonl` 保存修改前副本；B与packets SHA不变。未批准训练，第二位真人审核仍缺。当前待展示第71题。A已审70/81、B0/81。

## 审核者A第69题已按用户明确判断保存（最新人工进度）

用户第69题：条件、原链语义、行域/来源通过；证据充分性与答案支持不通过；N1/N2均错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第69条，样本 `2-17085947-32.html.csv:8`；用户确认r5 Nicola Spirig排名6，链筛=7后空集，未保留排名6反证。`human-A-events/069.json` 保存理由，`reviewer-A.before-069.jsonl` 保存原记录；B与packets SHA不变，未批准训练。当前待展示第70题。A已审69/81、B0/81。

## 审核者A第68题已按用户明确判断保存（最新人工进度）

用户第68题五项正链检查均通过，N1/N2均错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第68条，样本 `1-25851971-1.html.csv:3`；筛前7集后筛Karin Gist仅余r6，用户据此判定“All episodes up to 7”命题为假且证据充分。`human-A-events/068.json` 保存判断，`reviewer-A.before-068.jsonl` 保存旧记录；B及packets SHA不变，未批准训练。当前待展示第69题。A已审68/81、B0/81。

## 审核者A第67题已按用户明确判断保存（最新人工进度）

用户第67题五项正链检查均通过，N1/N2均错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第67条，样本 `2-16652101-4.html.csv:1`；r5为成绩7.26、道次8。`human-A-events/067.json` 保存判断，`reviewer-A.before-067.jsonl` 保存修改前副本；B和packets SHA不变。未批准训练，第二位真人审核仍缺。当前待展示第68题。A已审67/81、B0/81。

## 审核者A第66题已按用户明确判断保存（最新人工进度）

用户第66题五项正链检查均通过；唯一提供的N1判错误；题包未提供N2，用户标记无法判断。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第66条，样本 `2-11916083-13.html.csv:0`。用户确认过滤后的r0、r2、r4、r6、r8、r10共6行均属于coin and puck set。`human-A-events/066.json` 记录N2未提供，`reviewer-A.before-066.jsonl` 保存修改前副本；B与packets SHA不变，未批准训练。当前待展示第67题。A已审66/81、B0/81。

## 审核者A第65题已按用户明确判断保存（最新人工进度）

用户第65题五项正链检查均通过，N1/N2均错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第65条，样本 `2-1598164-6.html.csv:0`；r2和r3分别为2010年1月Africa Open与Joburg Open。`human-A-events/065.json` 保存判断，`reviewer-A.before-065.jsonl` 保存修改前副本；B和packets SHA不变。未批准训练，第二位真人审核仍缺。当前待展示第66题。A已审65/81、B0/81。

## 审核者A第64题已按用户明确判断保存（最新人工进度）

用户第64题：条件完整性和原链语义不通过；行域/来源、证据及答案支持通过；N1/N2均错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第64条，样本 `2-10885968-6.html.csv:6`。用户将tie解释为平局；原链只定位对阵r2，未比较比分。r2双方108与136，非平局；原表证据支持假答案。`human-A-events/064.json` 保存判断，`reviewer-A.before-064.jsonl` 备份原记录；B与packets SHA不变，未批准训练。当前待展示第65题。A已审64/81、B0/81。

## 审核者A第63题已按用户明确判断保存（最新人工进度）

用户第63题五项正链检查均通过，N1/N2均错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第63条，样本 `1-22078972-2.html.csv:1`；r6为季内第7集且18.15百万为全季最大观众数。`human-A-events/063.json` 保存判断，`reviewer-A.before-063.jsonl` 保存修改前副本；B与packets SHA不变。未批准训练，第二位真人审核仍缺。当前待展示第64题。A已审63/81、B0/81。

## 审核者A第62题已按用户明确判断保存（最新人工进度）

用户第62题：条件完整性、原链语义、证据、答案支持不通过；行域/来源见证通过；N1/N2均错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第62条，样本 `2-18578883-3.html.csv:1`。用户指出“heat 1”被用作小组1，但Brigitte Foster-Hylton实际在小组2（r6），反应时间0.162；原链机械行域正确但筛选映射错。`human-A-events/062.json` 保存理由，`reviewer-A.before-062.jsonl` 保存修改前副本；B与packets SHA不变，未批准训练。当前待展示第63题。A已审62/81、B0/81。

## 审核者A第61题已按用户明确判断保存（最新人工进度）

用户第61题五项正链检查均通过，N1/N2均错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第61条，样本 `2-16175675-2.html.csv:0`；r21满足圈数<20、发车位21、Aprilia三条件。`human-A-events/061.json` 保存判断，`reviewer-A.before-061.jsonl` 保存修改前副本；B与packets SHA不变。未批准训练，第二位真人审核仍缺。当前待展示第62题。A已审61/81、B0/81。

## 审核者A第60题已按用户明确判断保存（最新人工进度）

用户第60题五项正链检查均通过，N1/N2均错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第60条，样本 `2-10158277-2.html.csv:2`；全表仅r20标注Accident且车手为Adrian Sutil。`human-A-events/060.json` 保存判断，`reviewer-A.before-060.jsonl` 保存修改前副本；B与packets SHA不变。未批准训练，第二位真人审核仍缺。当前待展示第61题。A已审60/81、B0/81。

## 审核者A第59题已按用户明确判断保存（最新人工进度）

用户第59题五项正链检查通过，N1/N2均错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第59条，样本 `2-11548185-5.html.csv:2`；按用户本题判定口径，“season 5”对应表中季内集数05（第5集），r4日期符合。`human-A-events/059.json` 保存用户结论，`reviewer-A.before-059.jsonl` 保存修改前副本；B与packets SHA不变。未批准训练，第二位真人审核仍缺。当前待展示第60题。A已审59/81、B0/81。

## 审核者A第58题已按用户明确判断保存（最新人工进度）

用户第58题五项正链检查均通过，N1/N2均错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第58条，样本 `2-10784349-12.html.csv:0`；用户确认11 July 1964的6场计数满足至少6场。`human-A-events/058.json` 保存判断，`reviewer-A.before-058.jsonl` 保存修改前副本；B与packets SHA不变。未批准训练，第二位真人审核仍缺。当前待展示第59题。A已审58/81、B0/81。

## 审核者A第57题已按用户明确判断保存（最新人工进度）

用户第57题五项正链检查均通过，N1/N2均错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第57条，样本 `2-17982112-1.html.csv:2`；r5为Leopold Lions，主场Leopold Memorial Park。`human-A-events/057.json` 保存判断，`reviewer-A.before-057.jsonl` 保存修改前副本；B与packets SHA不变。未批准训练，第二位真人审核仍缺。当前待展示第58题。A已审57/81、B0/81。

## 审核者A第56题已按用户明确判断保存（最新人工进度）

用户第56题：条件完整性通过；原链语义、行域/来源、证据、答案支持不通过；N1/N2均错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第56条，样本 `1-26958265-17.html.csv:4`。用户指出February与April筛选被串为同列AND，应该分别计数（February 5场，April 3场）后比较。`human-A-events/056.json` 保存判断，`reviewer-A.before-056.jsonl` 保存修改前副本；B与packets SHA不变，未批准训练。当前待展示第57题。A已审56/81、B0/81，双人批准0。

## 审核者A第55题已按用户明确判断保存（最新人工进度）

用户第55题：条件完整性、原链语义、证据、答案支持不通过；行域/来源通过；N1合法、N2错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第55条，样本 `1-2453243-3.html.csv:1`。用户指出链先筛Virgil Fabian再取最大，丢掉其他导演比较对象；实际Virgil=7、Steve=4、其余各1，标签为真但原链没证明。`human-A-events/055.json` 保存判断，`reviewer-A.before-055.jsonl` 保存旧记录；B与packets SHA不变，未批准训练。当前待展示第56题。A已审55/81、B0/81，双人批准0。

## 审核者A第54题已按用户明确判断保存（最新人工进度）

用户第54题：条件完整性、原链语义、行域/来源通过；证据充分性与答案支持不通过；N1/N2均错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第54条，样本 `1-10621256-1.html.csv:2`。用户确认r2最高分120、平均分恰为49.76，不满足严格小于；链以空集结束，未保留等值反证。`human-A-events/054.json` 保存判断和理由，`reviewer-A.before-054.jsonl` 保存修改前副本；B与packets SHA不变，未批准训练。当前待展示第55题。A已审54/81、B0/81，双人批准0。

## 审核者A第53题已按用户明确判断保存（最新人工进度）

用户第53题五项正链检查通过，N1/N2均错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第53条，样本 `2-1252129-1.html.csv:1`；用户确认1961–1964区间内排名数字最小的是r4（1962年第4名），即最佳排名。`human-A-events/053.json` 保存判断和理由，`reviewer-A.before-053.jsonl` 保存修改前副本；B与packets SHA不变。未批准训练，因第二位真人审核尚缺。当前待展示第54题。A已审53/81、B0/81。

## 审核者A第52题已按用户明确判断保存（最新人工进度）

用户第52题五项正链检查均通过，N1/N2均错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第52条，样本 `2-1151047-4.html.csv:0`；r5同时满足初始BMI=42.2与Heba Salama。`human-A-events/052.json` 保存用户判断，`reviewer-A.before-052.jsonl` 保存修改前副本；Reviewer B与packets SHA256保持不变。未批准训练，双人批准仍0。当前待展示第53题。A已审52/81、B0/81。

## 审核者A第51题已按用户明确判断保存（最新人工进度）

用户第51题：条件完整性、原链语义、行域/来源通过；证据充分性与答案支持不通过；N1/N2均错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第51条，样本 `1-14460085-3.html.csv:6`。用户确认r18 Racing de Córdoba在1987–88积分为31，不满足严格小于31；原链得空集但未保留反证。`human-A-events/051.json` 保存理由，`reviewer-A.before-051.jsonl` 保存修改前副本；B与packets SHA不变，未批准训练。当前待展示第52题。A已审51/81、B0/81，双人批准0。

## 审核者A第50题已按用户明确判断保存（最新人工进度）

用户第50题：条件完整性与原链语义不通过；行域/来源见证通过；证据和答案支持不通过；N1/N2均错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第50条，样本 `2-17337726-61.html.csv:3`。用户指出题目要求识别并计数获胜者，原链只按agg分成14组并取并列最大值，没有回答题意。`human-A-events/050.json` 保存判断，`reviewer-A.before-050.jsonl` 保存修改前副本；B及packets SHA不变，未批准训练。当前待展示第51题。A已审50/81、B0/81，双人批准0。

## 审核者A第49题已按用户明确判断保存（最新人工进度）

用户第49题：条件完整性与原链语义通过；行域/来源、证据、答案支持不通过；N1合法、N2错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第49条，样本 `2-17102076-9.html.csv:9`。用户明确指出原表r7为New York且场馆Madison Square Garden，而“场馆≠MSG”的操作本应剔除r7，见证却保留r7，操作与见证矛盾。`human-A-events/049.json` 保存理由，`reviewer-A.before-049.jsonl` 保存旧记录；B与packets SHA不变，未批准训练。当前待展示第50题。A已审49/81、B0/81，双人批准0。

## 审核者A第48题已按用户明确判断保存（最新人工进度）

用户第48题：条件、原链语义、行域/来源通过；证据充分性与答案支持不通过；N1/N2均错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第48条，样本 `2-18506777-1.html.csv:4`。用户确认 r8 距离列=10.8，累计距离列=36.2；原链使用距离列正确，但空集未保留反证。`human-A-events/048.json` 保存判断和理由，`reviewer-A.before-048.jsonl` 保存修改前副本；Reviewer B 与 packets SHA256 未变，未批准训练。当前待展示第49题。A已审48/81、B0/81，双人批准仍0。

## 审核者A第47题已按用户明确判断保存（最新人工进度）

用户第47题：条件、原链语义、行域/来源通过；证据充分性与答案支持不通过；N1/N2均错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第47条，样本 `2-15950317-3.html.csv:7`。用户指出 r2 比分为 2–1 OT，可支持“第8场并非常规时间获胜”，但原链以空集结束、未保留该反证。`human-A-events/047.json` 保存逐项判断和理由，`reviewer-A.before-047.jsonl` 保存修改前副本；Reviewer B 与 packets SHA256 不变，未批准训练。当前待展示第48题。A已审47/81、B0/81，双人批准仍0。

## 审核者A第46题已按用户明确判断保存（最新人工进度）

用户第46题：条件完整性、原链语义、证据充分性和答案支持均不通过；行域/来源通过；N1/N2均错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第46条，样本 `2-17201619-10.html.csv:5`。用户指出题目询问12首MV平均时长，原链只按时长分组计数后筛5:30，未计算平均；实际约4:17。`human-A-events/046.json` 保存用户判断与理由，`reviewer-A.before-046.jsonl` 保存修改前副本；Reviewer B与题包SHA256未变，未批准训练。当前待展示第47题。A已审46/81、B0/81，双人批准仍0。

## 审核者A第45题已按用户明确判断保存（最新人工进度）

用户第45题：条件完整性、原链语义、行域/来源见证通过；证据充分性与答案支持不通过；N1/N2均错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第45条，样本 `1-2082992-5.html.csv:4`。用户指出两值在r9（Edmonton）中互换：小型=12.41、中型=11.07；空集没保留这条反证。`human-A-events/045.json` 保存逐项判断和理由，`reviewer-A.before-045.jsonl` 保存修改前副本；Reviewer B 与 packets SHA256 保持不变，未批准训练。当前待展示第46题。A已审45/81、B0/81，双人批准仍0。

## 审核者A第44题已按用户明确判断保存（最新人工进度）

用户第44题：条件、原链语义、行域/来源均通过；证据充分性与答案支持不通过；N1/N2均合法。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第44条，样本 `2-17326036-5.html.csv:3`；正链筛 November 18 后再筛 T. J. Ford (18) 得空集。用户认定语义结论正确，但最终证据未保留 Danny Granger (34) 这一反证。`human-A-events/044.json` 保存逐项判断和理由，`reviewer-A.before-044.jsonl` 保存修改前副本；Reviewer B 与 packets SHA256 保持不变。未批准训练。当前待展示第45题，须等待用户独立判断。A已审44/81、B0/81，双人批准仍0。

# Table-understanding 项目指南

## 审核者A第22题已按完整表复核后判断保存（最新）

用户第22题最终判断：条件完整性不通过、原链语义不通过、行域及来源见证通过、证据充分性不通过、答案支持不通过；N1错误、N2合法。理由为真实第2轮只有2场而非3场；原链取最大组回答了错误问题，N2删除该错误步骤后保留分组计数。已保存human-A-events/022及A第22条，B与packets未改。A22/81、B0/81、双人批准0。当前第23题待审。

## 审核者A第13题已记录（最新人工进度）

用户第13题条件完整性通过，原链语义、行域见证、证据充分性和答案支持均不通过，N1/N2均错误。已仅更新prefix100-human-review的A第13条；event/backup留档，Reviewer B与packets未改。A13/81、B0/81、双人批准0；标记为“答案碰巧命中参考标签但过程无证据”，未批准训练。当前展示第14题`7f43a7ae776aa2654d95a07e095afaca97fc8cfaef58a15c8385d3213fcda82f`。

## 审核者A第9题已记录（最新人工进度）

用户第9题五项正链检查全部通过，N1/N2均判合法。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第9条；`human-A-events/009.json` 保存用户理由与判断映射，`reviewer-A.before-009.jsonl` 保存修改前副本。Reviewer B 与 `packets.jsonl` SHA256 保持不变。A已审9/81、B0/81，双人批准仍0；本题没有确认的错误负例，不批准训练。用户要求每次回答后自动展示下一题；当前展示第10题 `e5ccd2e784b0222c5e7f77476c83098808c23f35c68ef82b13f55e3f4353c3dc`，等待用户判断。未启动训练、GPU或扩采。

## 审核者A第8题已记录（最新人工进度）

用户第8题判断：条件完整性通过、原链语义不通过、行域见证通过、证据充分性不通过、答案支持不通过；N1合法，N2错误。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第8条；`human-A-events/008.json` 保存用户原意与逐项映射，`reviewer-A.before-008.jsonl` 保存修改前副本。Reviewer B 与 `packets.jsonl` SHA256 保持不变。A已审8/81、B0/81，双人批准仍0；正链被A拒绝但尚无B复核，不批准训练。当前待审第9题 `681b53434b2d30bbd82668a5f0adb83b761e698a2d4b1e8581bedc9014296f51`，需展示材料后等待用户判断。未启动训练、GPU或扩采。

## 审核者A第7题已按用户明确判断保存（最新人工进度）

用户第7题五项检查均通过，N1/N2均合法。已仅更新 `runs/clause-collection-server-ready-20261203/prefix100-human-review/reviewer-A.jsonl` 第7条，绑定 `829d652349905cb69d3cb22ede37a037e699abc31fd93782b7b9e51ae626a104`、样本 `2-14649522-2.html.csv:3`；`human-A-events/007.json` 保存用户原意与映射，`reviewer-A.before-007.jsonl` 保留修改前副本。Reviewer B 与 `packets.jsonl` 的 SHA256 均保持不变。A已审7/81、B0/81，双人批准仍0；本题两条负候选均被判合法，没有因此产生可用的错误负例，不批准训练。当前待展示第8题 `ba0c31ce4474467d560a2496c39a2c368b45cfd889c683e5311ddcc5fadbf420`，须等待用户独立判断。未启动训练、GPU或扩采。

## 审核者A第6题拒绝正链并标记参考不一致迹象（最新人工进度）

用户第6题仅conditions_complete=true，其余positive_semantically_valid/domains_valid/evidence_complete/answer_faithful=false，N1/N2 negative_invalid均true。已只更新A第6条c3559003c42cb9e23a4501ccd9813a4b61c4bc342b1060fecb9b5f58a04f9505；human-A-events/006.json逐字保留用户详细理由（St Kilda73与Melbourne53、跨行/主客列错位、错误阈值和比较符、空证据不能支持0、N1数值歧义、N2仍空），before-006保留旧A，其余A/B/packets SHA保持。官方reference仍0，另留用户报告的不一致标志，不改标签/旧分数/旧归档。A6/81，其中前5正链检查全通过、1正链拒绝；B0/81、双人批准0，未训练。当前展示第7题829d652349905cb69d3cb22ede37a037e699abc31fd93782b7b9e51ae626a104：Detroit Lions观众60594，待判断。

## 审核者A第5题明确结论已保存（最新人工进度）

用户在排名题意/lt3/空QA证据讨论后仍明确第5题五项通过、N1/N2合法，按原话仅写A第5条9f2c68bf8dbeb66226607fc5e48a77b047c8eb7dadead335d5618aaa0aba4026；不把AI疑点替代用户判断。human-A-events/005.json及before-005保留依据和备份，其余A、B、packets核验未变。A5/81、B0/81，双人批准仍0、未训练。当前展示第6题c3559003c42cb9e23a4501ccd9813a4b61c4bc342b1060fecb9b5f58a04f9505：St Kilda与Melbourne分差；需如实展示跨行对比、空证据、数值串与阈值，不能以官方标签吻合代替过程审核。

## 审核者A第4题已按明确判断记录（最新人工进度）

用户第4题五检查全部通过，N1/N2均合法，已仅更新A第4条packet9bbdaaf07a7a963a1935ece27383bec796cdb2d0bfd28e4918fca630cd8b78c5。human-A-events/004.json和before-004保存原话/映射/备份，其余A、B、packets核验不变。A4/81、B0/81、双人批准0；未因模型提示存在疑点改写用户判断，也未批准训练。当前展示第5题9f2c68bf8dbeb66226607fc5e48a77b047c8eb7dadead335d5618aaa0aba4026：Costanera Center Torre1排名与3比较，原链筛lt3为空，需如实展示比较符、空证据及候选差异，等待用户判断。

## 审核者A第3题记录完成（最新人工进度）

用户第3题五检查通过、N1不确定、N2合法，已仅写A第3条packet00a1f0f036bbc7c587ac078373dc2fbbd9b3d1c15c746069a24c91065693daa0；五checks=true、N1 negative_invalid=null、N2=false，不把未知算错误负例。human-A-events/003.json保留原判断与映射，before-003保留旧A；其余A、B、packets核验不变。A3/81、B0/81、双人批准0，无训练/扩采。当前展示第4题9bbdaaf07a7a963a1935ece27383bec796cdb2d0bfd28e4918fca630cd8b78c5（Jeris Pendleton overall228），等待判断。

## 审核者A第2题已按用户判断记录（最新人工进度）

用户第2题五项全部通过、N1/N2均合法，已仅写reviewer-A.jsonl第2条packet75c7b159bfb996b3e65e74740ab1901963105587d095978e2823fdf755807695；human-A-events/002.json存逐项原话及结果，before-002保留旧A文件。其他A记录、B和packets均核验保持。A已审2/81、B0/81、双人批准0；两题均无已确认错误负候选，不绕过对比样本门槛。当前展示第3题packet00a1f0f036bbc7c587ac078373dc2fbbd9b3d1c15c746069a24c91065693daa0、Texas Wildcatters 2006–07季后赛，尚未录入判断。未启动训练/新GPU/扩采。

## 审核者A第1题已按用户逐项判断真实记录（最新人工进度）

用户明确以审核者A身份提交第1题：五检查全部通过，N1/N2均合法。已仅修改prefix100-human-review/reviewer-A.jsonl首条，reviewer_id=reviewer_A/type=human，五checks=true、两negative_invalid=false；绑定packet9676d78fdfe6bf374b2cb7801768b62e888b9a0dfd79cd3ed6e8c76a85c2f7e7及样本2-12261806-2.html.csv:1。human-A-events/001.json保存原话/映射/结果，reviewer-A.before-001.jsonl保存原模板。B和packets原件SHA保持，未代填B。A已审核1/81、B0/81，双人批准仍0；本题没有已确认错误负例，即使正链通过也不能按当前对比规则自动进入训练。历史report/integrity-check中的human批准0仍是当时快照，不覆盖旧凭证。接下来展示第2题75c7b159...（Stanthorpe最大人口9860），尚未记录该题判断。

## 2026-12-04 完整100成功结束、归档/本地重放/预算与待审材料已完成（最新终态）

原prefix100 worker492008/start1205566596已退出，成功terminal clause_collection_single_card_prefix100_replayed/exit0，unix1796356294.4492085；unix1796356676.0267863实核teacher100/QA100、两GPU空闲。禁止重启旧prefix1/20/100。用户即时继续后先暂停automation-2避免与本次验收重复；随后用户明确要求每半小时自动继续，现已将同一automation-2改为ACTIVE、MINUTELY interval30、目标thread01a23063-1ba9-7aa2-bd58-d4db1480e0b6。每轮先查运行/验收进程，只有空闲且前置齐全才接续，不绕过真人/隔离/预算，不另造重复任务。

archive-prefix100已真实执行：212原件归档SHA a51b1a2170c7468dc29442778c635237c2d05603aa886e35e772b07285de33ae，服务器100P+100QA及前20的40记录SHA保持；下载后本地冻结388文件和212结果SHA、100P+100QA消息/执行/非时间账本及父链/源绑定独立重放全部通过，prefix100-frozen-independent-replay/report.json实际完成，未用后续工作区代替冻结库。0新生成/权重加载/训练。归档不覆盖旧1/20。

全100 train：81 candidate_complete、19失败、63答案弱匹配、298调用、23修复、1输入超限(3605>3584)、0输出上限。失败13计划/6条件；详细终因5反馈依赖分块、4歧义数值、3唯一原文片段、2未解析条件、2缺列、1聚合命名、1JSON转义、1输入超限。28空证据/21弱命中，18非空或空的完成答案不匹配，不能硬拒绝所有空集或把答案命中当链批准。无同来源旧方法对照，不与独立Tab66比较，不是新确认/test准确率。

已知输入256144/输出14909token，各有1题未知，不能当完整总量；模型时段和59046.91秒非在线e2e。prefix100-input-token-audit真实两原tokenizer8文件SHA通过，298请求中297已记输入计数和逐题账本一致、1超限调用未知输入不回填；保存重建input IDs hash，不冒充原IDs/输出生成IDs验证。两模型全程单GPU0、教师BF16 CPU卸载后QA分进程，未新增GPU。

prefix100-human-review已生成81份完整域/见证待审包、100 coverage、先行条件trace/采集绑定、两空白独立真人模板和review-guide。81空白双审全被approve拒绝，388冻结文件SHA再次保持；0真人批准，机械变异负候选仍未判真错。prefix100-review-budgets实际用原3B tokenizer重放81包域、无损codec，B0—B4正链及QA各81预算内、81各有至少1可容纳负候选，机械潜在共同预算81/100；不构造human_approved记录、不证明语义门槛达成。完整dev/test普查仍未解除。正式训练/扩采/确认/test/默认切换均未执行，下一步须真人审核与隔离补证，不凭81机械完成自动训练。diagnostic、review、budget、token、local replay目录均在runs/clause-collection-server-ready-20261203。详docs/clause-first-collection-20261203.md。四集历史独立45/66/BLEU26.7498/Hi49不变，整体目标未达；新代码文档未推GitHub。

## 2026-12-04 接续现场仍教师90/100；完整dev/test原始普查前置未解除（最新）

最新unix1796349982.8774574实际核对原492008/start1205566596和teacher492009/start1205566602均存活、teacher/run、教师90/100、QA20/100，GPU0约32968MiB/64%，无terminal；相距上轮约9分钟，不能据同一落盘数判定卡死，进程仍运行。未重复启动、改提示或训练。原100成功终态前全量归档/分析仍不能执行。

等待时检查完整dev/test原始隔离证据：本地official-training-raw.zip仅有tabfact/tokenized_data/train_examples.json（不是dev/test全量）；本地data目录不存在，服务器三个历史候选路径raw-tabfact/tokenized_data、data/raw/tabfact-official、data/raw/tabfact-full.tar.gz均不存在。只说明这些已查路径无原始证据，不声称全盘没有数据/证明无重叠。现有已知历史身份排除仍有效，但完整official dev/test普查前置未完成，正式训练不得因16待审包或候选弱命中而绕过。未下载新数据、未将dev/test题面/答案送入生成提示，无新GPU调用。

## 2026-12-04 原100队列教师90/100；冻结/复用/单卡现场复核通过（最新）

最新进度unix1796349432.6110964：原worker492008/start1205566596及teacher492009/start1205566602实际存活，teacher/run、教师90/100、QA20/100，无terminal。GPU0约32968MiB/78%，GPU1未使用。后续仍查同原PID/start，不能重启旧队列或把QA20当作全100回答完成。

新增只读check-live-bindings.py实际执行于unix1796349505.7378776：378冻结源码、4冻结输入、100来源、原前20的40条复用记录SHA全部保持；子进程PID/start仍一致、/proc环境实际CUDA_VISIBLE_DEVICES=0。仅读取指定CUDA项，不输出其他环境/凭据，不读中途答案得分；0新生成/训练。凭证runs/clause-collection-server-ready-20261203/prefix100-live-bindings.json。

archive-prefix100.py已上传远端独立路径，SHA本地远端一致4fc3c674fbcaab81827dc1162c15f4475c2d77f448968eb7bbbc4db73c8d97ce，但尚未执行，不能称完整100归档/重放已完成。仅待真实成功终态/原进程退出/租约释放才运行；之后下载SHA、本地100P+100QA+原20复用验证、真实token输入、全量错误/审核包，仍需两真人及完整隔离/预算门槛才能训练。当前human批准0，四集独立成绩及默认不变、目标未达，无新GPU队列/训练/推GitHub。

## 2026-12-04 原100队列教师53/100，前20真实输入token复核完成（最新）

最新unix1796329161.8923347实核原worker492008/start1205566596、teacher492009/start1205566602均身份一致存活，teacher/run，教师53/100、QA20/100，无prefix100-terminal。GPU0约32506MiB/87%，GPU1未使用，旧队列不重启、配置不改。完整100尚未结束，不能运行全量归档或宣称新合格率。

新增本地audit-completed-inputs.py --prefix20/100：先核已完成归档/冻结源/来源绑定，教师和QA tokenizer各4文件SHA对原protocol.model_files，再用真实apply_chat_template重建每次实际消息，核对已有响应input_tokens及完整已知账本；未知项不回填，前后结果原件SHA保持。不加载LLM权重/不生成。前20真实59请求全部输入计数一致、未知0、预算超0，proof在runs/clause-collection-server-ready-20261203/prefix20-input-token-audit；对应请求/重建input IDs hash已保存。原后端未保存原input/output IDs，不能把重建hash称逐ID比对，也不能验证生成output IDs或据此补写输出成本。

本入口已实际完成20，尚未对100执行；完整100后在原全量验收顺序中加入同口径token审计。不改旧归档/proof、不新增GPU或人工标签，human批准0、未训练。完整100归档和人工审核前置仍生效，目标未达、四集独立成绩与默认不变。docs/clause-first-collection-20261203.md追加此实际凭证，代码文档未推GitHub。

## 完整100后处理入口已准备并通过前20 CPU验收（最新接续）

最新unix1796313640.8125474原prefix100 worker492008/start1205566596及teacher492009/start1205566602仍实际存活、teacher/run，无terminal，teacher28/100、QA20/100；GPU0约33196MiB/75%，不使用GPU1，不重启或修改冻结推理包。不是完整100完成，不把本地后处理准备当实际全量结果。

新增本地diagnose-completed.py和build-completed-review.py显式--prefix20/100及新--output，复用旧入口逻辑但保留原输出。已对验收前20真实运行：诊断counts/失败/costs逐项不变，5份包/覆盖/绑定/双审文件逐字一致，16空白双审全被approve拒绝。两个入口用--prefix100均在缺100独立重放证据时于输出创建前拒绝，真实负例日志与validation.json保存runs/clause-collection-server-ready-20261203/completed-entry-validation。0新生成/训练/人工标签，未改冻结GPU代码。

接续顺序：原成功终态+进程退出+租约释放→archive-prefix100服务器真实重放/原40复用SHA→下载SHA→verify-completed-local --prefix100新输出（默认prefix100-frozen-independent-replay）→diagnose-completed全100→build-completed-review全100→两真人独立批准+完整隔离/真实token共同预算→满70/100才可训练。当前后100五步均未实际执行，不自动训练；正式dev确认/test不运行。详docs/clause-first-collection-20261203.md准备清单。历史四集及默认不变、整体未完成，代码文档未推GitHub。

## 2026-12-03 完整100队列推进至24教师记录；16份人工待审包已真实生成（最新）

最新unix1796311512.5949976实核原prefix100 worker492008/start1205566596及teacher492009/start1205566602仍存活、teacher/run，无terminal；teacher24/100、QA20/100，仅GPU0约32504MiB/67%，GPU1未使用。不是完整100终态，勿启动第二队列或更改冻结配置；继续用observe-prefix100.py核原PID/start。原前20结果及SHA不变。

等待期间新增本地build-prefix20-review.py，从已SHA验收的388文件冻结库读取原20来源并重放，16 candidate_complete全部成功转为domain_supervision.make_packet，无预算/语义自动批准；4失败完整保留coverage共20。输出runs/clause-collection-server-ready-20261203/prefix20-human-review：packets16、collection-bindings16（条件阶段tracehash/先行条件绑定/原采集hash）、两独立空白reviewer模板及完整review-guide；每包均有待审负变异，不当作已证明错误负链。未按答案匹配筛包，条件仍未批准模型提案。integrity-check.json实际确认16空白双审全部被approve拒绝、388冻结文件SHA保持，0新模型调用/训练/真人批准。仅20前缀材料，不能当100完整70%门槛达成。

本地verify-completed-local.py补完整100验收时原40条复用记录覆盖及SHA对旧20归档双向核验；archive-prefix100.py修正预算错误提示，仅验收工具未改运行源码。完整100归档/重放仍未执行，须等待成功终态。全回归不重复（冻结推理代码未变），此前991项978过13跳过仍原时点。整体目标/历史四集分数/默认不变，代码文档未推GitHub。

## 2026-12-03 前20题完整归档重放完成，同一冻结100题已接续（最新）

VPN本轮先断开（aTrustVNIC Disconnected/无10.*路由/两次SSH超时），用户「已连接」后已实测SSH恢复，不沿用阻塞状态。原prefix20 worker392752/start1203853777已退出，成功terminal clause_collection_single_card_prefix20_replayed/exit0，unix1796303819.5687246；teacher20/QA20齐全，禁止重启旧prefix1或prefix20。

prefix20服务器重放及本地冻结源码独立重放均20P+20QA通过；388冻结原件与51结果原件SHA前后保持，归档be8a762f25649042aa622c36ef473584a9640f2bbdca9cf179e1774bcacd977a。本地verify-completed-local初版误把protocol文件SHA当canonical digest而停在协议检查，失败目录保留；已修正为原文件SHA，新prefix20-frozen-independent-replay实际完整通过，不跳过协议/绑定。未做本地逐token ID核验；没加载权重/新生成。

前20训练题16 candidate_complete/4失败，14/20答案弱匹配、4修复、59调用；0输入超/输出上限，已知token输入53153/输出3269，模型时段和12075.17秒非在线e2e。失败3计划（1数值歧义128 (2 7 )、2反馈依赖分块）/1条件unresolved，5题空证据不自动判错。0真人批准、非新独立准确率，不与Tab66或旧协议不同来源对比归因。runs/clause-collection-server-ready-20261203/prefix20-diagnostic实际生成全20案例及报告，不按结果改提示。

用户继续任务后接续同冻结100来源剩80题，不扩来源、不训练。唯一新prefix100 worker492008/start1205566596，teacher492009/start1205566602，启动unix1796309100.722981，最新unix1796309133.8928185两进程start实际存活、teacher/run，teacher20/100、qa20/100为已复用前20，尚无新终态/新持久记录；当时GPU0仅17MiB，仍模型SHA核验/加载前，不宣称已生成。原32B BF16 CPU卸载+原3B分进程仅GPU0，最多320次新生成，全100最多400（已59+剩至多320=379实际可达上界），每题全程共享一次修复，冻结源码/提示/模型/来源不变。prefix100-reuse-before.json绑定原40记录SHA，未来必须确认不变。

后续直接observe-prefix100.py核原PID/start与prefix100-status/terminal；旧observe-prefix20/profile仅历史，不用于新队列。成功终态须clause_collection_single_card_prefix100_replayed/exit0。archive-prefix100.py已准备/语法通过但未执行，需成功/原进程退出/租约释放/100P+100QA重放/旧20不变才归档；verify-completed-local.py支持100但尚无100归档可验。完整100后机械、答案弱匹配、人工批准分别统计；真实共同语义合格<70%不训练/扩采。全回归仍991项978过13跳过，本轮未改冻结推理库。docs/clause-first-collection-20261203.md追加结果与接续。四集历史独立45/66/BLEU26.7498/Hi49及默认不变，整体目标未达，未推GitHub。

## 2026-12-03 首题单卡真实完成并独立重放，固定前20题已接续（最新）

首题旧worker384318/start1203709142已退出，profile-terminal为clause_collection_single_card_prefix1_replayed/exit0，unix1796291202.8453817。条件/计划/QA共3次真实调用、0修复，candidate_complete仅机械完成，人工批准0，不报单题准确率。9原件归档prefix1-completed.zip SHA2090be0fe557bb74947b9a1246497d3595ca26887d8932e04f8ab279e70aab1a；本地SHA和teacher/QA真实消息、执行、非时间指标、父链hash独立重放通过，prefix1-local-replay.json已实际完成；尚未本地逐token ID复核，不夸大验收。

同一冻结100来源的前20题已启动接续：原目录/memory/tableqa/runs/clause-collection-profile-20261203，新worker392752/start1203853777、teacher392753/start1203853781，启动unix1796291972.5333133。最新unix1796292135.3824522两PID/start实际存活，teacher/run，teacher1/20、qa1/20（复用首题），无prefix20-terminal。GPU0约32508MiB/86%；GPU1的338443为其他进程，不使用或操作。两模型仍分进程串行、32B BF16 CPU卸载，来源/提示/预算未改；新19题最多76次生成，含已完成首题前20总上限80，非训练/扩采/默认切换。不能把100注册分母写成20题已完成，更不能把中途candidate完成当语义批准。

后续先查prefix20-launch/status/terminal及上述原PID/start，不重启旧prefix1或新队列。runs/clause-collection-server-ready-20261203/observe-prefix20.py只读保存prefix20-observer.jsonl和latest观察；旧observe-profile.py绑定首题旧PID，不应用来判断新队列。首题两记录SHA仍为teacher2cb219ea1f3781676faf271f0d5b5a345b744994e55b2dae23daa9c7b582cdca / QA a7e2f65bd039b023579e9d37ba205ce9fc5643a196b10b7cc2a9ff396378f3a6。

archive-prefix20.py已准备/语法通过但未执行，要求新成功终态、原进程退出、租约消失、20计划+20QA真实重放与预算/父链绑定后才归档；不覆盖首题归档。全回归仍991项978过13可选跳过，本轮未改冻结推理源码；不重复跑无变化全回归。新文档/代码未推GitHub，四集历史独立45/66/BLEU26.7498/Hi49不变，整体目标未达。

## 2026-12-03 条件提案新入口完成独立预检，首题单卡BF16可行性已启动（最新）

原42缺条件源审计：20不完整JSON围栏、4比较符、4引文、7旧断言能力/不确定、2输入超、2其他JSON、2数值、1参数；这42源80返回中40上限不完整/39完整JSON旧校验拒绝/1其他JSON，另2后端超。只机械归因，不当人工误拒，484原件SHA及100旧首请求保持。audit_clause_collection_sources.py与runs/clause-collection-source-audit-20261203保存原件定位。

新增clause_collection.py独立原文条件提案→原四类计划→程序执行QA，纯train Wiki/Tab，先行片段不来自计划/参考；不再要求采集阶段生成可执行最终断言，但语义仍必须真人批准，不替换旧role严格协议或分数。完整JSON/唯一原文/不确定严格检查，不自动补全。collect/complete/replay支持教师批次结束后卸载、QA分进程单卡，共享一次修复/最多4调用，失败/未知成本保留；新run_clause_collection.py有freeze/preflight/teacher/qa/export，活跃阶段租约失败保留防并发，不自动清理/重启。正常candidate_complete不是语义合格/训练批准。

新TabFact100/100表，seed clause-first-fresh-tabfact-train-20261203，samples bd53a258c84c73b155bfb193cbbd1fae48171979641c8f28d827019f5e4b2aec。原始132326身份注册/去重19417/未解析0，排题/表/结构/cell-bag后56990候选，身份hash选100，QA4096四重重叠0；未新证明完整official dev/test普查或预训练曝光。CPU真实两tokenizer：条件最大321、整表规划fixture3569、QA3564，100均输入内；整句片段/整表交接为研究者fixture，不是模型输出或充分证据。未来输出未知。

服务器/memory/tableqa/runs/clause-collection-profile-20261203已实际通过388SHA、100官方来源/完整train固定hash重算、300输入IDs/消息本地远端一致、原两模型全部文件与原Tab3B cp256适配器SHA及11项新CPU测试，无跳过/CUDA0/0模型生成；原32B实际64层BF16未量化。冻包f7e28e63feccb2a4e21c4ddd3f0a1be1b6b3448b0686a59ee0094cf60ad2f080。local ready/root已绑定源码，请勿修改冻结版本。全回归991项978过13可选跳过；旧loss Torch补验仍以原冻结报告为准。

唯一首题profile worker384318/start1203709142、teacher384319/start1203709147，启动unix1796290526.1821225，最新unix1796291029.1250076实际已完整加载32B17/17分片，原worker/teacher PID及start仍存活，GPU0 32938MiB，仍teacher/run、teacher/000与qa/000均未落盘、无terminal；生成次数/输出尚不能由持久记录确认，不记为0或完成。原32B前31层+embedding/head GPU0、33层CPU卸载，原BF16；教师进程退出后才QA。仅同冻结100前缀1题总上限4次生成，不自动继续99题、不训练。GPU1当前占用属另一个PID338443/GPU-96a0...，本profile不使用或操作它，不能再称GPU1空闲。本地server-ready保存CPUproof/launch、observer.jsonl与latest-observation.json；observe-profile.py只读检查原worker，可续用脚本，不复用旧exec会话。后续先查原PID/start及profile-status/profile-terminal，不重启、不改冻包。成功终态须clause_collection_single_card_prefix1_replayed/exit0，当前尚未出现。

原CPU预检session87982已结束；profile为脱离SSHworker，观察结束不代表worker结束。human批准仍0，整体训练目标未达，旧52审核仍待签认；新可行性不与旧33弱命中/独立Tab66比较。详docs/clause-first-collection-20261203.md。新代码文档未推GitHub。


## 2026-12-03 联合见证无损共享表示已完成真实CPU闭环，52条预算障碍解除（最新）

新增domain_codec.py独立typed-domain-refs-v1，r/u/c/e共享表+s七类型引用；解码只收wire与源行数，不拿实际表值/操作/执行结果补缺失。保留行序、组数、组分区/重复、空集、源列/源格，坏索引/bool/越界/未知/未使用池拒绝。原full-v1默认不变。新domain_contrastive_sft_refs_v1.json显式启用，记录/训练/真实prepare+QA/机制路由及CPU验收都绑定线格式，混格式拒绝。B4共享token取使用步骤最大权重、引用槽仍逐步加权；对比mask仍只操作对象，不是原长目标CE数值等价。

同旧52条train待审材料，全部无损往返及实际执行/evidence/QA消息不变；260组原v1提示/目标/掩码hash保持。规划fit36→52/52，最大目标1146→425；总目标25047→11534（约-53.95%），输入最大3287→3317；QA52都在预算内最大308/6，候选负链亦在预算。这是原100次中52条的全分支机械预算上界，不是语义合格率、模型新答案或准确率；QA回复为官方train标签控制fixture，0真实生成/LLM权重加载/正式训练。

runs/domain-refs-study-20261203保存real-cpu-report、52源×3阶段真实token IDs绑定及v1基线。服务器独立CPU29项测试全部通过无跳过、CUDA可见0，含新格式Torch反向/原真实Trainer一步更新与完整批次等价；52对prepare+QA、156组本地/服务器实际token IDs/消息一致，260旧绑定再复核。源码包387文件SHA510b181c294e9a030b3c763c8cc2ef8e9543f9a28a15dcf1b27080670187c869；报告/tests.log已下载runs/domain-refs-cpu-20261203，zip及387原件/本地对应源码输入又SHA复核通过。只读CPU全部结束，无可继续旧session或新GPU队列。全回归980项967通过13可选跳过；其中6项Torch在服务器实际补跑，日志runs/domain-refs-full-tests-20261203.log。

原100尝试按审核构建首失败42缺独立条件、6缺有效完整链、52待审；这是首失败分类，不证明只存在这些语义问题。真人批准仍0，52/100仍低70%；未扩采/训练/改分数/切默认。原审核包完整格式不变，人工仍审核完整语义见证，不因压缩另造标签。下一步修正独立条件采集/完整链产出并安排真人，仍需完整official dev/test隔离证明。详docs/domain-reference-codec-20261203.md。当前代码文档未推GitHub，原推送403尚未恢复，整体训练实验目标未完成。


## 2026-12-03 新监督计划已实现独立核心闭环，正式训练尚缺标签与合格来源（最新）

用户确认第三章优先、真实序列对比辅助损失、链与行域联合输出、自动预审后真人批准；CL-CoT待核实。新增domain_supervision/objective/training/pipeline/mechanisms独立模块、run_domain_supervision入口和domain_contrastive_sft_v1配置。原默认/旧TypedTrainer/第四章未改，不加RL或额外编码器，不增第五公开操作，不恢复摘要。

已实现B0—B4审核包→目标→真实offset掩码→五组预算共同来源→单卡训练→仅原开发评估→CPU重放→全部epoch选点。loss为操作/域/见证/答案各自归一CE，另0.1*softplus(0.2+s_negative-s_positive)，只评分操作对象；B4保护步骤权重2。未知/空集、原始/聚合物理单位、顺序和精确源格分开；等价list/ranges接受。人工审核绑定正链/独立声明和逐条负例，未知/AI/重复审核身份不批准；所有组必须共同预算交集，不允许baseline暗留长题。首次100共同合格<70%不训练/扩采；真实反向曝光/负链计算和各部分token记录。新路由仅机械域状态/冲突/空证据，完整条件可解析性路由仍未集成，不按参考选路，不重置一次共享修复。

最终本地全回归972项960过12可选跳过，runs/domain-sft-final-full-tests-20261203.log。Torch缺失的5项已在服务器CPU真实补跑：v3全部21新测试无跳过、CUDA可见0，包含Trainer一步更新/累积梯度等价、五组tiny模型优化及真实3B tokenizer输入IDs一致。v3源码380文件，zip a00d04cd5b931d4133cb3cc2a6f2749b428d864308611394b28b4bf3c4480509；原v1/v2也保留，v3报告/日志已下载。无LLM权重加载、真实生成或GPU训练。所有服务器CPU命令已结束，勿按旧session重启。

已核484原归档原件、从官方训练zip重建既有Tab train100；新runs/domain-sft-real-review-20261203含52可审核包、48机械/声明失败、两份空白真人模板及review-guide.md，0人工批准/0正式训练。52条B0规划全在预算，联合B3规划仅36在预算、最长1146目标token；36是机械规划预算上界，QA/负链与语义未批准，不是合格轨迹/新准确率。不能以这批旧尝试直接凑70%。隔离继承旧已知注册19317身份并补当前200开发题，未新证明完整official dev/test普查。原training-data目录是0批准的失败快照，代码后续有改动，不能当最终冻结包；签认后须使用build --output新目录重新冻结，保留旧证据。

正式3B单卡LoRA、三种子、独立确认与test未执行；GRPO关闭。当前无新GPU队列；不切默认，四集历史独立45/66/BLEU26.7498/Hi49不变。详docs/domain-contrastive-sft-20261203.md。上次Git本地51e9ec0推送403，尚无凭据恢复，本轮新代码文档未推GitHub。整体实施未完成，不把工程验收冒充数据/实验完成。


## 2026-12-03 范围保留候选CPU闭环完成；准备同步GitHub

新增tableqa/scope_evidence.py独立scope-evidence-preserving-plan-v1，沿用四类操作/原R2 QA/一次共享修复，只增加规划范围说明；真实逐步执行审计标记删空位置和排他题竞争值消失，不硬拒绝合法空集、不自动改计划。候选prepare/answer绑定方法配置/源表及真实审计，篡改拒绝；不接默认或第四章。新增5测试与原相关9测试共14通过；未做新GPU/训练/分数，候选提示尚无真实有效性证据。用户要求全代码推GitHub，正在全回归及提交检查；不把准备写成已推送。


## 2026-12-03 单卡规模对照864原件归档、400本地独立重放与差异诊断完成（最新）

已实际服务器归档/本地下载SHA fc1accf41a54926797e623ab85397bd426b790da91611db05e1599304be23d30，22581236字节/864原件；不含模型权重，绑定实际候选权重SHA和训练元数据，含冻结383payload、全部case/predictions、两实际tokenizer和官方tagged。原resume306444已成功结束，不重启。新archive-completed.py已实际执行；verify-local初版读QA成本层级错误停止，旧日志/部分产物保留；verify-local-v2.py读取metrics.qa后真实完成400回答/各自tokenizer输入长度/消息/执行/非时间账本/官方得分和原表配对CI一致，864原件前后SHA保持。未存生成输出IDs，不能称逐ID验证；0新生成/训练/本地权重加载。

local-independent-replay-v2/report.json及paired-cases实际生成。Wiki共同对54/共同错41/7B改对2改错3；Tab共同对73/共同错17/改对6改错4，十个改分均0→1。共同错准备14+4、空证据6+4、非空待语义审21+9。准备成功后空证据Wiki9（3B/7B命中3/2），Tab24（命中19/20），命中非链批准，也不能硬拒绝全部合法空集。nt-13637原表Herbie38.79/Lionel29.14均符合题面，官方单参考仍保留得分，勿把此例标成确定推理错。Pedro连续1966/1963交集空仍7B命中，only-France筛掉其他国反例，支持继续输入域/并列范围验收，不是新自动训练许可。

两规模QA次数Wiki各86、Tab各96，0QA修复；token输入/输出Wiki各21631/651、Tab各24798/576。没有规范预热/e2e重复，不宣称后台时间构成加速比。结果仍57/56与77/79，均CI跨0，不切默认。详docs/qa-7b-matched-results-20261203.md。后续只用单卡；当前无新GPU队列，完整P0—P3尚未完成、未推GitHub。


## 2026-12-03 单卡7B两集队列已成功完成（最新终态）

resume队列306444/start1202363479已成功终态matched_qa_scale_two_datasets_replayed/exit0，unix1796280829.868939；不得重启原299851或resume队列。两卡当前实核各14MiB/0%，无训练占用；本轮所有模型仅GPU0串行。

本次同源原开发各100题：Wiki retained3B57%、7B56%，差-1pp，原表配对95%CI[-5,+3]pp；Tab retained3B77%、7B79%，差+2pp，CI[-4,+8]pp。各组报告200回答重放，共400；两组均训练1epoch32/256步验收通过。Tab7B权重ed6fdf9e1451bcf7f176f752484a2e8cc794be8e177c6c5afa250eb0c719a374。区间跨0，不能宣称可靠提分，不自动切默认。不是独立确认/正式test，不与历史独立45/66拼接。

已下载completed-reports/wikitq.json、tabfact.json、terminal.json并核对成功与200重放；尚未完整下载全部逐题原件/做本地独立重放，不将报告下载冒充完整跨机验收。下一步先完整归档与逐题差异诊断，不重复训练。完整目标未达，后续实验遵守单卡约束。


## 2026-12-03 用户要求所有实验单卡；Wiki7B训练完成、评分环境待接续（最新）

用户明确实验只用单卡，不双卡。后续训练和评测须限制单张物理GPU，串行运行；旧32B balanced配置不能不经显存评估直接用于新实验。当前7B原队列始终CUDA_VISIBLE_DEVICES=0，并非双卡。原299851已失败终态wikitq/evaluate exit1；Wiki训练已32步/epoch1验收通过，权重1156949fc995ffa08ecaecba384f90f58c745becdff1cbf6ed7140e5343976be。原3B100题QA已保存，官方评分子进程因PYTHONPATH缺少冻结库而ModuleNotFoundError停止；无新分数。准备独立resume-single-gpu入口只补PYTHONPATH，复用既有3B响应，接续Wiki评测后Tab训练/评测，不重复Wiki训练、不改冻结payload或旧失败凭证。已启动单卡接续PID306444/start1202363479；恢复状态查新resume-single-gpu-status/terminal，不再以原queue running判断。


## 2026-12-03 7B同源规模对照已实际启动（最新）

唯一队列/memory/tableqa/runs/qa-7b-matched-scope-20261203，PID299851/start1202292659；实际子进程299852/start1202292663已完成7B四分片加载；最新unix1796276614.22674原队列/start持续存活，Wiki训练14/32，无terminal。较早GPU0 27492MiB/100%，GPU1空闲。latest-observation.json及observer.jsonl保存真实只读记录，观察脚本已结束，不是训练队列结束。未出现terminal；后续先核对原PID/start/queue/terminal，不重复启动。训练后依次Wiki配对QA、Tab训练256步和配对QA，保留原3B，不调用32B新生成、不运行确认/test，不自动采用。

新入口scripts/run_matched_qa_scale.py，服务器payload-v2冻结383文件，zip b4a4fae7ff0d628c76ce2dcf1c9ebe2387b052e11828112f3ad5046b6f424663。旧payload第一次预检因本轮新入口误将组合适配器摘要当权重单文件摘要失败，未训练；已保留旧包/失败日志，修正为配置+权重组合摘要，新两项身份/篡改测试通过。v2服务器真实3B/7B训练编码/掩码与本地预算逐条完全相同，Wiki512/32步与Tab4096/256步均固定1epoch。7B官方11文件全SHA已实际通过，不是下载或预检待完成。

原开发各100题/既有R2教师准备已验证原题hash、协议绑定、原报告验证hash后复制；3B使用retained Wiki cp32/Tab cp256重新QA，不偷换Tab另一路cp512。服务器preflight与launch凭证已下载。无新准确率；四集历史独立45/66/BLEU26.7498/Hi49仍不变。Fe已有7B独立对照不改善，本轮不重复。完整P0—P3未完成，未推GitHub。


## 2026-12-03 第四章500批量CPU归档/本地验收完成；7B同源token预检中（最新）

原110392已成功终态500/1400/exit0，禁止重启。归档fa61bb773631372535ffd5add8b85e050807afea4c54ea57722b79700d43b71d/4663021字节、511payload已下载SHA一致。新本地verifier已实际核对500源组/1400真实token响应/事件账本、两tokenizer、冻结4输入/356旧库及原件前后SHA，fixture状态500ok。archive-entry-ready/local-verifier-entry-ready现executed=true；execution/local-verification.json保存。无本地Parquet/SQL再执行或官方语义准确率/训练批准。

7B预检先发现旧本地Transformers未读导出目录chat_template.jinja（模板None），已按该保存文件显式加载后重试，不自写新提示。session95322已正常结束，Wiki512/Tab4096两规模逐条编码/损失掩码及预算完全相同，输入最大3472/3569，目标最大96/7（具体以local-tokenizer-preflight.json为准）；训练尚未启动。勿重复运行/覆盖原结果。服务器原始7B文件身份仍须全核验，训练尚未启动。完整P0—P3未达，未推GitHub。


## 2026-12-03 用户同意新增32B+7B对照；已核对历史与同源训练输入（最新）

用户“可以”确认保留32B+3B并新增32B+7B规模对照。已查FeTaQA原7B对照及独立确认3B BLEU26.7498/7B26.3698，不重跑或声称升级必提分。服务器实际7B目录存在，两A40各14MiB空闲；尚未再次全文件校验/加载/训练。

实际读取保留Wiki checkpoint32/Tab checkpoint256 trainer_state均epoch1，32/256步（不能误用另一个Tab直接QA选择cp512替换当前retained）。已生成qa-7b-matched-scope-20261203：Wiki512、Tab4096原训练来源与记录逻辑hash/配置hash校验通过并复制，7B候选固定1epoch/同曝光32、256步，原3B不改，固定教师准备不新调32B。scope.json及baseline-checkpoint-state.jsonl保存。尚需实际7B文件/tokenizer编码/3584+512预算、固定原开发准备和baseline身份、冻结/服务器预检，当前training_started=false。

原CPU110392实核已成功结束500/1400/exit0，终态chapter4_collection_batch_fixture_replayed，unix1796246249.940441；尚未本轮归档验收，禁止重启。整体P0—P3未完成，未推GitHub。


## 2026-12-03 原CPU80/500存活，五项改进机制与缺口已盘点（最新）

实际unix1796242832.3718894原110392/start1198809832存活80/500、224受控请求、无terminal，不重启/改包。已核对条件role现有in/连续eq负例及Total明细输入域回归，不再编重复镜像测试；独立胜负分量链已有机制但不能当角色主管线统一集成。priority-mechanism-evidence-20261203.md逐项标明执行能力/真实声明/跨范围/人工证据缺口，不把CPU机制冒充提分或正式矩阵。

本轮0新测试/模型/训练/分数，后续继续原批量终态验收；完整P0—P3未达，未推GitHub。


## 2026-12-03 原CPU79/500持续存活（最新）

实际unix1796242786.832945原110392/start1198809832存活79/500、221受控请求、无terminal；4轮76→77→78→79，未改包/跳题/重启。execution快照及observer保存真实记录。观察session8235正常到期，勿write_stdin；到期不等于原CPU终态，后续查原PID/start。人工审核安排仍无答复，缺失标签不伪造；完整P0—P3未达，无新真实生成/训练/默认变化。


## 2026-12-03 原CPU75/500存活，审核安排仍待答复（最新）

实际unix1796242576.7511227原110392/start1198809832存活75/500、210受控请求、无terminal，4轮72→73→74→75。不重启/改包/跳题，execution快照和observer记录保持。观察session6788已按上限正常结束，勿write_stdin，不代表原任务终止；后续查原PID/start/progress/terminal。

真人审核安排尚无答复，不把沉默当批准或标签，独立CPU验收继续。整体目标未达，无新真实生成/训练/默认变化/推GitHub。


## 2026-12-03 原CPU70/500存活，P0真人审核交付口径准备/询问安排（最新）

实测unix1796242362.5736682原110392/start1198809832存活70/500、196受控请求、无terminal，不重启。已核对显式v2审核包98首声明/57首计划及两份null模板、2无声明/43无计划覆盖；文档p0-human-review-handoff-20261203.md明确独立human匿名签认/真假合法/机械与规则拒绝区分/未知不剔除/分歧裁决。不生成标签或训练批准。

已async询问用户是否可安排两位真人，属于缺失人工安排信息，不是GPU权限或暂停目标；尚无答复，独立CPU继续。不得把AI、模板或包生成当人工完成，P0正式5%门槛/Fe事实审核仍缺。完整P0—P3未达，无新GPU/训练/分数，未推GitHub。


## 2026-12-03 原CPU70/500持续存活（最新）

实测unix1796242317.1119227原110392/start1198809832存活70/500、196受控请求、无terminal；本轮4次65→67→68→70，未改运行包/重启/跳题。execution快照及observer已更新。观察session38844按上限正常结束勿write_stdin，不等于原任务终态；后续只查原PID/start/progress/terminal。尚无真实教师采集/训练/新成绩，完整P0—P3未达。


## 2026-12-03 原CPU63/500存活，完整P0—P3验收台账已对齐（最新）

实际unix1796242113.219669原110392/start1198809832存活63/500、176受控请求、无terminal，不重启/改包。已更新p0-priority-tracker-20261201.md与experiment-requirements-inventory-20261201.md的2026-12-03节：P0各独立训练14/28/33不配对比较且均不采用；完整长度已验收/collector CPU未终态，A/D/L正式矩阵/三种子/人工误拒和Fe事实审核/效率/正式test均仍缺。

新增docs/p0-explicit-schema-v2-train-results-20261203.md，绑定已完成484原件/100独立重放及33弱上界不扩采决策，不据机读格式错误静默改分。当前仅台账证据对齐，无新GPU/训练/分数，完整目标未达，未推GitHub。所有本轮工具会话结束，后续查原CPU身份。


## 2026-12-03 原批量CPU持续推进61/500（最新）

实际unix1796242050.6641076原110392/start1198809832存活61/500、170受控请求、无terminal；4轮57→58→60→61，原身份一致。未改冻结/跳题/重启，execution快照observer保持真实记录。观察session47712按4轮上限正常结束，勿write_stdin；结束不是原CPU终态。下轮检查原PID/start/progress/terminal，完整500结束再归档验收。0真实模型/训练/新分数，完整P0—P3未达。


## 2026-12-03 原批量CPU4轮持续推进至55/500（最新）

原110392/start1198809832实际unix1796241859.5127704存活55/500、154受控请求、无terminal。4轮实测47→51→54→55，原身份一致，不重启/改包/读官方分数。execution快照及observer保存。只读观察session62703已按上限正常结束，勿write_stdin；观察器结束不是原CPU停止。下一轮查原PID/start/batch/progress/terminal，真500终态及原PID退出后再归档。本轮0模型/训练/默认变化，完整目标未达。


## 2026-12-03 原批量CPU42/500存活，本地500归档token验收入口准备（最新）

实际unix1796241649.668591原110392/start1198809832存活42/500、117替身请求、无terminal，不重启/改冻结。新增verify_chapter4_collection_cpu_archive.py，终态下载后核对ZIP SHA/清单与解包原件、冻结4payload/356库与tokenizer、500身份/协议/fixture标记、实际token/解码及调用账本；明确local_parquet_or_sql_replay=false，无官方语义/训练批准。

仅语法检查/准备，execution/local-verifier-entry-ready.executed=false，当前没有归档/本地500验收结果；不能把脚本准备或旧审计当完成。新工具不改运行中的包，整体P0—P3仍未达，0新GPU/训练/分数，未推GitHub。


## 2026-12-03 批量collector CPU36/500存活，全回归944项通过（最新）

实际unix1796241569.7182553原110392/start1198809832存活36/500、100替身请求、无terminal，不重启/改冻结。完整回归session3472已正常结束，944项937过7可选跳过，日志runs/chapter4-collector-full-tests-20261203.log；勿write_stdin旧句柄。

新增archive-chapter4-collector-cpu-batch-20261203.py仅准备/语法检查，execution/archive-entry-ready.executed=false；要求原成功终态/原PID退出、500唯一源组记录与注册逐条一致、fixture_only/0模型/调用账本、冻结4输入SHA保持才导出。统计失败不抹除、不把CPU计数当问答准确率，不接受旧1200任务终态。尚未上传或执行归档。完整P0—P3未达，无新GPU/训练/成绩，未推GitHub。


## 2026-12-03 第四章真实原表500受控任务CPU验收已启动（最新）

独立目录/memory/tableqa/runs/chapter4-collector-cpu-batch-20261203，PID110392/start1198809832，启动unix1796241533.1181338；实际unix1796241534.5688372原PID/start存活、尚无progress/terminal。包1081eff984edd9a659e2275d30731a1072b39ea862b2c2367be825a962473bc2，4payload/13283字节已服务器SHA核验。部署实查MemAvailable>=192GiB/旧长度失败进程退出/前序CPU成功，96GiB硬限/单线程/nice10/禁用CUDA，不加载模型。

原共同DataBench train100/44表/500受控任务，通过新collect_batch逐题采集/token/原表fp/执行重放；固定count与真实题意无关，fixture_only/0模型/0评分/0训练，不入监督。绑定旧356库manifest/原80表报告与每表SHA，两实际tokenizer；尚无本候选终态/全覆盖归档，不能借旧1200或小表500测试宣称完成。

execution保存deployment/latest-observation，capture脚本绑定原PID/start；所有本轮工具会话结束，后续只查原PID/start和batch/progress/terminal，不重启或覆盖。第三章原v2已完成33弱命中不采用勿重启；完整P0—P3未达，未训练/推GitHub。


## 2026-12-03 第四章真实原表批量collector CPU入口准备（最新，未启动）

新增scripts/preflight_chapter4_collection_batch.py，绑定旧first-request356payload manifest/原80表report SHA/固定100来源，加载新collection模块、两实际tokenizer、逐表核Parquet SHA。计划通过collect_batch跑真实原表500受控count/view/read并各自重放，明确fixture_only/0真实模型/0评分/0训练，96GiB低优先级单线程部署仍待准备。collection批量输出新增fixture_only标记，避免受控记录混入教师监督。小表batch/单题8测试再次通过，脚本语法通过；尚无本入口服务器包/运行或100真实原表验收结果，不能借旧1200审计冒充新collector已通过。

原第三章v2已成功终态/本地100验收/33弱命中不采用，禁止重启旧21446。当前无新GPU/训练，完整P0—P3仍缺；下一步独立CPU冻结包/资源门槛/实际执行，再决定真实教师采集，未推GitHub。


## 2026-12-03 恢复核验原v2成功终态，归档完成/本地独立重放中（最新）

恢复后首SSH255失败，直接hostname复核成功，再查同原21446/start1197101821确认已退出/100题。终态explicit_scope_v2_role_train100_replayed/exit0 unix1796232450.5888534，最新实核unix1796241266.8449068。未重启/重复提交。CIM网络适配器查询失败，不据此断言VPN断开。

484payload归档1af0d31bfa326b9eebb8b3f61d9bd03730ce7155d84b7eb6aa118c646fd0d94f/27274755字节已下载并SHA一致；archive下载session82734正常结束勿write_stdin。verify-explicit-schema-v2-train-local已启动，本地重放session83351已正常结束，勿write_stdin：100官方重建/身份选择/实际token解码消息执行全部复现，484原件SHA保持。275尝试273返回/2超限，管线36/弱命中33，不达70%上界，不扩大/训练/切默认，不在同100继续叠GPU提示。新报告和审核包已实际依归档冻结库生成；合法人工分母仍缺，不能跨不同来源与旧28作配对增益。

上轮第四章collect_batch已实现完整500任务/源hash/组别/调用修复cap检查、原表fp核对、逐题collect/token/replay、失败保留/禁止覆盖；新增500合成任务测试正常完成1400替身请求且拒绝缺任务/重复运行，与单题合8项通过。尚无官方100原表批量实际CPU或真实教师采集，不能冒充训练批准。原GPU终态不等于新队列授权立即启动，仍需第四章冻结/服务器预检。完整P0—P3未达，未训练/推GitHub。


## 2026-12-02 原GPU3/100；第四章collector真实token12场景CPU验收通过（最新）

原21446/start1197101821实际unix1796224914.3015604存活3/100、无terminal，不重启/改冻结。chapter4_collection新增diverged显式标记，防失败路径吞掉重放消息差异；verify_tokens核对真实teacher输入IDs/输出IDs/count/decode、student输入预算和已返回输出512上限，未知失败成本不补零。

9项collector/full_stages相关测试实际通过，包含token篡改/缺IDs拒绝。另用SHA认证两真实tokenizer在独立合成2行表跑12受控路径collect/replay/token核验，38实际请求通过；records/report保存runs/chapter4-collector-token-cpu-20261202。fixture_only/0 real_model_calls/0训练批准，不是官方100来源或自然模型行为，不编入监督。初始化曾提示默认HF缓存不可写但本地tokenizer校验和流程完成，后续显式用workspace HF_HOME。

仍需原共同train100/原表/500任务的批量入口CPU与冻结/服务器验收后才能真实采集，不把12合成场景当完成。完整目标未达，未训练/推GitHub。


## 2026-12-02 原GPU2/100；第四章采集器阶段/预算8项验收通过（最新）

原21446/start1197101821实际unix1796224779.2448225存活2/100、无terminal；不重启/改冻结。chapter4_collection及full_stages共8测试通过：12受控路径重放、L4/no_repair_training同消息及修复权、上下文后端失败/前置超限保留、共享修复不重置、train绑定/validation/test拒绝。初测把L2误当可修复导致断言失败，已依据实际L4路径修正测试，不改执行器或历史分数。

实际协议只有L4修复cap1，L2/L3为0；新registration-v2.json逐任务明确repair_cap，移除旧泛化shared_repairs字段，旧registration.json保留。文档追加澄清，不把主组说成同修复权；L4三消融线上权限仍一致。尚未做真实token/批量collector冻结/服务器核验或500任务采集，0新GPU/训练/成绩，完整目标未达，未推GitHub。


## 2026-12-02 原v2 GPU1/100；第四章逐题采集/重放CPU入口实现（最新）

实际unix1796224669.7034895原21446/start1197101821存活role_train/1/100、无terminal，不重启/改冻结。新增tableqa/chapter4_collection.py独立collect/replay，绑定DataBench train身份/公共表问题/Protocol，记录实际backend请求响应与已知异常；执行器未捕获异常保留记录，重放比较全部非时间预测与调用预算，拒绝消息/组别篡改。reference不入绑定或模型提示，不自动训练批准。

2新增CPU测试实际通过：真实小表计数/重放/参考隔离/消息与协议篡改拒绝，SQLite超大整数未捕获异常保留且重放。随后补binding也显式要求train，尚需扩展各阶段/错误预算与真实token验证、完整批量入口/冻结/服务器预检，不等于已执行500教师任务。新模块未接默认或运行中的P0冻结库，0新GPU/训练/成绩；完整目标未达，未推GitHub。


## 2026-12-02 原v2加载中；第四章共同教师采集登记完成（最新）

实际unix1796224542.6918888原21446/start1197101821存活loading_models/0/100，无terminal；不重启/改冻结。已从验收长度/来源生成chapter4-common-teacher-registration-20261202/registration.json：5组各100，共500任务/最大2100生成，逐题身份和完整长度绑定，不换题。L0官方监督、L1原底座，no_repair_training保持L4线上协议仅移除反馈监督/另训；主组3/3/5/5/5调用上限分列成本。公开3B不加载Tab适配器用于本章。

只完成登记，尚无实际采集/新GPU/训练；先等P0终态/GPU空闲及新的源码预算冻结/服务器预检/共同语义交集。文档chapter4-common-teacher-registration-20261202.md。完整目标未达，未推GitHub。


## 2026-12-02 v2服务器实际预检通过，新唯一GPU train100启动（最新）

session73900已exit0勿write_stdin。原服务器实际核对372payload、100官方重建/身份哈希选择、两原模型/QA适配器文件、300正常消息与300修复记录/1200消息实际IDs及解码/执行重放；新生成0，真实未来计划/QA预算仍未知。execution下载server-preflight/deployment-verification，本地372payload SHA再次保持。

唯一新目录/memory/tableqa/runs/p0-explicit-schema-v2-train-20261202，PID21446/start1197101821，启动unix1796224453.2835226；实际unix1796224454.372771同PID/start存活loading_models/0/100、无terminal。最终protocol062bf59ba6390db8eecadae83163d8cccebf5cce64a0d2a6d2f3ceed1e9fd298，原32B+Tab3B、新train100/100表、全题1共享修复/4调用、合400。只提交一次start，禁止重启/改冻结/换题/读中途分数。capture-explicit-schema-v2-train-20261202.py绑定原PID/start；所有本轮工具会话正常结束。

终态须explicit_scope_v2_role_train100_replayed/exit0及100实际重放，原PID退出后归档/本地独立验收才报分数。低70%弱上界不扩大，不自动训练或默认切换、不在同100继续叠GPU提示。旧28%不同来源不配对比较。当前0训练/扩采/dev确认test/新成绩，P0—P3未达，未推GitHub。


## 2026-12-02 原v2服务器CPU预检真实存活，终态工具准备（最新）

session73900仍运行未返回，实际SSH pgrep确认PID19871正在执行新独立collector preflight同一目录，日志尚空；不代表失败，不重复deploy/start。下一轮先write_stdin73900或核验同原预检进程，服务器proof未产生前不生成模型。

已准备verify-explicit-schema-v2-train-local-20261202.py，绑定新execution及归档新collector，语法通过；local-replay-entry-ready.executed=false。另准备report_explicit_scope_train_study_v2.py/build_explicit_scope_review_packet_v2.py仅新终态分派，尚未对本轮结果执行。它们不改变已部署冻结库，不把工具准备当模型或语义验收。当前0新GPU/训练/分数，完整P0—P3未完成，未推GitHub。


## 2026-12-02 v2最终包封装，服务器CPU预检已提交（最新）

ready追加registration/launch后最终protocol062bf59ba6390db8eecadae83163d8cccebf5cce64a0d2a6d2f3ceed1e9fd298（初始1f7b仅历史bootstrap）；372payload/361源码，zip80c2ec10d482daa7904ef46488b8df348223f9776011eccbab7be302c14cfc44/25413128字节。本地最终bootstrap实际通过，预算100题/400生成/共享修复/原32B+3B，失败全分母、无自动训练与默认切换；低门槛失败不扩大、不在同100继续叠GPU提示。

独立manager及launch绑定新collector与explicit_scope_v2_role_train100_replayed终态。部署+仅CPU preflight已提交session73900，尚无返回；下轮先write_stdin73900，不重复deploy或调用start。服务器新目录/memory/tableqa/runs/p0-explicit-schema-v2-train-20261202；旧v1成功终态为前置门槛，旧结果保持。没有新GPU生成/训练/成绩，完整P0—P3仍未完成，未推GitHub。


## 2026-12-02 v2真实预算预检完成、独立collector冻结通过，全回归进行中（最新）

session23624已正常结束勿write_stdin。新100正常/300消息及300修复/1200消息CPU真实重放完成：声明/计划/QA最大3948/3342/3592，超3584为2/0/1；修复最大3989/3375/3624，超3/0/1，均保留。替身未强制输入预算且非语义合格题解，real_plan_qa_and_repair_budget_verified=false，不冒充未来路径全可用。

新增独立run_explicit_scope_train_study_v2.py；ready已实际freeze和bootstrap通过，361源码，初始protocol1f7b1c838de236b861dde4139acfad27163f7d6ff9a87b9f4e24d1883bb59eae，终态explicit_scope_v2_role_train100_replayed，100题/400尝试。execution/initial-local-bootstrap.json保存；尚未加注册/launch/部署包，后续最终hash可能改变但必须明确，不冒充已服务器验收。

全回归session31795已正常结束：936项929通过7可选跳过，日志p0-explicit-schema-v2-full-tests-20261202.log，勿再write_stdin或无故重跑；当前0服务器部署/GPU/训练/新成绩，完整目标未达，未推GitHub。


## 2026-12-02 v2新train100/100表来源固定，真实CPU预算预检运行中（最新）

来源session90328已正常结束勿write_stdin。官方92283/13182中按seed role-explicit-schema-v2-fresh-tabfact-train-20261202身份hash固定100题/100表，samples2d1da579b854514e80a947d49393373a4f194156c2e173ea80f197837e7b53e0。112994原身份/19317去重/0缺身份，57770可选；不按题面/标签/长度/分数选择，QA4096四项重叠0。另实际重算对程序范围与explicit-v1两批100的题/表/结构/cellbag均0，prior-two-studies-overlap.json保存。预训练/未索引历史不可保证未见。

独立preflight_explicit_scope_training_v2.py已准备并实际启动session23624，输出p0-explicit-schema-v2-training-preflight-20261202，尚无终态/最终长度；下一轮先write_stdin23624，不重复运行或覆盖。正常100+三类共享修复300使用实际新v2入口/两tokenizer，0真实生成/训练。旧preflight不改，collector/冻结/服务器验收/GPU均未开始，完整P0—P3未完成，未推GitHub。


## 2026-12-02 v2批量CPU39闭环/旧400真实记录保持通过；新来源扫描已启动（最新）

scripts/verify_explicit_scope_pipeline_v2.py真实执行，runs/p0-explicit-schema-v2-pipeline-cpu-20261202保存39合成来源/117真实token消息响应与重放。实际操作/终态及QA逐字保持；声明/计划/QA输入最大1491/1290/211，0超3584，替身未强制预算，不证明新真实题预算/模型能力。旧expanded/compact200及derived100/explicit-v1 100在当前工作区实际重放共400，原914/469/477payload SHA保持，additional-legacy-and-budget-check.json保存本次证明。0模型/训练/新分数。

已启动新来源prepare_role_train_sources，seed role-explicit-schema-v2-fresh-tabfact-train-20261202，输出p0-explicit-schema-v2-training-sources-20261202；扫描尚未终态，不能宣称100固定或隔离通过。来源扫描session90328仍待终态，下一轮先write_stdin90328，勿重复提交/覆盖。collector/预检/冻结/新GPU尚未完成，完整目标未达，未推GitHub。


## 2026-12-02 角色/单行表达式说明独立v2接口已实现，CPU基础闭环通过（最新）

新增role_scope_schema_v2.py独立METHOD/PIPELINE_METHOD-v2及role_pipeline显式explicit_scope_schema_v2分派；旧v1提示不改。说明selection含排序/位置/极值，statistic必须mode=groupby+aggregations；支持主张为假仍resolved，展示既有单行expression二元and/or比较树。仍要求1最终断言，跨input_from不可自动合并、不删条件、不强行取首行。新协议无新增公开操作/执行器放宽。

v2身份/完整修复predict-replay及旧schema/排序/复合边界相关22项实际通过，非全量回归。尚未做新v2的39案例批量/旧300行为保持/真实token/训练来源或collector冻结；不能套用旧v1预算与部署包。0模型/训练/新分数，完整目标未达，未推GitHub。


## 2026-12-02 多断言范围全覆盖细分，析取/多行拒绝CPU验证完成（最新）

multiple-assertion-scope-audit.json实际统计17未解析失败中14多断言：10同引用、4不同引用，保留逐例问题/声明且不读参考重标。非11/6分类冲突：14含主动unresolved的多断言。同引用不证明单行或逻辑连接关系，0自动合并/分数改写。

新增完整predict/replay析取6或10的两真一假及多行拒绝，现有单终点expression多行仍拒绝，不偷取首行。与原合取/排序边界共4项测试通过；文档condition-role-boundaries追加明确限制。未改执行器/接口/模型权重，0GPU/训练。下一步独立接口应说明selection排序与单行expression，跨范围能力需另设计，不把CPU支持夸大为已纠正14题。完整P0—P3未达，未推GitHub。


## 2026-12-02 17未解析失败细分及同状态复合断言CPU见证完成（最新）

unresolved-declaration-audit.json已实际核对17末次响应：11例多assertion却unresolved=false，6例主动unresolved（其中含多断言限制、真假混淆、日期差和题意不确定）。不是统一“模型不会推理”或人工误拒证明，0新模型。原接口只允许1终断言，不能静默选一个丢条件。

现有core已支持kind=expression的and/or与比较树，但声明提示仅列cell/row_count。新增tests/test_role_compound_assertion.py在同一已准备单行数值上下界合取上跑完整predict/replay，真假均通过、编译不提前求真假；与排序边界共3项测试通过。未改执行器/提示或旧分数。该见证仅同状态同一行，不证明跨分支多范围断言都能合并。下一步区分可用同终态表达式与真正跨范围能力缺口，再做独立接口说明/CPU验收，不任意放行或同100叠GPU。整体目标未完成，未训练/推GitHub。


## 2026-12-02 排序/位置角色边界真实CPU正反例通过（最新）

新增tests/test_role_order_selection.py：独立三行合成题sortby→first均selection→最终cell断言，实际predict/replay真假均完成；sort或first标statistic仍拒绝。2新增机制测试与原范围/schema合22项通过。未改执行器/角色契约/历史声明或分数，0模型调用。结论是原执行器已有正确selection路径，无需为挽回10题放宽statistic聚合约束，不证明旧10题都语义正确。

docs/condition-role-boundaries-20261202.md明确filter/sort/位置/极值均selection，group_aggregate为statistic，最终真假为assertion；作为下一独立接口说明依据，未修改已冻结提示/启动GPU。P0条件完整性/人工合法分母、P1—P3仍未完成，当前无存活模型队列，未训练/推GitHub。


## 2026-12-02 显式schema失败100全覆盖机械审计完成（最新）

report/mechanical-error-audit.json实际生成，477原件SHA保持：52声明失败=未解析/不支持17、statistic操作不匹配10、JSON10、引文7、超限2、其他6；计划失败8中域/依赖5，QA失败10中标签断言不一致6。不是人工合法性/误拒归因，误拒率仍null。

statistic-role-audit.json实际核对10来源末次响应，10次first与4次sortby被标statistic；操作次数非题数，不能直接认定语义合法或误拒。下一步明确排序/位置选择为selection、statistic聚合的契约说明并用独立正反例验收，不自动改写旧标签/分数或立即同100叠提示。新结果文档docs/p0-explicit-schema-train-results-20261202.md。0模型调用/训练/默认变动；当前无存活实验队列，完整P0—P3未完成，未推GitHub。


## 2026-12-02 两原任务成功终态归档，长度100完整已验收，GPU本地重放中（最新）

审批恢复后实核GPU4121110与CPU4123325均退出：GPU explicit_scope_role_train100_replayed/exit0 unix1796214627.110572，100/100；CPU chapter4_complete_lengths_measured/exit0 unix1796211286.1285944，100/100。禁止重启两旧任务。两原目录完整导出下载SHA均一致，GPU477payload ZIP d45f63f20bb7467e064c1777ed34fd14d2f6c37e5167f17535ad2741b20a5c54；CPU ZIP066f964cb845be71851b42acf274f1f1a80abda80098cad3922bfc2ee9282634。

长度v2已真实执行专用本地report，100题/44表，短2/长98/未知0，完整输入最小2433/最大192133129。local-report-entry-ready.executed=true。服务器完整分词证明与本地记录/SHA/统计验收分开，本地未重分词整表；不是问答准确率。原32GiB失败14条保留不改，96GiB重测成功不改变抽样/预算。

GPU本地session86643已正常结束：477原件SHA保持，100官方重建/哈希选择/实际token解码消息执行全部复现。263尝试261返回，2输入超限保留；管线完成30/弱命中28，未达70%弱上界，不扩采/训练/默认切换。新报告及审核包已实际调用归档冻结库生成，误拒/放行仍缺合法审核分母。不得跨不同来源旧14直接声称翻倍提升。归档下载session62268已结束勿write_stdin。整体目标未完成，无新训练/默认切换/推GitHub。


## 2026-12-02 GPU18/100、长度v2 16/100；新报告拒绝旧归档实际负例通过（最新）

原GPU4121110/start1195323169实测unix1796208036.8833213存活18/100、无terminal；原CPU4123325/start1195351480实测unix1796208036.906125存活16/100、无terminal。未读本轮中途分数/改配置/重启。

已真实将旧derived100完整已验收归档交给新report/review两个入口，均以Method/declaration protocol changed拒绝，未创建输出；旧469payload SHA保持。execution/report-cross-protocol-negative-check.json保存证据，0模型调用。该检查不是新一轮结果报告，report-entries-ready仍executed=false，仍需当前终态100和本地独立验收后执行。所有本轮工具会话结束，下一轮查两原PID/start，整体目标未达，无新分数/训练/默认切换/推GitHub。


## 2026-12-02 原任务4轮确认存活：GPU17/100、长度v2 15/100（最新）

GPU4121110/start1195323169实际unix1796207949.1740134存活17/100；CPU4123325/start1195351480实际unix1796207950.5407596存活15/100。均无terminal，原身份持续一致，未读中途准确率/改配置/换题/重启。各execution的latest-observation与observer为真实凭证。本轮有界观察session39089已正常结束，勿write_stdin；观察结束不是原任务停止。后续查两原PID/start，尚无新分数/归档/训练，完整目标未达。


## 2026-12-02 GPU14/100、长度v2 15/100；schema输入开销实测+233token（最新）

原GPU4121110/start1195323169实际unix1796207692.5446572存活14/100、无terminal；原CPU4123325/start1195351480实际unix1796207694.6983714存活15/100、无terminal，已超过旧14记录。另ps实际98.8%CPU/RSS23579636KiB/VSZ33906320KiB，日志无新错误；不据此保证全部大表成功。

已对同固定100新训练来源用SHA认证原32B tokenizer比较base和explicit声明首消息，每题+233token，超3584由1→2，新增跨预算1；execution/prompt-token-cost.json含逐题记录。0生成/参考选题/运行配置变更，不是准确率或延迟比较。执行文档追加成本分析；不按中途成本修改冻结提示或换样本。

两原任务继续，所有本轮工具会话结束，无write_stdin待续；下轮查原两PID/start。整体目标未达，无新成绩/训练/默认切换/推GitHub。


## 2026-12-02 原两任务有界4轮存活：GPU13/100、长度v2 14/100（最新）

GPU4121110/start1195323169实测unix1796207638.9281034存活13/100、无terminal；CPU4123325/start1195351480实测unix1796207640.2758243存活14/100、无terminal。4轮实际观察GPU11→12→13，长度14；当前不能断言96GiB足够或已通过旧失败点，需等真实完整终态。未读分数/改配置/换题/重启。execution快照/observer均更新。

只读观察session58546已正常结束，勿write_stdin，观察到期不代表原任务停止；下一轮查原两PID/start。无新成绩/训练/默认变化，完整目标仍未达，未推GitHub。


## 2026-12-02 GPU9/100、长度v2 13/100；新终态报告入口已独立准备（最新）

原GPU4121110/start1195323169实际unix1796207366.8862095存活9/100、无terminal；CPU4123325/start1195351480实际unix1796207372.5925775存活13/100、无terminal。另真实ps确认CPU99.7%、RSS13942716KiB、VSZ19402524KiB，日志只有完整分词长输入警告；保存v2execution/resource-observation.json，不当模型推理或新失败。未重启/改冻结/读中途分数。

新增scripts/report_explicit_scope_train_study.py与build_explicit_scope_review_packet.py，仅把终态核对分派到独立新collector，旧报告保留；语法检查完成，report-entries-ready.executed=false。须本轮成功终态100/完整归档/本地独立重放后才能执行，不把旧来源或未完成本轮凑成报告；审核模板仍空，不伪造人工/AI批准。新工具不在运行冻结库内，不改变模型路径。

完整P0—P3目标未完成，无新成绩/训练/默认切换/推GitHub。所有本轮工具会话已结束，下一轮查两原PID/start，不重复启动。


## 2026-12-02 两原任务4轮有界实测存活：GPU8/100、长度v2 12/100（最新）

原GPU4121110/start1195323169实际unix1796207277.1928537存活8/100、无terminal；原CPU4123325/start1195351480实际unix1796207278.5441916存活12/100、无terminal。本轮4次真实/proc身份观察均一致，GPU6→7→8，CPU11→12；未读中途分数/改冻结/换题/重启。最新快照与observer保存各execution目录。

有界观察session79597已正常结束，勿write_stdin；其结束不是原任务终态。下轮只查两原PID/start/queue或progress/terminal，仍无新成绩/归档/训练/默认切换。完整P0—P3目标未达，未推GitHub。


## 2026-12-02 两原任务存活，长度v2独立归档报告入口准备（最新）

实际GPU4121110/start1195323169 unix1796207052.8612306存活4/100、无terminal；CPU4123325/start1195351480 unix1796207054.9692066存活10/100、无terminal。仍两原任务，不重启/换题/改运行源码/读中途准确率，旧失败长度目录保持。

新增scripts/report_chapter4_complete_lengths_v2.py，单独绑定新CPU PID/start及96GiB launch字段，仍检查原100身份/完整覆盖/unknown/SHA/统计；不修改旧报告原件。语法检查通过，复用统计/长度5测试再次通过，不是独立完整v2归档验收。execution/local-report-entry-ready.executed=false，报告未对本次结果执行；须真终态/原PID退出/完整归档SHA后再验。模型任务也无新终态/分数，整体目标未达，0新训练/默认切换/推GitHub。


## 2026-12-02 长度v2资源重测已启动；原显式schemaGPU4/100（最新）

新CPU唯一目录/memory/tableqa/runs/chapter4-complete-lengths-v2-20261202，PID4123325/start1195351480，启动unix1796206949.597238；实际unix1796206950.857986同PID/start存活，尚无progress/terminal。启动门槛实际检查MemAvailable>=192GiB、旧失败4029933/start1193639528已退出和前序完整阶段CPU成功；96GiB地址空间硬限，单线程/nice10/禁用CUDA。包6e853f93f71afa32fe77d236000657ae1eb5ae9928d957e6a530a2394c21978d实际验证。旧失败目录/14记录保持，不覆盖或重启。

原GPU4121110/start1195323169实际unix1796206980.2300982存活role_train/4/100、无terminal，已真实开始生成；不读中途准确率，不改冻结库/预算/样本。两任务均有独立capture脚本，所有本轮工具会话已正常结束；下轮直接查原两PID/start。长度v2execution保存deployment/latest-observation，尚无终态/完整分层/归档；旧报告硬编码旧PID不能直接验新v2，需显式新身份版本，禁止手改旧原件凑验收。

0新训练/扩采/dev确认test/默认切换；CPU无模型调用、不是新GPU队列。整体P0—P3未达，无新验收分数，未推GitHub。


## 2026-12-02 原GPU仍加载；长度v2资源包准备，尚未部署（最新）

实际unix1796206822.1782992原GPU4121110/start1195323169存活loading_models/0/100、无terminal；不重启/改冻结。服务器实际MemAvailable255025956kB（约243GiB），总263999768kB，cgroup限制9223372036854771712；旧长度32GiB原目录/14条/内存失败保持。

新runs/chapter4-complete-lengths-v2-ready-20261202及zip已准备，包6e853f93f71afa32fe77d236000657ae1eb5ae9928d957e6a530a2394c21978d；仅原脚本地址空间32→96GiB（及说明），原source不改。原100来源/完整模板/3Btokenizer/3584分组不改；单线程低优先级无模型，注册明确资源重测不保证成功、不裁剪/换题。独立manager和新目录chapter4-complete-lengths-v2-20261202已准备/语法检查，尚未部署/启动。部署前仍需再次核对可用内存及原任务退出，不能将准备当运行。完整P0—P3未达，未推GitHub。


## 2026-12-02 原显式schema队列加载中，终态独立验收入口已准备（最新）

实际unix1796206735.559375原4121110/start1195323169持续存活loading_models/0/100、无terminal。不重启/改冻结库/读中途分数。新增capture-explicit-schema-train-20261202.py绑定原PID/start/protocol；只读快照和observer保存execution。所有本轮工具会话结束，后续直接查原进程。

新增verify-explicit-schema-train-local-20261202.py绑定本研究execution及归档新collector，语法验收完成，local-replay-entry-ready.executed=false；必须真实成功终态100+原PID退出+完整归档后才执行。docs/p0-explicit-schema-train-execution-20261202.md记载来源/预算/服务器实核/启动/验收边界，不把准备当完成。尚无新成绩/训练或默认变化，完整目标未达，未推GitHub。


## 2026-12-02 显式schema服务器预检通过，新train100唯一GPU队列已启动（最新）

原session78307已exit0，勿write_stdin。服务器实际通过365payload、100官方重建/固定哈希选择、原模型/适配器全部文件、300正常消息和300修复记录/1200消息实际IDs/解码重放；新模型调用0，不等于语义合格或未来预算无超限。execution保存server-preflight/deployment-verification原始凭证，本地365SHA再次保持。

唯一新目录/memory/tableqa/runs/p0-explicit-schema-train-20261202，PID4121110/start1195323169，启动unix1796206666.75822；实际unix1796206667.741579同PID/start存活，loading_models/0/100，无terminal。protocol fe861ed52f009d339951fca2133e4ca9433eaccc78bbb77d270f74a2a6d4ff70，原32B+原Tab3B、100新train/99表、共享1修复/4调用、总400。已提交一次start，禁止重复启动/改冻结库/看中途分数。下轮只查该原PID/start/queue/terminal，不因观察结束重启。所有本轮工具会话已结束。

0训练/扩采/dev确认test/默认切换。终态必须explicit_scope_role_train100_replayed/exit0并100实际重放，之后完整归档/本地独立验收才报告成绩；旧14%仍保持不采用，不能跨来源当配对增益。大表内存问题与P1—P3仍未完成，完整目标未达，未推GitHub。


## 2026-12-02 显式schema部署包完成，服务器仅CPU预检进行中（最新）

新ready追加registration及唯一launch并重算协议，最终protocol fe861ed52f009d339951fca2133e4ca9433eaccc78bbb77d270f74a2a6d4ff70（取代初始bootstrap的0e6a，初始仅历史）；本地最终bootstrap再次通过。365payload/354源码，zip2b2f30d38224fbe6997a7f2d9f8aae793516c30e9e4d163777ae30727bbfc347/24901697字节。manager独立部署/启动/观察/归档，终态explicit_scope_role_train100_replayed，注册单臂100题400上限/共享修复/70%弱上界/0自动训练。

服务器部署及仅CPU preflight已提交session78307，尚未返回；下一轮先write_stdin78307，不能重新deploy或声称服务器已验收。新目录/memory/tableqa/runs/p0-explicit-schema-train-20261202，尚未调用start/真实模型/训练。前序原100终态被部署门槛检查。所有旧队列禁止重启。最终部署凭证将写execution/deployment-command.json。完整目标未达，未推GitHub。


## 2026-12-02 显式schema独立train100已实际冻结/本地bootstrap通过，全回归进行中（最新）

runs/p0-explicit-schema-train-ready-20261202已由独立collector真实freeze，354源码，protocol0e6a52fabb69bcdbf630c197254211647149b55782e1733b9f7c5491bf4f10d1。本地bootstrap真实通过100来源/原模型预算/CPU记录及300修复记录1200消息绑定；method role-program-scope-explicit-schema-pipeline-v1，终态必须explicit_scope_role_train100_replayed，各题共享1修复/4调用合400上限。execution/local-bootstrap-verification.json已保存，0真实生成/训练，服务器预检/GPU尚未启动。

完整回归session31284已正常结束：923项916通过7可选跳过，日志runs/p0-explicit-schema-full-tests-20261202.log；勿再write_stdin。冻结后不修改源码补测冒充同版本。尚无部署zip/启动脚本/服务器CPU核验或新分数；旧14%不改。大表内存问题及P1—P3目标仍未完成，未推GitHub。


## 2026-12-02 显式schema新train100实际token/修复CPU预检完成，collector独立入口准备（最新）

session31891已正常结束，勿write_stdin。runs/p0-explicit-schema-training-preflight-20261202已实际完成100正常记录/300消息和300修复记录/1200消息的真实token及完整重放、参考隔离。正常声明/计划/QA最大4890/4590/5329，超3584分别2/1/2；修复最大4931/4623/5361，超限2/1/2，全部保留不换题。替身不强制预算且原题意非语义合格，real_plan_qa_and_repair_budget_verified=false；未来真实路径/修复未知，不冒充无超限或模型分数。

新增独立scripts/run_explicit_scope_train_study.py，仅显式新协议，独立terminal explicit_scope_role_train100_replayed；原run_role_train_study不改。当前仅语法及协议分派实际验收，尚未执行freeze/服务器preflight/部署/GPU/训练，不能称collector完整验收。新来源仍原100/99表样本hash09b35a4b5e3f6a3070ee4bc256882207b90779cacc7a49cff079b3b7965fbba1。下一步采集入口完整CPU冻结/重放检查与预算预登记；大表长度内存失败仍需解决，P0—P3目标未达。未推GitHub。


## 2026-12-02 显式schema新train100来源固定，真实预算CPU预检已启动（最新）

prepare_role_train_sources已真实完成新seed role-explicit-schema-fresh-tabfact-train-20261202，100题/99表；samples09b35a4b5e3f6a3070ee4bc256882207b90779cacc7a49cff079b3b7965fbba1。扫描112594原身份/19217去重/0缺身份，58591可选；对保留QA4096题ID/表ID/结构/cellbag重叠全0，先身份哈希选择，不用题面/标签/长度/分数。来源runs/p0-explicit-schema-training-sources-20261202，来源进程session23346已正常结束。

新增独立scripts/preflight_explicit_scope_training.py，原preflight_role_training未修改；使用新显式协议、正常300消息及独立三类共享修复1200消息实际token与重放。已启动session31891，尚未终态/报告；下一轮先write_stdin31891，不重复启动或覆盖输出runs/p0-explicit-schema-training-preflight-20261202。20相关测试再次通过，不是全量回归。0GPU/训练/新分数，collector/冻结/服务器验收仍未接，完整目标未达。


## 2026-12-02 显式schema39合成闭环真实token及300旧真实记录保持完成（最新）

scripts/verify_explicit_scope_pipeline.py实际执行，runs/p0-explicit-schema-pipeline-cpu-verified-20261202保存39合成来源完整predict/replay、117真实token消息/响应对；同实际操作/终态及原QA逐字一致、参考隔离。声明/计划/QA最大输入1207/1290/211，均0超3584，但替身未强制预算，不能当新训练来源预算或模型能力证明。初次同名无verified目录仅HF缓存创建导致入口拒绝，未写结果；真实凭证在verified目录。

当前工作区另实际重放expanded/compact旧200真实记录及derived旧100，均保持；旧914payload SHA原样。新增additional-budget-and-legacy-check.json保存旧100与合成长度检查。0新真实生成/权重/训练记录，new_accuracy=null。下一步独立新训练来源身份隔离/真实消息及修复路径预算预检；collector仍未注册新协议，勿直接调用旧研究启动。大表内存问题/P1—P3仍缺，完整目标未达，未推GitHub。


## 2026-12-02 显式schema完整管线CPU闭环完成（最新，无新GPU）

role_pipeline新增显式declaration_protocol=explicit_scope_schema，独立pipeline method role-program-scope-explicit-schema-pipeline-v1。原expanded/compact/derived默认和旧归档不改。新声明保留原编译结果并附schema_prompt绑定；prepare/QA前剥除外层后由原验证器重编译范围，拒绝提示hash篡改，不绕过校验。完整声明→四类准备→原QA及实际重放已通过合成CPU测试；首声明缺after仍消耗共享唯一修复，合4调用/1修复，不自动补字段。

25项相关测试实际通过，含新完整管线4调用重放、跨旧协议拒绝和prompt绑定篡改拒绝；非全量回归，无真实模型生成/训练/新分数。尚未接新训练研究collector/冻结/token预算预检，不能直接启动旧run_role_train_study冒充支持新协议。下一步真实token预算与多场景重放；大表内存问题及P1—P3完整目标仍未完成。未推GitHub。


## 2026-12-02 显式条件schema独立CPU接口完成（最新，无新GPU）

新增tableqa/role_scope_schema.py，method role-program-scope-explicit-schema-cpu-v1；完整合成JSON显式含after:[]、input_from和嵌套operation/assertion，说明二者不可替代。独立提示绑定，调用原编译器时显式绑定基础方法并返回外层prompt身份；尚未注册模型/prepare/QA管线，不声称已可用于真实推理。原role_scope_declarations及历史14%结果不改。

3新增测试与原范围/导入管线测试合19项实际通过：完整合成例真实解析/范围编译/契约转换、缺after仍拒绝、新旧身份隔离和参考不入消息。没有自动补依赖、没有执行断言真假或重新生成模型输出。下一步需要完整管线显式集成及真实token预算验收，再决定新来源验证，不能把CPU接口当提分。大表长度内存问题仍未解决，完整目标未达，0新GPU/训练/默认切换/推GitHub。


## 2026-12-02 after实际提示全覆盖审计完成（最新，无新模型）

已核对P0归档全部真实声明请求，系统提示均与冻结INSTRUCTION逐字相同；明确写after (predecessor IDs)，不是完全漏告字段，但无包含after:[]的完整条件JSON示例。69条可解析声明响应缺after，最终38来源因此失败；响应次数不等于独立题数，未证明缺示例是唯一因果。runs/p0-program-scope-train-report-20261202/after-schema-audit.json含逐来源证据/提示SHA，0新生成/旧分数改写。结果文档追加本次审计。

下一步独立版本完整schema与合成可执行示例验收，再决定新来源验证；不能静默补依赖或在旧100题反复叠提示。长度内存失败仍需解决，完整P0—P3未完成。当前无新GPU或训练，未推GitHub。


## 2026-12-02 P0程序范围100本地独立验收完成：14%弱命中，不采用（最新）

原GPU100题成功终态后，469payload归档及本地100官方重建/固定哈希选择/实际token解码消息执行全部复现，原SHA保持。session22450已正常结束勿write_stdin。报告与审核包已实际由final-verified/source生成；archive-entries-ready.executed=true。100分母管线完成16/失败84，弱命中14；声明69/计划7/QA8失败，38题最终缺after。245尝试244返回，1输入超限保留。全部token未知null、已返回375782/64549；无合法审核分母，误拒/错误放行null，0语义批准。

不扩采/训练/默认切换，不拿新训练14与旧12/17/Tab66比较泛化。审核包100声明30计划/70无计划，未填人工或AI标签。详docs/p0-program-scope-train-results-20261202.md。下一步核对after提示与契约，不修改旧分数。长度原CPU14/100内存失败仍保留现场、无重启；当前无原存活模型任务。整体目标未完成。


## 2026-12-02 审批恢复，P0原100成功终态归档；长度原任务内存失败（最新）

审批恢复后实际SSH成功。GPU4013584/start1193401975已退出，100/100，terminal program_scope_role_train100_replayed/exit0，unix1796196145.5284958；禁止重启。469payload归档802a739454e153930058335b79f4e56279d93e5807688cc3553c62f6f028bd8c，26058795字节已下载并SHA一致。runs/verify-program-scope-train-local-20261202.py已真实启动，本地重建/重放session22450仍待检查，不重复运行或覆盖final-verified/local-replay-work；未完成前不能称本地验收完成或发布新分数。下载session60810已结束。

长度CPU4029933/start1193639528已不存在，只有14/100记录且无terminal；实际audit.log为memory allocation of 2281701392 bytes failed。不能当100分层成功，不覆盖/重启原目录。需要保留失败现场并设计能完整测量大表的资源策略；当前无存活原GPU/CPU队列。最近实测分别unix1796205132.6185412/1796205161.2559183。此前审批故障已解除，不再作为当前阻塞。

整体P0—P3未完成、尚无新验收成绩/训练/默认切换/推GitHub。


## 2026-12-02 远程检查因自动审批额度未执行，当前状态未知（最新）

两次原GPU/CPU只读检查均在执行前被自动审批服务拒绝：usage limit使审核无法完成，并非认定动作不安全。未绕过审批、未重启原任务、未把拒绝当远端终态。当前GPU4013584/start1193401975及CPU4029933/start1193639528真实状态未知；旧32/100与13/100仅为上次实际观察，不代表当前进度。两execution目录approval-service-status.json另存本次故障，不覆盖旧latest-observation原始快照。

这是本次审批服务阻塞首次记录，不借历史VPN故障累计blocked，不标目标完成。额度/审批服务恢复后只查两原PID/start与queue/progress/terminal，不重复启动。旧完整阶段CPU已结束，仍勿重启。整体目标未达、无新分数/训练/默认切换。


## 2026-12-02 原GPU32/100与完整长度CPU13/100存活；长度报告及真实token校验已补齐（最新）

原GPU4013584/start1193401975实测unix1796190289.1019974持续存活32/100、无terminal；原完整表CPU4029933/start1193639528实测unix1796190290.5333838持续存活13/100、无terminal。CPU此前11/100大表阶段实际ps确认100%CPU、RSS约10.5GiB，后已推进13，不是停止；完整表超模型长度警告仅为分词，不送模型。不得重启/修改原冻结库或按中途长度换样本。不读GPU中途分数。旧完整阶段CPU已成功结束勿重启。

新scripts/report_chapter4_complete_lengths.py只在真实终态/归档后复核100身份完整分母、边界、unknown、SHA和统计，明确local_full_table_tokenization=false。2项新增报告负例与3长度测试共5项通过；不是重复全量回归。local-report-entry-ready.executed=false；finalize也仍false，尚无真实100归档或最终长短分布。

本地已用原3B真实tokenizer及冻结first-request模板验证合成0/40/500行，输入386/715/5369，实际IDs及摘要与直接调用完全一致，参考隔离；凭证execution/local-synthetic-actual-tokenizer-verification.json。合成样例不计真实来源/模型分数，无模型权重或新生成。新报告模块未改正在运行的冻结包，仍原2payload SHA和32GiB CPU硬限。

本轮有界观察session51662已按4轮正常结束，不再write_stdin；所有本轮工具会话均已结束。下轮直接查两原PID/start/queue或progress/terminal；观察器到期不是原进程终态。执行文档docs/chapter4-complete-lengths-execution-20261202.md已追加历史观察和验收边界。P0—P3目标未达，未新增GPU/训练/扩采/dev确认test/默认切换/推GitHub，历史四集独立得分保持。


## 2026-12-02 完整原表长度CPU已启动7/100；P0原GPU27/100（最新实际状态）

唯一新CPU目录/memory/tableqa/runs/chapter4-complete-lengths-20261202，PID4029933/start1193639528，启动unix1796189830.0780864；最新实测unix1796189873.8294275同PID/start存活7/100、无terminal。原GPU4013584/start1193401975实测unix1796189874.3388705持续存活27/100、无terminal，不读中途分数/改配置/重启。前序CPU4020025已成功结束并完整验收，勿重启或再轮询其旧句柄。

长度任务沿用共同DataBench train100/44表、原冻结first-request库356payload/3B tokenizer；运行实际complete_input_tokens完整answer模板含原表所有行，不用局部视图/字符估计。4096总预算预留512、3584输入阈值；每题保存长度、消息及uint32le实际IDs SHA。完整source/hash/原80表报告与隔离/原100来源/tokenizer前置检查实际通过，每表加载前核Parquet。0模型调用/训练/官方评分/评测题面答案。

独立CPU32GiB地址空间硬限、nice10、单线程/禁用CUDA，不改变P0推理冻结库。资源失败保留unknown，不当长表/删除/换题；任务意外终止先查实际原因，不覆盖重启。100覆盖与全部长度已知分别验收，complete_lengths_measured和partial终态区分。仍未终态，不宣称完成长短分层或未来请求无超限。

包SHA d0e1bf108891638a97b525fc9a79ced400f702f595b8769486f6c4db23a7fb4e，5383字节/2payload，服务器实际校验后启动。scripts/audit_chapter4_complete_lengths.py与3新增测试；长度/首请求/完整阶段/归档11项测试实际全过，没有再跑全量。manager及capture在runs/；execution保存deployment/scope/latest-observation/observer，finalize-entry-ready.executed=false。详docs/chapter4-complete-lengths-execution-20261202.md。所有本轮工具会话已结束，无write_stdin待续句柄；后续直接查两原PID/start。

下一步等原长度任务终态归档核验，再冻结真实教师采集；P0队列继续原100验证。正式主矩阵/三种子/人工审核/效率/test仍未完成，0新GPU队列/训练/默认切换/推GitHub，历史独立成绩保持，完整目标未达。


## 2026-12-02 第四章1200完整场景终态及本地3800请求验收完成；P0原GPU22/100（最新）

CPU4020025/start1193488901已真实退出，终态chapter4_full_stage_fixture_audited/exit0，unix1796189307.806202；12组各100合1200，服务器逐场景实际SQL执行及原表重放全部完成。禁止重启原CPU。归档19848c81bba5a38f735c04fd8daba56d60fa2ade4d293e3a02c07fc53b7b4bfb/18216070字节，6输出SHA一致；本地1200身份/唯一覆盖、3800请求两套input/受控output IDs及800原首请求逐字核验实际完成，原件SHA保持。没有本地Parquet/SQL重放，不作该主张。

12组受控响应/物理count均100完成，0最终流水线失败/未捕获异常，最大输入3130/输出31，无输入超限/响应缓存；与官方题意无关，不是准确率。100来源真实记录证明no_repair_training线上消息与L4相同并各一次探查/修复，generic仅PLAN_FAILED、结构化保留INVALID_COLUMN，no_probe实际0探查并反馈PROBE_NOT_AVAILABLE/仍可一次修复。没有自然触发率、学生能力或训练消融成绩；CPU model_seconds为分词替身成本，且与P0并行，不作推理延迟/加速比。

runs/chapter4-full-stage-cpu-execution-20261202的finalize-entry-ready和local-verifier-entry-ready现executed=true，archive-download-verification/local-output-token-verification/ablation-mechanism-verification均实际生成；trace SHA5b142f91b0a4e372f403b7c306d0c06a45eec361cb2ab19976a63e0b5e14647e。详docs/chapter4-full-stage-cpu-results-20261202.md，执行文档已追加实际终态，旧未完成说明为历史时点。

GPU4013584/start1193401975最近实核unix1796189517.6369236持续存活22/100、无terminal，冻结357payload再次SHA保持；不得重启/改配置/读中途分数。CPU2payload也保持。所有本轮有界观察/下载/本地验证session91992/63737/19194/70499均已正常结束，不再write_stdin；下轮直接查原GPUPID/start/queue/terminal，不再观察旧CPU。

下一步第四章同原100来源的完整原表统一模板长度/3584分层；局部视图3130不能证明整表不超限。随后真实采集与语义审核/独立适配器/三种子/主矩阵仍未完成。P0—P3整体未达，0新真实模型启动/训练/扩采/dev确认test/默认切换/推GitHub；四集历史独立45/66/BLEU26.7498/Hi49保持。


## 2026-12-02 原任务继续；完整阶段归档本地token验收入口已补齐（最新）

GPU4013584/start1193401975实际unix1796188933.2409067持续存活，15/100，无terminal；CPU4020025/start1193488901实际unix1796188934.8202643持续存活，613/1200，无terminal。未重启或改冻结库、不读GPU中途分数。原任务仍未终态，勿把观察脚本结束当任务停止。

新增scripts/verify_chapter4_full_stage_archive.py，绑定原样本hash、800首请求原件SHA、1200完整唯一覆盖及原PID/start/终态；本地重算两tokenizer输入和受控输出IDs、异常/探查/修复汇总，核对归档前后SHA。不会另读Parquet或执行SQL，local_parquet_or_sql_replay=false，不把服务器SQL证据冒充本地重放。local-verifier-entry-ready.executed=false，必须终态归档后真实执行才改为完成。

3新增归档测试及3完整阶段测试共6通过，覆盖缺失/重复/token篡改/伪造语义与训练批准拒绝；没有再次全量回归，前次906项899过7跳过仍是此前时点。新入口在正在运行冻结库之外，不改变CPU/GPU调用或预算。详docs/chapter4-full-stage-cpu-execution-20261202.md。当前0新正式成绩/训练/默认切换/推GitHub，P0—P3仍未达成。


## 2026-12-02 P0原GPU10/100持续运行；第四章完整阶段CPU审计已启动（最新）

P0唯一GPU4013584/start1193401975仍存活，最新实际unix1796188409.2595851 role_train/10/100，无terminal，不读中途分数/改冻结代码/重启。另独立CPU4020025/start1193488901，目录/memory/tableqa/runs/chapter4-full-stage-cpu-20261202，启动unix1796188323.8142629；最新实际unix1796188409.5385594原PID/start存活，145/1200受控场景，无terminal。后续先查两原PID/start与各自queue/progress/terminal，观察器到期不代表任务停止。本轮所有SSH/scp及测试会话已结束，没有write_stdin待续句柄。

新增scripts/audit_chapter4_full_stages.py，只用原共同DataBench train100/44表，沿用冻结first-request库356SHA/800首请求和80表实际内容审计，再逐表SHA加载；P0运行source未改、没有第二条GPU队列。每题12受控路径合1200完整执行及各自从原表重放：L0—L4/三消融正常、L4探查后修复、通用反馈修复、no_repair_training线上探查修复、no_probe被拒后修复。普通8组首消息与两tokenizer IDs须复现前次800。CUDA禁用、OMP/OpenBLAS1线程；有实际SQLite扫描/查询，非模型生成。

L0固定CPU_FIXTURE字符串，其他count(*)物理行数，与官方题意无关；fixture_output_matches不是问答准确率，强制探查/修复不是自然发生率。记录包外层fixture_only/0 real_model_calls/training_approved=false，非监督格式，不允许入训。不调用官方grader，不改reference来造正确答案；未捕获执行器异常逐例保留，全分母不跳过。当前所选表最大713107行/合2224552行，只用于成本画像，不据此重选。CPU与P0并行，不作正式加速比。

审计包SHAde686496f8014f7ca5fcfc31b4ee598b8d4484eeb77cb5036d229b4d13bcff49，2payload及登记文档已服务器核验。3新增完整阶段测试+原首轮/选题共8项通过；全回归906项899过7可选跳过，runs/chapter4-full-stage-full-tests-20261202.log。不得把合成测试或CPU场景数当模型分数。

终态需chapter4_full_stage_fixture_audited/exit0且原PID退出、12x100场景全覆盖及完整实际消息/执行重放；成功终态只代表审计完整，不代表无执行失败。manage-chapter4-full-stages-20261202.py finalize已准备未执行，finalize-entry-ready.executed=false；届时需真实导出SHA/下载逐项核对，不能冒充本地Parquet/SQL独立重读。完整原表长度分层、真实教师采集/监督语义/共同来源/三种子矩阵均仍未完成。详docs/chapter4-full-stage-cpu-execution-20261202.md；CPU凭证runs/chapter4-full-stage-cpu-execution-20261202。

目前两原任务运行中，无新成绩/训练/默认变化。P0—P3目标未达，历史四集独立45/66/BLEU26.7498/Hi49及旧12/17不采用保持，未推GitHub。

## 2026-12-02 程序范围新train100已通过最终v3服务器验收并启动（最新）

唯一新目录/memory/tableqa/runs/p0-program-scope-train-v3-20261202，PID4013584/start1193401975，启动unix1796187454.8175218；最新实测unix1796187644.7754629原PID/start存活，role_train、2/100完成、无terminal。先查原PID/start及queue/terminal，不重启/修改冻结配置、不读中途分数。此前所有旧模型与CPU队列都已结束勿重启；本轮SSH/scp/预检会话均已结束，无需write_stdin旧句柄。

新官方TabFact train100/99表，seed role-program-scopes-fresh-tabfact-train-20261202，samples9b9427859ae8324e9684312b4564204a7ecd06d5b8546d509f6869dbf2f96cbd；--no-ignore登记111994原身份/19117去重/0缺表，余59442。与保留QA4096和前两批角色研究100题的题ID/表ID/结构/cell-bag实际重叠均0。先身份固定后预算，不按题面/标签/长度/分数选择，不宣称预训练或未索引历史未见。

当前方法derived_scopes：原32B声明/规划+原Tab3B，3584/512、seed42，共享一次修复、4次/题合400上限；无warmup/训练/扩采/dev确认test/默认切换。单臂可行性无同源基线，不能直接同旧12/17/Tab66比增益。低于70%弱上界不扩采，达到仍待语义审核。角色schema反馈现在明确missing/unknown；审核包补实际role_scope_inputs，report/review绑定新方法终态。

启动前复现多义务同时越域时错误ID随PYTHONHASHSEED变化(a/b)，在condition_roles两处matched循环排序修复；拒绝条件和合法计算不变，反馈可确定重放。角色源当前547b16d5c6e7990dff7d98cbe0d5e7d9c8f4f6776d604749bec9d5eb859d3bf0，声明源7749ce8b1a984a3cc45c307def998dc9dadb62f635a2a377a88ab836b3e9db6e，pipeline仍f4e3482458d219a26eeb617042fe392eeba4cacf5c462714f543923945072ce1。v1仅本地，v2曾实际服务器CPU验收但无模型启动/结果，保留而不用；v3新目录重新验收。不得借用v1/v2凭证。已再次实际39合成三阶段/117token消息对及旧200真实记录当前重放，原914SHA保持，当前证据p0-program-scope-pipeline-cpu-v3-20261202；旧a012/eb39源码时点已过。

当前CPU-v3正常100条/300消息最大声明3549/plan3527/QA3186，均0超；占位声明输出91。新增三类修复各100/合300记录1200消息重放，maxretry3590/3560/3218，声明修复1超3584保留，fixture不强制预算/与题意无关，不是模型成绩或未来保证。真实批量入口现显式注册scope_compiler/declaration_method和修复证明，旧缺字段/错版本不能冻结。全回归903项896过7可选跳过，runs/p0-program-scope-study-v3-full-tests-20261202.log。

ready runs/p0-program-scope-train-ready-v3-20261202，346源码/357payload；protocol209e78dc2d6a821a57532ee62d46fe76eb2a43883e64b3e146e10bf7a80c18c8；zip0d99c3ce969506e07cb907911bbf92afcac86e74eb4e217d15e3c71a6dc46d71。实际服务器通过357SHA、完整官方train固定哈希/100来源重建、全部模型和原适配器、300正常+1200修复实际消息/input IDs和输出解码，预检0真实生成。原件已下载execution/server-preflight及deployment-verification，本地再次357SHA与门控保持。scope.json记录当前用户目标授权及范围，不假称逐包签认。

终态必须program_scope_role_train100_replayed/exit0且原PID退出、100真实重放后再archive。manage-program-scope-v3-20261202.py archive与verify-program-scope-train-local-20261202.py仅准备/语法验收，archive-entries-ready.executed=false；不能把准备当完成。届时要真实归档SHA、从归档source本地官方来源/哈希选择、100实际token/解码/消息/执行/预算重放及原件保持，未知成本null/人工FRFA缺失null/0自动训练批准。完整docs/p0-program-scope-train-execution-20261202.md。四集历史独立45/66/BLEU26.7498/Hi49和旧12/17不采用保持，P0—P3未达，未推GitHub。

## 2026-12-02 独立声明程序范围三阶段CPU闭环完成（最新，无GPU）

新增tableqa/role_scope_declarations.py，role-condition-program-scopes-v1 / independent-declaration-source-scopes-v1；模型只声明原角色/操作/引文/after及input_from(source或显式前置输出)，不枚举域行ID。程序从独立声明和原表编译输入/输出域；断言阶段仅检查读取范围，不预求真假。独立实际计划仍另生成，绝不从其结果反推合法范围；不替代人工语义审核。未知范围保留unresolved，未知引用/环/断言后继/来源和编译结果篡改拒绝。

role_pipeline显式derived_scopes，方法role-condition-program-scopes-pipeline-v1，正常3调用/共享一次修复最多4，规划消息只传scope引用、不重新塞长域ID数组；原QA模板/四公开类型/无摘要/默认与第四章不变。新范围见证验证物理统计单位/相关值/来源，可删无关列；已有count-row-identity许可才允许计数单元格来源差异沿后续确定性计算传播，值和贡献单位仍核对，不是普遍等价证明。源码角色kernel和旧声明未改。新初次编译记入verify_seconds，scope_declaration_seconds为其子集；后续编译及独立实际重放计入execute_seconds，不重复加成本。

合成反例已实际证明：2原行先聚合成1再count，原行并集不变，旧角色域规则会接受错误计数QA；新见证因物理单位不符拒绝且原状态不变。10新增测试覆盖此反例、删无关列/count可选列/null与0、空集否定真假、全局并列、前向引用、位置选择的无关重排、来源/范围篡改及共享修复。全回归898项891通过7可选跳过，runs/p0-program-scope-full-tests-20261202.log。

scripts/verify_program_scope_pipeline.py实际对固定39合成来源运行新三阶段并重放，117真实tokenizer input IDs/替身输出解码全核对；实际链/准备状态/原QA消息与旧fixture一致，参考替换不改消息。合成范围仅从事先单前置依赖构造，不从计划/答案推断。当前工作区另实际重放旧expanded/compact200真实记录，原914SHA保持；行为一致，不声称源码仍等于旧冻结。产物runs/p0-program-scope-pipeline-cpu-20261202，source a0128d787d94fb54fc55e62ca892a4d9ce264a23da062ecd0979881af0cd7bdc，pipeline f4e3482458d219a26eeb617042fe392eeba4cacf5c462714f543923945072ce1，helper170848a5864ebe0a7365204d0d1b6d5f691847244115acd83d29758c47586ef9。

0真实生成/权重/训练资料，fixture未强制预算，39不是模型准确率/新误拒率。模型能否生成正确角色/完整条件/范围仍未证明。批量run_role_train_study及pair冻结仍只注册旧两协议，不可直接套新方法。下一步须新隔离train身份固定→真实token/修复预检→独立freeze/服务器CPU验收→有限可行性，不在旧100研究题GPU叠提示。目前无运行队列，旧所有PID均已结束勿重启；原12%/17%候选不采用、四集历史独立45/66/BLEU26.7498/Hi49保持；P0—P3与人工审核未完成，未推GitHub。详docs/p0-program-scope-pipeline-cpu-20261202.md。

## 2026-12-02 配对研究完整验收不采用；第四章80表和800首次请求验收完成（最新终态）

原GPU3825719/start1190175715已退出，terminal compact_role_pair200_replayed/exit0，unix1796173366.5994813；两组各100真实重放，510尝试≤800。旧CPU3829438/start1190228979也已成功结束80/80，terminal chapter4_source_tables_verified/exit0 unix1796156420.2298598。后来独立首次请求CPU3923553/start1192095360已退出并完整生成800记录；该子进程未保存退出码，原exit保持null，后续验证工具成功只证明完整产物。当前无GPU或CPU队列，不轮询/重启这些旧PID。旧所有SSH/scp/本地重放会话均已结束，无write_stdin句柄。

P0同新train100/100表 expanded弱命中12%、compact17%，差+5pp，配对95%CI[-2,+12]pp；9紧凑独中/4原独中/8共同/79均未命中。声明通过43→38，准备28→26，流程12→18；最终失败声明57/62、plan15/12、QA16/8。输出上限103→15均声明事件；完整JSON59→154，紧凑116次完整但机械无效，主要角色字段37、原行ID31、引文13等（尝试不是独立题数）。完整紧凑返回出现88个整数列表域侧，不自动修补旧输出或按此改分。长度减轻但质量未解决，两臂均未达70%弱上界，不扩采/训练/采用/切默认，不在这100题继续GPU叠提示。人工合法性未知，FR/FA均null；QA最后标签与官方相符但声明不同2/1题仅待核实。

完整914payload归档SHA a0b7cdb3abe99f4650df5d636b55efa14c16678b00ba898d4b3e1c251b23dbc8。本地实际从各自冻结source重建100官方来源/固定哈希，200实际token IDs/输出解码/消息/执行/共享预算完全重放，与服务器相同，914原件SHA保持，0新生成/本地远程权重。archive-entries-ready.executed及report-entry-ready.executed_on_real_study现true。报告runs/p0-compact-role-pair-report-20261202/report.json SHA32fa4b90ca17c46aecfc72f719a4db75f335fef6ce34411487a7a75d66c0358c，冻结统计库实际载入；mechanical-diagnostic已实际执行。两臂261/249尝试、261/248返回，紧凑1输入3599超限保留；紧凑全尝试token未知null，已返回390571/56792，原383885/80545。后端秒10566.14/7521.43，期间有CPU审计并行/固定顺序/不含加载，不作正式加速比。详docs/p0-compact-role-pair-results-20261202.md。

第四章原表审计全80（train49/validation16/test15）实际指纹全与准备清单匹配；所选新100题/44训练表对eval表ID与实际指纹交集均0。90下载原件SHA匹配、4冻结输入保持，本地重新算身份交集；未本地重读Parquet/SQL。parent报告SHA9352e4e8f8cc9778b72d30a062c4ccb53604189c09b745960fbea6610a1c797b；terminal-verifier-ready.executed=true。原v6归一化/表加载/指纹函数AST与当前一致。44表本身曾用于研究，题ID不同，不称新表泛化；selected samples db8a3ea54e22b35eba89a10b99c914db885c36028a967fd5f00b0ef9c516fbce。

新增preflight_chapter4_first_requests从实际入口截首请求/超限，调用前中断，0模型/SQL/监督；同源100八组800记录，私有参考替换不改消息，原两tokenizer逐SHA。首轮最大L0 2312、L1/L2 2877、L3/L4及三消融2214，两tokenizer计数一致/均0超限。未检查后续probe/repair/read预算，未算整表长短分类，不能当完整矩阵/训练资料。原包aab17b40cc3a899ff49419459a23439a59ba0ba244e6533015a1a396f8717508，356payload保持；下载4原件SHA保持，实际本地800消息两套1600 input ID数组全重算一致，来源/全覆盖/父报告绑定一致。报告SHA5c9b869c38b2c5f0b470a4fcf61881dda08c79d66eacb2bcbcf626db9db2f70b，证明runs/chapter4-first-request-execution-20261202/local-output-token-verification.json；无本地原表入口/SQL重放。2新增入口测试+3选题测试通过，全回归888项881过7跳过，runs/chapter4-first-request-full-tests-20261202.log。

下一步P0重评声明表达负担与语义绑定，不用同研究100继续GPU调提示；P1仍需完整阶段及来源选择重建CPU验收、逐组真实教师采集/合格共同来源/曝光预算，之后才能训练。当前原80表、800首请求和P0两臂都已结束验收，勿沿下文运行中状态重启。四集历史独立Wiki45/Tab66/FeBLEU26.7498/Hi49不变，不能拿新train12/17拼旧分数；P0—P3目标未达、人工审核未补，未推GitHub。

## 2026-12-02 第四章共同train100身份已固定，80原表CPU核验进行中（最新）

原P0配对GPU队列3825719/start1190175715持续存活，最新unix1796155887.8301437 expanded/run、5/100，compact未启动，无terminal。继续同原队列，不重启/改冻结配置，不读中途分数。新增独立CPU原表审计PID3829438/start1190228979，目录/memory/tableqa/runs/chapter4-common-table-audit-20261202；最新unix1796155888.1101573同PID/start存活，10/80原表已核，无terminal。先查两原PID/start及各自queue/progress/terminal；旧SSH观察会话均结束，无write_stdin句柄。不要把CPU/观察器退出当GPU终态。

为P1公平L0—L4准备共同来源，不再使用L4成功筛选114池。固定原DataBench semeval revision e75d53add267d2f9cfa32efd65ad77f0807adfad，完整train988逻辑hashd19271deff11a7906ab46e257f9392d91235201637eea0c0dfd50a18f81fb2d5与原v6一致；validation320/test522仅导出身份白名单，无评测题面/答案。输入zip0706a24614e26b46ff81626bac1e989e1928f56c6d34064526f8516c90a070b7，本地4payload SHA保持。

scripts/prepare_chapter4_common_sources.py先按评测表ID/指纹隔离、再排先前研究题ID；--no-ignore扫描已知样本文件得2500原身份/500唯一题，余488；seed chapter4-common-official-train-before-arms-20261202固定100题/44表，samples db8a3ea54e22b35eba89a10b99c914db885c36028a967fd5f00b0ef9c516fbce，旧题ID重叠0。44训练表全部在既有研究出现过，明确不是新表泛化；选题前没有组别输出，不按题面/答案/长度排名。3选择器反例测试通过；本轮全回归886项879通过7可选跳过，runs/chapter4-common-source-full-tests-20261202.log。

现在独立CPU审计只接原表/身份，CUDA禁用、OMP/OpenBLAS1线程，用原v6冻结归一化库及134输入SHA重算全部80官方原表指纹/文件SHA/行列数，再校验selected与评测的实际内容。审计包SHA02f97db3adcc5b25c1cc2efbf313e8aa9ad8d3d3db1abd0f47566e1a7fcb802b、4payload已服务器实核；尚未完整成功，不把已准备manifest当原表全验收。终态工具verify-chapter4-table-audit-remote-20261202.py仅语法准备，terminal-verifier-ready.executed=false；需真实成功终态/原PID退出后生成下载SHA并本地逐一核验。没有本地Parquet独立重算或新监督/模型准确率。

新来源在runs/chapter4-common-training-sources-20261202，CPU凭证在chapter4-common-table-audit-execution-20261202；详docs/chapter4-common-training-sources-20261202.md。之后仍需官方来源重建/固定哈希复算、各组真实消息与预算预检、逐组真实教师链，失败/共同合格来源/曝光与监督token全报告；尚未训练/切默认或新GPU采集。CPU审计与P0并行，P0本轮耗时不能当正式效率或加速比。

两任务均在运行，无新分数。四集历史独立45/66/BLEU26.7498/Hi49及原角色20/100不采用保持；P0—P3未达、人工审核未补，源码文档未推GitHub。

## 2026-12-02 新train100双协议配对已通过服务器预检并启动（最新实际状态）

唯一新目录/memory/tableqa/runs/p0-compact-role-pair-20261202，PID3825719/start1190175715，启动unix1796155192.1171036。最新实际unix1796155341.4678533同PID/start存活，expanded/run、role_train、1/100完成，compact尚未启动，无terminal。另实际确认子进程3825720存活，占双A40约37492/33120MiB；未据此声称已生成或新分数。先查原PID/start/paired-queue-status及两臂queue/terminal，禁止重启或更改冻结源码。此前全部旧队列结束勿重启，SSH/scp/预检会话均已正常结束，勿write_stdin旧句柄。

新Tab官方train100/100表，先身份固定再预算，seed role-condition-compact-fresh-tabfact-train-20261202，samples9f158900191920bf45fad077baabb4023a53fd35293a65254cb6d492d7258b27。111294原登记记录/19017去重项/0缺表身份；与原研究100和保留QA4096的题ID/表ID/结构/cell-bag实际重叠均0。剩60229题，不按题面/标签/长度挑选，不声称基础预训练或全部历史内容未见。expanded/compact同100各自真实生成，原32B+原Tab3B适配器，3584/512、seed42、共享一次修复，每臂400/合800尝试；不训练/扩采/dev确认test/默认切换。不是使用旧100反复GPU叠提示。

两组各100真实token CPU记录重放完成；原声明输入3462/0超，紧凑3599/1超（保留）；占位计划3851/1超、QA3171/0超，语义无关fixture不强制预算，不是未来长度保证或分数。run_role_train_study现在显式登记compact_ranges，旧包缺字段仍只认原方法；独立run_compact_role_pair强制同源/模型/预算，未授权切旧目录。2协议+2配对反例和原接口共13相关测试通过；全回归881项874过7跳过，runs/p0-compact-role-pair-full-tests-20261202.log。后新增报告守卫另2测试通过，不冒充已重跑883全回归。

ready runs/p0-compact-role-pair-ready-20261202，两臂各339源码/共697payload。pair protocol95230934ac9c41b0f3e02ab07142030b4934ba05320cbab698f7d025f9de1992；expanded12e43fab996f8db54cb7e8098b6222c839228415711784478ebdf7976faaf820；compact91536bac06116bc98402c015498c51dba8cc5f0aabd0c0ffda45fbdb19857e26；zip29a7b6882ccbf3bdfeda62984332644bc4e6c0711305442adf49378fe2cf6690。服务器实际通过697SHA、完整官方train身份及固定哈希重算、100样本重建、两模型全部文件/原适配器、两臂各300真实消息/input IDs与解码一致，预检0生成；全部原始凭证已下载execution。当前源码678副本及697payload再次SHA保持；旧451归档原样、旧100默认入口当前实际重放一致（未在本次复核重做旧token IDs验证）。

执行先expanded run/verify再compact run/verify，必须两组各100真重放和compact_role_pair200_replayed/exit0。归档archive-compact-role-pair-20261202.py、本地verify-compact-role-pair-local-20261202.py仅准备/语法验收，archive-entries-ready.executed=false；终态且原PID退出后才归档SHA/本地200实际token解码消息执行/官方来源核验。report_compact_role_pair同样未执行真实研究，强制完整重放/原件SHA/从归档source载入统计；全100失败分母、按表bootstrap、未知成本null，无人工FR/FA或自动训练。方法差异是编码加提示组合，不能全归因区间。详docs/p0-compact-role-pair-execution-20261202.md和输出前登记protocol文档。

当前无新成绩/训练/默认变化；历史独立Wiki45/Tab66/FeBLEU26.7498/Hi49保持，P0—P3未达。原角色20/100不采用结论不变，不拿新train和旧开发/确认拼分。代码文档未推GitHub。下文“当前无GPU”及旧runner仅expanded状态已被本节取代。

## 2026-12-02 紧凑声明已接真实三阶段入口并完成CPU重放（最新，无GPU）

新增tableqa/compact_role_declarations.py独立role-condition-compact-ranges-v1，新pipeline方法role-condition-compact-verification-pipeline-v1；显式declaration_protocol=compact_ranges，默认expanded保持。只改变行域wire编码，完整JSON→有界解码→原角色/域/断言解析；来源/方法/codec绑定，拒绝截断/越界/重复。正常3调用，全题共享一次修复最多4调用，不新增公开操作/摘要/默认切换/第四章变化。

3新增接口反例测试，全回归877项870通过7可选跳过，runs/p0-compact-role-full-tests-20261202.log。scripts/verify_compact_role_pipeline.py实际重放旧39合成默认记录并新运行/重放39紧凑记录，准备状态/实际链/执行证据/QA核对及后续规划QA消息一致；两原tokenizer文件身份核对，117组真实入口input IDs/替身输出解码全核验。产物runs/p0-compact-role-pipeline-cpu-20261202；0真实模型调用，fixture未强制预算，不是39题模型准确率/语义审核或提分。

现run_role_train_study仍仅expanded旧研究，不可直接套新协议复用旧冻结/服务器凭证。下一步新隔离训练来源身份固定→实际预算→新独立冻结及服务器验收；不在旧100研究题GPU叠提示。原20/100弱命中不采用，所有旧队列结束勿重启，无训练/新GPU/默认变化。四集历史独立成绩保持，P0—P3未达，未推GitHub。详docs/p0-compact-role-pipeline-20261202.md。下文codec“未接任何模型入口”已被本节显式独立入口取代。

## 2026-12-02 声明无损长度审计及独立区间codec完成（最新，无GPU）

上轮归档/诊断为实际进展；本轮只读原451SHA保持的100题结果，159声明尝试=80不完整JSON+79完整。未修补80条截断。79完整返回正文token（排除EOS）31694→紧凑JSON19308→行域区间18271，静态减少39.1%/42.4%，不是生成成本/救回题数/准确率。区间比紧凑JSON45更短/34相同/0更长；79完整也不代表语义正确。

新增tableqa/row_domain_codec.py独立source-row-domain-ranges-cpu-v1，显式ranges只压原行ID，原顺序/间隙/null/空集保真；按实际row_count拒绝未知/重复/重叠/越界/前导零/bool索引。未接模型解析/默认/第四章，不变条件/断言。2新增往返与边界测试通过。scripts/audit_role_declaration_compression.py已用原真实tokenizer执行79完整声明往返，runs/p0-role-declaration-compression-20261202含report/cases及源SHA；codec53aaaa6e392de06c2f10d8fb95eb5f897f7a78b8098178e2d0f999e3687228c0。

下一步新紧凑声明协议/提示与解码后角色范围/两阶段重放，再新来源预算与有限可行性；不在旧100题GPU叠提示、不把压缩证明当模型已会生成。原角色100已成功终态/独立验收但20弱命中不采用，两个旧任务均结束勿重启。无新GPU或训练，人工审核/正式配置未冻，P0—P3未达、四集历史独立和默认保持，未推GitHub。详docs/p0-role-declaration-compression-20261202.md。

## 2026-12-02 角色train100成功终止但不采用；第四章兼容性审计完整结束（最新）

原3734634/start1188394663已退出，terminal role_train100_replayed/exit0，unix1796147511.9786808，禁止重启。100题272尝试/271返回，21流程完成/20弱答案命中；79失败=声明50/计划9/QA20。80条输出上限全在声明、42题受影响，机械接受0；1输入超限。只有20%弱合格上界，低于70%试采门槛，不扩采/训练/切默认。这是新train100，不能与旧独立Tab66%直接比较，无新开发/确认/test成绩或人类误拒率。

451payload归档SHA22badacbd881b6b1269dc2a1bc113872296510b4056ddecae12b5dc082f282da，已实际本地从归档source重建100官方来源和固定哈希，100实际token/解码/消息/执行/共享预算完全重放，451原件SHA保持，未本地加载远程权重，0新生成。execution/local-independent-replay.json实际凭证，archive-entries-ready.executed=true。report_role_train_study/build_role_review_packet已真实执行，terminal-tools-ready.executed_on_real_study=true。报告runs/p0-role-train-report-20261202；复核包runs/p0-role-train-review-20261202含100首声明/49首计划、51无首计划单列，A/B全未填写，不假称已审。全部尝试token未知null，返回已知390771/76777；累计后端10091.49秒含CPU审计并行，不作正式加速比。详docs/p0-role-train-results-20261202.md。

第四章独立CPU audit进程3741734/start1188521806也已正常结束，SSH75382已完成勿再write_stdin。冻结v6、官方grader4.0.1、原3B tokenizer实核114来源：L0 114来源/114记录；L2 0/0；L3 0/0；L4 114/346且原记录逐条相同；no_probe0/0；generic_feedback112/340；no_repair_training114/344。四主组共同完整来源交集0，不能删阶段直接训练公平矩阵；修复监督仅2条。134原输入SHA保持，下载输出SHA全部匹配，未做本地独立SQL回放，不是组别推理准确率。结果runs/chapter4-supervision-compatibility-execution-20261201/audit-result，详docs/chapter4-supervision-compatibility-20261202.md。CUDA禁用，无新模型或权重训练，审计记录不自动批准训练。

当前这两个任务均终止，无需旧观察句柄。下一步P0先CPU压缩声明表达/范围来源设计和反例，不在同100题继续GPU叠提示；P1须新共同train队列及各组真实可见提示采集，不能绕消息一致性。目标P0—P3未达、四集历史独立与默认保持，未推GitHub。下文9/14运行中与工具未执行状态均已过时。

## 2026-12-01 原角色train100推进8/100，终态报告与独立复核工具准备完成（最新）

本轮开始实核3/100，最新只读unix1796138201.8385684：原PID3734634/start1188394663持续存活，role_train8/100、无terminal；execution/latest-observation.json原件。继续原进程，禁止重启/改冻结提示或预算。SSH观察已结束不是模型句柄，无需write_stdin旧会话。没有读中途模型结果或启动第二GPU队列。

新增scripts/build_role_review_packet.py和report_role_train_study.py，均必须成功终态+本地100真实重放/来源重建+原件SHA保持才读真实结果。复核包取首次返回，后端未返回/阶段未达单列缺失，不能用修复替代；隐藏guard裁决/官方标签/最终QA，A/B审核身份/类型/布尔字段全部null。完整未知/漏标/重复拒绝统计；不假装已真人审核或代码可认证独立性。原始候选围栏安全展示。

报告全100分母/失败阶段/共享预算/未知成本，弱答案命中只是语义合格链上界，低于70%直接不扩采，达到也仍待语义复核，不批准训练。输出上限标记与机械失败分离；已知返回token单列不填未知；无合法性审核分母时FR/FA均null。QA参考相符但断言不符只标复核，不宣称链合法误拒。

4新工具反例测试实际通过，runs/p0-role-terminal-tools-tests-20261201.log。真实报告/审核包尚未生成，terminal-tools-ready.json executed_on_real_study=false，归档/本地验收也仍executed=false。待role_train100_replayed/exit0且原PID退出后归档下载、本地从冻结source全重放再运行；没有新分数/人工语义批准或默认变化，P0—P3未完成。详docs/p0-role-terminal-tools-20261201.md。

## 2026-12-01 P0新train100来源/预算/服务器预检完成，真实角色管线已启动（最新）

上一轮是实际进展；本轮从完整官方Tab train92283题/13182表核对原zip与训练JSON SHA，扫描398规范来源文件得110794身份记录/18917去重注册项（不是独立训练题数），包含保留QA Wiki512/Tab4096/Fe4096/Hi512及开发确认研究记录，无缺表身份。排表ID/结构/cell-bag后剩61042，seed role-condition-fresh-tabfact-train-20261201按身份哈希固定新100题/100表，先选后预算、不用题面标签长度分数。samples51a0bd61a96050a6e97644fd008610c93068d3f768c592781d4cffedcf891aaf。与保留TabQA4096题的题ID/表ID/结构/cell-bag均0重叠；不宣称基础预训练或未索引历史来源完全未见，也未假称全官方dev/test内容普查。

sources在runs/p0-role-training-sources-20261201；真实token入口CPU在runs/p0-role-training-preflight-20261201，100记录/300消息token+解码+执行账本重放，私有参考替换消息不变。声明首次最长3577、0输入超；占位plan3858/2超、QA3522/0超；占位声明输出最大558/1超512，全保留。占位“行数≥0”不代表真实题意、fixture input_limit_enforced=false，不是成绩/训练或未来无超限保证，真实生成/修复未知。

scripts/run_role_train_study.py独立freeze/preflight/run/verify已接。ready runs/p0-role-train-ready-20261201，protocol657493493cb30a1e6cb12238b87675c8ad863fd6f43d2efab67e874c00782e62，zip37d8dad54b5ca849d1cb54b68838e76f9807c7058dbde0a42206ed241caa3009，340payload本地再次SHA保持。服务器/memory/tableqa/runs/p0-role-train-20261201真实通过340SHA、100官方原样本/CSV、全train+冻结注册表固定哈希选择重算、原32B/3B全部文件和Tab适配器、300真实入口消息/input IDs与本地逐字核验，0预检生成。execution/server-snapshot已真实下载预检/部署/启动原件。15相关测试通过，2协议篡改反例拒绝；旧867全回归是上一轮时点，不称本轮868全跑。

唯一新队列PID3734634/start1188394663，启动unix1796137381.4215071。最新实际观察unix1796137644.9565618：同PID/start存活、role_train2/100、无terminal；execution/latest-observation.json原件。后续直接查同一PID/start/queue/terminal，不重启、不改冻结规则/预算，不把观察过期当模型结束。所有SSH/scp观察句柄已结束，不再write_stdin12675/24069；它们不是模型句柄。旧3608364及Hi各旧队列已终止勿重启。

本轮范围仅新Tab train100，原32B声明+规划、原Tab3B回答、3584/512、seed42贪心、全题一次共享修复/至多4调用，总400尝试；无warmup/训练/扩采/dev确认test/默认更换。归档archive-role-train-20261201.py与verify-role-train-local-20261201.py仅准备/语法检查，execution/archive-entries-ready.json executed=false；成功role_train100_replayed/exit0且原PID退出后才真实归档SHA、本地从归档source独立重建100来源/固定哈希及实际token解码消息执行预算全重放，原件保持。不能拿准备当验收。最近真实AI校准30%/35.48%不变、无新分数/人工语义批准，P0—P3未达、四集历史独立/默认不变，未推GitHub。详docs/p0-role-train-execution-20261201.md。

## 2026-12-01 P0角色声明与完整三阶段模型接口CPU重放完成（最新，无GPU）

本轮实际进展：新增tableqa/role_declarations.py独立role-condition-declaration-v1，公开白名单/稳定ID/来源方法绑定/严格围栏JSON；角色selection/statistic用四类v2参数，assertion为独立校验元数据不是第五公开动作。拒绝标签参考字段、重复键/非有限、非唯一引文、缺域/未知行，保留unresolved。初轮仅verification可行性，不把Wiki/Fe/Hi切到该受限方法。

tableqa/role_pipeline.py独立role-condition-verification-pipeline-v1已接声明→四类准备执行→原R2模板QA；正常3调用、全题最多共享1修复/4调用，短反馈不堆错误输出，声明失败/超限/错误QA全保留，不自动换标签/回退。旧mode=A4只是完整计划接口，不是论文A4成绩。replay重建消息、真实执行/QA核对和非时间账本，后端异常重建/来源设置篡改拒绝；执行与校验分开计时，未知token保持null。

补强condition_roles准备绑定，除state/domains还绑定声明内容/角色/计数许可/fulfilled，防止QA阶段换断言或伪造已履行条件。默认core/第四章/旧声明包未改。角色模块当前SHAeb39ae156b018f3a6f0e8da9c2be375fc1808e08acc62f02e8b8e0737c5609f4；v2旧CPU证明不对应当前代码，v3的46场景已重新实跑。角色声明模块SHAf37362b091a4722e88d59d5744062ae119b617991083177b383eb819268e580f，pipeline8da9c23cf8c2e614f93b3de3f6774926c385db8df9f4f47fee009302e4dd18a1。

全项目867测试实际完成，860过7可选跳过，runs/p0-role-pipeline-full-tests-20261201.log。新增5完整接口测试含共享修复耗尽、schema/超限/消息源题篡改、QA错误不替换。scripts/verify_role_pipeline_synthetic.py已实跑39完整合成来源（11阈值/18否定/9全局并列/1计数QA），117替身调用、39消息执行账本重放，runs/p0-role-pipeline-synthetic-20261201。不是39次真实预测，actual_model_token_ids_verified=false，0新GPU/训练/监督记录/默认切换。

下一步新训练来源官方身份/开发确认隔离/历史研究使用核对，先固定身份再真实token预检与有限模型冻结；目前还没有本轮真实来源冻结、preflight、服务器包或GPU队列。现4096 Tab官方QA池已用于保留适配器，不能不说明就称权重未见；需区分提示研究未用与权重未见来源。不得重跑旧开发声明队列。最近真实AI开发校准仍30%误拒/35.48%错误放行，人工与配置冻结未完成。目标P0—P3未达、四集历史独立和默认保持，未推GitHub。详docs/p0-role-pipeline-cpu-20261201.md。

## 2026-12-01 P0角色分离及两阶段QA校验CPU闭环完成（最新，无GPU）

tableqa/condition_roles.py新增独立condition-selection-statistic-assertion-cpu-v1，显式selection/statistic/assertion，复用题面跨度、前置关系及真实原操作，不把false断言当违规。run_role_preparation只允许唯一最终断言延后，未完成筛选/统计仍拒绝；现行四类v2编解码已过实际测试。角色断言元数据可用atomic/已有四类v1表达，不是第五公开操作，尚未接模型生成schema/默认/第四章。

verify_role_qa接受整数0/1，在独立快照求值声明断言，只核对不替换3B标签、不改实际准备状态/来源；core抽象后终止规则不改。返回契约绑定准备state和domains hash，换值/换行/借初始契约/省略原范围均拒绝。statistic显式count_witness=row_identity才可比较同分组/同输出的count可选列写法；实际值和贡献原行一致才能履行统计义务，保留实际lineage/evidence/full signature，记录差异，不宣称普遍完整等价。sum替代count、分组改变、未知列不通过。

27相关测试实际全过（9角色新增+原18），runs/p0-condition-roles-tests-20261201.log。覆盖否定真假、全局最小候选域、并列全保留、数值断言、多年in、detail/Total重复、失败回滚及QA来源/范围篡改。scripts/verify_condition_roles_synthetic.py已实跑46合成场景（11阈值/18否定/9全局并列/8计数），当前证据runs/p0-condition-roles-synthetic-v2-20261201，角色模块SHAf37abfdb8758af755e8b03d99d274c288a78bb0704750127fb6c71a9eb2d168b。无v2旧CPU目录在状态/范围绑定前，保留不作当前证明。合成不是官方train100、不是46题模型预测，0模型/训练记录/权重更新，不使用6开发题写特例。

下一步接独立角色声明消息/解析与真实prepare/QA重放，然后新训练来源身份固定/隔离及token预检，再有限真实模型可行性。不能拿旧declare3/37可解析记录冒充新角色输出，不能把CPU看作已提分/新误拒率。旧30%/35.48%AI校准结论不变、正式配置未冻、当前无GPU队列。P0—P3未达、四集历史独立/默认保持，未推GitHub。详docs/p0-condition-roles-cpu-20261201.md。

## 2026-12-01 P0五策略配对校准及误拒机制已实际完成（最新）

分数据集by-dataset.json亦已实际生成：中间三配置Wiki FR1/4、FA5/15、覆盖7/19；Tab FR4/7、FA2/10、覆盖9/17；Fe FR1/9、FA4/6、覆盖5/15。Wiki合法仅4，不能用合并30%代表正式Wiki误拒；均历史AI开发诊断。

scripts/calibrate_condition_declarations.py按预登记5策略执行CPU回放，0新增模型调用，原397SHA再次保持；60题/51候选/20合法31非法历史AI分母完整，9无候选单列。runs/p0-condition-calibration-20261201保存report/cases/CSV/图PNG+PDF、执行脚本副本及mechanism-review。实际脚本副本SHA与report执行值相同；图已视觉检查并修正文字重叠。18相关测试通过，runs/p0-calibration-tests-20261201.log（2新增）。

实际结果：execution_only误拒0/20、错误放行17/31（54.84%）；conditions_if_resolved、input_if_resolved、input_output_if_resolved均误拒6/20（30%）、错误放行11/31（35.48%），21/51尝试规则，21无语义规则接受；declaration_required误拒16/20（80%）、错误放行0/31。仅执行37完成/14失败；条件配置14规则拒绝/12执行失败/4带规则接受/21未覆盖接受。当前执行器与旧冻结不同，不能把30%接在旧85/40/35后写连续提分。AI非人工，尚无可冻结配置。

同一声明采集共同成本59返回、输入96716/输出22714 token、逐题累计2973.49秒（含调用解析，不含模型加载/不是QA e2e）；不能五组各重复计GPU，也不能说校验无声明开销。三中间策略接受相同，双侧域使2个原已拒绝的非法Wiki计划提前为输出域错误，只有定位改变没有决策增量。

6个AI误拒机制已保存公开题面/真实首链/声明：3个Tab候选范围与断言混用（全局最低再核验城市、否定不存在被写ne过滤、球员轮数可断言不必过滤）；2个count可选列写法；1个Fe contains文本差异。两count真实前缀CPU见证数值/列相同但lineage/evidence/full signature不同，不能直接删count.column冒充完整证据等价。没有改旧计划或按标签加特例。

下一步优先分开候选范围与最终断言义务，在训练侧合成反例验证受限等价见证/统计义务与证据区别，再设独立新校准；不在同开发题继续GPU叠提示，不冻结/扩采/训练。当前无GPU队列，旧3608364已成功退出勿重启。P0—P3完整目标仍未达，四集历史独立/默认不变，未推GitHub。详docs/p0-condition-calibration-results-20261201.md；下文“下一步五策略校准”已被本节完成状态取代。

## 2026-12-01 P0声明队列已结束并本地重放，围栏解析缺陷已修复（最新终态）

原3608364/start1185878177已退出，terminal condition_declarations_replayed/exit0，unix1796115222.0219007。60题=59真实生成返回+1输入超限。禁止重启，旧17/50/54/58等观察已过时，当前无GPU队列。

397payload归档SHAf2e62af9452c6eb7fb6ba36e94204ef2e09841192aab26efdc911250629877ef；本地从归档source完成60条实际token/解码/消息/旧解析结论独立重放，与远程完全一致，原397SHA保持，0新生成/本地远程权重加载。execution/local-independent-replay.json为真实凭证。原冻结解析器直接严格JSON解码，59真实响应全带围栏导致原59invalid、1超限；12条output_limit_hit，不能全归因于截断。

当前tableqa/condition_declarations.py解析器condition-declaration-json-envelope-v2只移除完整外层json/空语言围栏，再严格检查正文；不补括号/改操作，重复键/非有限数/尾文/不完整围栏仍拒绝。scripts/reparse_condition_declarations.py已重新核对397SHA并零生成离线重解析：37通过（22结构可检查、15unresolved）、22失败（12围栏不完整、7引文不在题面、2resolved双侧null、1引文无效）、1超限。结果runs/p0-condition-declarations-reparsed-20261201，记录hash2ec3ffdf2b391b25c470b66ed05851d3d7f00a5030eac0744c03ff479acebb88，parser源3e2d03d955163047987c09f9ba3fa3a29905ac318d51dca5b45f2367eabad8e0。22相关测试全过，runs/p0-fenced-declaration-tests-20261201.log。原59失败不改；工作区新解析器不是服务器冻结v1源码，旧包只从归档source验。

五策略校准在读新逐题输出前登记：runs/p0-calibration-registration-20261201.json（unix1796115215.5549166），规范docs/p0-declaration-calibration-protocol-20261201.md SHA182c481ec0f1f0caa43517c3b355d6973403cea755538964926174dfc784f61b。下一步同51旧首候选/20合法31非法历史AI标签，对无语义规则、条件、输入域、双侧域、声明必需做配对CPU校准；失败/未覆盖全保留，不用参考或标签逐题改声明。人工效度未完成，22结构可检查不代表语义批准/达到5%，当前无新误拒或准确率。

等待时实际补P1—P3凭证盘点docs/experiment-requirements-inventory-20261201.md，旧A/B与论文A0—A5/D0—D4不等价，现QA适配器不是操作链学生。scripts/audit_chapter4_training_coverage.py实核旧v6四原件归档SHA及全部346监督与已接受事件精确绑定：114来源，view114/plan118/read114，仅4探查来源（3.51%）、2修复来源（1.75%），2条结构反馈监督/4条probe目标；runs/chapter4-training-coverage-20261201。1新增反例回归通过，不改第四章或批准训练。正式L0—L4、三消融、配对、三种子/效率/人工/test均未据此宣称完成。目标P0—P3仍未达，四集历史独立/默认保持，未推GitHub。详docs/p0-condition-declaration-results-20261201.md。

## 2026-12-01 P0声明重抽取已通过服务器预检并真实启动（最新）

最新实际只读观察unix1796112575.1952932：同PID3608364/start1185878177持续存活，declarations6/60、无terminal；execution/latest-observation.json保存原始输出。下文1/60为初次观察，不是当前最新节点。没有持久SSH观察会话需恢复，下一轮直接重新查原PID/start。

上一轮为进展；本轮实际完成真实token预检/冻结/服务器CPU核验并启动原开发60题声明重抽取。唯一新目录/memory/tableqa/runs/p0-condition-declarations-20261201，PID3608364/start1185878177，启动unix1796112216.5617874。实际观察unix1796112322.980228同PID/start存活、declarations1/60、无terminal；恢复直接查此原PID/start/queue/terminal，勿因观察到期重启。所有旧HiTab队列已完成，不再轮询或重启。

仅原开发Wiki/Tab/Fe各20题，原32B无适配器、3584输入/512生成、seed42/贪心，每题一次无修复，总尝试上限60。真实token预检59预算内、1题8343超限保留，故实际至多59次生成；无新操作链/QA/训练/确认/test。部署样本白名单无参考/私有标签，消息hasha3457eca4fc3dccfaabb4776dcc697d2f55f1f740da57e015402f85f51e2f0ac保持。

实际ready-v2为runs/p0-condition-declarations-ready-v2-20261201；326payload，zip49faf5ae186de30f4d4e334930e3136cebae90f0fab00872d879dbeab90f9264，protocolf33690a32a2369dffb241f0f1bfb8f76cabbb19b1c160a821f669d6d5acb17ca。早期ready缺完整协议自校验仅本地阶段，保留未部署；v2真实server通过全部payload SHA、原32B全部文件、60真实消息/input_ids与本地逐字一致。server-preflight/deployment/launch原件已实际归档到execution/server-snapshot，queue快照不是实时进度。

scripts/run_condition_declaration_study.py提供freeze/preflight/run/verify，真实生成抄录输入/输出张量；24项相关测试通过，runs/p0-declaration-study-tests-20261201.log。后续须原队列condition_declarations_replayed/exit0、60全覆盖后完整归档SHA及本地从归档source独立重放，再做声明与同首候选校准。无新误拒/质量/准确率，未冻结正式校验配置；human审核仍未完成，hard_check_eligible不代表语义批准。目标P0—P3仍未达，四集历史独立/默认保持，未推GitHub。详docs/p0-condition-declaration-execution-20261201.md。

## 2026-12-01 P0新版声明真实入口与首候选前缀审核包完成（最新）

本轮为实际进展：新增tableqa/condition_declarations.py方法condition-declaration-input-output-v1，统一request/parse/declare入口，仍四类v2、不生成摘要答案；明确输入/输出域、null/空集、题目主体/列值、聚合来源。公开消息白名单仅问题和带稳定ID原表，源表/题ID/方法/消息hash绑定；拒绝重复键/非有限数/私有额外字段/缺失域/未知行，保留unresolved和生成失败。hard_check_eligible仅结构准入，不是人工语义批准/配置冻结。已用合成ReplayModel完成调用→解析→真实双侧契约闭环；0真实新声明生成/GPU/训练/test。

scripts/prepare_condition_domain_review.py已实跑开发60题：按attempt首哈希取真实响应逐步执行，51首候选中14执行失败。75条件有25已执行同指纹匹配、50无匹配；无匹配背景5无首候选/21所在链失败/24执行完成但无同指纹。旧行域在成功匹配中4匹配真实输入、11匹配真实输出；这与孤立执行3/25/24统计不同，不能互相替代或判定语义。新审核包runs/p0-condition-prefix-review-v2-20261201含60请求/60前缀/可读review.md/summary源SHA；无v2早期目录保留，逻辑请求/前缀hash一致。匹配不是语义证明，未匹配不自动等于漏条件。

23相关测试全过，runs/p0-condition-declarations-tests-20261201.log；3新增测试包含真实入口和参考隔离、解析/后端失败保留、实际前缀区分。下一步真实token预算预检→冻结新的声明调用范围→重新抽取与同首候选校准；当前新声明/配对新误拒/人工审核均未完成。不得把新提示当已提分，不重跑历史确认/test。P0—P3目标仍未达，历史独立45/66/BLEU26.7498/Hi49与默认不变，未推GitHub。下文旧Hi运行状态已由上一节终态纠正，不重启任何旧队列。

## 2026-12-01 新目标优先P0：条件声明审计与输入/输出域CPU契约（最新）

当前目标为补齐P0—P3：先解决条件声明质量/误拒与错误放行、统一错误分类，再补两章对照/三种子/机制案例，最后冻结后正式test一次及FeTaQA人工事实审核、教师学生实测效率。整体未完成。本轮不启动GPU/训练/test，不重复旧队列。

历史85%、40%、35%不是同一配置连续改进：严格条件/行域17/20误拒、6/31错误放行；conditions默认规范化8/20、10/31；严格行域加真实二阶复核7/20、8/31。标签均为AI双审及裁决而非人工；60题中51有首候选、9无首候选。scripts/report_p0_evidence.py已实跑，runs/p0-evidence-20261201含JSON/CSV/Markdown/PNG/PDF，图已视觉检查，仅四个离散工作点，未做连续阈值扫描/冻结。100题拆解28/21/12/3/10/26来自历史confirmation/wikitq ABC；只汇总已有审计，不用于规则调参或再确认。

scripts/audit_condition_declarations.py对开发60题/75条件实际全覆盖审计，runs/p0-declaration-audit-20261201保存源SHA/逐条公开输入绑定。30题unresolved、27条空行域、70条行域格式及原ID合法、5条孤立执行失败；3条匹配原表输入，25条匹配孤立操作输出，其中24仅匹配输出。不能把此自动转换为24条正确条件或真实前缀结论。引文75/75匹配也不证明语义完整。

tableqa/condition_domains.py新增独立condition-input-output-domains-cpu-v1：显式input_rows/output_rows/status，执行前查输入、真实执行后查输出；未解析/缺失/重复/越界拒绝，失败原子回滚。None与空列表区分；不改变旧contracts/default/第四章，不自动将旧行域转换为输出域，尚未接模型或产生新误拒/准确率。20项相关测试实际全过（本轮7新增+原13），详docs/p0-priority-tracker-20261201.md。下一步为开发/训练侧新版声明提示及真实前缀审核，再同首候选配对校准；人工效度未完成，不可宣称满足5%。

此前Hi元数据保护队列已真实完成：3549917/start1184744875退出，terminal hitab_protected_projection_three_replayed/exit0，unix1796106748.1034086；三组各100真实重放，禁止重启。834payload归档SHA85eadb35afa02f7ec1c227e4d8b69cdcae8e720c2140aa862ce225597a6c5263，本地300P+300QA独立重放全通过、原SHA保持，execution/local-independent-replay.json为实际凭证，归档/本地entry-ready已executed=true。train100/91表selected24%、catalog26%、nodes26%，两候选对基线+2pp区间均跨0，不采用/扩采/训练/切默认；不是独立成绩。CPU分支OR原型tableqa/hitab_left_paths.py及研究者能力见证已完成，未接模型，无新提分证据，优先级让位当前P0。旧下文58/100运行状态已过时。四集历史独立45/66/BLEU26.7498/Hi49不变，源码文档未再次推GitHub。







## 2026-12-01 元数据保护前两组各100已真实重放，接续精确节点组（最新实际状态）

唯一新目录/memory/tableqa/runs/hitab-protected-projection-20261201，原队列PID3549917/start1184744875实际持续存活，启动unix1796100883.6081417。最新unix1796105766.8401418 selected100与catalog_only100均已records_replayed100；仍nodes/run（接续unix1796104245.1749413），nodes58/100，无terminal/新分数。不重启、不改冻结代码或预算。只读观察session7133已按有界上限正常结束，56146/96338/87349/72561/26720/61965也均结束，勿再write_stdin；下轮直接查原PID/start/queue/terminal。旧3330250、3217468均已成功结束勿重启。

新freeze_hitab_protected_study/report_hitab_protected入口显式protected_metadata分支；旧freeze/report默认方法不变。新统计从原模型请求复算projection_binding，拒绝把补原表列冒充保护元数据；必须新成功终态hitab_protected_projection_three_replayed/exit0，不接受旧节点终态。3新增负例测试，全回归832项825过7可选跳过，runs/hitab-protected-freeze-full-tests-20261201.log。

本地runs/hitab-protected-study-ready-20261201：476源码/502payload；protocol187b6dff376899c8f55096cf4d42a179ae1565ff73f126f1a256b72c1c0172ba，zip92ec1c97e3d16e5bdb947809a20aa9b58d82c63d605f6e70278f01810f933841；launcher0611f1291a1d4d10cfb33521fe7c436cb81617478348fd85734117810bb8bf57；server preflight脚本a442353b4985fc815f91b52f526b57c3769b0b194f8294f32da6eab69ebb548d。绑定CPU-v2新100train/91表和samples d2fc50f05d30c79cd58c389c17ba12088a69c7c3218996eaa403314fb655407f，先身份固定后预算，仍selected/cat/nodes各400总1200尝试、一次共享修复、原32B+原Hi512 cp64 3B，无训练/扩采/dev确认test/默认切换。

部署前实际检查新路径不存在、旧v2成功/GPU空闲。服务器实际通过502SHA、5208隔离注册记录官方身份/原fp/canonicalfp、完整官方train/dev排查与固定哈希重算、100官方样本重建、两模型全部文件与原适配器、三组300整表+100节点前缀记录对真实消息/input_ids一致、请求/实际元数据编译与QA重放一致。fixture超限保留，预检0真实生成，不把此当准确率或未来无超限保证。本地502payload/zip和CPU运行入口再次SHA保持。

execution目录runs/hitab-protected-study-execution-20261201保存frozen-package、authorization、local-frozen-recheck、server-deployment-verification、server-preflight、launch-observation原始凭证。archive-hitab-protected-20261201.py和verify-hitab-protected-local-20261201.py仅准备/语法检查，executed=false；新终态后需真实归档SHA、本地300P+300QA实际token/解码/消息/请求与执行/官方配对统计。报告从归档冻结source载入，不用后续工作区覆盖，未知成本null/失败全分母/0自动训练批准。

候选对selected包含目录/schema/契约组合效应，不可全归因于保护元数据；nodes对catalog进一步分析节点。详docs/hitab-protected-study-execution-20261201.md。新分数尚无、四集历史独立45/66/BLEU26.7498/Hi49保持、整体目标未达。源码文档未再次推GitHub。


## 2026-12-01 元数据保护真实prepare/QA与新train100 CPU闭环已完成（最新，无新GPU）

新增tableqa/hitab_protected_pipeline.py独立方法hitab-protected-first-projection-two-stage-v1：模型首轮请求原表列，程序依事先声明的新契约仅保留两派生元数据列。requested_operation_chain与实际operation_chain/operations分开，projection_binding保存请求/实际/来源表hash；不补原表左轴/度量列，不复活删行，首次投影后恢复原严格操作语义。正常两规划+原QA，一次全题共享修复、最多4次调用，四类公开操作/无模型摘要/默认及第四章不变。

QA用记录响应逐条重建真实消息、执行失败重试及两轮事务，比较请求/实际链、审计、状态、trace、evidence及非时间账本，拒绝跨题/方法/变体、篡改、修复重置。按真实阶段边界重放，合法第二阶段首步反馈不被误判为全链中间反馈。相同证据QA逐字相同，原参考/私有标注不入消息。新collector_method=hitab-protected-projection-train-study-v1已在run_r2_training_pilot显式分派/inputs/verify登记，仅Hi train100，各4次上限；selected仍旧schema-first。helper不再只是无模型CPU函数，但尚无本候选真实生成或训练。

11新增闭环测试；全回归829项822过7可选跳过，runs/hitab-protected-reply-schema-full-tests-20261201.log。旧方法source预算保持，复制旧v2预检后实际跑300整表+100节点前缀，消息和实际token IDs与旧CPU证据逐字一致；旧v1/v2归档819/825payload全部SHA再次保持，旧node/schema-first模块及retained默认配置与冻结v2副本相同。old-method-preservation.json记录实核。

scripts/prepare_hitab_protected_study.py及verify_hitab_protected_preflight.py复用显式protected_metadata分支。先排除全部official dev/既有开发确认、原512/4096训练研究、两批schema研究及已完成node v1/v2同批研究表；5208条隔离注册记录（非去重训练数量），剩825；seed hitab-protected-projection-fresh-train-20261201按身份哈希固定新100题/91表ID/91结构，samples d2fc50f05d30c79cd58c389c17ba12088a69c7c3218996eaa403314fb655407f。ID/表ID/结构/cell-bag重叠0，先选题后测预算，不按题面/参考/长度/分数选题。

初版runs/hitab-protected-study-cpu-20261201完成CPU后发现只描述单个投影schema、完整operations数组说明不够明确；没有GPU，原目录保留。现用完整回复JSON schema，外层仅operations数组、首步投影、nodes才可选第2步；仅为提示说明，不是约束解码器。新CPU-v2目录runs/hitab-protected-study-cpu-v2-20261201同100来源/固定路径逐字保持，300首轮消息改变、900其他阶段保持；schema-correction证明和当前400对真实批量入口/input_ids核验均实际完成，不复用初版证明。

当前v2实际token：selected首轮3072/0超、数据8268/72超；catalog4121/2超、数据8403/73超；nodes4287/2超、数据8529/75超；相同整表QA7699/63超。研究者最长路径fixture数据4346/2超、QA3233/0超，不是模型路径/充分证据/救回题数。全保留超限，未来模型选择/修复/QA未知。候选fixture实际只请求原表列，真实编译附加元数据；300整表记录对+100节点前缀记录对均消息hash与两真实tokenizer ID逐字一致，官方来源/禁用来源身份已复核，0真实生成/训练。

下一步为本候选新增独立freeze/服务器preflight/统计归档入口，绑定CPU-v2而非初版；旧freeze_hitab_node_study及report_hitab_nodes仍只认旧节点study身份，不能直接套用或手改JSON。新来源未来三组各400总1200尝试，同原模型/适配器/解码/预算，不训练/扩采/dev确认test/默认切换。当前尚无新冻结/部署/服务器预检/GPU队列，旧3330250/3217468均成功终止勿重启。候选对selected差异包含目录/schema/首轮契约，不可全部归因于元数据保护；节点对catalog的同源差值才进一步分析节点作用。详docs/hitab-protected-pipeline-cpu-20261201.md。四集历史独立成绩不变、整体目标未达。代码文档未推GitHub。


## 2026-12-01 VPN恢复，节点v2完整失败验收；首次投影元数据保护CPU原型完成（最新）

用户恢复目标后已实核aTrust Up与SSH成功，连接阻塞解除；不再使用旧blocked计数。computer-use技能检查发现已有aTrust安装、未返回可操作窗口，尝试打开过程工具状态丢失，未操作登录/凭据/配置；随后实测网络已恢复，不能断言由该尝试引起。原3330250/start1180351523已退出，terminal hitab_left_node_three_replayed/exit0，unix1796061909.7493944；三组各100真实重放。不要重启v1或v2，当前无新GPU队列，旧各观察句柄均失效/结束。

同100train/92表 v2 selected31%、catalog_only1%、nodes4%，准备58/6/10；尝试277/213/218=708≤1200，响应240/210/215，修复21/99/97，输入超限37/3/3。目录减基线-30pp CI[-39.39,-20.83]；节点减基线-27pp CI[-37.25,-16.67]；节点减目录+3pp CI[-1.02,7.48]（名义未校正），不采用/扩采/训练/默认切换。selected与v1的100对消息/实际输出IDs/答案和状态完全相同，重复调用不是缓存；不是新独立泛化，也不与旧独立Hi49比较。节点11条提交筛选、10完整准备/4弱命中，0语义批准。基线1空证据命中仍待核实，未知token保持null。

825payload归档SHA0fa2e3bf881962f593de99487ce0aaf51f80d8a029df4e7a47c27ce22f8387b6，本地300P+300QA实际token/解码/消息/执行/官方计数全复现，原件SHA保持，未本地加载远程权重/新生成。runs/hitab-node-study-v2-execution-20261201的local-independent-replay、paired-report、node-interface-diagnostic、projection-requirements-audit和selected-control-reproduction已实际完成。报告SHAd08a54f2680ea31287c497ee89339e4cc0af1e82b8efe80c24af6916ecd26101。归档/本地验收entry-ready现在executed=true，不再沿用尚未执行描述。

v2真实字段错误消失，但目录189/节点183次必留列失败。独立原结构重算并用真实parse逐条确认372次均真缺列，无错误拦截。目录174/节点169次只漏派生结构元数据，共343；另15/14共29次同时漏原表左轴。两组113/76次有效解析输出恰为示例c0,c1，可能示例锚定/长目录注意力不足，未证明因果。旧契约要求显式保留全部列，旧拒绝正确，不能放宽旧分数挽回。

新增tableqa/hitab_projection.py独立CPU契约hitab-protected-metadata-projection-cpu-v1：首次投影仅自动保留c{raw_width}/c{raw_width+1}两列派生路径/行类型，模型仍显式选原表列；未知字段/列、非投影、遗漏原表左轴继续拒绝，不补度量列/原始左轴、不复活删行。记录requested/effective/源表hash/新版本；旧core默认和v2提示/结果完全不改。只对完整原表的首次投影生效，后续语义未改，当前未接任何模型/协议/prepare/QA。

runs/hitab-protected-projection-cpu-20261201对既有训练侧372失败尝试仅做首轮CPU能力见证：343元数据遗漏投影执行保真、29原表左轴遗漏仍拒绝，0剩余链/QA/新模型调用，不是恢复343题或新准确率/链批准。6新增测试，全回归818项811过7可选跳过，runs/hitab-protected-projection-full-tests-20261201.log。详docs/hitab-node-v2-results-20261201.md。

下一步先完成新契约真实prepare/QA/整体重放与requested/effective审计，再做新来源固定哈希CPU/token预检；不得把CPUhelper当模型已可用，不在这同100研究题继续GPU叠提示，不运行旧已消费dev/确认/test。后续GPU须新独立目录/来源/模型/预算冻结与服务器CPU验收；当前没有新冻结/启动，四集历史独立45/66/BLEU26.7498/Hi49不变，目标未达。源码文档未再次推GitHub。


## 2026-12-01 VPN断开，v2远端当前状态未知；已请求重连（最新）

本轮原观察从selected64推进至75/100，最后实际unix1796057993.6029449 PID3330250/start1180351523存活、selected/run、无terminal，catalog_only/nodes均0。随后工具超时/exec运行环境重建，旧观察句柄82782已不可依赖，不再write_stdin。恢复后两次单次SSH均连接超时；本机只读实际确认aTrustVNIC Disconnected，内网10.*路由无条目。不能将旧75当当前进度，也不能宣称原实验已停止/成功；当前远端进程状态未知。

已向用户请求重新连接校园VPN/aTrust，等待「已连接」。只恢复检查原PID3330250/start1180351523及同一目录queue/terminal，不重启、不重复提交。当前已在连续第3个目标轮实核同一联网阻塞（aTrust仍Disconnected、内网路由仍无、SSH再次超时），已满足三轮blocked审计；需要用户恢复VPN这个外部状态，接下来请求目标工具标记blocked，未完成目标。此前其他历史VPN故障不计入本次连续三轮。

本地493冻结payload与部署zip1045ae0b1b84322166379664ea9dd6536d9c35cb4947e4c14d84d5d39aff45b7再次实核保持。observer-20261201-2.jsonl保存原始快照，latest-observation为最近真实旧观察；connectivity-status-20261201.json另记当前连接故障/远端未知，不篡改旧alive值冒充当前。0新模型调用/训练/重启；四集独立成绩和默认不变，目标未达。


## 2026-12-01 节点接口v2完成服务器预检并启动同批复测（最新实际状态）

原v1已完整结束/跨机验收不采用，禁止重启3217468。新目录/memory/tableqa/runs/hitab-node-study-v2-20261201，唯一新队列PID3330250/start1180351523，启动unix1796056950.0847135，实际/proc存活且selected/run；最新unix1796057792.8741796 selected58/100、其余0，原PID/start持续实际存活，无terminal；较早已确认子进程3330254占双A40并真实生成，尚无新分数。观察session13609及1617均已按有界上限正常结束，勿再write_stdin；下一步直接查同原PID/start，不重启。后续先查这一个原PID/start/queue/terminal，不重复启动，不修改冻结源码。

v2结果前已补可执行首轮keep_columns示例；此次依据v1目录61/节点98来源真实投影字段错误开展接口修正复测。同100train/92表，samples d4729cf8710987a3eebdc13276c004e7339d6ca4e491aa3bb4d9a3d4f01096ea，三组重新生成，各400总1200尝试，一次共享修复，原32B+原Hi512 cp64适配3B。selected方法/全部来源/模型/预算相同；不声称重复基线零成本或新独立泛化，不训练/扩采/dev确认test/默认切换，v1所有不利结果保留。

ready-v2为runs/hitab-node-study-v2-ready-20261201，467源码/493payload。protocol23a39752fd24ee8ff7874212e7d36b22e64c10ee4bb0b6e2650fc18f043d0ca9；zip1045ae0b1b84322166379664ea9dd6536d9c35cb4947e4c14d84d5d39aff45b7；launchera4e82f2aa263c28950b47813f604c35538cea0bbd7d3e003fbaa7fe1d08c79d3。本地AST证实推理模块仅METHOD/SCHEMA_COMMON不同，另冻结工具和测试有变，不能称整个source仅常量不同。493payload再次SHA保持。

服务器实际通过493 SHA、5108 blocked官方身份/原fp/canonicalfp、全部官方train/dev隔离和固定哈希取题重建、100样本、两模型全部文件与原适配器、三组300整表CPU记录对+100节点前缀记录对真实消息/input_ids逐字一致。fixture超限保留，预检0模型调用不等于未来无超限。部署前实际确认v1终止/GPU空闲/新目录不存在。execution-v2保存原始preflight/deployment/launch及授权，不修改旧v1凭证。

新归档archive-hitab-nodes-v2-20261201.py及本地verify-hitab-nodes-v2-local-20261201.py仅准备和语法验收，executed=false；绑定新目录/协议，不借用v1SHA。待真正三组各100重放和hitab_left_node_three_replayed/exit0后完整归档、本地300P+300QA实际token/解码/消息/执行/官方配对统计及接口诊断，不能仅据启动或准备率宣称提高。详docs/hitab-node-v2-retest-20261201.md。四集历史独立成绩不变、整体目标未达，源码文档未再次推GitHub。


## 2026-11-30 节点v1完整结束：基线31%、目录0%、节点2%，严重接口失败，不采用（最新终态）

原3217468/start1178129197已退出，terminal hitab_left_node_three_replayed/exit0，unix1796040906.0336316；三组各100真实重放。禁止重启旧队列。旧14742/6475/24930等观察均非模型句柄，不据其超时重启。latest-observation unix1796045278.4109936已确认原进程不存在。

固定train100/92表 selected31%、catalog_only0%、nodes2%；准备58/0/4，实际尝试277/199/209=685≤1200，输入超限37/2/4，修复21/99/99。目录减基线-31pp CI[-40.40,-21.78]，节点减基线-29pp CI[-38.30,-20.00]，节点减目录+2pp CI[0,5.10]，名义未校正。0采用/扩采/训练/默认更换，不能与旧独立Hi49比较。节点6条提交筛选、4完整准备/2弱命中，0语义批准；基线1空证据命中待核实。总token未知null，后端时间1271.84/1664.55/2909.34秒不含加载、非e2e。

完整819payload归档SHA0a70793faec50b1672f33ec7e6043346b2f2b1b0988b2385fc8e07e2b9b601c4，本地300P+300QA实际token/解码/消息/状态/官方计数一致，原件全部SHA保持；用冻结v1不是工作区v2，0新生成/本地远程权重加载。runs/hitab-node-study-execution-20261130的local-independent-replay.json、node-interface-diagnostic.json、local-replay-work/paired-report.json均已实际完成；报告SHA08d74cca41c91aec9c733b476316c283ae6b7ef7f64bc121fa8213cebc967294。

真实首轮响应审计：目录61来源、节点98来源投影字段错误，随后首轮接受0/6；其余还含非法封装/操作类型、JSON错误，不能只称字段不一致。目录80次None/None、24次非对象，节点94次column_ids缺keep_columns、30次columns_to_delete缺该字段，都是尝试不是独立题数。样例000节点修复首轮后仍因聚合缺输入列失败。v1提示缺实际keep_columns说明是严重已证缺陷，本次不支持评估节点算法有效性，也不能断言全部失败仅由此造成。

结果统计前已准备的v2首轮可执行示例/400对CPU复核仍无新GPU/部署。实际失败支持下一次新目录修正版可行性复测：同批100train三组最多1200尝试，一次共享修复，不训练/扩采/dev确认test/默认切换；需新源码/模型/来源/token冻结与服务器验收。标为接口修正复测，不是新独立成绩；保留v1不利结果，不据旧dev调参。详docs/hitab-node-study-results-20261130.md。四集历史独立分数不变，目标未达。


## 2026-11-30 原节点v1两组已真实重放，接续精确节点组；本地v2仍未部署（最新）

原3217468/start1178129197持续实际存活，最新unix1796038056.4322634 selected100与catalog_only100均已records_replayed100；原队列于1796037885.3115346自动进入nodes/run，nodes3/100，无terminal；子进程3234544实际占两A40约35000/36734MiB，已开始真实生成。0新分数，不根据前两组中途成绩改提示或配置。不重启、不改原冻结v1源码或数据。只读观察session6475已按有界上限正常结束，勿再write_stdin；随后单次SSH确认原PID/start及节点子进程真实存活。下一步直接查原PID/start/queue/terminal，不重启。session24930/28893及其他旧观察已正常到期，勿再write_stdin。

静态复核发现冻结v1的SCHEMA_COMMON没有给出投影keep_columns字段，catalog_only/nodes首轮系统均未定义该键，而实际解析器要求它；execution/schema-doc-audit.json保存源SHA/真实columns误用拒绝反例。仅提示接口说明缺项，未检查中途准确率，也不能断言模型一定出错或该项造成低分。

本地hitab_node_pipeline修为方法hitab-column-left-node-two-stage-v2：补可执行JSON投影示例和keep_columns/mandatory要求；AST对比证明只改METHOD与SCHEMA_COMMON常量，执行/目录/数据/QA逻辑不变。新增实际首轮示例过真解析器检查，810回归803过7可选跳过，runs/hitab-node-schema-doc-v2-full-tests-20261130.log。

runs/hitab-node-study-cpu-v2-20261130重新CPU验证同100/92表、同样本hashd4729cf...、同固定路径；200条catalog_only/nodes首轮消息各+48token，selected全阶段和其他数据/QA消息逐字不变，AST/逐题核对在schema-doc-correction-verification.json。首轮catalog4378/1超，nodes4569/1超，其他长度同原；0真实v2生成，没有v2 freeze/服务器预检/队列。新增scripts/verify_hitab_node_preflight.py实际复核v2批量300整表记录对及100节点前缀记录对：官方100来源重建、全部消息hash及两实际tokenizer的input_ids逐字相同，runtime-entry-verification.json为本次真实凭证，0新模型生成。未复用v1凭证。scripts/freeze_hitab_node_study.py现在先比对全部方法版本再创建目录；旧v1预检配工作区v2实际被拒绝，未创建部分冻结目录，old-version-freeze-guard.json保存反例。

原ready-20261130的462源码/488payload逐SHA仍原样，服务器仍v1；不要把工作区v2当作运行版本，不修改原proposal/strategy_spec。原v1终态后必须由verify-hitab-nodes-local脚本先加载归档source再重放，不能直接用工作区v2 inputs验旧v1。v1全结果保留，之后审计真实API参数错误/修复比重再决定是否需要新修正版验证，不自动重跑或宣称文档修复提分。docs/hitab-node-schema-doc-fix-20261130.md。

新增scripts/audit_hitab_node_attempts.py仅在原件SHA、真实三组终态和本地300P/300QA完整独立重放之后统计真实投影字段/错误/后续修复；不读参考、不自动重跑。2新增反例测试及原2统计测试通过；全回归812项805过7可选跳过，runs/hitab-node-attempt-audit-full-tests-20261130.log。尚未对当前v1真实结果执行。原进程观察以本节首段为准，观察器到期不代表模型队列终态。

额外100固定官方参考的可评分/自匹配检查全过，execution/reference-integrity.json；只是参考数据合法性，不是模型100%准确率，0额外模型生成。新dev已消费不可调参/训练/再次确认。当前四集历史独立/默认不变，无新模型分数、整体目标未达。源码文档未推GitHub。


## 2026-11-30 精确节点新train100三组已启动（最新实际观察）

GPU14唯一新目录/memory/tableqa/runs/hitab-node-study-20261130，原PID3217468/start1178129197实际存活；最新只读观察unix1796035411.203141 selected46/100、catalog_only0、nodes0，仍selected/run，无terminal。启动unix1796034726.8548462。恢复先查原PID/start/queue/terminal，禁止重启或更改冻结源码。旧3189819独立验证已完整结束并验收，不再轮询/重启。当前无新分数、目标未达。有界只读观察session74272已按5分钟上限正常结束，不能再write_stdin74272；其到期不是原模型终态。后续直接核查原PID/start/queue/terminal，勿因观察到期重启。session56430/89727及其他旧句柄已结束勿重试。

冻结ready：runs/hitab-node-study-ready-20261130，462源码/488payload；protocol d636d3c6868fba3e6d7760a42d1acda147b884008e622b76ce213d03d948812c，zip e445c11eab21f444d8aaf88abe46d4d4d026d7b116dc2b45a77a8ec8aea3f41c，launcher a4e82f2aa263c28950b47813f604c35538cea0bbd7d3e003fbaa7fe1d08c79d3。同新100train/92表，selected/目录控制catalog_only/精确nodes各400上限，总1200，共享一次修复、原32B+原Hi512 checkpoint64 3B，无warmup/训练/扩采/dev确认test/默认切换。

实际服务器CPU通过488 SHA、5108 blocked官方身份/原fp/canonicalfp、完整官方train/dev隔离与固定哈希取题重算、100原样本重建、两模型全部文件和Hi适配器SHA、三组各100整表入口与100节点前缀真实消息/input_ids逐字核验。fixture超限不换题，不称模型正确率。execution/launch-observation.json及latest-observation.json含真实验收/活进程观察。源码未改变，807项主回归是冻结前CPU时点（800过7跳过），不是新GPU分数。 本轮额外实际重核本地462冻结源码和488payload全部SHA保持，execution/frozen-local-recheck.json；未读取中途准确率、未修改规则或另开GPU。

launcher顺序selected run/verify→catalog_only run/verify→nodes run/verify；应等真实terminal hitab_left_node_three_replayed/exit0后再配对统计/完整下载SHA/本地300计划+300QA独立重放。scripts/report_hitab_nodes.py在冻结推理库之外准备，2统计反例测试已过，未实际运行；同源模型/失败100分母/400上限/真实重放计数/官方判分/节点实际执行与不重叠成本均显式检查，未知token保持null、名义多重比较CI不自动采用/训练。

runs/archive-hitab-nodes-20261130.py和verify-hitab-nodes-local-20261130.py已语法检查，执行凭证execution/*entry-ready.json均executed=false，未把准备当完成。归档要求指定原协议、真三组终态和原PID退出、每组100重放、0自动训练/语义批准，禁止覆盖；本地验收需实际归档SHA。session56430/89727已结束，不再write_stdin。docs/hitab-node-pipeline-cpu-20261130.md追加完整冻结/服务器/启动记录。源码文档未再次推GitHub，四集历史独立与默认保持。


## 2026-11-30 精确节点两阶段prepare/QA及新train100真实入口CPU预检完成（最新，无新GPU）

新增tableqa/hitab_node_pipeline.py显式两阶段prepare/answer：catalog_only/nodes共用问题+列/左轴目录，节点按出现保存[cell,value,parent_index]而非按cell合并父边；首轮先投影、nodes可额外一个精确左路径，数据轮显示已提交当前原行/真实新协议历史。总8步、全题共享一次修复，2正常规划+QA、含修复至多4调用；不猜未见数值，不复活删行，无摘要/第五公开类型，不接默认或第四章。

新QA完整重放新链并比对原子/公开链、trace、state_signature、evidence及调用/修复账本再构造原HiTab QA。相同证据QA逐字一致，引用缓存行/篡改预算不得绕过。来源/方法/协议绑定、参考私有标注隔离、失败保留。原始select_left_nodes/独立协议仍不注册默认core，但新的显式prepare现在能处理新参数，不能沿用旧“没有任何模型入口”说法；尚未真实加载模型运行。

run_r2_training_pilot新增hitab-left-node-train-study-v1，仅Hi train100，selected复用原schema-first、catalog_only/nodes走新方法，各4次上限；source spec/protocol/state签名/实际消息和重放显式检查，旧模式预算不放宽。9新增接口测试，全回归807项800过7可选跳过，runs/hitab-node-runtime-full-tests-20261130.log。

scripts/prepare_hitab_node_study.py认证官方raw和两实际tokenizer，整表排除all official dev（含已消费新dev100）、旧Hi512/4096训练研究、上轮两份CPU研究train100。5108 blocked记录，剩1149，按seed hitab-left-nodes-new-train-study-20261130身份hash固定新100/92表，不按题/参考/长度选择；samples d4729cf8710987a3eebdc13276c004e7339d6ca4e491aa3bb4d9a3d4f01096ea。

runs/hitab-node-study-cpu-20261130实际预检：全列全行fixture selected首轮1516/0超、数据9306/66超；catalog_only首轮4330/1超、数据9267/66超；nodes首轮4521/1超、数据9399/68超；三组QA8779/63超且逐字相同。研究者按坐标选最长路径的nodes fixture数据3740/1超、QA1556/0超，100来源均执行，但不是模型选择/充分证据/准确率或救回题数。未来修复/真实QA预算未知，全部超限保留不换题。

runtime-entry-verification.json实际认证100官方重建、512/4096来源及旧研究/消费dev哈希，实际批量pipeline再执行300整表计划/QA记录对+100节点前缀计划/QA记录对，所有消息hash逐字等于真实token预检；全是CPU替身，0新模型生成/训练/链批准。完整docs/hitab-node-pipeline-cpu-20261130.md。源码/文档未再次推GitHub。

下一步准备三组同新train100的冻结/服务器CPU预检：selected、catalog_only、nodes，每臂最多400、总1200尝试，同原32B+原Hi512 checkpoint64 3B、一次共享修复，无warmup/训练/扩采/dev确认test或默认更换。尚无本候选freeze部署包/服务器预检/新GPU队列。旧3189819独立验证已结束勿重启，新dev100已消费不可再调参/训练/确认。四集历史独立与默认保持、整体目标未达。不要把旧806回归或CPU“3740/1超”当模型分数或无超限保证。


## 2026-11-30 精确左轴训练表覆盖和独立CPU参数协议完成（最新，无新GPU）

上一轮独立验证3189819已完整结束/跨机验收，33→38%、CI[-3,+13]仍初步，未切默认。当前无GPU队列，不重启任何旧队列。目标和四集历史独立成绩不变。

scripts/audit_hitab_left_nodes.py认证官方2519 train表ID，按ID/原结构/非空cell-bag排除62 dev重叠，2457分母，2358结构/2357 cell-bag内容。画像只消费表级树/原格，不传题面/参考/模型输出。2122嵌套左轴、835同列祖先后代、1207不同父路径重复标签、1260至少两字符完整标签子串碰撞，均为结构覆盖不是错误/可改对题数。2122最深路径坐标CPU见证全部成功，原端点/状态保真；335非嵌套未演练嵌套路径。runs/hitab-left-node-train-audit-20261130保留全部cases/源SHA/指纹，0模型/QA/训练批准，不作为70%门槛。

新增tableqa/hitab_node_protocol.py独立four-types-hitab-left-nodes-v1 CPU解析/执行：原Select_key_rows内mode left_nodes+node_cells，其余仍原四类转换；1–8步、严格字段、全块回滚/真实错误位置、路径列静态依赖、trace+node audit、往返编码一致。未修改默认core/operation_language注册表、未接模型，不增第五公开类型，不恢复摘要。已知train三步研究者协议链重放得r18及0.787/0.825，runs/hitab-node-protocol-cpu-20261130/witness.json，不冒充模型纠错。

2画像+5协议新增测试；798全回归791过7可选跳过，runs/hitab-node-protocol-full-tests-20261130.log。docs/hitab-left-path-cpu-audit-20261130.md追加覆盖/限制/集成边界。代码文档未推GitHub。

下一步接真实两阶段prepare/answer与新train来源CPU/token预检，尚无模型提示/输入冻结/服务器预检/新GPU包。不能直接用旧HiTab.plan_messages回放新节点历史（它按旧协议解码），也不能用旧answer_arm默认restored_rows（它调用旧run_plan拒绝新原子）；必须新方法显式重放真实前缀/终态并裁剪public_structure，再构造原QA消息，绑定公开来源/方法/全题共享一次修复。模型可在第一阶段只依据问题+列/左轴节点目录选择原四类参数，不猜未见数值；新目录/新节点能力的影响需有明确对照，不把额外调用算同成本。未来训练来源排除全部official dev（含已消费新dev100）及已研究train/QA训练表，先按身份固定再查长度，不按答案/长度挑支持题，失败保留。不要在本次新dev100叠加精确节点提示。


## 2026-11-30 HiTab新dev独立验证完整结束：33→38%，区间跨0，保留初步候选（最新终态）

原3189819/start1177612300已退出，terminal hitab_schema_validation_replayed/exit0，unix1796032256.094629，两组各100服务器真实重放完成；不要重启。本地完整694payload逐SHA保存，zip dfe78be78ee72b0348fe701ea8e990dafbaa4af7d8c12ae8a8b871605b8a0f76；本地200计划+200QA实际token/解码/消息/执行及官方计数全部复现，0新生成，未本地加载远程权重。session86407/91054/82400/71414均已结束；其他旧观察也勿再轮询。

新dev100/100内容唯一表原33%、选列38%、+5pp，按原表配对95%CI[-3,+13]pp。点估计改善但区间跨0，只称初步改善，不称可靠提分。该来源不同于旧独立49%，不能写49→38、不能挑两套分数最大值拼成绩。四集历史独立Wiki45/Tab66/FeBLEU26.7498/Hi49保持，另列本次同源33/38；目标未达。

prepared/QA60→80；尝试167/298（合465≤700）、响应131/286（合417）、修复7/20、上下文溢出36→12。候选98首投影/88实际删列。准备+独占QA模型后端秒869.98→1613.48（约+85%，不含加载/非在线e2e），token异常未知仍null。预算内64题33→29命中，超预算36题0→9，12改对/7改错；描述分组不能事后拼预算路由成“已验证更高成绩”。两组0个empty_result命中，不等于非空链都正确。

execution/local-independent-replay、local-replay-work/paired-report及paired-cases、diagnostic-and-costs、budget-diagnostic-cases、decision均实际生成，原694归档不改，配对报告SHA e74681b653ca5b3dd0341fa2fb69399d1c6bc8a6760dea1c72e442b60e8b5414。docs/hitab-schema-validation-results-20261130.md完整记录。必要点估计条件满足，但先前train仅22%弱命中且0语义批准，不扩采/训练，也不自动切默认。当前无GPU队列；本轮新dev100已消费，今后必须整表/题ID/指纹排除，不用于训练、提示、权重选择或再次确认，不重跑旧确认/test。

等待期间新增独立CPU原型tableqa/hitab_left_nodes.py，只按同一原左轴路径的精确节点单元格坐标选当前域原行，保留值/类型/lineage/次序，拒绝篡改/聚合/已交接/删除路径列，合法不匹配为空；跨不同路径不拼接。父节点自己行可能保留，不自动删祖先/小计/空行。未接core/operation_language/任何模型入口，不增第五类型，不改contains。7新增测试全回归791项784过7可选跳过，runs/hitab-left-nodes-cpu-full-tests-20261130.log。已知train研究者三见证女父女叶r18、男父男叶r9、跨分支空集，源状态signature保持；runs/hitab-left-nodes-cpu-20261130，0模型调用/训练批准。新模块不在本轮451冻结文件，已实际核对451与工作区保持，未影响独立验证。详docs/hitab-left-path-cpu-audit-20261130.md。一次临时见证误用snapshot方法在创建产物前失败，改按真实view/signature重做，不是运行管线错误。

下一步只在训练侧检验精确节点的可推广覆盖和真实协议/入口，先CPU来源隔离/重放/提示预算，再据证据决定新的有界GPU；不把此CPU见证算提分，不在消费dev100叠提示。代码/文档尚未再次推GitHub。


## 2026-11-30 独立验证候选42/100；训练表层级筛选边界CPU复核（最新）

原3189819/start1177612300持续实际存活，最新unix1796031315.3285148，original100已真实重放100、selected42/100，仍selected/run，无terminal。只读观察session31397已按5分钟上限正常结束，不能再write_stdin31397；其到期不等于实验停止。下次直接核查原PID/start、queue、结果数和terminal，不重启，不改冻结方法/数据/预算。0额外GPU/训练，无新独立分数，四集独立与默认不变、目标未达。

等待期间仅CPU复核已用train题446a814fd4cb13a68ae1ed90e7508b25：官方原表重建及原归档SHA通过；原链c0先eq females再eq65to74成空集，但c1/c11两年份度量都已保留。研究者使用原四类操作在c15左路径contains females再c0 eq65to74，真实执行留下r18，值0.787/0.825；不需要第五类型即可表达此实例。男性交叉反例contains males同时匹配males与females，得到r9+r18，符合字符串定义但不等于精确节点匹配；已知canonical JSON字面边界模式可手工得r9，仅格式依赖见证，不称通用API或模型能力。

runs/hitab-left-path-capability-20261130/evidence.json保存三种CPU操作/trace/原细胞/源SHA，docs/hitab-left-path-cpu-audit-20261130.md解释限制。0真实生成/自动修复/链批准，非模型提分，不用该题作few-shot或训练，不混入正在运行的独立验证。后续若研究精确节点参数须独立协议/一般规则/新train来源，不修改通用contains，也不统一拦截合法空集。首个临时审计误用TableState.indices，在产物创建前失败；改按真实row_ids/rows重做，非执行器bug。


## 2026-11-30 独立验证基线已真实重放100并接续候选（最新实际观察）

原HiTab独立验证3189819/start1177612300持续实际存活，最新unix1796030607.9364002：original100/100且original/verification.records_replayed100，selected0，仍selected/run，无terminal。原launcher于1796030533.4930468自动接候选；此0为模型身份重核/加载期，不是失败。未看中途评分，不报告单臂分数，不修改方法/题目/预算或另开GPU。

有界只读观察session5527已按“接selected即退出”正常结束，不能再write_stdin5527；观察结束不代表模型终态。恢复直接核查原PID/start、queue、selected结果数和terminal，严禁重启。session3376及其他旧句柄也均已结束。

本轮额外完整复核本地冻结451源码文件及两臂proposal/source hash均保持，execution/frozen-local-recheck.json为实际证据。完整终态仍需原selected真实重放100、官方配对、归档SHA、本地200计划+200QA独立重放及成本诊断；已准备的归档/分析入口未提前运行。当前四集独立与默认不变，目标未达。


## 2026-11-30 独立验证原队列继续；终态成本与归档工具已准备（最新观察）

原HiTab独立验证3189819/start1177612300实际持续存活，最新unix1796030220.9669654，original61/100、selected0，仍original/run、无terminal。有界只读观察session3376已按5分钟上限正常结束；观察器结束不是实验终态，不再write_stdin3376，后续直接核查原PID/start/queue/terminal。配置、源码、题目、预算不改，0额外GPU任务，无中途准确率或默认更换。

新增scripts/analyze_hitab_validation.py，只允许完整归档SHA与本地200计划+200QA真实重放通过后，输出不重叠准备+独占QA成本、既定3584阈值预算描述子组和空证据标记；不改评分/采用标准，不将空结果等同错误。替身烟测实际通过累计QA重复计数反例及未知token保持null，execution/cost-analysis-smoke.json；真实分析未运行，不能称新实验结果。

runs/archive-hitab-schema-validation-20261130.py已语法检查，未执行；只允许原登记协议、真实hitab_schema_validation_replayed/exit0、原PID消失、两组100重放且evaluation_only、无训练审核文件后归档，禁止覆盖已有产物。execution/archive-entry-ready.json记录SHA和未执行状态。原远程冻结451源码/471payload未改。当前四集独立分数仍Wiki45/Tab66/FeBLEU26.7498/Hi49、目标未达。下文较旧计数仅历史。


## 2026-11-30 HiTab新dev100一次独立验证已启动（最新实际观察）

唯一新GPU目录/memory/tableqa/runs/hitab-schema-validation-v2-20261130，原PID3189819/start1177612300实际存活，最近unix1796029702.815063实际original3/100、selected0，仍original/run、无terminal；原进程/启动ticks持续匹配。恢复先核查此原进程/启动ticks/queue/terminal，不重启。上轮train三组3164803已终态并本地独立重放完毕，不再轮询或重启。

本轮原方法/32B+原Hi512 checkpoint64适配器3B完全不变，只比较原方案与预选schema-selected，无全列第三候选；每题3/4调用上限、一次共享修复，合700，无warmup/训练/扩采/旧确认/test，不恢复摘要或第五动作。结果不用于继续调提示/选检查点。采用标准：独立主指标点估计提高且无确定性隔离/执行问题；区间跨0仅初步改善、下界>0才主张本次可靠收益。默认尚未变。

新scripts/prepare_hitab_schema_validation.py：逐SHA认证原官方train/dev/表包，排除全部官方train整表ID/原结构/非空cell-bag，以及已登记旧开发/确认四清单身份和整表内容。选择函数只接收id/table_id/指纹，先固定seed hitab-schema-independent-new-dev-20261130，dev1671中955可选，固定100题/100内容唯一表，再测长度，不按答案/长度挑题、不打开test。samples a9a2afb13f2bdf073b504de5e07c73b60e5f530c6d946170fee53db13ea30bc0。原规划max5800/36超3584，整表QA替身5341/18超；选列目录1435/0超，保留全列替身规划5858/37超、QA逐字相同，非真实效果。

run_r2_training_pilot新增显式独立validation方法，仅original/selected，旧训练方法仍只接train；评测不创建训练审核/扩采gate。新增2来源隔离反例和1实际分派测试；784回归777过7可选跳过，runs/hitab-schema-validation-full-tests-20261130.log。实际freeze.inputs两臂通过。首次准备用错已归档evaluation路径，在输出前失败，改为final-verified路径后完整重做，不换题/放宽隔离。

最终ready-v2冻结451源码/471payload，protocol e9857a1e4ee1442779f2d72f333bc4580e96d9dafa6709109cc398e6b75894c1；zip cc4f24c516b2a4182eff31ec253b80ea4478c0b9aef49f0e829370ec3735c212。v1仅本地，v2追加blocked-identities使服务器可完整重算排除与哈希取题，样本/方法/消息未变；不运行v1。服务器471SHA、官方100重建、完整train/旧eval隔离选择、全模型及适配器身份、两组100真实CPU入口消息/token逐字核验实际通过。

本地runs/hitab-schema-validation-execution-20261130/launch-observation.json含全部验收和实际活进程观察。launcher依次original run/verify→selected run/verify，终态应hitab_schema_validation_replayed/exit0，仍需官方配对统计、完整下载SHA和本地200计划+200QA独立重放。runs/verify-hitab-schema-validation-local-20261130.py已准备/语法检查，未执行，不把脚本存在当完成。docs/hitab-schema-independent-validation-20261130.md。目前无新独立分数，四集独立Wiki45/Tab66/FeBLEU26.7498/Hi49不变、整体目标未达，代码/文档未再次推GitHub。


## 2026-11-30 HiTab三组完成并跨机验收：长表训练侧15→22%，独立成绩未变（最新终态）

原3164803/start1177142157队列终态hitab_schema_three_replayed/exit0，unix1796028185.2715888，不重启；所有观察/重放session已结束。原完整表15%、全列控制12%、模型选列22%，新train100/81表全部在分母；按表配对选列对原+7pp/名义95%CI[1.90,12.90]，对全列+10pp/[3.92,16.83]，全列对原−3pp/[−6.86,0]。未多重校正、非新dev/独立成绩；研究排除长度筛选4096整表导致长表富集。默认及四集独立Wiki45/Tab66/FeBLEU26.7498/Hi49不变、目标未达。

三组prepared27/25/45、尝试129/276/271（合676≤1100）、响应58/212/224（合494）、原上下文失败71/64/47、修复2/60/31。选列95首投影、86实际删列；全列91首投影0删列。准备+独占QA模型后端秒419.98/1370.41/1211.50，不含加载/非在线e2e，token因异常未知null。弱匹配不是训练语义批准，0链批准、不训练/扩采。

8官方改对/1改错，7改对原超限；9条全做单root AI证据观察非人审/双审。特别446a814fd4cb13a68ae1ed90e7508b25连续同c0筛females和65to74成空集，QA猜2015碰巧匹配，不能批准；JoeWilson175人物/俱乐部总体仍待核实。唯一改错aircraft movements保留total54066却读international2217，是QA错读，不是删total。其余6个原超限改对的相关指标值/比较行在真实QA证据中。不能统一拦空集或按这9题叠提示，也不篡改官方评分。

801payload下载逐SHA保持，zip f5cb511deb7493c769bee215040d48cf1aa188ee953b1b571c12a5057e6b6b49；execution/local-independent-replay实际300计划+300QA token/解码/消息/状态/官方计数完全复现，不本地加载远程权重。paired-report在local-replay-work旁路生成，原归档不改。新增scripts/report_hitab_schema.py及2反例测试，781回归774过7可选跳过，runs/hitab-schema-report-full-tests-20261130.log。docs/hitab-schema-study-results-20261130.md保存结论/成本/语义限制。源码/文档未再次推GitHub。

下一步保持方法不变，准备未使用官方dev100的原方案vs选列一次独立验证，严格整表ID/原结构/内容指纹隔离训练与已研究/旧开发确认；不重跑旧确认或test、不按长度/答案换题，先冻结与CPU服务器验收。当前下一轮来源/包尚未准备，0新GPU队列，不把此训练侧+7当独立提分。下文运行中记录均历史。


## 2026-11-30 HiTab新训练来源三组验证已启动（最新实际观察）

GPU14独立目录/memory/tableqa/runs/hitab-schema-study-20261130，原队列PID3164803/start1177142157实际存活；最近original51/100、all_columns0、selected0，仍original/run，无terminal。恢复先核查原进程/启动ticks/queue/terminal，不重复启动或改冻结源码。原Tab五组3097735已完整结束勿重启。当前只有进度，没有新准确率。

新增schema-first全列控制与三组批量run/verify显式入口。原组调用上限3/题，两阶段全列控制和模型选列各4/题，均共享一次修复、总1100；真实选列仍原四类操作，投影占8步中的1步，无摘要/第五动作/训练/默认变更。原32B+原Hi512 checkpoint64。779项回归772通过7可选跳过，runs/hitab-schema-study-final-tests-20261130.log。

scripts/prepare_hitab_schema_study.py逐SHA认证官方train/dev/表包，排除原512/4096研究整表、已登记开发确认及全部官方dev整表的原结构/非空cell-bag指纹。固定hash新train100/81表，samples 29fcb60e404e7f2dba24cee5749c0da67aebfc8c0fcc4e493f74042e21f68fe1；v2加强dev内容别名隔离，v1的100/82仅历史CPU未运行。不是长度挑题，旧20预览均由512整表排除；不读test。剔除历史长度筛选4096来源导致长表富集，不能当普通dev泛化成绩。

runs/hitab-schema-study-cpu-v2-20261130：原规划max7117/71超3584，原整表QA替身6597/67超；目录全列1775/0超、选列1753/0超；保留全列替身的数据规划7207/72超，QA与原逐字相同。只是CPU替身，真实模型可能删掉必要列，仍需正式生成和重放判定，不把目录短当准确率收益。

runs/hitab-schema-study-ready-20261130冻结447源码、470payload，protocol795c7b3d2ec71eb3243fd0f74c16bcc66fea68fa284b2ee775bdbbf42d260cc0，zip d69b938c908a0eba222da3c51ad198f01828d9d4fafcfe067597f8766a4d95d5。服务器470SHA、官方100重建、两模型全文件及Hi适配器、三组100实际CPU入口消息/token逐字核验通过。首次系统Python3.8不支持Path.is_relative_to，在创建目标前退出；改用项目既定venv成功，未覆盖旧目录/放宽路径校验。一次只读观察审批超时未执行，按允许重试后成功，不是网络/GPU故障。

本地execution/launch-observation.json保存实际部署/CPU预检/原进程/队列观察。launcher依次original run/verify→all_columns run/verify→selected run/verify，terminal hitab_schema_three_replayed仍需配对统计/完整下载SHA/本地独立重放，不等于已采用。四集独立Wiki45/Tab66/FeBLEU26.7498/Hi49不变，整体目标未达；本轮代码文档尚未推GitHub。docs/hitab-schema-first-cpu-20261130.md追加完整方案和边界。


## 2026-11-30 HiTab表头先行两阶段CPU原型完成，未运行真实模型（最新）

当前Tab五组已完整结束，不重启3097735。停止继续few-shot堆叠，转HiTab用户提出的先看表头方向。新增tableqa/hitab_schema_first.py独立入口：首轮只给问题/原列目录/轴标签/形状，不给数据行或标注；模型必须用一次Delete_unrelated_column选充分列，程序强制保留实际左轴列和两结构列，不固定top5/猜关键词。第二轮看所选列全部原行，生成剩余四类操作，再原HiTab QA。投影占8步中的1步，后续最多7；2次正常规划+QA及一次全题共享修复，总上限4。后续失败块回滚，已投影域不复活删除列；原合法合并锚点仍按Hi协议提供。无摘要/第五操作/训练批准/默认变更。

scripts/preflight_hitab_schema_first.py认证Hi512训练池，固定身份hash取20来源（均已被原QA训练，仅CPU接口/长度演练），真实保留32B tokenizer逐文件SHA检查。最终runs/hitab-schema-first-cpu-v3-20261130：原完整输入max4081/6超3584，目录首轮max1134/0超；保留全列数据轮max4115/6超，研究者固定“左轴/结构+首个可选列”数据轮max3902/1超。不是模型选列、不是可答性/准确率或恢复5题证据，不能保证任意表不过限；未知真实QA/修复预算保留。v2补token身份，v3补完整父方法身份绑定，sources/messages/token与v2逐字不变，旧产物保留。

6新增测试验证完整原行/来源/层级、必留列、共享名额、删列隔离、来源/标注隔离、上下文失败、8步总预算；全回归776项772通过4可选跳过（runs/hitab-schema-first-full-tests-20261130.log），父方法绑定增强后6相关测试再过。docs/hitab-schema-first-cpu-20261130.md。0真实生成/训练，尚无本候选GPU冻结/服务器预检/队列，四集独立和默认保持、整体目标未达。

接下来在未用于当前研究的新train来源固定对照：原完整表/两阶段保留全列控制/两阶段模型选列，同原模型/Hi适配器，额外调用不能当同成本，先完成来源/消息/模型/预算冻结与服务器CPU核验，再真实采集和跨机重放；不得再拿旧开发13题或20训练预览题叠提示。源码/文档尚未再次推GitHub。

## 2026-11-30 Few-shot阶段精确缓存诊断完成，完整阶段成绩仍未知（最新）

五组原队列已完成，不重启。为区分规划/QA示例同时改变的混杂，本轮仅用已跨机验收缓存作离线反事实，0模型生成/训练。新tableqa/exact_message_cache.py按公开来源hash、QA模型/权重/适配器/解码身份、完整messages及实际input_ids匹配；冲突答案标未知，不按gold择缓存，不复用不同修复反馈后的回答。

scripts/diagnose_fewshot_stage_cache.py先验500计划500QA凭证及原996payload SHA，再以原冻结源码重放计划重建QA消息、核验原3B tokenizer。最终runs/fewshot-stage-cache-v2-20261130：仅规划示例63命中/29缺失/8上游失败，已知正确52，完整100最坏/最好界限[52%,81%]；仅QA示例63命中/30缺失/7失败，已知正确51，界限[51%,81%]。不是准确率或CI，不把缺失填0，不把其他路径救回失败。两行匹配子集不保证相同，不直接相减。第一行子集原baseline/fewshot各51正确，新缓存52；第二行子集原52/50，新51；有选择子集不外推总体。冲突0，不证明仅规划示例有可靠增益。

4新增严格缓存测试，全回归770项766通过4可选跳过，runs/fewshot-stage-cache-full-tests-20261130.log。docs/fewshot-stage-cache-20261130.md及cases/report/code-evidence齐全；v1保留。默认/四集独立成绩不变、整体目标未达，当前无GPU队列。不能用宽界限作采用理由或在同百题继续提示堆叠；后续阶段验证需另行固定来源和真实生成，不能把缓存当新模型效果。源码/文档尚未再次推GitHub。

## 2026-11-30 TabFact五组全部结束并跨机验收，未获大幅提升（最新终态）

原3097735/start1175825811已退出，terminal tabfact_five_verified/exit0；五组各100服务器verify及本地500计划+500QA真实token/解码/消息/执行/配对统计全部一致，不重启。全部观察session28544/34102及此前观察器已结束，不再轮询。最后原队列实际终态unix1796021658.459633。

同train100/100表（全被QA4096见过）baseline75%、budget2 76%、fewshot72%、reflection77%、both73%。反思对同预算控制+1pp/按表95%CI[0,3]pp，非可靠改善；fewshot对baseline−3pp/[-9,3]、both对reflection−4pp/[-10,1]、both对baseline−2pp/[-8,4]。均名义区间，未多重校正。不采用fewshot/组合，不自动推广反思/扩采/训练，不在同百题继续叠提示；弱命中>=70不等于语义批准，gate仍awaiting_review，0链批准。四集独立Wiki45/Tab66/FeBLEU26.7498/Hi49及默认不变、目标未达。

实际1149尝试/1144响应，各组203/210/202/268/266，均保留100分母和各1上下文溢出，token总成本因异常未知为null。prepared/QA完成93/94/92/94/92。反思58次（40不变/13替换/5失败回滚），组合57次（39/14/4），不将替换当纠错。模型后端秒1494.2080/1591.2473/1460.0188/2398.8326/2397.1772；用prep+独占QA累加，不含加载非在线e2e。反思对同预算多58调用/约50.75%后端时间，仅多1弱命中。

execution/final-verified 996payload全SHA保持；zip SHA c6f0297c9052390381c9fda5cc90a7d3fc83c78e6b70b9f20399a9f2550c9299。local-independent-replay.json已实际通过，未本地加载远程权重。cost-and-failure-analysis、paired-answer-changes/diagnostic及semantic-observations均已实际生成，原报告不改。额外预算恢复2-12233235-1.html.csv:7不算反思独有；反思唯一改对1-2290097-4.html.csv:4从count国家行数改sum semifinalists，六国均3。fewshot4改对7改错，其中3题QA用户消息完全相同而仅系统示例不同，1改对2改错；单root AI观察，非人审/独立双审/链批准。

docs/tabfact-five-results-20261130.md保存完整结果。当前没有新GPU队列；下一步优先指标角色/条件总体/QA提示迁移的离线证据，不继续同批示例或预算堆叠，不把已见train成绩冒充泛化。本轮结果/代码尚未再次推GitHub。下文全部本轮运行快照已过时。

## 2026-11-30 最后组合组持续运行；成本统计独立脚本已验收（最新）

原3097735/start1175825811持续实际存活，最新观察unix1796020849.54791，both67/100、仍run，无terminal；前四组100实际verify均已完成。只读观察session66096（此前98109/64564）已按约5分钟上限正常结束，不能再write_stdin；其结束不代表GPU终态，已另行SSH确认原PID/start实际存活且both67。后续直接核查原PID/queue/terminal，禁止重启。当前没有五组最终差值或新独立分数。

新增本地runs/summarize-tabfact-five-costs-20261130.py，仅在原完整归档SHA及本地500计划+500QA独立重放通过后运行；prep.metrics加q.metrics.qa，避免父级重复累计，未知token保持null，单列plan/strategy_reflection/qa尝试与实际返回、反思决策和失败，时间明确不含加载/不是在线端到端。临时synthetic500记录烟测实际通过双计数反例与未知成本传播，证据execution/cost-analysis-smoke.json，0真实生成、不混入真实数据、未执行真实成本分析。另准备runs/diagnose-tabfact-five-pairs-20261130.py，仅在500计划及500QA独立重放后导出五项同题变化/改对改错/QA输入变化供审核，已语法检查但未实际运行。此脚本及上轮archive/verify均只为终态准备，远程冻结运行源码未改。

四集独立成绩、默认和总目标保持；继续同一原队列，完成后按预置归档/下载SHA/独立重放/统计流程验收，不能把已准备脚本当完成。原5组预算1800不变，无新增实验/训练。

## 2026-11-30 五组对照已进入最后组合组（最新实际观察）

原3097735/start1175825811实际持续存活，baseline/budget2/fewshot/reflection各100全部生成且服务器真实verify各records_replayed100，实际尝试203/210/202/268。队列已于unix1796019149.585979进入both/run；最新unix1796019427.6554244组合9/100，真实子进程3135006占双A40约38478/34142MiB，尚无终态。未据中间分数选候选或改变冻结参数。恢复先查原PID/start、queue、both结果数和terminal，不重启。观察session69033已按“切both即退出”条件正常完成，不再轮询。

本地runs/tabfact-five-execution-20261130/latest-observation.json保存实际凭证。已准备runs/archive-tabfact-five-20261130.py：必须原进程退出、原terminal tabfact_five_verified/exit0、五组verify100和原部署SHA保持才允许归档；尚未执行。runs/verify-tabfact-five-local-20261130.py已检查五组副本统计目录排除和语法，等待完整归档SHA，再实际重放500计划+500QA及配对统计；未运行、不冒充本地加载权重。

当前只做原队列等待和最终验收准备，无新模型实验/提示/训练。五组最终比较和独立重放未完成，四集独立成绩及默认不变、整体目标未达。下文组合未开始/基线0均为旧快照。

## 2026-11-30 TabFact五组训练侧真实队列已启动（最新，尚无分数）

GPU14独立目录/memory/tableqa/runs/tabfact-five-20261130，原PID3097735/start1175825811已真实写launch-observation；最近实际仍存活、baseline/run、结果0（权重身份检查/加载前期，尚无GPU占用，不冒称生成完成）。恢复先核查原PID/start、queue及terminal，不重复启动、不改冻结代码。旧标题及其他队列均已结束，不恢复旧任务。

本轮按用户反思/few-shot及继续任务授权，固定新Tab官方train100/100表，排除原开发/旧试采/CPU20预览来源整表指纹，220身份参与隔离、3938可选，以seed tabfact-five-strategy-train-20261130身份hash取题，不按题型/答案/分数/长度。所有100来源仍已被QA4096训练，只作训练侧策略筛选，不称泛化。五配置baseline/budget2/fewshot/reflection/both同来源/原32B+原Tab3B/checkpoint256；上限300/400/300/400/400，共1800尝试，额外预算不称成本相同。无warmup/权重训练/扩采/dev确认test/默认切换。五组首轮各1题超3584，原max3594/fewshot3820，保留超限失败，不截断换题。

冻结runs/tabfact-five-ready-20261130，protocol acee0195f2037b92c84906095c7896436b98ee01fadafd3ec38a52ca2bb7a3d9；438源码配置、463部署payload，zip SHA3fa3d2b5de0f1f29285d2bec3c2f684cccc6c1b3564e8eff60418b67c3d52751，launcher SHA365170c92e183b949940e3410ef4d2674f39c18f7e7b090b1df4dbc5a1bb8553。新freeze/report/preflight脚本已包括在冻结源码；766回归762通过4可选跳过，runs/tabfact-five-full-tests-20261130.log。独立统计contract烟测只在临时目录，未混入真实结果。

服务器CPU真实通过所有权重文件/原Tab适配器、此前认证官方4096 canonical池逐字SHA及100来源、五组500实际接口消息/tokenID逐字一致，预检0真实生成后才启动队列。预检PID3096157已成功退出，不重跑。runs/tabfact-five-execution-20261130保存授权/协议/启动/服务器部署与预检凭证。顺序每组run→真实verify，再report_tabfact_reflexion；预期terminal tabfact_five_verified/exit0，遇错停留现场不自动续跑。

runs/verify-tabfact-five-local-20261130.py已准备/语法检查但未执行，等待最终完整归档SHA后副本重放500计划+500QA及配对统计；不得把准备当已通过或冒充本地权重加载。四集独立Wiki45/Tab66/FeBLEU26.7498/Hi49不变，目标仍未达。本轮代码/文档尚未再次推GitHub。

## 2026-11-29 TabFact18漏判已逐题复核；独立反思/few-shot候选CPU闭环完成（最新）

用户新要求马上加反馈重试/few-shot并检查18漏判。本轮完成所有18来源公开原表/原计划/QA逐题root单AI复核，非人审/独立双审/盲审；10计划或证据范围、3明确QA读出、5术语/标签待核实，只有5题显式逻辑词（only4/no1），并非全是not/except。runs/tabfact-false-negative-review-20261129的cases/reviews/summary完整、每条来源hash绑定；歧义保持原标签/评分，0开发题进入训练或示例。明确计划问题包括双主体/年份连续eq清空、先筛主体再求全域极值、丢比较总体、国家种类数误当最大组行数；QA清楚错读pick6=wr、April8全域最大、injured0。详docs/tabfact-reflexion-fewshot-20261129.md。

新增tableqa/tabfact_reflexion.py为TabFact独立原four-types-v2/R2方法：原32B规划+原3BQA，无模型摘要、第五assert或DPO/S1S2批准。两条合成Gold示例（多年份in/全域极值）实际执行和独立原表标签计算，QA平衡1/0；真实题/参考不进入消息。baseline/budget2/fewshot/reflection/both五配置分别比较，名额1/2，最多全管线3/4调用；额外预算不伪装同成本。已有一次修复是基线，新增最多两次全题共享。现有warning或空执行结果至多触发一次复核，提供完整原表/原计划/机械风险，允许合法空集不变；非法替换回滚原有效链，仍扣共享名额；QA不重置预算。新pipeline和verify显式分派、来源/方法绑定/决策重放，旧方法上限不变。

scripts/preflight_tabfact_reflexion.py从认证Tab4096池排除原dev/旧试采，seed tabfact-strategy-token-preview-20261129按身份hash取20题/20表；20均已被原QA4096训练，只作CPU接口/预算预览，不称泛化。五配置100题配置组合全部CPU替身，研究者手写合法空集演练；不是模型生成链/准确率。原/示例首轮实际tokenmax2515/2741、模拟复核2217、空证据QA206/365，均0超3584；不保证未来真实计划/QA/反馈都不过限。runs/tabfact-reflexion-preflight-20261129保存来源/消息与IDhash/方法/代码身份。尚无本候选GPU冻结/服务器预检/队列，0真实生成或训练，默认/四集独立成绩不变，目标未达。

8新增测试，全回归766项762通过4可选跳过，runs/tabfact-reflexion-full-tests-20261129.log。接下来可按用户本轮算法方向和总体授权准备有边界的新训练侧GPU对照，但先完成独立源码/模型/来源/预算冻结和服务器CPU验收，不反复请求相同许可，不用18开发错题作few-shot/训练/新评分选择，不重启旧队列。候选代码/本轮文档尚未再次推GitHub。

## 2026-11-29 用户指定先查格式/表头计数：400开发输出已离线重算，无提分（最新）

本轮遵从先不跑大模型：0新模型调用/训练/GPU。新增response_format.py显式bounded-json-envelope-v1，只剥完整围栏/单对象数组，按引号栈补唯一容器后缀；拒绝多候选/重复键/未闭字符串/非有限/额外叙述/已知token截断补全。保留raw SHA/动作，不改答案内容/任务类型；旧默认解析器和冻结方法不改。没有强转Fe列表或改变官方匹配。

scripts/audit_format_and_counts.py实际检查原开发四集400来源、349次QA（86/96/91/76），全部合法对象，无QA格式重试/清理动作，51原上游失败保留，0答案改变、0可仅靠清洗恢复的合法完整计划。tableqa/count_audit.py从各步实际输入域/by独立重算47个count（Wiki29/Tab17/Fe1/Hi0）全部一致；未发现表头计数bug，不改正确len(indices)或自动删“像表头”的数据行。原操作/状态完整重放、QA-prep hash绑定通过，312历史输入文件SHA保持。

runs/format-count-audit-v2-20261129为最终复算，report/cases/input-sha及每集预测齐全；v1保留为历史，v2多了已知截断保护和可复现统计。原开发Wiki57→57、Tab77→77、Hi47→47、FeBLEU26.4432239800→同值，ROUGE同值；真正调用官方Wiki/Hi判分和固定SacreBLEU2.4.3、rouge-score0.1.2，未运行新正式test/确认或调标签。Wiki官方实际已将100/100.0/100.00匹配，不能再改评分“捡分”。metrics依赖仅在runs/format-recompute-metrics-runtime隔离安装，不改全局Python。

Tab金标True51，成功预测True32/False64，4失败；TP31/TN46/FP1/FN18，失败金标各2，不支持“全猜True”前提。Fe成功91题预测/参考空白词中位数16/19，不能把低BLEU归咎废话多或直接强制Key:Value。下一步优先诊断Tab18漏判的条件/范围，已有一次反馈修复不再冒充新功能。32B规划+3BQA主线和四操作/无模型摘要不变，DPO/课程/新回退尚未启动。

本轮另核对原表对照的检查点混杂：Tab保留checkpoint256原表80%，文档86来自另一检查点；Wiki保留checkpoint32原表46%对链57%。不得把不同权重并作证据删除因果，也不按金标在线择路。详docs/format-count-audit-20261129.md。10新增测试，全回归758项754通过4可选跳过，runs/format-count-v2-full-tests-20261129.log。当前独立Wiki45/Tab66/FeBLEU26.7498/Hi49不变、目标未达；本轮新增源码/文档尚未再次推GitHub。下文旧执行状态均非当前队列。

## 2026-11-27 数值视图真实接口及新来源预检完成，不启动本候选GPU（最新）

新增独立four-types-numeric-view-v1及numeric_view_pipeline真实prepare/answer：模型选四类操作和格式参数，底层执行/回滚/完整重放保留numeric_view_audit与原单元格；一次共享修复不重置，来源hash只绑public题表/标题/任务，参考不入消息，跨题/方法拒绝。旧v2/row-id/relative仍拒绝新字段，原提示常量/默认和第四章不变。core只对显式numeric_view原子分派，run_plan保存审计，thesis条件提示按新协议显示。run_r2_training_pilot增加numeric-view-train-pilot-v1显式分派和新字段真实重放检查，尚无服务器冻结/预检/新GPU。

scripts/prepare_numeric_view_pair.py先排除原Wiki百题/当前QA512/relative100/title100/既有评测表身份及内容指纹，从1352可选train来源以seed numeric-view-new-train-pair-20261127固定100题/92表，不看题面/答案/格式/长度选题；blocked1112来源。runs/numeric-view-pair-cpu-20261127保留全部样本/cases/preflight。实际32B tokenizer首轮基线max3597/候选3961，两组均2超3584，失败候选保留不重选；200计划+200QA均CPU替身，真实生成0，源表/题目除协议标识外一致，whole-table fixture QA逐字相同，不代表后续真实计划QA等长。

只有2个来源表部分匹配格式、0来源含整列单格式覆盖；不能断言无可用子域，但支持面有限且增加提示长度。本轮不为该候选启动GPU、不换种子挑支持题、不在这100题叠改提示。保留为备用能力，接下来优先更广泛的计划语义/证据问题。7新增闭环测试及全回归748项741通过7可选跳过，runs/numeric-view-runtime-full-tests-20261127.log，详docs/numeric-views-cpu-20261127.md。四集独立分数和默认不变、整体目标未达，当前代码尚未再次推送GitHub。下段尚无模型协议的说法为历史时点。

## 2026-11-27 显式数值视图 CPU 候选完成，未接入模型（最新）

上轮标题配对已完整结束且不采用，不重启1747863。检查确认km2/#10拒绝符合原strict-number契约，不能把日期/比分/多单位任意抽首数放行。新增tableqa/numeric_views.py独立execute_numeric_view：原四类操作中的sortby/filter/extreme可声明numeric_view=unit_suffix+字面unit或hash_rank；不增加第五动作、不换算/猜单位。临时数值键只在本算子内部，返回原值/r/c/lineage，记录完整字符跨度；并列保留、非法值回滚，只有显式is_number逐条检测，默认协议仍拒绝新字段。旧number、提示、默认和第四章不变，尚无真实模型入口/冻结GPU包。

scripts/audit_numeric_views.py认证既有4096官方train池，只给profile传表；1126表ID按内容合并1125表，48表/54列存在匹配，20列被同一格式完整覆盖，491匹配单元格。runs/numeric-views-train-audit-20261127保留全部表cases/verification；不是可改对题数或语义合格率。两个已知train研究者手写CPU能力见证：LakeBafa数值极值、October7的#10保留，capability-witnesses.json；0模型生成，不能计为模型纠错/准确率。

7新增边界测试，全回归741项734通过7可选跳过，runs/numeric-views-full-tests-20261127.log。docs/numeric-views-cpu-20261127.md。空证据可能是合法空集/零计数/否定题，未统一硬拦截。后续若推进需独立协议/真实调用与重放/未用于当前研究的新来源对照，不能只挑支持题，不混标题/relative、不在旧百题叠提示。当前0新GPU/训练，四集独立成绩不变、目标未达。本次CPU新增文件尚未推送GitHub。

## 2026-11-27 标题配对已结束并跨机核验，不采用（最新终态）

原GPU14标题v2 PID1747863/start1149686885已退出，terminal page_title_pair_verified、exit0；不要重启。新Wiki100官方train/94表原R2命中44→标题45%，+1pp，按原表配对95%CI[-5.15,+7.77]pp，6官方改对/5改错。两组均83 prepared/17上游失败保留，205实际调用和返回/22修复，各不超300，总410不超600。没有可靠改善，不采用、不扩采、不训练、不改默认，不在同100题继续叠提示。

两组服务器各100真实重放通过；753payload归档下载逐SHA、本地200计划+200QA的tokenID/解码/消息/执行/官方配对报告完全一致，原字节保持。zip SHA861319388837a02a62ee64a7b33e24bc4733092f48ab8ae995e866c9f12e5ea3；runs/page-title-pair-v2-execution-20261127/final-verified、local-independent-replay.json。没有本地重新加载远程权重。验收副本目录原误写relative，执行前修为title并独立检查，未改服务器冻结源码或报告。旧观察session98710已随实际终态结束，不再轮询。

逐题官方变化11条与100配对诊断已保存execution/paired-answer-changes.jsonl、paired-answer-diagnostic.json；单root AI离线分析，非独立双审/人审/链批准。51计划不同、29回答不同、8准备状态不同。nt11143标题帮助识别2008赛季并数出6失利；nt10165比较方向纠正为>14得到22；nt3963数值解析拒绝km2而文本排序碰巧命中，不准据此批准数值链。nt6578文本排序不能代替任期；nt4150无国籍证据；nt10534的is_number排除#10后真实QA空证据却答1。优先离线审计数值/单位/列类型与空证据QA，不能直接取首数字放行日期/比分/多单位，也不删失败分母。详见docs/page-title-pair-results-20261127.md。

当前无新GPU队列，四集独立Wiki45/Tab66/FeBLEU26.7498/Hi49不变，整体目标未达。以下标题运行中快照均为历史。Git同步请求已在本轮之前完成到c09695a；本次新增终态文档尚未另行推送。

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

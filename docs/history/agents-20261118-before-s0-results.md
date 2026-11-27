## 2026-11-18 当前状态（优先于下文历史）


最新：HiTab S0训练已真实完整结束，原2238009／2238012退出、training_verified。实际成功微批1024、512来源各2次、实际11022目标token、64优化步／2epoch，6条loss／梯度有限，loss0.5314→0.1467。两个检查点各504张量／59867136元素全有限；cp32 SHA27249066e584b40076d323ba8c22c30f9e38ce1a12500193456f4367fb9f5664，cp64 SHA16dc192d08c1e7827d1e4edcad005e43a840882e94b3206f661e9049998bb50a。不要等待或重启已结束训练。实际训练证明不等于QA效果，暂无新S0答案分数。

独立评测已实际接续，原等待器2242544／启动时钟1075611502存活，最新实查checkpoint64 chain23/100；checkpoint32的chain/direct已跑完。两检查点共400新QA，保留全部失败，完成后真实tokenizer逐字重放再统一按原开发chain准确率选择（平分早者），direct不参与选择／回退，不看确认或test。入口evaluate_hitab_qa.py SHA2c4f2b46a7409b9b70b4a29b9e129bbd179307e401d50e3ec996ea0ee20a4968、wait_hitab_qa.py SHAecbdc74b302d6c5c5a349fcce74d602a0ec41a49ddb37cb72e3a40c0a405a84c独立部署，不改训练冻结库4ca7...。17文件evaluation-freeze-verified.zip已本地逐一核验，SHAaaa05d71fa4b972d148a8ed9f2f60e00c97bc7d9c9a1c69ab8fe61306a77ee22，包含实际曝光、训练审计、源运行库及评测冻结。恢复先查原评测进程／终态，不重复启动。

新增离线HiTab公式引用可见性诊断tableqa/hitab_diagnostics.py与scripts/audit_hitab_evidence.py，未进入模型／训练库。原100计划的76 prepared中，55题公式引用原格在初始QA公共载荷中全部可见，21题部分缺失；不把缺失自动判错，派生字段lineage不冒充原格直接可见，另标注首QA响应是否返回，100题标注均可解析。报告runs/hitab-development-20261118/evidence-coverage-audit.json，仅诊断，不能据此按参考答案选择在线路径。最新本地388项382通过6可选跳过，runs/hitab-evidence-diagnostic-tests-20261118.log。原三集结果不变，目标未完成；下文10/64、49/64及等待训练的快照均过时。


最新训练实查已到10/64步，原队列2238009与训练子进程2238012继续运行，training-start-observation.json为存活及步数证据；实际曝光最终验收尚无，不能用预期1024微批代替实测。18文件训练冻结包runs/hitab-official-qa-candidate-20261118/training-freeze-verified.zip本地逐一核验，SHA256=20aeb02d06ca7dab5920adf8504caf6e441753292f95b7f4e53d93eec48efd3c，绑定完整候选源码／来源、训练运行库、正式配置、评测预登记、真实依赖测试和启动证据，不是训练或提分完成。


最新状态：HiTab零样本开发已完整结束，原队列2225191退出、development_verified，100计划及200QA真实tokenizer重放通过，独立100计划完整前后状态重放通过。链13%对原表1%，差+12pp、按表95%CI[5,19]pp，仅开发对照，绝对成绩仍低。计划76 prepared／24失败（21超限3执行）；链QA19合法、43非对象、14JSON错误及24上游失败，原表1合法、23超限／48非对象／28JSON错误。592文件final-verified.zip本地逐一核验，SHA99f2c6b08220251fd0716c48c1cebb39d428f581ccdb54d34001882667c0f073。仅离线去单对象数组外壳的首轮诊断31%／38%不能当新正式分数，未采用自动转型或修补非法JSON。

HiTab官方答案S0已真实开始试训：/memory/tableqa/runs/hitab-official-qa-candidate-20261118，队列2238009／启动时钟1075538410，训练子进程2238012，实查2/64步、GPU0约29322MiB。固定3B新LoRA、seed42、rank32/alpha64、lr1e-4、2epoch64步。全部512来源从599次尝试中取得（81预算、6dev内容重叠排除），415表ID；前100尝试89条预算通过，不是链语义合格率。全部512条已在服务器从官方train重建、提示逐字一致、目标仅官方答案，最长3571／37，5511监督token/epoch，无教师链监督。

训练前已独立登记：checkpoint32/64仅按原开发链后官方准确率选，平分早者；原表是诊断，不作选路或检查点选择。新运行库source-training-v1 hash4ca7d61d44f5c5e642717c42fb63ad8e4ba6216520612bd1b3b3ce905681f4b4。训练器新增HiTab混训隔离门槛与可选成功backward后的实际曝光计数，真实依赖6项梯度／曝光测试通过；本地384项378通过6可选跳过，runs/hitab-actual-exposure-tests-20261118.log。训练后须核验实际1024微批、512来源各2次、11022监督token、64步/2轮、损失／梯度与checkpoint权重，再做开发QA重放判分；无新训练成绩，无确认/test，不混原三集LoRA，目标仍未完成。下文零样本运行中或尚未训练的段落均为历史快照。继续先查原训练PID，不重启已结束零样本队列或重复试训。详见docs/hitab-development-results-20261118.md。


最新：VPN已恢复，HiTab独立开发对照已实际启动，GPU14 `/memory/tableqa/runs/hitab-development-20261118`，队列PID2225191／启动时钟1075342695，计划子进程2225194，双A40已加载32B。队列顺序plan→chain→direct→verify，仅固定原开发100题；QA使用独立原生3B、adapter=null，不复用原三集LoRA；这是零样本基线，不是HiTab训练完成。随后需要100计划、200QA真实tokenizer逐字重放和官方判分，目前尚无HiTab准确率。继续先查原PID、queue-status与report，不重复启动。

启动后实查已落盘10条计划（7 prepared／3 failed），全部首次实际消息与预检导出逐字相同；这是执行进度，不是答案成绩。证据`startup-observation.json`。11文件冻结证据包`development-freeze-verified.zip`已关闭后计算摘要、逐一回读核验，SHA256=becd73584a687e4cc7876dfb95171c42d21725423432f24b822640bc11e88a24，包含完整源码输入包、模型冻结、预算和启动证据；不等于最终推理验收。

初始表示真实预算有开发45/100教师超限、26/100原表QA超限。新增`tableqa/hitab_serialization.py`将结构路径与表头转为可逆数组、去JSON空格，原始单元格不改，编码立即反解对比；方法独立升为`hitab-four-operation-table-qa-v2`。同一批题开发超限降至21／8，确认CPU预算20／11；不按预算换题，剩余超限计失败。当前待用提示为budget-prompts-v3.jsonl SHA=d7603b7b000d14e5265cb04a822863999e66ada10c3cf4b36bec768ece13f6a4；v1/v2提示仅历史，不用于本轮运行。32B/3B固定官方快照24／9个运行文件全部逐字节核验，真实本地与服务器token计数200题逐一相同。零模型准确率证据，不能把预算恢复写成提分。

新开发源码独立冻结source hash=34f6d0371bd31bd18755bd25370ebbcc29356f981763cd989383ab7fca335e9d，259项源码／配置／测试打包，`development-inputs-v2.zip`正确SHA=ebdbd0f54ee6c0f341c1b492406171ec85da3978b8850c881f971dc503b140a0。首次在ZIP关闭前计算摘要导致门槛拒绝，未解包／调用模型；后在关闭后重算并回读核验163项身份绑定文件，已修正，旧b039...摘要不可用。冻结库运行中不修改。最新本地380项375通过5可选依赖跳过，runs/hitab-development-tests-20261118.log。下文VPN断开／尚未tokenizer检查／v2提示待用的段落均为更早快照。

HiTab已明确授权独立扩展，原三集主线与第四章不变。CPU适配与官方评价封装已完成：`tableqa/hitab.py`保留完整矩阵、原坐标、上下轴树和合并关系，可逆编码追加左轴路径与轴角色两列，不按header计数删行。全部train2519表、dev540表逐表还原通过；其中99／14表的合并范围超过裁剪矩阵，保留原范围，仅公开可见交集和可用锚点，不补造数值。仅打开这3059个train/dev引用的raw成员，未读test题答案或未引用表成员。

表ID虽零重叠，内容结构／非空单元格多重集查重发现51个dev表ID与训练重叠，已从评测候选排除。`scripts/prepare_hitab.py`以seed2080、公开身份哈希在485个隔离内容组中冻结开发100题、确认100题，两组内容不重叠，不按答案、长度或分数选题。冻结文件`runs/hitab-extension-20261117/question-freeze.json`；后续不得重抽确认集或据确认调参。

`tableqa/hitab_evaluation.py`核验固定官方源Git blob后提取5个原函数体执行，保持答案列表顺序和重复项、绝对数值误差严格小于1e-5；百分号按官方语义处理，不套WikiTQ集合指标。7417个train官方答案自反检查通过，仅评价器健全性检查，不是模型准确率。`tableqa/hitab_pipeline.py`独立封装四类操作及表格QA，R2公共规则加层次规则；不改全局三集ARMS、不恢复模型摘要、不复用其他数据集LoRA。真实调用路径已通过Replay测试，答案／标注不进提示，一次修复预算共享。

`scripts/preflight_hitab.py`已导出200题公开初始计划及完整原表QA提示，当前待用`budget-prompts-v2.jsonl` SHA256=d3059bb5f0fd50dc138628e506f72122e8776eebb326077c5a86d3b46f533cff；旧budget-prompts.jsonl仅早期方法绑定快照，不用于后续预算或推理。尚未真实tokenizer检查、HiTab模型调用或训练，无HiTab分数。375项本地回归370通过5可选依赖跳过，日志`runs/hitab-adapter-tests-20261118.log`。

本轮GPU14 SSH连接超时，原生route无服务器内网路由、ipconfig显示aTrustVNIC断开；Get-NetRoute/Get-NetAdapter因CIM访问限制失败，不能据该失败判断网络。已询问用户连接本机VPN，等待回复；未启动远程HiTab任务或重启任何已结束实验。恢复后先核查服务器与现有进程，再传独立预算包用真实32B／3B tokenizer计数；超限保留，不换题。目标未完成，不能把本地CPU验收当效果验收。

本轮277文件CPU准备包已归档并逐一回读核验：`runs/hitab-extension-20261117/cpu-preparation-verified.zip`，SHA256=fb23a1733bfb2e731b93296939bde680e6d75ad24a6d43685ed5becd58807e25。它绑定当时源码、配置、测试、官方8项来源、200题冻结及v2公共提示；只证明本地准备字节，不是服务器tokenizer或模型验收。


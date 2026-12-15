# 第四章共同train100：原表隔离及首次请求预算已核验

## 原表隔离的实际完成状态

原CPU审计PID3829438/start1190228979已退出，80/80官方原表核验完成，终态 `chapter4_source_tables_verified/exit0`，unix1796156420.2298598。实际表数：train49、validation16、test15。原清单所有指纹都由原始Parquet重算复现，所选100题／44训练表与评测表的ID及真实内容指纹重叠均为0。

服务器结果已下载，90payload逐SHA一致，原4输入保持；本地依据下载身份和实算指纹重新计算了交集。没有在本地重读远端Parquet，不能称为本地完整原表／SQL重放。原v6与当前代码的normalize_cell、load_parquet_table、table_fingerprint函数AST一致，已另存兼容性证据。

证明文件：`runs/chapter4-common-table-audit-execution-20261202/local-output-sha-verification.json`。原表报告SHA `9352e4e8f8cc9778b72d30a062c4ccb53604189c09b745960fbea6610a1c797b`；下载清单SHA `5ae96cefcb98ca4b1b54c533c5401e11899d8f6d6318d4441305490e85725f3d`。旧“10/80进行中”状态已失效，不重启该任务。

## 实际首次请求

固定同100题／44表，样本hash `db8a3ea54e22b35eba89a10b99c914db885c36028a967fd5f00b0ef9c516fbce`。新增 `scripts/preflight_chapter4_first_requests.py` 从真实predict_longtable入口截取首轮消息，调用模型前中断，不执行SQL或使用参考答案作为输入。替换私有参考／标注后再次运行同入口，消息和IDs保持一致；两套原tokenizer文件身份逐SHA核对。

|组别|首次阶段|学生／教师最大输入token|超过3584题数|
|---|---|---:|---:|
|L0|固定视图回答|2312／2312|0|
|L1|固定视图规划|2877／2877|0|
|L2|固定视图规划|2877／2877|0|
|L3|选择视图|2214／2214|0|
|L4|选择视图|2214／2214|0|
|L4 no_probe|选择视图|2214／2214|0|
|L4 generic_feedback|选择视图|2214／2214|0|
|L4 no_repair_training|选择视图|2214／2214|0|

八组各100条，共800条真实入口请求，1600套学生／教师input IDs。超限也由真实入口预算检查捕获，未另写宽松模板。L0按论文原定义使用固定视图做答案监督，不是完整原表直接回答；本轮没有修改该定义。

首轮阶段相同不能证明三项消融在探查／修复阶段表现相同。这里只证明首次可见输入，**尚未核验后续生成、探查、反馈、修复、读出预算，也未计算完整原表输入长度来划分长短表**。没有模型生成、权重加载、SQL、训练监督或新准确率。

## 冻结和独立核验

包SHA `aab17b40cc3a899ff49419459a23439a59ba0ba244e6533015a1a396f8717508`，356payload，独立目录 `/memory/tableqa/runs/chapter4-first-request-preflight-20261202`。原PID3923553/start1192095360已退出，800条完整产物已验证，356冻结输入保持。原CPU子进程没有保存退出码，因此该字段保持null；不补写原exit0。后续验证工具实际完成并返回成功，证明完整产物，而不是推断原进程退出码。

下载4份结果原件SHA一致，清单SHA `707490d298c2e39467f3c4609738b6667a40746d489c02083bc4c8b60ee9f35d`。本地从原tokenizer重新计算全部800消息的两套input IDs，1600数组逐个匹配，来源索引、组别全覆盖、摘要及父80表报告绑定均一致。没有本地原表入口重放或SQL重放。

产物在 `runs/chapter4-first-request-execution-20261202`；本地证明 `local-output-token-verification.json`，原首次请求报告SHA `5c9b869c38b2c5f0b470a4fcf61881dda08c79d66eacb2bcbcf626db9db2f70b`。新增2个实际入口／超限边界测试和原3个选题测试通过；全回归888项881通过7可选跳过，`runs/chapter4-first-request-full-tests-20261202.log`。

下一步仍需完整阶段与来源选择重建的CPU验收，再冻结逐组真实教师采集；采集后统计全尝试、正确性／重放／自然探查修复覆盖和共同合格来源，再确定训练资料与公平曝光。不能把这800条中断式请求编为监督或当作L0—L4主实验完成。当前没有GPU任务、权重训练或默认修改，P0—P3目标未完成。

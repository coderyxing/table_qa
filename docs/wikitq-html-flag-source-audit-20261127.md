# WikiTQ 原始HTML国旗信息的单表来源审计

## 已验证事实

固定官方提交7d455a5a707b96341ef72aff9428749d443d8aa9的[原表HTML](https://github.com/ppasupat/WikiTableQuestions/blob/7d455a5a707b96341ef72aff9428749d443d8aa9/csv/203-csv/439.html)中有17个国旗图像，alt文本包含Australia、Denmark、United Kingdom、United States。原字节的Git blob SHA为670e63ffc427ac75b4ff8249ad96e9d3b18ef8ab，已计算核对；首次连接传输失败，随后成功取得来源，不把失败请求当作证据。

HTML与既有已验官方CSV均为19行（含表头）×6列，本表没有非1的rowspan/colspan。去掉图像后的HTML文本与CSV全部114个单元格在仅归一化空白后逐格相等，故17个图像可定位到相应规范row_id/column。原CSV没有显式国籍/国家表头，图标提供了CSV纯文本未保存的公开信息。

## 限制与后续

这是一个已知官方训练表的只读审计，不代表全数据集频率、模型预测或提分；没有读取参考答案进行对齐，也没有把国旗文本注入当前模型。不能将官方CSV省略图像说成项目CSV解析器漏列，更不能据此断言这是整体低准确率的主要原因。

若未来研究该输入扩展，应先建立训练侧可推广、带来源且正确处理合并单元格的规则，保留原CSV原值并显式报告新增公开信息；不能将United Kingdom等标签按目标答案改写为其他国家名，也不能只挑这道题验证。HTML附加信息属于新的实验输入条件，不能伪称原CSV设置下的收益。

当前标题v2队列仍沿原冻结输入运行，不增加图标信息或改变四类操作、默认配置、评分或修复预算。

## 产物

runs/wiki-html-flag-audit-20261127/source.json保存精确来源内容与blob身份；verification.json记录图标和原始DOM坐标；alignment-verification.json记录逐格对齐及规范坐标。无新模型生成、无训练批准。

## 严格读取工具（CPU独立能力，不是推理候选成绩）

tableqa/wikitq_html_flags.py现提供extract_flag_annotations，仅对固定官方Git对象、单个无嵌套/合并的矩形表、全部单元格文本仅空白归一化后逐格相同的情况返回旁路注释。只识别图像src含Flag_of_且有明确alt的图标，不下载图像或访问链接；不声称覆盖所有图标写法。表头图标用row_id=null明确标记，数据行保留r/c规范坐标，不改CSV值，不归一化国家别名。

该工具不被当前public输入、推理入口或默认配置调用。遇到复杂HTML会拒绝此项可选提取，不作为模型计划合法性的硬拦截。合成来源测试不冒充官方真实性证明；实际已验官方实例通过Gitblob及全部单元格匹配后产生17注释，见strict-parser-verification.json。734项全回归727通过7可选跳过，日志runs/html-flag-source-full-tests-20261127.log。尚无全训练池覆盖率、GPU运行、训练批准或准确率收益。

## 后续全训练池覆盖审计（仅CPU，更新上述覆盖率待办）

scripts/audit_wikitq_html_flag_pool.py已对既有4096官方train来源的全部1126独立表执行相同冻结规则，不按题面、答案、模型分数或是否含国籍问题选表。1126份HTML原始Git对象全部验签；初次Windows检出将换行转换为CRLF，严格SHA检查正确阻止了审计。随后从同一固定Git tree批量导出原始blob字节并再次验签，没有放宽SHA或覆盖旧检出文件。

| 结构审计结果 | 表数 |
|---|---:|
| 全部文本单元格可严格对齐 | 427 |
| 对齐且有可识别国旗注释 | 67 |
| 不支持、完整保留原因 | 699 |
| 合并单元格未支持 | 261 |
| 国旗缺少明确alt | 163 |
| 文本差异超出空白归一化 | 152 |
| 表格形状不一致 | 122 |
| 嵌套表 | 1 |

可识别注释共2052条；67表对应池中277道来源题，但这些题不一定询问国籍，不能把277题当作可改对数或泛化收益。全部4096来源仍属先前已验训练池，不代表完整官方train划分或独立测试分布。可提取覆盖率不代替70%教师语义门槛，不自动批准训练、扩大采集或开启模型。

缓存和注册表见runs/wiki-html-flag-pool-audit-20261127；raw/为原始Git对象字节，git-object-export.json记录导出核验，results/cases.jsonl和results/verification.json保留所有表的结果。旧页面JSON缓存不变；工作树后来新增HTML是本次只读源审计，不改变先前“仅检出页面JSON”时点的历史证据。当前标题试跑、默认输入和评分保持不变。

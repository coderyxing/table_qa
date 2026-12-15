"""汇总已有P0证据，不推理、不重评确认集、不伪造连续阈值曲线。"""
import argparse
import csv
import hashlib
import json
from pathlib import Path


def error_partition(row):
    """互斥分类：正确→上游失败→QA格式失败→空/非空证据答错。"""
    n=row['n']; prep=row['preparation_failures']; qa=row['qa_failures_after_preparation']
    overflow=prep.get('input_context_limit',0)
    other=sum(prep.values())-overflow
    formatting=qa.get('qa_schema',0)+qa.get('invalid_json',0)
    if formatting!=sum(qa.values()):raise ValueError('Unclassified QA failure; do not silently merge')
    empty=row['empty_result']
    if empty['qa_failed']:raise ValueError('Empty QA failures require explicit partition')
    values={'correct':row['correct'],'input_context_limit':overflow,'preparation_failure_other':other,
            'qa_format_failure':formatting,'empty_evidence_incorrect':empty['n']-empty['correct'],
            'nonempty_evidence_incorrect':row['qa_success']-row['correct']-(empty['n']-empty['correct'])}
    if any(v<0 for v in values.values()) or sum(values.values())!=n:
        raise ValueError('Partition does not cover the full denominator')
    if n-sum(prep.values())!=row['prepared'] or row['prepared']-sum(qa.values())!=row['qa_success']:
        raise ValueError('Stage accounting differs')
    return values


def report(repo, output):
    if output.exists():raise ValueError('Preserve existing P0 report')
    paths={'audit':'runs/thesis-20261111-acceptance/chapter3-review/audit-ai-final.json',
           'normalization':'runs/thesis-20261111-acceptance/chapter3-review/default-normalization-summary.json',
           'review':'runs/chapter3-second-stage-20261111/real-review/report.json',
           'errors':'runs/accuracy-code-audit-20261113-v3/summary.json'}
    data={k:json.loads((repo/v).read_text(encoding='utf-8')) for k,v in paths.items()}
    points=[]
    def add(name,legal,illegal,fr,fa,scope):
        if legal!=20 or illegal!=31 or not 0<=fr<=legal or not 0<=fa<=illegal:
            raise ValueError('Historical candidate denominator differs')
        points.append({'configuration':name,'legal_candidates':legal,'illegal_candidates':illegal,
                       'false_rejected':fr,'false_allowed':fa,'false_reject_rate':fr/legal,
                       'false_allow_rate':fa/illegal,'scope':scope})
    for key,label in [('dynamic','dynamic_no_semantic_guard'),('row_domains','strict_row_domain_guard')]:
        c=data['audit']['groups'][key]['review_counts']
        add(label,c['legal'],c['illegal'],c['false_reject_before'],c['false_allow_before'],'frozen first candidates')
    c=data['normalization']['groups']['conditions']['after']
    add('normalized_conditions',c['legal'],c['illegal'],c['false_rejected'],c['false_allowed'],'offline normalization; not row-domain repair')
    c=data['review']['audit']['groups']['llm_review']['review_counts']
    add('strict_guard_plus_llm_review',c['legal'],c['illegal'],c['false_reject_after'],c['false_allow_after'],'27 real second-stage calls; no replanning')
    row=data['errors']['groups']['confirmation/wikitq']['ABC']; partition=error_partition(row)
    result={'review_type':'AI dual review/adjudication, not human','questions':60,'reviewed_first_candidates':51,
            'without_first_candidate':9,'points':points,'continuous_threshold_sweep':False,
            'configuration_frozen':False,'human_review_complete':False,'new_model_calls':0,
            'historical_confirmation_only':{'cohort':'confirmation/wikitq','variant':'ABC','n':row['n'],
                'partition':partition,'used_for_rule_tuning':False},
            'source_sha256':{v:hashlib.sha256((repo/v).read_bytes()).hexdigest() for v in paths.values()}}
    output.mkdir(parents=True)
    (output/'report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    with (output/'operating-points.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.DictWriter(f,fieldnames=list(points[0]));writer.writeheader();writer.writerows(points)
    labels={'correct':'正确','input_context_limit':'输入超限','preparation_failure_other':'其他准备失败',
            'qa_format_failure':'QA格式错误','empty_evidence_incorrect':'空证据答错',
            'nonempty_evidence_incorrect':'非空证据答错'}
    text=['# P0 已有证据汇总','',
          '过程标签为 AI 双审及裁决，非人工；60题中51题有首候选，9题无候选。',
          '图为不同方法的实测工作点，不是连续阈值扫描。不得把85%→40%→35%写成同一配置的连续改进。',
          '40%条件规范化对应错误放行32.26%；35%二阶复核对应25.81%。均未满足5%误拒门槛，不能冻结正式配置。','',
          '|配置|误拒（合法分母20）|错误放行（非法分母31）|','|---|---:|---:|']
    text += [f"|{p['configuration']}|{p['false_rejected']}/20 ({p['false_reject_rate']:.2%})|{p['false_allowed']}/31 ({p['false_allow_rate']:.2%})|" for p in points]
    text += ['','## 历史确认集100题互斥分类','',
             '来源：confirmation/wikitq，ABC组。仅汇总已存在审计，不新增确认集评分或逐题调参。','',
             '|类别|题数|比例|','|---|---:|---:|']
    text += [f'|{labels[k]}|{v}|{v/row["n"]:.0%}|' for k,v in partition.items()]
    text += ['','总数100，无静默剔除。非空证据答错不等于纯QA理解错误；仍可能是选列、选行、聚合域或证据不足。',
             '下一步在开发/训练侧重做输入域/输出域声明及可证明等价形式，按同一首候选配对重放多个冻结策略；人工合法性复核完成前不宣称达到5%。']
    (output/'report.md').write_text('\n'.join(text)+'\n',encoding='utf-8')
    return result


def plot(result, output):
    """标准绘图库画离散实测点；不插值、不用已有标签选择运行阈值。"""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(8,5))
    for p in result['points']:
        x=100*p['false_reject_rate'];y=100*p['false_allow_rate']
        ax.scatter(x,y,s=55);ax.annotate(p['configuration'],(x,y),xytext=(5,7),textcoords='offset points',fontsize=8)
    ax.axvline(5,color='gray',linestyle='--',label='5% false rejection target')
    ax.set(xlabel='False rejection among legal candidates (%)',ylabel='False allowance among illegal candidates (%)',
           title='Observed operating points — AI labels, n=51',xlim=(-4,112),ylim=(0,65))
    ax.grid(alpha=.2);ax.legend(loc='upper right');fig.tight_layout()
    fig.savefig(output/'tradeoff.png',dpi=180);fig.savefig(output/'tradeoff.pdf');plt.close(fig)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();r=report(Path(__file__).resolve().parents[1],args.output);plot(r,args.output)
    print(json.dumps({'points':len(r['points']),'partition':r['historical_confirmation_only']['partition'],'new_model_calls':0}))

"""对已冻结HiTab教师计划离线检查原格覆盖，不向模型注入公式或标注。

覆盖不证明语义正确，缺失不自动判错。计划失败、未返回QA响应、标注无效
分别列出；输出只作诊断，不构造按参考答案选择在线路径的规则。
"""
import argparse
from collections import Counter
import hashlib
from pathlib import Path

from tableqa.data import digest, read_jsonl
from tableqa.hitab_diagnostics import evidence_coverage
from scripts.run_hitab_development import binding
from scripts.run_representation_study import filename, load, save


def audit(root, output):
    if output.exists():raise ValueError('Preserve previous offline audit')
    protocol=load(root/'protocol.json');samples=read_jsonl(root/'samples.jsonl')
    if digest(samples)!=protocol['samples_hash']:raise ValueError('Frozen sample identity differs')
    rows=[]
    for i,sample in enumerate(samples):
        p=load(root/'plan'/filename(i,sample));q=load(root/'chain'/filename(i,sample))
        if p['binding']!=binding(protocol,sample,'plan') or q['binding']!=binding(protocol,sample,'chain'):
            raise ValueError('Original case identity differs')
        prep=p['value'];qa=q['value']
        if qa['common_preparation_hash']!=digest(prep):raise ValueError('QA used another plan')
        row=evidence_coverage(sample,prep,qa['initial_messages'])
        row['first_qa_response_returned']=bool(qa['generation_trace'] and qa['generation_trace'][0]['response'] is not None)
        row['preparation_hash']=digest(prep);rows.append(row)
    report={'scope':'offline annotation/initial-QA-payload diagnosis only; not semantic judgement',
        'n':len(rows),'samples_hash':digest(samples),'plan_statuses':dict(Counter(r['preparation_status'] for r in rows)),
        'annotation_statuses':dict(Counter(r['annotation_status'] for r in rows)),
        'complete_visible_among_prepared':sum(r['preparation_status']=='prepared' and r['all_references_directly_visible'] is True for r in rows),
        'prepared_with_missing_original_cells':sum(r['preparation_status']=='prepared' and r['all_references_directly_visible'] is False for r in rows),
        'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'diagnostic_module_sha256':hashlib.sha256((Path(__file__).parents[1]/'tableqa/hitab_diagnostics.py').read_bytes()).hexdigest(),
        'model_calls':0,'annotation_used_for_inference':False,'rows':rows}
    save(output,report)
    print({k:v for k,v in report.items() if k!='rows'})
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);args=p.parse_args();audit(args.root,args.output)


if __name__=='__main__':main()

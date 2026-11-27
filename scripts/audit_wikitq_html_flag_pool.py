"""对已验官方训练池做只读HTML图标覆盖审计；不按答案挑表、不生成模型输出。"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from tableqa.data import read_jsonl,write_jsonl,digest
from tableqa.wikitq_html_flags import extract_flag_annotations


def audit(pool_path, protocol_path, registry_path, html_root, output):
    """所有独立表保留分母；不支持的结构记录原因，不当作模型答错。"""
    if output.exists():raise ValueError('Preserve prior HTML coverage audit')
    pool=read_jsonl(pool_path);protocol=json.loads(protocol_path.read_text(encoding='utf-8'))
    registry=json.loads(registry_path.read_text(encoding='utf-8'))
    if (len(pool)!=4096 or digest(pool)!=protocol['sources_hash']
            or registry['canonical_train_pool_hash']!=digest(pool)
            or any(s['dataset']!='wikitq' or s['split']!='train' for s in pool)):
        raise ValueError('Verified official train pool identity differs')
    tables={};frequency=Counter()
    for s in pool:
        tid=s['table_id'];frequency[tid]+=1
        if tid in tables and tables[tid]!=s['table']:raise ValueError('Conflicting canonical table IDs')
        tables[tid]=s['table']
    if set(registry['files'])!={tid[:-4]+'.html' for tid in tables}:
        raise ValueError('Registry must cover exactly this training pool')
    cases=[];errors=Counter()
    for tid,table in sorted(tables.items()):
        path=tid[:-4]+'.html';raw=(html_root/path).read_bytes()
        blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
        if blob!=registry['files'][path]:raise ValueError('Official HTML bytes changed: '+path)
        case={'table_id':tid,'source_questions_in_pool':frequency[tid],'git_blob_sha1':blob,
              'status':None,'annotations':[],'failure':None}
        try:
            # 明确不向读取工具传题面、参考、标注或模型输出。
            result=extract_flag_annotations({'dataset':'wikitq','table_id':tid,'table':table},raw,registry)
            case.update(status='aligned',annotations=result['annotations'])
        except ValueError as exc:
            case.update(status='unsupported',failure=str(exc));errors[str(exc)]+=1
        cases.append(case)
    supported=[r for r in cases if r['status']=='aligned'];flagged=[r for r in supported if r['annotations']]
    report={'scope':'all unique tables in preverified official train4096; CPU structural coverage only',
        'source_questions':len(pool),'source_tables':len(tables),'official_html_blobs_verified':len(cases),
        'aligned_tables':len(supported),'unsupported_tables':len(cases)-len(supported),
        'aligned_tables_with_recognized_flags':len(flagged),
        'flag_annotations':sum(len(r['annotations']) for r in flagged),
        'questions_on_aligned_flag_tables':sum(r['source_questions_in_pool'] for r in flagged),
        'unsupported_reasons':dict(errors),'cases_hash':digest(cases),
        'pool_hash':digest(pool),'registry_sha256':hashlib.sha256(registry_path.read_bytes()).hexdigest(),
        'new_model_generations':0,'inference_enabled':False,'training_approved':False,
        'semantic_accuracy_or_trajectory_quality_measured':False,'current_title_trial_changed':False}
    output.mkdir(parents=True);write_jsonl(output/'cases.jsonl',cases)
    (output/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('pool','protocol','registry','html-root','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();audit(a.pool,a.protocol,a.registry,a.html_root,a.output)

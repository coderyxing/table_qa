"""用修复后的围栏解析器离线重读原响应；原始失败和归档SHA保持。"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from tableqa.condition_declarations import parse_declaration, PARSER_VERSION
from tableqa.data import digest


def run(execution,output):
    if output.exists():raise FileExistsError(output)
    proof=json.loads((execution/'local-independent-replay.json').read_text(encoding='utf-8'))
    if proof['records_independently_replayed']!=60 or not proof['actual_token_decode_messages_and_verdicts_verified']:
        raise ValueError('Actual independent replay required')
    root=execution/'final-verified'
    manifest=json.loads((root/'archive-manifest.json').read_text(encoding='utf-8'))['files']
    for name,expected in manifest.items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest()!=expected:raise ValueError('Original SHA changed: '+name)
    samples=json.loads((root/'samples.json').read_text(encoding='utf-8'))
    rows=[];counts=Counter();errors=Counter()
    for i,sample in enumerate(samples):
        path=root/'results'/f'{i:02d}.json';original=json.loads(path.read_text(encoding='utf-8'))
        row={'binding':original['binding'],'original_status':original['status'],
             'original_record_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
             'parser_version':PARSER_VERSION,'status':original['status']}
        if 'response' in original:
            try:
                row['declaration']=parse_declaration(sample,original['response']['text'],original['binding'])
                row['status']='parsed'
            except (ValueError,KeyError,TypeError,RuntimeError) as exc:
                row.update(status='invalid',error=f'{type(exc).__name__}: {exc}')
                errors[row['error']]+=1
        rows.append(row);counts[row['status']]+=1
    summary={'questions':len(rows),'status_counts':dict(counts),'errors':dict(errors),
        'structurally_eligible':sum(r.get('declaration',{}).get('hard_check_eligible',False) for r in rows),
        'parsed_unresolved':sum(r.get('declaration',{}).get('unresolved',False) for r in rows),
        'parser_version':PARSER_VERSION,'original_archive_sha256':proof['archive_sha256'],
        'parser_source_sha256':hashlib.sha256(Path('tableqa/condition_declarations.py').read_bytes()).hexdigest(),
        'records_hash':digest(rows),'new_model_calls':0,'original_payloads_preserved':len(manifest),
        'human_review_complete':False,'accuracy_improvement_proven':False,'automatic_training_approval':False}
    output.mkdir(parents=True)
    (output/'records.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (output/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execution',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();run(args.execution,args.output)

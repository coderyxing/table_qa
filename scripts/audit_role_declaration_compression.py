"""只审计完整真实声明的无损压缩，不补被截断的输出、不运行新模型。"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from tableqa.role_declarations import strict_object
from tableqa.row_domain_codec import transform,VERSION


def audit(workspace,output):
    from transformers import AutoTokenizer
    if output.exists():raise FileExistsError(output)
    execution=workspace/'runs/p0-role-train-execution-20261201'
    proof=json.loads((execution/'local-independent-replay.json').read_text())
    if proof['records_independently_replayed']!=100:raise ValueError('Actual complete replay required')
    root=execution/'final-verified';manifest=json.loads((root/'archive-manifest.json').read_text())['files']
    for name,expected in manifest.items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest()!=expected:raise ValueError('Original SHA changed')
    cache=workspace/'runs/hitab-extension-20261117/teacher-tokenizer'
    identity=json.loads((cache/'verification.json').read_text())
    for name,entry in identity['files'].items():
        if hashlib.sha256((cache/name).read_bytes()).hexdigest()!=entry['sha256']:raise ValueError('Tokenizer changed')
    tok=AutoTokenizer.from_pretrained(str(cache),local_files_only=True,trust_remote_code=False)
    samples=json.loads((root/'samples.json').read_text());rows=[];counts=Counter()
    dump=lambda v:json.dumps(v,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    length=lambda text:len(tok.encode(text,add_special_tokens=False))
    for i,sample in enumerate(samples):
        record=json.loads((root/'results'/f'{i:03d}.json').read_text())
        for j,event in enumerate(record['generation_trace']):
            if event['phase']!='declaration':continue
            response=event['response'];counts['attempts']+=1
            if response is None:counts['no_return']+=1;continue
            item={'id':sample['id'],'event_index':j,'accepted_by_original_parser':event['accepted'],
                  'actual_output_tokens':response['output_tokens'],'output_limit_hit':response['output_limit_hit']}
            try:value=strict_object(response['text'])
            except ValueError:
                counts['not_complete_json']+=1;item['complete_json']=False;rows.append(item);continue
            counts['complete_json']+=1;item.update(complete_json=True,original_surface_tokens=length(response['text']),
                                                  compact_json_tokens=length(dump(value)))
            try:
                packed=transform(value,len(sample['table']['rows']))
                if transform(packed,len(sample['table']['rows']),unpack=True)!=value:raise RuntimeError('Lossless roundtrip failed')
                item['range_json_tokens']=length(dump(packed));counts['range_roundtrip_verified']+=1
            except ValueError as exc:item['range_error']=str(exc)
            rows.append(item)
    complete=[r for r in rows if r['complete_json']]
    report={'codec':VERSION,'counts':dict(counts),'complete_response_surface_totals':{
        key:sum(r[key] for r in complete if key in r) for key in ('original_surface_tokens','compact_json_tokens','range_json_tokens')},
        'complete_json_over512':{key:sum(r.get(key,0)>512 for r in complete) for key in
            ('original_surface_tokens','compact_json_tokens','range_json_tokens')},
        'scope':'Complete returned text only; surface token counts exclude EOS. No reconstruction or savings claim for truncated responses.',
        'original_archive_sha256':proof['archive_sha256'],'new_model_calls':0,'model_parser_changed':False,
        'new_accuracy_or_false_rejection_rate':None,'codec_semantics_or_question_binding_verified':False,
        'source_sha256':{p:hashlib.sha256((workspace/p).read_bytes()).hexdigest() for p in
            ('tableqa/row_domain_codec.py','scripts/audit_role_declaration_compression.py')}}
    output.mkdir(parents=True)
    for name,value in [('report',report),('cases',rows)]:
        (output/f'{name}.json').write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();audit(Path(__file__).resolve().parents[1],args.output)

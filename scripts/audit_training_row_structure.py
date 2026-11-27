"""训练侧无损行结构与token预算检查；不生成模型答案或监督记录。"""
import hashlib
import json
from pathlib import Path
from collections import Counter
from transformers import AutoTokenizer

from tableqa.data import digest
from tableqa.row_structure import plan_messages,encode_table,decode_table,VERSION
from tableqa.component_messages import plan_messages as baseline


def main():
    root=Path(__file__).resolve().parents[1];out=root/'runs/row-structure-cpu-20261119'
    if (out/'audit.json').exists():raise ValueError('Preserve existing row-structure evidence')
    source=root/'runs/accuracy-qa-scale-4096-20261115/final-verified/fetaqa/source-samples.jsonl'
    sha=hashlib.sha256(source.read_bytes()).hexdigest()
    if sha!='8a36f6e22a58298ba264403add3baae50d56e9846a4737809e2bee226e9ae3b7':raise ValueError('Source changed')
    samples=[json.loads(l) for l in source.read_text(encoding='utf-8').splitlines()]
    if len(samples)!=4096 or any(s['split']!='train' for s in samples):raise ValueError('Train only')
    cache=root/'runs/hitab-extension-20261117/teacher-tokenizer'
    verified=json.loads((cache/'verification.json').read_text(encoding='utf-8'))
    for name,item in verified['files'].items():
        if hashlib.sha256((cache/name).read_bytes()).hexdigest()!=item['sha256']:raise ValueError('Tokenizer changed')
    tokenizer=AutoTokenizer.from_pretrained(str(cache),local_files_only=True,trust_remote_code=False)
    count=lambda m:len(tokenizer.apply_chat_template(m,tokenize=True,add_generation_prompt=True))
    rows=[];tables={};applicability=Counter()
    for sample in samples:
        encoded,_=encode_table(sample)
        if digest(decode_table(encoded))!=digest(sample['table']):raise AssertionError('Matrix/metadata changed')
        messages,audit=plan_messages(sample)
        base=count(baseline(sample));candidate=count(messages)
        applicability[audit['applicability']]+=1;tables[audit['table_hash']]=audit
        rows.append({'id':sample['id'],'table_hash':audit['table_hash'],'baseline_tokens':base,
                     'candidate_tokens':candidate,'delta_tokens':candidate-base,
                     'patterns':audit['patterns'],'compressed_rows':audit['compressed_rows'],
                     'roundtrip_exact':True,'applicability':audit['applicability']})
    report={'version':VERSION,'scope':'train-only structural/encoding audit; not semantic precision or accuracy',
            'source_sha256':sha,'questions':len(samples),'unique_tables':len(tables),
            'applicability_questions':dict(applicability),
            'tables_with_repeated_text':sum(bool(a['patterns']['repeat_text']) for a in tables.values()),
            'tables_with_total_label':sum(bool(a['patterns']['total_label']) for a in tables.values()),
            'tables_with_colon_label':sum(bool(a['patterns']['colon_label']) for a in tables.values()),
            'all_source_roundtrips_exact':True,'baseline_max':max(r['baseline_tokens'] for r in rows),
            'candidate_max':max(r['candidate_tokens'] for r in rows),
            'baseline_over_budget':sum(r['baseline_tokens']>3584 for r in rows),
            'candidate_over_budget':sum(r['candidate_tokens']>3584 for r in rows),
            'input_token_sum_delta':sum(r['delta_tokens'] for r in rows),
            'new_model_calls':0,'new_training_records':0,'semantic_row_roles_verified':False,
            'code_hashes':{p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in
                          ['tableqa/row_structure.py','scripts/audit_training_row_structure.py']},'rows':rows}
    out.mkdir(exist_ok=True)
    (out/'audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ['rows','code_hashes']},ensure_ascii=False))


if __name__=='__main__':main()

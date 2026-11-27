"""HiTab CPU审计与独立题目冻结；不筛短表、不看答案或模型成绩选题。"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil

from tableqa.data import digest,write_jsonl
from tableqa.hitab import HiTabSource,encode_table,restore_table,fingerprints
from tableqa.hitab_evaluation import OfficialHiTabScorer
from scripts.download_hitab import verify_bytes


def select_groups(records,dev_tables,train_tables,n=100,seed=2080):
    """按内容表分组，先冻结开发题再冻结确认题；答案字段完全不读取。"""
    if type(n) is not int or n<1:raise ValueError('Positive question count required')
    if len({str(r['id']) for r in records})!=len(records):raise ValueError('Duplicate question ID')
    forbidden_ids={r['table_id'] for r in train_tables}
    forbidden={k:{r[k] for r in train_tables} for k in ['structure','cell_bag']}
    groups={};excluded=set()
    for r in records:
        tid=str(r['table_id']);fp=dev_tables[tid]
        if tid in forbidden_ids or any(fp[k] in forbidden[k] for k in forbidden):
            excluded.add(tid);continue
        rank=digest([seed,'question',str(r['id'])]);key=fp['cell_bag']
        if key not in groups or rank<groups[key][0]:groups[key]=(rank,r)
    ordered=[row[1] for key,row in sorted(groups.items(),key=lambda pair:digest([seed,'table',pair[0]]))]
    if len(ordered)<2*n:raise ValueError('Insufficient isolated table groups for dev and confirmation')
    return ordered[:n],ordered[n:2*n],{'eligible_distinct_content_groups':len(groups),
        'excluded_dev_table_ids':sorted(excluded),'seed':seed,'answer_or_length_filtering':False}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--n',type=int,default=100);args=parser.parse_args();root=args.root
    if any((root/p/'samples.jsonl').exists() for p in ['development','confirmation']):
        raise ValueError('Never overwrite frozen HiTab evaluation questions')
    manifest=json.loads((root/'download-manifest.json').read_text())
    for entry in manifest['files']:verify_bytes((root/'raw'/entry['path']).read_bytes(),entry)
    sources={};indexes={};reports={}
    for split in ['train','validation']:
        source=HiTabSource(root/'raw',split);sources[split]=source;rows=[];errors=[];extended=0
        for tid in sorted(source.table_ids):
            raw=source.raw_table(tid);rows.append({'table_id':tid,**fingerprints(raw)})
            try:
                table,meta=encode_table(raw)
                if restore_table(table,meta)!=raw:raise ValueError('Raw table did not reconstruct')
                h,w=len(raw['texts']),len(raw['texts'][0])
                extended+=any(x['last_row']>=h or x['last_column']>=w for x in raw.get('merged_regions',[]))
            except Exception as exc:errors.append({'table_id':tid,'type':type(exc).__name__,'message':str(exc)})
        indexes[split]=rows;reports[split]={'questions':len(source.records),'tables_attempted':len(rows),
            'roundtrip_passed':len(rows)-len(errors),'errors':errors,'tables_with_extended_merge_ranges':extended,
            'opened_members':len(source.opened_members),'archive_sha256':source.archive_sha256}
        print(split,reports[split]['roundtrip_passed'],'roundtrip,',len(errors),'errors',flush=True)
    for kind in ['structure','cell_bag']:
        overlap={r[kind] for r in indexes['train']}&{r[kind] for r in indexes['validation']}
        reports[kind+'_overlap_count']=len(overlap)
        reports[kind+'_overlap_dev_table_ids']=[r['table_id'] for r in indexes['validation'] if r[kind] in overlap]
    previous=root/'adapter-audit.json';initial=root/'adapter-audit-initial.json'
    if previous.exists() and not initial.exists():shutil.copy2(previous,initial)
    previous.write_text(json.dumps(reports,indent=2));(root/'table-fingerprints.json').write_text(json.dumps(indexes,indent=2))
    if any(reports[s]['errors'] for s in sources):raise ValueError('Inspect adapter errors before question freeze')
    dev,confirm,selection=select_groups(list(sources['validation'].records.values()),
        {r['table_id']:r for r in indexes['validation']},indexes['train'],args.n)
    scorer=OfficialHiTabScorer(root/'raw')
    sample_hashes={}
    for name,records in [('development',dev),('confirmation',confirm)]:
        samples=[sources['validation'].sample(r['id']) for r in records]
        write_jsonl(root/name/'samples.jsonl',samples);sample_hashes[name]=digest(samples)
    audit={'passed':True,'scope':'CPU source/roundtrip/isolation only; no model or accuracy',
        'adapter_audit_hash':digest(reports),'selection':selection,'samples_hashes':sample_hashes,
        'per_set_questions':args.n,'distinct_content_groups_across_sets':2*args.n,
        'train_overlap':0,'development_confirmation_overlap':0,'scorer':scorer.protocol(),
        'files':{name:hashlib.sha256((Path(__file__).parents[1]/name).read_bytes()).hexdigest() for name in
                 ['scripts/prepare_hitab.py','tableqa/hitab.py','tableqa/hitab_evaluation.py']},
        'test_questions_or_answers_read':False}
    (root/'question-freeze.json').write_text(json.dumps(audit,indent=2))
    print(json.dumps({'frozen':sample_hashes,'selection':selection}),flush=True)


if __name__=='__main__':main()

"""从完整官方TabFact train按身份固定新100题；不看标签/题型/token选题。"""
import argparse
from collections import Counter
import csv
from functools import lru_cache
import hashlib
import io
import json
from pathlib import Path
import subprocess
import zipfile

from tableqa.core import TableState
from tableqa.data import digest, table_fingerprint, example

SEED='role-condition-fresh-tabfact-train-20261201'


def identity(table_id,table):
    cells=sorted(json.dumps(v,ensure_ascii=False,sort_keys=True) for row in table['rows'] for v in row)
    return {'table_id':str(table_id),'structure':table_fingerprint(table),'cell_bag':digest(cells)}


def normalized_rows(value):
    """只找样本身份/原表，不用题面或参考答案作隔离判据；支持已知列表/包装。"""
    if isinstance(value,list):
        for child in value:yield from normalized_rows(child)
    elif isinstance(value,dict):
        if value.get('dataset') in {'wikitq','tabfact','fetaqa','hitab'} and 'id' in value:
            yield {k:value[k] for k in ('dataset','id','table_id','table') if k in value}
            if 'table' in value:return
        for key,child in value.items():
            if key not in {'table','reference','question','messages','generation_trace'}:
                yield from normalized_rows(child)


def select_ids(tables,table_identities,blocked,*,count,seed):
    """参数不接受题面/标签/长度；独立统计三种整表排除及固定哈希顺序。"""
    banned={key:{r[key] for r in blocked if r.get(key) is not None}
            for key in ('table_id','structure','cell_bag')}
    banned_ids={r['id'] for r in blocked if r['dataset']=='tabfact'}
    eligible=[];excluded=Counter()
    for tid,n in tables.items():
        ident=table_identities[tid]
        reasons=[key for key in banned if ident[key] in banned[key]]
        if reasons:
            excluded.update(reasons);continue
        eligible.extend(f'{tid}:{i}' for i in range(n) if f'{tid}:{i}' not in banned_ids)
    eligible.sort(key=lambda uid:(digest([seed,'tabfact',uid]),uid))
    if len(eligible)<count:raise ValueError('Insufficient isolated sources; do not relax criteria')
    return eligible[:count],{'eligible_questions':len(eligible),'excluded_table_reasons':dict(excluded),
        'selection_uses_labels_question_length_or_scores':False,'seed':seed}


def prepare(workspace,output,*,seed=SEED):
    if output.exists():raise FileExistsError(output)
    archive=workspace/'runs/accuracy-repair-goal-20261113/official-training-raw.zip'
    metadata=json.loads(archive.with_suffix('.metadata.json').read_text(encoding='utf-8'))
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=metadata['sha256']:raise ValueError('Official raw archive SHA changed')
    bundle=zipfile.ZipFile(archive);source_name='tabfact/tokenized_data/train_examples.json'
    source_bytes=bundle.read(source_name);official=json.loads(source_bytes)
    pool=workspace/'runs/accuracy-repair-goal-20261113/official-qa-pool-4096-v2-verified/tabfact/protocol.json'
    if hashlib.sha256(source_bytes).hexdigest()!=json.loads(pool.read_text(encoding='utf-8'))['source_file_sha256']:
        raise ValueError('Pinned official training statements changed')
    table_names={n.rsplit('/',1)[-1] for n in bundle.namelist() if n.startswith('tabfact/data/all_csv/')}
    if table_names!=set(official):raise ValueError('Complete official train table cache required')
    @lru_cache(maxsize=128)
    def table(tid):
        rows=list(csv.reader(io.StringIO(bundle.read('tabfact/data/all_csv/'+tid).decode('utf-8'),newline=''),delimiter='#'))
        result={'headers':rows[0],'rows':rows[1:]};TableState.from_table(result)
        return result
    identities={tid:identity(tid,table(tid)) for tid in official}
    # 先锁定本轮开始时的来源文件清单，不让本次产物反向进入自身排除表。
    names=subprocess.check_output(['rg','--files','--no-ignore','runs','-g','samples.jsonl','-g','samples.json',
        '-g','source-samples.jsonl','-g','sources.jsonl','-g','chapter3-dev60.jsonl'],cwd=workspace,text=True).splitlines()
    blocked=[];input_files={};counts=Counter();unresolved=[]
    for name in sorted(names):
        path=workspace/name;data=path.read_text(encoding='utf-8-sig')
        value=[json.loads(s) for s in data.splitlines() if s.strip()] if path.suffix=='.jsonl' else json.loads(data)
        records=list(normalized_rows(value))
        input_files[Path(name).as_posix()]={'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'identity_records':len(records)}
        for record in records:
            ds=record['dataset'];uid=str(record['id']);tid=record.get('table_id')
            if tid is None and ds=='tabfact' and ':' in uid:tid=uid.rsplit(':',1)[0]
            ident=None
            if isinstance(record.get('table'),dict) and {'headers','rows'}<=set(record['table']):
                ident=identity(tid or '',record['table'])
            elif ds=='tabfact' and tid in identities:ident=identities[tid]
            else:unresolved.append({'file':Path(name).as_posix(),'dataset':ds,'id':uid,'table_id':tid})
            blocked.append({'dataset':ds,'id':uid,**(ident or {'table_id':tid,'structure':None,'cell_bag':None})})
            counts[ds]+=1
    # 去重只压缩注册表；raw记录计数独立保留，不能当训练样本数量。
    unique={digest(r):r for r in blocked};registry=list(unique.values())
    if not isinstance(seed,str) or not seed.strip():raise ValueError('Explicit nonempty selection seed required')
    selected,selection=select_ids({tid:len(v[0]) for tid,v in official.items()},identities,registry,count=100,seed=seed)
    samples=[];table_sha={}
    for uid in selected:
        tid,index=uid.rsplit(':',1);index=int(index);questions,labels,caption=official[tid]
        if len(questions)!=len(labels):raise ValueError('Official label count mismatch')
        cells=table(tid)
        samples.append(example('tabfact','train',uid,tid,cells['headers'],cells['rows'],questions[index],int(labels[index]),title=caption))
        table_sha[tid]=hashlib.sha256(bundle.read('tabfact/data/all_csv/'+tid)).hexdigest()
    # 原QA训练来源明确单列，比笼统“研究未用”更强；逐题和三种表身份均应零重叠。
    qa_path=workspace/'runs/accuracy-qa-scale-4096-20261115/frozen-inputs/tabfact/source-samples.jsonl'
    qa=[json.loads(s) for s in qa_path.read_text(encoding='utf-8').splitlines() if s.strip()]
    expected=json.loads(pool.read_text(encoding='utf-8'))['sources_hash']
    if len(qa)!=4096 or digest(qa)!=expected:raise ValueError('Retained QA training source identity changed')
    qa_ident=[identity(s['table_id'],s['table']) for s in qa]
    overlaps={k:len({identities[s['table_id']][k] for s in samples}&{q[k] for q in qa_ident})
              for k in ('table_id','structure','cell_bag')}
    overlaps['question_id']=len({s['id'] for s in samples}&{s['id'] for s in qa})
    if any(overlaps.values()):raise ValueError('Retained QA training overlap')
    report={'dataset':'tabfact','official_train_questions':sum(len(v[0]) for v in official.values()),
        'official_train_tables':len(official),'selected':100,'selected_tables':len({s['table_id'] for s in samples}),
        'selection':selection,'raw_registry_records':len(blocked),'unique_registry_records':len(registry),
        'registry_counts_by_dataset':dict(counts),'unresolved_identity_records':len(unresolved),
        'source_files':input_files,'official_archive_sha256':metadata['sha256'],
        'official_train_json_sha256':hashlib.sha256(source_bytes).hexdigest(),'selected_table_sha256':table_sha,
        'samples_hash':digest(samples),'qa_training_overlap':overlaps,
        'all_historical_weight_exposure_excluded':False,
        'limits':'Known normalized source artifacts scanned; pretrained model exposure and unindexed historical sources not proven absent. Official train authenticity verified; no claim of full dev/test content census.',
        'real_model_calls':0,'token_budget_checked':False,'training_started':False}
    output.mkdir(parents=True)
    for name,value in [('samples',samples),('blocked-identities',registry),('unresolved-identities',unresolved),('report',report)]:
        (output/f'{name}.json').write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:report[k] for k in ('official_train_questions','official_train_tables','selected','selected_tables',
        'selection','raw_registry_records','unique_registry_records','unresolved_identity_records','qa_training_overlap','samples_hash')},ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--seed',default=SEED)
    args=parser.parse_args();prepare(Path(__file__).resolve().parents[1],args.output,seed=args.seed)

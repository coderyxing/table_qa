"""在组别结果之前固定第四章共同训练来源，不复用L4成功筛选池。

仅按身份排除评测表、既有研究题，再按固定哈希选择；训练表可复用，
但明确报告表重叠，不能宣称全新表泛化。此阶段只认证已准备manifest，
尚需在原始Parquet上重新核对指纹及实际输入预算，不创建监督或启动模型。
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess

from tableqa.data import digest, read_jsonl

SEED='chapter4-common-official-train-before-arms-20261202'
FIELDS={'dataset','split','id','table_id','table_fingerprint'}


def select_ids(identities,used_ids,*,count=100,seed=SEED):
    """接口只接受身份字段；题面、答案、长度和模型结果无法进入排名。"""
    if type(count) is not int or count<1 or not isinstance(seed,str) or not seed:
        raise ValueError('Explicit count and seed required')
    seen=set();tables={};train=[];blocked_tables=set();blocked_fp=set()
    counts=Counter()
    for row in identities:
        if (set(row)!=FIELDS or row['dataset']!='databench' or row['split'] not in ('train','validation','test') or
                any(not isinstance(row[k],str) or not row[k] for k in FIELDS)):
            raise ValueError('Exact canonical DataBench identity fields required')
        if row['id'] in seen:raise ValueError('Duplicate official question identity')
        seen.add(row['id']);tid=row['table_id'];fp=row['table_fingerprint']
        if tid in tables and tables[tid]!=fp:raise ValueError('One table ID has conflicting fingerprints')
        tables[tid]=fp;counts[row['split']]+=1
        if row['split']=='train':train.append(row)
        else:blocked_tables.add(tid);blocked_fp.add(fp)
    eligible=[];excluded=Counter()
    for row in train:
        reasons=[]
        if row['table_id'] in blocked_tables:reasons.append('evaluation_table_id')
        if row['table_fingerprint'] in blocked_fp:reasons.append('evaluation_table_fingerprint')
        if row['id'] in used_ids:reasons.append('prior_research_question_id')
        if reasons:excluded.update(reasons)
        else:eligible.append(row['id'])
    eligible.sort(key=lambda uid:(digest([seed,'databench',uid]),uid))
    if len(eligible)<count:raise ValueError('Insufficient unused training questions; do not relax isolation')
    return eligible[:count],{'official_split_counts':dict(counts),'eligible_train_questions':len(eligible),
        'excluded_question_reasons':dict(excluded),'seed':seed,
        'question_answer_length_or_group_result_used_for_ranking':False}


def source_identities(value):
    """只登记已知规范样本，跳过模型消息／预测；不将官方全集当已使用题。"""
    if isinstance(value,list):
        for child in value:yield from source_identities(child)
    elif isinstance(value,dict):
        if value.get('dataset')=='databench' and 'id' in value:
            yield {k:value[k] for k in FIELDS if k in value}
            return
        for key,child in value.items():
            if key not in {'question','reference','table','messages','generation_trace','predictions'}:
                yield from source_identities(child)


def prepare(workspace,inputs,output):
    if output.exists():raise FileExistsError(output)
    manifest=json.loads((inputs/'files-sha256.json').read_text())
    for name,expected in manifest.items():
        if hashlib.sha256((inputs/name).read_bytes()).hexdigest()!=expected:raise ValueError('Input SHA changed: '+name)
    report=json.loads((inputs/'report.json').read_text());data=read_jsonl(inputs/'train.jsonl')
    if digest(data)!=report['official_train_logical_hash']:raise ValueError('Official normalized train changed')
    if digest(data)!='d19271deff11a7906ab46e257f9392d91235201637eea0c0dfd50a18f81fb2d5':
        raise ValueError('Original pinned DataBench train required')
    identities=json.loads((inputs/'identities.json').read_text())
    train_identities={r['id']:r for r in identities if r['split']=='train'}
    if len(train_identities)!=len(data) or any(
            {k:s[k] for k in FIELDS}!=train_identities.get(s['id']) for s in data):
        raise ValueError('Official train identities differ')
    # --no-ignore确保忽略目录中的既有样本也纳入登记；不扫描官方train全集文件。
    names=subprocess.check_output(['rg','--files','--no-ignore','runs','-g','samples.jsonl','-g','samples.json',
        '-g','source-samples.jsonl','-g','sources.jsonl'],cwd=workspace,text=True).splitlines()
    registry=[];files={}
    for name in sorted(names):
        path=workspace/name;text=path.read_text(encoding='utf-8-sig')
        value=[json.loads(line) for line in text.splitlines() if line.strip()] if path.suffix=='.jsonl' else json.loads(text)
        rows=list(source_identities(value))
        if rows:
            files[Path(name).as_posix()]={'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'identity_records':len(rows)}
            registry.extend(rows)
    used={str(r['id']) for r in registry}
    selected,selection=select_ids(identities,used)
    lookup={s['id']:s for s in data};samples=[lookup[uid] for uid in selected]
    old_tables={r['table_id'] for r in registry if r.get('split')=='train' and r.get('table_id')}
    value={'method':'chapter4-common-train-identity-selection-v1','selection':selection,'selected':100,
        'selected_tables':len({s['table_id'] for s in samples}),'samples_hash':digest(samples),
        'historical_source_files':files,'raw_historical_identity_records':len(registry),
        'unique_historical_question_ids':len(used),'selected_prior_question_overlap':len(set(selected)&used),
        'selected_prior_training_table_overlap':len({s['table_id'] for s in samples}&old_tables),
        'identity_inputs_sha256':manifest,'raw_parquet_fingerprints_reverified':False,
        'token_budget_checked':False,'group_outcomes_used_for_selection':False,
        'new_model_calls':0,'weight_training':False,'training_records_created':0,'automatic_adoption':False,
        'limits':'Known normalized source files; training tables may recur. Raw Parquet fingerprints and actual stage budgets still require independent preflight.'}
    output.mkdir(parents=True)
    for name,body in [('samples',samples),('report',value),('historical-identities',registry),('official-identities',identities)]:
        (output/(name+'.json')).write_text(json.dumps(body,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:value[k] for k in ('selected','selected_tables','samples_hash','selection',
        'raw_historical_identity_records','unique_historical_question_ids','selected_prior_question_overlap',
        'selected_prior_training_table_overlap','raw_parquet_fingerprints_reverified')},ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();prepare(Path(__file__).resolve().parents[1],args.inputs,args.output)

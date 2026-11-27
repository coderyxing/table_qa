"""门槛通过后的训练入口：冻结来源、导出审核包、构建记录、训练与检查点评测。

本入口不会替标注者填写审核。S1/S2 必须具备绑定哈希的条件审核；FeTaQA
还要求两位独立真人。未达到70%试采门槛时禁止扩大采集及链模型训练。
"""
import argparse
from copy import deepcopy
from pathlib import Path
import json
from collections import Counter

from tableqa.accuracy import ARMS, answer, direct_preparation, method_spec
from tableqa.accuracy_training import make_records, review_identity, pilot_gate, preflight_record
from tableqa.data import digest, read_jsonl, write_jsonl, table_fingerprint
from tableqa.models import make_model
from tableqa.training import train, encode_record, prepare_training_data
from scripts.run_accuracy_study import cfg, checked_samples, read_preparation, source_hash
from scripts.run_representation_study import save, load, filename


def freeze(args):
    """仅通过确认集的数据集可试采；先冻结全部尝试来源，pilot为其前100题。"""
    adoption=load(args.confirmation/'adoption.json')
    if adoption.get('eligible_for_training_pilot') is not True:raise ValueError('No confirmed gain: stop collection')
    samples=read_jsonl(args.candidates)
    if len({(s['dataset'],s['id']) for s in samples})!=len(samples):raise ValueError('Duplicate train IDs')
    if any(s['split']!='train' for s in samples):raise ValueError('Training candidates only')
    ds=adoption['dataset']
    if any(s['dataset']!=ds for s in samples):raise ValueError('Train datasets independently')
    excluded=[]
    for folder in [args.confirmation,args.development]:excluded+=read_jsonl(folder/'samples.jsonl')
    fps={table_fingerprint(s['table']) for s in excluded};tids={s['table_id'] for s in excluded}
    eligible=[s for s in samples if s['table_id'] not in tids and table_fingerprint(s['table']) not in fps]
    eligible.sort(key=lambda s:digest([2054,s['dataset'],s['table_id'],s['id']]))
    n=1000 if ds=='wikitq' else 500
    if len(eligible)<n:raise ValueError('Insufficient isolated training candidates')
    selected=eligible[:n]
    if (args.root/'protocol.json').exists():raise ValueError('Preserve existing training freeze')
    p=load(args.confirmation/'protocol.json')
    p.update(phase='training',variants=[adoption['candidate']],n=n,samples_hash=digest(selected),
             adoption_hash=digest(adoption),source_hash=source_hash(),pilot_n=100,
             dataset=ds,training_approved=False)
    save(args.root/'protocol.json',p)
    write_jsonl(args.root/'all-sources.jsonl',selected)
    write_jsonl(args.root/'samples.jsonl',selected[:100])
    p.update(n=100,samples_hash=digest(selected[:100]))
    save(args.root/'protocol.json',p)


def expand(args):
    """扩大使用新目录；将百题原输出完整引用并重绑定，绝不重复计成新来源。"""
    gate=load(args.root/'pilot-gate.json')
    if gate.get('expansion_allowed') is not True:raise ValueError('Pilot is below quality threshold')
    if args.output.exists():raise ValueError('Expansion needs a new output directory')
    p=load(args.root/'protocol.json');samples=read_jsonl(args.root/'all-sources.jsonl')
    p.update(n=len(samples),samples_hash=digest(samples),phase='training-expanded',
             pilot_gate_hash=digest(gate),pilot_root=str(args.root))
    save(args.output/'protocol.json',p);write_jsonl(args.output/'samples.jsonl',samples)
    write_jsonl(args.output/'all-sources.jsonl',samples)
    save(args.output/'approved-pilot-gate.json',gate)
    # 不复制成“新实测”；完整题可在独立扩大量中重新运行并保持尝试身份唯一。
    save(args.output/'source-accounting.json',{'n':len(samples),'includes_pilot':100,
          'distinct_sources':len({(s['dataset'],s['id']) for s in samples}),
          'warning':'Pilot and expansion counts must not be added as different questions'})


def review_packet(root,variant):
    """导出全部尝试，包括失败；不把空白审核或答案匹配自动当成通过。"""
    _,samples=checked_samples(root)
    predictions=read_jsonl(root/variant/'predictions.jsonl')
    packet=[]
    for i,(s,pred) in enumerate(zip(samples,predictions)):
        prep=read_preparation(root,i,s,variant)
        packet.append({**review_identity(s,prep,pred),'question':s['question'],'table':s['table'],
              'operations':prep['operation_chain'],'answer':pred['answer'],'reference':s['reference'],
              'decision':None,'conditions_checked':False,'reviewers':[],
              'reference_visible':True,'purpose':'training source semantic approval, not blind model evaluation'})
    write_jsonl(root/'training-review-template.jsonl',packet)


def records(args):
    """同来源三组都构建成功才计合格题；缺失审核明确计入未合格。"""
    p,samples=checked_samples(args.root);v=p['variants'][0]
    predictions=read_jsonl(args.root/v/'predictions.jsonl')
    reviews=read_jsonl(args.reviews) if args.reviews else []
    index={(r['dataset'],r['id']):r for r in reviews}
    if len(index)!=len(reviews):raise ValueError('Duplicate reviews')
    # WTQ采用已经绑定的官方评分；TabFact也使用对应逐题标签判分。
    scores={}
    if p['dataset']=='wikitq':
        report=load(args.root/v/'official'/'scores.json')
        if report['predictions_structured_sha256']!=digest(sorted(predictions,key=lambda r:(r['dataset'],r['id']))):
            raise ValueError('Official scores not bound to this prediction set')
        scores={r['id']:r['score'] for r in report['scores']}
    elif p['dataset']=='tabfact':
        from tableqa.evaluation import diagnostic_score
        scores={s['id']:diagnostic_score(r,s) for s,r in zip(samples,predictions)}
    outputs={g:[] for g in ['S0','S1','S2']};audit=[];qualified=0;outcomes=Counter()
    for i,(s,pred) in enumerate(zip(samples,predictions)):
        prep=read_preparation(args.root,i,s,v)
        try:
            rows={g:make_records(s,prep,pred,index.get((s['dataset'],s['id'])),cfg(),v,g,scores.get(s['id']))
                  for g in outputs}
        except ValueError as exc:
            code=getattr(exc,'code','record_or_replay_failed')
            outcomes[code]+=1
            audit.append({'dataset':s['dataset'],'id':s['id'],'qualified':False,
                          'reason':str(exc),'reason_code':code})
            continue
        qualified+=1
        outcomes['qualified']+=1
        audit.append({'dataset':s['dataset'],'id':s['id'],'qualified':True,'reason_code':'qualified'})
        for g in outputs:outputs[g]+=rows[g]
    if len(samples)==100:
        pending=sum(outcomes[k] for k in ['review_missing','review_stale','review_incomplete','human_review_missing'])
        gate=pilot_gate(len(samples),qualified,args.verified,pending_review=pending)
    else:
        prior=load(args.root/'approved-pilot-gate.json')
        gate={'qualified_distinct_sources':qualified,'attempted_distinct_sources':len(samples),
              'qualified_rate':qualified/len(samples),'expansion_allowed':prior.get('expansion_allowed') is True and args.verified,
              'pilot_gate_hash':digest(prior),'independent_verified':args.verified}
    gate['source_outcomes']=dict(outcomes)
    for g,rows in outputs.items():write_jsonl(args.root/g/'records.jsonl',rows)
    write_jsonl(args.root/'training-source-audit.jsonl',audit)
    save(args.root/'pilot-gate.json',gate)


def preflight_and_configs(args):
    """真tokenizer检查全部目标，不截断；三个种子、三个适配器配置分开保存。"""
    from transformers import AutoTokenizer
    p=load(args.root/'protocol.json');gate=load(args.root/'pilot-gate.json')
    if gate.get('expansion_allowed') is not True:raise ValueError('Pilot quality gate has not passed')
    model=p['qa_model']['model'];tokenizer=AutoTokenizer.from_pretrained(model,local_files_only=True)
    base=load(Path('configs/student_train.json'))
    encoded={};original={}
    for g in ['S0','S1','S2']:
        rows=read_jsonl(args.root/g/'records.jsonl')
        encoded[g]=[preflight_record(row,tokenizer) for row in rows]
        original[g]=rows
        if not rows:raise ValueError('No approved records')
        for seed in [42,43,44]:
            config=dict(base,model=model,seed=seed,max_epochs=3,save_total_limit=3,
                        training_method_hash=rows[0]['training_method_hash'],sampling_policy='coverage')
            _,stats=prepare_training_data(config,rows,tokenizer)
            save(args.root/g/f'train-seed{seed}.json',config)
            save(args.root/g/f'same-source-budget-seed{seed}.json',stats)
    # 近似token对照允许重复来源，完整保留每条原记录；与同来源对照分别命名。
    target=2*max(sum(sum(t!=-100 for t in row['labels']) for row in encoded[g]) for g in encoded)
    for seed in [42,43,44]:
        schedules={};totals={}
        for g in original:
            rows=original[g];lengths=[sum(t!=-100 for t in e['labels']) for e in encoded[g]]
            cursor=0;scheduled=[];total=0
            while total<target or len(scheduled)<len(rows):
                # 以完整有效批次补齐；S1/S2原记录成对排列，保持两类数量相等。
                for _ in range(16):
                    at=cursor%len(rows);scheduled.append(rows[at]);total+=lengths[at];cursor+=1
            schedules[g]=scheduled;totals[g]=total
        if (max(totals.values())-min(totals.values()))/min(totals.values())>.05:
            raise ValueError('Token-matched schedules differ by more than preregistered 5%')
        for g,scheduled in schedules.items():
            destination=args.root/g/'token-matched';write_jsonl(destination/f'records-seed{seed}.jsonl',scheduled)
            config=dict(base,model=model,seed=seed,max_epochs=3,save_total_limit=3,
                 training_method_hash=scheduled[0]['training_method_hash'],sampling_policy='frozen',
                 frozen_records_sha256=digest(scheduled),frozen_supervised_tokens_per_epoch=totals[g])
            _,stats=prepare_training_data(config,scheduled,tokenizer)
            save(destination/f'train-seed{seed}.json',config)
            save(destination/f'budget-seed{seed}.json',stats)
    save(args.root/'tokenizer-preflight.json',{'passed':True,'no_truncation':True,'groups':['S0','S1','S2']})


def train_group(args):
    """种子42闭环验收前不启动其它种子；输出目录不可覆盖。"""
    if args.seed!=42 and not (args.root/'seed42-acceptance.json').exists():
        raise ValueError('Verify seed42 training/inference closure before other seeds')
    folder=args.root/args.group
    if args.regime=='token_matched':folder=folder/'token-matched'
    c=load(folder/f'train-seed{args.seed}.json')
    output=folder/f'seed{args.seed}'
    if output.exists():raise ValueError('Preserve previous checkpoint directory')
    records_path=(folder/f'records-seed{args.seed}.jsonl' if args.regime=='token_matched' else folder/'records.jsonl')
    result=train(c,read_jsonl(records_path),output)
    save(output/'training-summary.json',result)


def student(args):
    """每个epoch检查点在原开发集推理；确认集禁止用于选择学生检查点。"""
    p,samples=checked_samples(args.development)
    if p['phase']!='development':raise ValueError('Student checkpoint selection uses original dev only')
    training=load(args.root/'protocol.json');v=training['variants'][0]
    if args.output.exists():raise ValueError('Preserve student evaluation')
    config=dict(p['qa_model'],adapter=str(args.adapter))
    model=make_model(config);outputs=[]
    from tableqa.accuracy import prepare
    for s in samples:
        prep=(direct_preparation(s) if args.group=='S0' else prepare(s,model,cfg(),v))
        pred=answer(s,prep,model,cfg(),v)
        outputs.append(pred)
        write_jsonl(args.output,outputs)
    save(args.output.with_suffix('.meta.json'),{'group':args.group,'model':config,
         'samples_hash':digest(samples),'method_hash':digest(method_spec(v,cfg())),
         'selection_set':'original development; confirmation not accessed'})


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('phase',choices=['freeze','expand','review','records','configs','train','student'])
    ap.add_argument('--root',type=Path,required=True)
    ap.add_argument('--confirmation',type=Path);ap.add_argument('--development',type=Path)
    ap.add_argument('--candidates',type=Path);ap.add_argument('--reviews',type=Path)
    ap.add_argument('--verified',action='store_true',help='Requires matching independent verification.json')
    ap.add_argument('--group',choices=['S0','S1','S2']);ap.add_argument('--seed',type=int,choices=[42,43,44],default=42)
    ap.add_argument('--regime',choices=['same_source','token_matched'],default='same_source')
    ap.add_argument('--adapter',type=Path);ap.add_argument('--output',type=Path)
    args=ap.parse_args()
    if args.verified:
        verify=load(args.root/'verification.json')
        if verify.get('passed') is not True or verify.get('source_hash')!=source_hash():
            raise ValueError('Independent verification artifact required')
    if args.phase=='freeze':freeze(args)
    elif args.phase=='expand':expand(args)
    elif args.phase=='review':review_packet(args.root,load(args.root/'protocol.json')['variants'][0])
    elif args.phase=='records':records(args)
    elif args.phase=='configs':preflight_and_configs(args)
    elif args.phase=='train':train_group(args)
    else:student(args)


if __name__=='__main__':main()

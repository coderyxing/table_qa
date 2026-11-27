"""第三章无摘要提分实验：导入、确认集冻结、推理、评分、独立重放与采用门槛。

所有模型输出按题原子保存并绑定样本、提示、配置与冻结源码。每个阶段独立
进程加载模型；仅开发集选择候选，确认集必须先登记候选再允许推理。
"""
import argparse
from collections import Counter
from copy import deepcopy
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from tableqa.accuracy import (ARMS, METHOD, VARIANTS, answer, diagnose, direct_preparation,
                             method_spec, prepare, select_confirmation)
from tableqa.data import adapt, digest, read_jsonl, table_fingerprint, write_jsonl
from tableqa.evaluation import diagnostic_score, paired_bootstrap, quantile
from tableqa.experiments import settings
from tableqa.models import make_model
from tableqa.operation_language import FOUR_TYPES
from tableqa.reporting import compare_freeform, freeform_metrics
from scripts.run_representation_study import filename, load, save
from scripts.verify_representation_study import Recorded, stable_equal, trace_equal, metric_equal


def cfg():
    """所有组使用同一操作预算和一次全题修复预算。"""
    return settings('A4', operation_protocol=FOUR_TYPES, compact=True, max_repairs=1)


def source_hash():
    """有冻结清单时先校验每个文件；本地开发入口也绑定全部研究源码。"""
    source = Path(__file__).resolve().parents[1]
    manifest = source / 'source-manifest.json'
    if manifest.exists():
        values = load(manifest)
        for name, sha in values.items():
            if hashlib.sha256((source/name).read_bytes()).hexdigest() != sha:
                raise ValueError('Frozen source changed: ' + name)
    else:
        values = {str(p.relative_to(source)).replace('\\','/'):
                  hashlib.sha256(p.read_bytes()).hexdigest()
                  for folder in ('tableqa','scripts','configs') for p in (source/folder).rglob('*')
                  if p.is_file() and p.suffix in {'.py','.json'}}
    return digest(values)


def binding(root, sample, variant, stage):
    """续跑只接受完全相同的源、模型角色和方法；失败也是一个完整题产物。"""
    protocol = load(root/'protocol.json')
    return {'sample': digest(sample), 'method': digest(method_spec(variant,cfg())),
            'protocol': digest(protocol), 'source': source_hash(), 'stage': stage}


def read_preparation(root, index, sample, variant):
    """A严格复用公共准备；其它组只能读取本组完整绑定的准备。"""
    if variant == 'direct':
        return direct_preparation(sample)
    owner = 'baseline' if variant in {'baseline','A'} else variant
    record = load(root/owner/'plan'/filename(index,sample))
    if record['sample_hash'] != digest(sample):
        raise ValueError('Preparation source mismatch')
    if 'binding' in record and record['binding'] != binding(root,sample,owner,'plan'):
        raise ValueError('Preparation method changed')
    return record['preparation']


def initialize(args):
    """从已验收旧实验导入完整三百题；不修改旧归档、原始输出及评分。"""
    policy = load(args.policy)
    source = source_hash()
    for dataset in ARMS:
        old = args.wikitq if dataset == 'wikitq' else args.extensions/dataset
        root = args.root/'development'/dataset
        if (root/'protocol.json').exists():
            raise ValueError('Preserve existing initialization')
        samples = read_jsonl(old/'samples.jsonl')
        predictions = read_jsonl(old/(ARMS[dataset]+'-predictions.jsonl'))
        if [(s['dataset'],s['id']) for s in samples] != [(p['dataset'],p['id']) for p in predictions]:
            raise ValueError('Historical baseline coverage mismatch')
        protocol = {'method': METHOD, 'phase':'development', 'dataset':dataset, 'n':len(samples),
                    'samples_hash':digest(samples), 'source_hash':source, 'settings':asdict(cfg()),
                    'teacher_model':policy['teacher_model'], 'qa_model':policy['qa_model'],
                    'baseline_source':str(old), 'historical_baseline_hash':digest(predictions),
                    'variants':list(VARIANTS), 'test_accessed':False, 'training_approved':False}
        # 先核对旧模型配置，不能把不同模型的历史分数冒充相同基线。
        for role,key in [('teacher','teacher_model'),('qa','qa_model')]:
            if load(old/(role+'-config.json')) != policy[key]:
                raise ValueError('Historical model configuration differs: '+role)
        save(root/'protocol.json',protocol)
        write_jsonl(root/'samples.jsonl',samples)
        write_jsonl(root/'baseline'/'predictions.jsonl',predictions)
        for i,s in enumerate(samples):
            previous=load(old/'teacher'/filename(i,s))
            if previous['sample_hash'] != digest(s):raise ValueError('Historical source changed')
            save(root/'baseline'/'plan'/filename(i,s),
                 {'sample_hash':digest(s),'preparation':previous['preparation'],
                  'provenance':'imported historical verified baseline'})
        print(json.dumps({'initialized':dataset,'n':len(samples)}),flush=True)


def freeze_confirmation(args):
    """在选择候选前只冻结题目；不按token长度筛除，超限将计入确认集。"""
    for dataset in ARMS:
        dev = args.root/'development'/dataset
        root = args.root/'confirmation'/dataset
        if (root/'protocol.json').exists():raise ValueError('Confirmation already frozen')
        prior = read_jsonl(dev/'samples.jsonl')
        if dataset=='wikitq':
            raw=args.wtq_raw or args.wikitq/'raw'
            candidates=adapt('wikitq',raw/'data/random-split-1-dev.tsv','validation',raw)
            # 恢复训练表用于内容指纹交叉核验，而不只看表ID。
            training=adapt('wikitq',raw/'data/random-split-1-train.tsv','train',raw)
            train={'table_ids':sorted({s['table_id'] for s in training}),
                   'fingerprints':sorted({table_fingerprint(s['table']) for s in training})}
        else:
            candidates=read_jsonl(args.extensions/(dataset+'-candidates.jsonl'))
            train=load(args.extensions/(dataset+'-train-index.json'))
        samples=select_confirmation(candidates,prior,train)
        p=load(dev/'protocol.json')
        p.update(phase='confirmation',samples_hash=digest(samples),n=len(samples),
                 excluded_prior_hash=digest(prior),train_index_hash=digest(train),
                 selection='seed2053; one question per unseen table; exclude train/prior IDs and fingerprints; no answer/token filter',
                 variants=['baseline'])
        p.pop('historical_baseline_hash',None)
        p.pop('baseline_source',None)
        save(root/'protocol.json',p)
        write_jsonl(root/'samples.jsonl',samples)
        save(root/'isolation-audit.json',{'passed':True,'train_overlap':0,'prior_overlap':0,
             'samples_hash':digest(samples),'train_index_hash':digest(train),'prior_hash':digest(prior)})


def checked_samples(root):
    """每阶段都重算样本与源码身份，防止队列间修改配置。"""
    protocol=load(root/'protocol.json');samples=read_jsonl(root/'samples.jsonl')
    if digest(samples)!=protocol['samples_hash'] or source_hash()!=protocol['source_hash']:
        raise ValueError('Frozen samples or code changed')
    return protocol,samples


def infer(root, variants, stage):
    """分阶段加载一次后端；按题安全续跑，完整失败不悄悄重试。"""
    protocol,samples=checked_samples(root)
    if protocol['phase']=='confirmation':
        selection=load(root/'selection.json')
        if selection['source_hash']!=source_hash() or selection['confirmation_samples_hash']!=digest(samples):
            raise ValueError('Preregistered candidate no longer matches frozen source/sample set')
        if set(variants)-{'baseline',selection['candidate']}:
            raise ValueError('Confirmation only permits baseline and preregistered candidate')
    model_config=protocol['teacher_model' if stage=='plan' else 'qa_model']
    missing=[]
    for v in variants:
        if v not in VARIANTS:raise ValueError('Unknown variant')
        if stage=='plan' and (v in {'direct','A'} or (v=='baseline' and protocol['phase']=='development')):
            continue
        for i,s in enumerate(samples):
            path=root/v/stage/filename(i,s)
            expected=binding(root,s,v,stage)
            if path.exists():
                if load(path)['binding']!=expected:raise ValueError('Resume binding differs')
            else:missing.append((v,i,s,path,expected))
    if missing:
        model=make_model(model_config)
        # 合成预热与实际模型加载另存，不计入每题阶段耗时。
        warm=model.generate([{'role':'system','content':'Return a JSON object.'},
                             {'role':'user','content':'Return {"ready":true}.'}])
        save(root/('warmup-'+stage+'-'+digest(variants)[:8]+'.json'),warm)
        for v,i,s,path,expected in missing:
            value=(prepare(s,model,cfg(),v) if stage=='plan' else
                   answer(s,read_preparation(root,i,s,v),model,cfg(),v))
            save(path,{'sample_hash':digest(s),'binding':expected,
                       'preparation' if stage=='plan' else 'prediction':value})
            save(root/'progress.json',{'stage':stage,'variant':v,'index':i+1,'n':len(samples),'dataset':s['dataset']})
            print(json.dumps({'stage':stage,'variant':v,'completed_index':i+1,'dataset':s['dataset']}),flush=True)
    if stage=='qa':
        for v in variants:
            rows=[load(root/v/'qa'/filename(i,s))['prediction'] for i,s in enumerate(samples)]
            write_jsonl(root/v/'predictions.jsonl',rows)


def score(root,variant,samples,official):
    """WikiTQ必须使用作者评测算法；FeTaQA不把自动相似度称准确率。"""
    rows=read_jsonl(root/variant/'predictions.jsonl')
    if [(r['dataset'],r['id']) for r in rows]!=[(s['dataset'],s['id']) for s in samples]:
        raise ValueError('Exact prediction coverage required')
    if samples[0]['dataset']=='wikitq':
        destination=root/variant/'official'
        subprocess.run([sys.executable,'scripts/evaluate_wtq_official.py',str(root/'samples.jsonl'),
                        str(root/variant/'predictions.jsonl'),str(destination),
                        '--evaluator',str(official/'evaluator.py'), '--tagged',
                        str(official/'tagged/data' if (official/'tagged/data').exists() else official/'tagged')],check=True)
        result=load(destination/'scores.json');values=[r['score'] for r in result['scores']]
        return rows,{'accuracy':result['accuracy'],'official':result['metric']},values
    if samples[0]['dataset']=='tabfact':
        values=[diagnostic_score(r,s) for r,s in zip(rows,samples)]
        return rows,{'accuracy':sum(values)/len(values)},values
    return rows,freeform_metrics(rows,samples),None


def report(root,variants,official):
    """主指标用于开发选择；全部失败与未知成本保留，输出逐题诊断。"""
    p,samples=checked_samples(root)
    result={'phase':p['phase'],'dataset':p['dataset'],'n':len(samples),'arms':{},'paired':{},
            'human_factuality':None,'source_hash':source_hash(),'samples_hash':digest(samples)}
    scored={}
    for v in variants:
        rows,metrics,values=score(root,v,samples,official);scored[v]=(rows,values)
        costs={}
        for key in ['model_calls','input_tokens','output_tokens','model_seconds','total_seconds']:
            known=[r['metrics'][key] for r in rows if r['metrics'][key] is not None]
            costs[key]={'mean_all':sum(known)/len(rows) if len(known)==len(rows) else None,'known_n':len(known)}
        result['arms'][v]={'metrics':metrics,'qa_success':sum(r['status']=='ok' for r in rows),
            'cost':costs,'p50_stage_sum':quantile([r['metrics']['total_seconds'] for r in rows],.5),
            'p95_stage_sum':quantile([r['metrics']['total_seconds'] for r in rows],.95)}
        diagnostics=[diagnose(s,read_preparation(root,i,s,v),r,None if values is None else values[i])
                     for i,(s,r) in enumerate(zip(samples,rows))]
        write_jsonl(root/v/'diagnoses.jsonl',diagnostics)
        result['arms'][v]['diagnosis_counts']=dict(Counter(r['primary_error'] for r in diagnostics))
    if 'baseline' in scored:
        base,base_values=scored['baseline']
        for v in variants:
            if v=='baseline':continue
            rows,values=scored[v]
            result['paired'][v]=(compare_freeform(base,rows,samples,1000,2053) if base_values is None else
                                 paired_bootstrap(base_values,values,10000,2053))
    result['timing_scope']='sum of warm plan and QA stages; excludes model loading; failures included; not continuous service wall time'
    save(root/'report.json',result)
    return result


def preregister(root):
    """按开发主指标选候选；并列取较简单版本，冻结后不允许改名重选。"""
    for ds in ARMS:
        dev=root/'development'/ds;confirm=root/'confirmation'/ds
        if (confirm/'selection.json').exists():raise ValueError('Candidate already preregistered')
        r=load(dev/'report.json');verification=load(dev/'verification.json')
        if not verification['passed'] or verification['report_hash']!=digest(r):
            raise ValueError('Verify development results before preregistration')
        key='sacrebleu' if ds=='fetaqa' else 'accuracy'
        candidate=max(['A','AB','ABC'],key=lambda v:r['arms'][v]['metrics'][key])
        save(confirm/'selection.json',{'candidate':candidate,'development_report_hash':digest(r),
             'development_primary':r['arms'][candidate]['metrics'][key],
             'selection':'max development primary; ties A before AB before ABC; direct excluded',
             'source_hash':source_hash(),'confirmation_samples_hash':load(confirm/'protocol.json')['samples_hash']})


def adoption(root):
    """必须重放验收通过才进入训练；正点估计与显著改善分别表述。"""
    r=load(root/'report.json');s=load(root/'selection.json');v=s['candidate']
    verify=load(root/'verification.json')
    if not verify['passed'] or verify['report_hash']!=digest(r):raise ValueError('Independent verification required')
    isolation=load(root/'isolation-audit.json')
    if isolation.get('passed') is not True or isolation['samples_hash']!=r['samples_hash']:
        raise ValueError('Verified confirmation isolation required')
    key='sacrebleu' if r['dataset']=='fetaqa' else 'accuracy'
    d=r['arms'][v]['metrics'][key]-r['arms']['baseline']['metrics'][key]
    comparison=r['paired'][v]
    ci=comparison['metrics'][key]['ci95'] if key=='sacrebleu' else comparison['ci95']
    result={'dataset':r['dataset'],'candidate':v,'difference':d,'ci95':ci,
            'eligible_for_training_pilot':d>0,'reliable_gain':ci[0]>0,
            'semantic_review_required':True,'human_factuality':None,
            'decision':'pilot_allowed_pending_training_quality' if d>0 else 'stop_expansion_keep_baseline',
            'report_hash':digest(r),'selection_hash':digest(s)}
    save(root/'adoption.json',result)
    return result


def blind_packet(root,candidate):
    """盲审材料保留原表和题面，隐藏方法、分数、参考答案，答案顺序按哈希轮换。"""
    if candidate=='baseline':raise ValueError('Blind comparison needs two distinct arms')
    if any((root/name).exists() for name in ['blind-review-packet.jsonl','blind-review-private-mapping.jsonl']):
        raise ValueError('Preserve existing blind-review packet and labels; use a new directory')
    samples=read_jsonl(root/'samples.jsonl')
    arms={v:read_jsonl(root/v/'predictions.jsonl') for v in ['baseline',candidate]}
    expected=[(s['dataset'],s['id']) for s in samples]
    if len(set(expected))!=len(expected):raise ValueError('Duplicate blind-review sources')
    for name,rows in arms.items():
        if [(p['dataset'],p['id']) for p in rows]!=expected:
            raise ValueError('Blind-review prediction coverage/order differs: '+name)
    packet=[];mapping=[]
    for i,s in enumerate(samples):
        order=sorted(arms,key=lambda v:digest([2053,s['id'],v]))
        token=digest([s['dataset'],s['id']])[:16]
        # 标题是模型的实际可见证据，不能在审核时丢掉；不传官方参考答案。
        packet.append({'review_id':token,'question':s['question'],'table':s['table'],
            'table_title':s.get('title',''),'task':s['task'],
            'answers':{str(j):arms[v][i]['answer'] for j,v in enumerate(order)},
            'answer_status':{str(j):arms[v][i]['status'] for j,v in enumerate(order)},
            'criteria':['unsupported_facts','omission','numbers_units','entity_relations'],
            'human_labels':None})
        mapping.append({'review_id':token,'dataset':s['dataset'],'id':s['id'],
                        'sample_hash':digest(s),
                        'prediction_hashes':{str(j):digest(arms[v][i]) for j,v in enumerate(order)},
                        'preparation_hashes':{str(j):arms[v][i].get('common_preparation_hash') for j,v in enumerate(order)},
                        'private_arm_mapping':dict(enumerate(order))})
    write_jsonl(root/'blind-review-packet.jsonl',packet)
    write_jsonl(root/'blind-review-private-mapping.jsonl',mapping)


def verify(root,variants,official):
    """独立逐消息重建与真实tokenizer计数；不加载生成模型，不修改原预测。"""
    from transformers import AutoTokenizer
    p,samples=checked_samples(root)
    tt=AutoTokenizer.from_pretrained(p['teacher_model']['model'],local_files_only=True)
    qt=AutoTokenizer.from_pretrained(p['qa_model']['model'],local_files_only=True)
    count=0
    for v in variants:
        rows=read_jsonl(root/v/'predictions.jsonl')
        for i,(s,pred) in enumerate(zip(samples,rows)):
            prep=read_preparation(root,i,s,v)
            if v!='direct':
                replay=Recorded(prep['generation_trace'],tt,prep['failure'])
                owner='baseline' if v=='A' else v
                rebuilt=prepare(s,replay,cfg(),owner);replay.finished()
                stable_equal(rebuilt,prep,['status','failure','operations','operation_chain','trace','evidence'])
                trace_equal(rebuilt['generation_trace'],prep['generation_trace'])
                metric_equal(rebuilt['metrics'],prep['metrics'])
            replay=Recorded(pred['generation_trace'],qt,pred['failure'])
            rebuilt=answer(s,prep,replay,cfg(),v);replay.finished()
            stable_equal(rebuilt,pred,['status','failure','answer','initial_messages','common_preparation_hash'])
            trace_equal(rebuilt['generation_trace'],pred['generation_trace'])
            metric_equal(rebuilt['metrics'],pred['metrics']);count+=1
    before=load(root/'report.json');rebuilt=report(root,variants,official)
    if before!=rebuilt:raise ValueError('Report recomputation differs')
    save(root/'verification.json',{'passed':True,'predictions_replayed':count,'n':len(samples),
                                  'report_hash':digest(rebuilt),'source_hash':source_hash()})


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('phase',choices=['initialize','freeze-confirmation','plan','qa','report','verify','preregister','adopt','blind'])
    ap.add_argument('--root',type=Path,required=True)
    ap.add_argument('--variants',nargs='+',choices=VARIANTS,default=list(VARIANTS))
    ap.add_argument('--policy',type=Path,default=Path('configs/active_method.json'))
    ap.add_argument('--wikitq',type=Path)
    ap.add_argument('--extensions',type=Path)
    ap.add_argument('--wtq-raw',type=Path,help='Complete pinned WikiTQ raw checkout, including train tables')
    ap.add_argument('--official',type=Path)
    args=ap.parse_args()
    if args.phase=='initialize':initialize(args)
    elif args.phase=='freeze-confirmation':freeze_confirmation(args)
    elif args.phase in {'plan','qa'}:infer(args.root,args.variants,args.phase)
    elif args.phase=='report':report(args.root,args.variants,args.official)
    elif args.phase=='verify':verify(args.root,args.variants,args.official)
    elif args.phase=='preregister':preregister(args.root)
    elif args.phase=='adopt':print(json.dumps(adoption(args.root)),flush=True)
    else:blind_packet(args.root,args.variants[-1])


if __name__=='__main__':main()

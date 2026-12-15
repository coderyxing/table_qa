"""第三章新SFT方法：审核材料→五组记录→真实token预检→单卡训练。

示例：python -m scripts.run_domain_supervision packets --episodes ... --blocked ...
--root runs/domain-pilot。审核文件外部填写；不自动生成 human 签认。
所有新目录拒绝覆盖；训练前重新检查记录、审核绑定、隔离注册和源码清单。
"""
import argparse
import hashlib
import json
from pathlib import Path

from tableqa.data import digest,read_jsonl,write_jsonl,table_fingerprint
from tableqa.domain_supervision import (METHOD,GROUPS,make_packet,review_template,build_record,require,IsolationIndex)
from scripts.run_accuracy_study import cfg


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def load(path):return json.loads(path.read_text(encoding='utf-8'))
def save(path,value):path.write_text(json.dumps(value,indent=2,ensure_ascii=False),encoding='utf-8')
def source_manifest():
    root=Path(__file__).resolve().parents[1]
    return {p.relative_to(root).as_posix():sha(p) for directory in ['tableqa','scripts']
            for p in sorted((root/directory).rglob('*.py'))}


def packets(args):
    require(not args.root.exists(),'Existing packet directory; do not overwrite')
    episodes=read_jsonl(args.episodes);blocked=read_jsonl(args.blocked)
    official=read_jsonl(args.official_train)
    official_index={(s['dataset'],s['id']):s for s in official}
    require(bool(official) and len(official_index)==len(official) and all(s['split']=='train' for s in official),
            'Independent normalized official train corpus required')
    require(bool(blocked) and len(episodes)==args.attempts,'Exact registered attempts and held-out registry required')
    keys=[(e['sample']['dataset'],e['sample']['id']) for e in episodes]
    require(len(set(keys))==args.attempts and len({k[0] for k in keys})==1,'Independent unique dataset sources required')
    pilot_gate=None
    if args.attempts!=100:
        require(args.attempts==({'wikitq':1000,'tabfact':500}[keys[0][0]]) and args.pilot_root is not None,
                'Expansion requires the registered dataset size and successful pilot')
        pilot=load(args.pilot_root/'training-data/protocol.json')
        original=read_jsonl(args.pilot_root/'attempts.jsonl')
        require(pilot['training_ready'] is True and pilot['attempts']==100 and episodes[:100]==original,
                'Expansion must include exactly the original pilot attempts')
        budget=load(args.pilot_root/'training-data/preflight-B3-42.json')
        require(budget['common_sources']['common_source_gate_passed'] is True and
                budget['data_protocol_hash']==digest(pilot),'Successful actual-token common-source pilot required before expansion')
        pilot_gate=digest(pilot)
    require(all(e['sample']['split']=='train' for e in episodes),'All attempts must be train')
    require(any(b['dataset']==keys[0][0] and b.get('split') in {'validation','test'} for b in blocked),
            'Held-out registry must include evaluation identities for this dataset')
    index=IsolationIndex(blocked)
    rows=[];coverage=[]
    for episode in episodes:
        s=episode['sample']
        original=official_index.get((s['dataset'],s['id']))
        fields=['dataset','id','split','task','table_id','table','question','reference']
        require(original is not None and all(s.get(k)==original.get(k) for k in fields),'Attempt differs from official train source')
        index.check(s)
        try:
            packet=make_packet(s,episode['operations'],episode['conditions']);rows.append(packet)
            coverage.append({'dataset':s['dataset'],'id':s['id'],'status':'pending_human_review','packet_hash':packet['packet_hash']})
        except (ValueError,KeyError,TypeError) as exc:
            coverage.append({'dataset':s['dataset'],'id':s['id'],'status':'mechanical_or_declaration_failure','error':str(exc)})
    args.root.mkdir(parents=True)
    for name,values in [('packets',rows),('attempts',episodes),('held-out',blocked),('coverage',coverage),
                        ('reviewer-A',[review_template(r) for r in rows]),('reviewer-B',[review_template(r) for r in rows])]:
        write_jsonl(args.root/(name+'.jsonl'),values)
    save(args.root/'registration.json',{'method':METHOD,'attempted_sources':args.attempts,'dataset':keys[0][0],
          'source_hash':digest(episodes),'blocked_hash':digest(blocked),'mechanical_packets':len(rows),
          'human_approved':0,'selection':'existing frozen train attempt registry; no score/length selection',
          'official_source_file_sha256':sha(args.official_train),'official_source_records':len(official),
          'official_source_membership_verified':True,
          'successful_pilot_hash':pilot_gate,
          'authoritative_official_source_verification':'normalized corpus provenance inherited; exact membership checked here'})
    print(json.dumps({'attempts':args.attempts,'packets':len(rows),'human_approved':0,'training_started':False}))


def build(args):
    root=args.root;output=getattr(args,'output',None) or root/'training-data'
    require(not output.exists(),'Existing training-data directory')
    config=load(args.config)
    require(config['method']==METHOD,'Config method differs')
    from tableqa.domain_codec import FORMATS
    wire_format=config.get('domain_wire_format','full-v1')
    require(wire_format in FORMATS,'Unknown domain wire format')
    registration=load(root/'registration.json');packets=read_jsonl(root/'packets.jsonl');blocked=read_jsonl(root/'held-out.jsonl')
    require(registration.get('official_source_membership_verified') is True,'Official source membership not verified')
    require(registration['method']==METHOD and digest(blocked)==registration['blocked_hash'] and
            digest(read_jsonl(root/'attempts.jsonl'))==registration['source_hash'],'Registration changed')
    reviews=[]
    for name in ['reviewer-A','reviewer-B']:
        values=read_jsonl(root/(name+'.jsonl'));indexed={r['packet_hash']:r for r in values}
        require(len(indexed)==len(values) and set(indexed)=={p['packet_hash'] for p in packets},'Review file coverage differs')
        reviews.append(indexed)
    records={g:[] for g in GROUPS};coverage=[]
    index=IsolationIndex(blocked)
    for packet in packets:
        key=packet['packet_hash'];sample=packet['payload']['sample']
        try:
            row={g:build_record(packet,[r[key] for r in reviews],cfg(),g,index,wire_format=wire_format) for g in GROUPS}
            for g in GROUPS:records[g].append(row[g])
            coverage.append({'dataset':sample['dataset'],'id':sample['id'],'status':'approved_pair'})
        except (ValueError,KeyError,TypeError) as exc:
            coverage.append({'dataset':sample['dataset'],'id':sample['id'],'status':'not_approved','error':str(exc)})
    output.mkdir()
    for g in GROUPS:write_jsonl(output/(g+'.jsonl'),records[g])
    write_jsonl(output/'held-out.jsonl',blocked);write_jsonl(output/'approval-coverage.jsonl',coverage)
    count=len(records['B0'])
    save(output/'config.json',config)
    protocol={'method':METHOD,'attempts':registration['attempted_sources'],'approved_pairs':count,
              'semantic_yield':count/registration['attempted_sources'],
              'training_ready':count>=70 if registration['attempted_sources']==100 else bool(registration['successful_pilot_hash']) and count>0,
              'official_source_corpus_sha256':registration['official_source_file_sha256'],
              'records_sha256':{g:sha(output/(g+'.jsonl')) for g in GROUPS},
              'blocked_sha256':sha(output/'held-out.jsonl'),'config_sha256':sha(output/'config.json'),
              'source_manifest':source_manifest(),'default_changed':False,'formal_test':False}
    if wire_format!='full-v1':protocol['domain_wire_format']=wire_format
    save(output/'protocol.json',protocol)
    print(json.dumps({k:protocol[k] for k in ['approved_pairs','semantic_yield','training_ready']}))


def checked(root,group):
    p=load(root/'protocol.json');config=load(root/'config.json')
    require(p['method']==METHOD and p['source_manifest']==source_manifest(),'Frozen source/method differs')
    require(sha(root/'config.json')==p['config_sha256'] and sha(root/'held-out.jsonl')==p['blocked_sha256'],'Config/registry changed')
    require(sha(root/(group+'.jsonl'))==p['records_sha256'][group],'Training records changed')
    return p,config,read_jsonl(root/(group+'.jsonl')),read_jsonl(root/'held-out.jsonl')


def run(args):
    from transformers import AutoTokenizer
    from tableqa.domain_training import prepare_data,train,common_sources
    p,config,records,blocked=checked(args.root,args.group)
    require(p['training_ready'] is True,'Semantic pilot yield below 70%; no training')
    config['seed']=args.seed
    tokenizer=AutoTokenizer.from_pretrained(args.tokenizer or config['model'],local_files_only=True)
    if tokenizer.chat_template is None:
        path=Path(args.tokenizer or config['model'])/'chat_template.jinja'
        require(path.exists(),'Saved chat template required');tokenizer.chat_template=path.read_text(encoding='utf-8')
    matrix={g:checked(args.root,g)[2] for g in GROUPS}
    filtered,common=common_sources(matrix,cfg(),tokenizer,blocked,p['attempts'])
    if args.phase=='preflight':
        if filtered[args.group]:
            _,report=prepare_data(filtered[args.group],cfg(),tokenizer,blocked,seed=args.seed,
                              supervised_token_budget=config.get('target_supervised_tokens'))
        else:report={'retained_unique_sources':0,'optimizer_steps_per_epoch':0,'positive_target_tokens':0,'negative_target_tokens':0}
        path=args.root/f'preflight-{args.group}-{args.seed}.json'
        require(not path.exists(),'Existing preflight proof; inspect before rerunning')
        save(path,dict(report,common_sources=common,data_protocol_hash=digest(p),model_loaded=False,training_started=False))
        print(json.dumps({k:report[k] for k in ['retained_unique_sources','optimizer_steps_per_epoch','positive_target_tokens','negative_target_tokens']}))
    else:
        require(args.tokenizer is None,'Training must use actual base-model tokenizer')
        train(records,cfg(),tokenizer,blocked,config,args.root/'models'/args.group/f'seed-{args.seed}',matrix=matrix,attempts=p['attempts'])


def evaluate(args):
    """只允许登记的原开发题；用同一学生适配器规划及QA，不接教师和正式test。"""
    import os
    import subprocess
    import sys
    import torch
    from tableqa.domain_pipeline import prepare,answer
    from tableqa.domain_supervision import public
    from tableqa.models import make_model
    from tableqa.evaluation import diagnostic_score
    require(torch.cuda.is_available() and torch.cuda.device_count()==1,'Exactly one visible CUDA GPU required')
    p,config,records,blocked=checked(args.root,args.group)
    require(p['training_ready'] is True,'Training source pilot not qualified')
    samples=read_jsonl(args.samples)
    require(len(samples)==100 and len({(s['dataset'],s['id']) for s in samples})==100 and
            all(s['split']=='validation' for s in samples),'Exact original validation100 required')
    ds=records[0]['sample']['dataset']
    require(all(s['dataset']==ds for s in samples) and digest(samples)==config['development_samples_hashes'][ds],
            'Not registered original development; confirmation/test forbidden here')
    isolation=IsolationIndex([r['sample'] for r in records])
    for sample in samples:isolation.check(sample)
    checkpoint=args.checkpoint.resolve()
    require(checkpoint.is_relative_to((args.root/'models'/args.group/f'seed-{args.seed}').resolve()),'Checkpoint outside group/seed')
    verification=load(args.root/'models'/args.group/f'seed-{args.seed}'/'verification.json')
    require(verification['passed'] is True,'Training not verified')
    identity={name:sha(checkpoint/name) for name in ['adapter_model.safetensors','adapter_config.json']}
    require(verification['checkpoints'].get(checkpoint.name)==identity,'Checkpoint differs from training verification')
    output=args.output
    require(not output.exists(),'Existing evaluation; inspect original queue, do not regenerate')
    model_cfg={'backend':'local','model':config['model'],'adapter':str(checkpoint),'device_map':{'':0},
               'max_input_tokens':3584,'max_new_tokens':512,'seed':args.seed}
    protocol={'method':METHOD,'group':args.group,'seed':args.seed,'checkpoint_files':identity,
              'model':model_cfg,'samples_hash':digest(samples),'data_protocol_hash':digest(p),'phase':'original_development'}
    output.mkdir(parents=True);save(output/'protocol.json',protocol);write_jsonl(output/'samples.jsonl',samples)
    model=make_model(model_cfg);predictions=[]
    for i,sample in enumerate(samples):
        prepared=prepare(sample,model,cfg(),args.group,wire_format=config.get('domain_wire_format','full-v1'))
        prediction=answer(sample,prepared,model,cfg(),args.group,wire_format=config.get('domain_wire_format','full-v1'))
        save(output/f'case-{i:03}.json',{'binding':digest([protocol,sample]),'preparation':prepared,'prediction':prediction})
        predictions.append(prediction)
        save(output/'progress.json',{'completed':i+1,'attempted':100})
    write_jsonl(output/'predictions.jsonl',predictions)
    if ds=='wikitq':
        require(args.official is not None,'Official WTQ evaluator/tagged corpus required')
        env=dict(os.environ,PYTHONPATH=str(Path(__file__).resolve().parents[1])+os.pathsep+os.environ.get('PYTHONPATH',''))
        subprocess.run([sys.executable,'-B','-m','scripts.evaluate_wtq_official',str(output/'samples.jsonl'),
                        str(output/'predictions.jsonl'),str(output/'official'),'--evaluator',str(args.official/'evaluator.py'),
                        '--tagged',str(args.official/'tagged/data' if (args.official/'tagged/data').exists() else args.official/'tagged')],check=True,env=env)
        official=load(output/'official/scores.json');scores=[r['score'] for r in official['scores']]
    else:scores=[diagnostic_score(pred,sample) for pred,sample in zip(predictions,samples)]
    require({name:sha(checkpoint/name) for name in identity}==identity,'Checkpoint changed during evaluation')
    checked(args.root,args.group)
    save(output/'report.json',{'accuracy':sum(scores)/100,'scores':scores,'n':100,'phase':'original_development',
         'domain_audit_counts':{status:sum(r['domain_audit']['status']==status for r in predictions)
                                for status in ['matched','warning','upstream_failed','not_applicable']},
         'formal_test':False,'default_changed':False,'independent_replay':'pending'})


def verify(args):
    """CPU独立重建两阶段提示、执行和预算，再复算开发分数；不加载权重。"""
    import os
    import subprocess
    import sys
    from transformers import AutoTokenizer
    from tableqa.domain_pipeline import prepare,answer
    from tableqa.evaluation import diagnostic_score
    from scripts.verify_representation_study import Recorded,stable_equal,trace_equal,metric_equal
    output=args.output;protocol=load(output/'protocol.json');report=load(output/'report.json')
    data_protocol,config,_,_=checked(args.root,protocol['group'])
    samples=read_jsonl(output/'samples.jsonl');predictions=read_jsonl(output/'predictions.jsonl')
    require(len(samples)==len(predictions)==100 and digest(samples)==protocol['samples_hash'],'Evaluation coverage differs')
    require(digest(data_protocol)==protocol['data_protocol_hash'] and
            digest(samples)==config['development_samples_hashes'][samples[0]['dataset']],
            'Not the frozen original development protocol')
    require(protocol['phase']=='original_development','Only registered development verification here')
    tokpath=args.tokenizer or protocol['model']['model']
    tokenizer=AutoTokenizer.from_pretrained(tokpath,local_files_only=True)
    if tokenizer.chat_template is None:tokenizer.chat_template=(Path(tokpath)/'chat_template.jinja').read_text(encoding='utf-8')
    for i,(sample,prediction) in enumerate(zip(samples,predictions)):
        case=load(output/f'case-{i:03}.json');original=case['preparation']
        require(case['binding']==digest([protocol,sample]) and case['prediction']==prediction,'Actual case/prediction differs')
        recorded=Recorded(original['generation_trace'],tokenizer,original['failure'])
        rebuilt=prepare(sample,recorded,cfg(),protocol['group'],wire_format=config.get('domain_wire_format','full-v1'));recorded.finished()
        stable_equal(rebuilt,original,['operations','operation_chain','status','answer','evidence','trace','errors','failure',
                                      'domain_method','domain_group','domain_audit','inference_settings'])
        trace_equal(rebuilt['generation_trace'],original['generation_trace']);metric_equal(rebuilt['metrics'],original['metrics'])
        recorded=Recorded(prediction['generation_trace'],tokenizer,prediction['failure'])
        rebuilt=answer(sample,original,recorded,cfg(),protocol['group'],wire_format=config.get('domain_wire_format','full-v1'));recorded.finished()
        stable_equal(rebuilt,prediction,['status','answer','failure','initial_messages','common_preparation_hash','domain_audit'])
        trace_equal(rebuilt['generation_trace'],prediction['generation_trace']);metric_equal(rebuilt['metrics'],prediction['metrics'])
    if samples[0]['dataset']=='wikitq':
        require(args.official is not None,'Official WTQ evaluator/tagged corpus required')
        env=dict(os.environ,PYTHONPATH=str(Path(__file__).resolve().parents[1])+os.pathsep+os.environ.get('PYTHONPATH',''))
        subprocess.run([sys.executable,'-B','-m','scripts.evaluate_wtq_official',str(output/'samples.jsonl'),
            str(output/'predictions.jsonl'),str(output/'cpu-official'),'--evaluator',str(args.official/'evaluator.py'),
            '--tagged',str(args.official/'tagged/data' if (args.official/'tagged/data').exists() else args.official/'tagged')],check=True,env=env)
        scores=[r['score'] for r in load(output/'cpu-official/scores.json')['scores']]
    else:scores=[diagnostic_score(p,s) for p,s in zip(predictions,samples)]
    require(scores==report['scores'] and sum(scores)/100==report['accuracy'],'Recomputed score differs')
    save(output/'independent-replay.json',{'passed':True,'preparations_replayed':100,'answers_replayed':100,
         'accuracy':report['accuracy'],'report_hash':digest(report),'protocol_hash':digest(protocol),
         'predictions_hash':digest(predictions),'output_token_ids_verified':False,'new_generation':False,'weights_loaded':False})


def select(args):
    """仅按完整且已重放的原开发成绩选检查点；并列时取更早训练步。"""
    candidates=[];group=None;seed=None
    for output in args.evaluations:
        proof=load(output/'independent-replay.json');p=load(output/'protocol.json');r=load(output/'report.json')
        require(proof['passed'] is True and p['phase']=='original_development','Unverified or nondevelopment selection')
        require(proof['report_hash']==digest(r) and proof['protocol_hash']==digest(p) and
                proof['predictions_hash']==digest(read_jsonl(output/'predictions.jsonl')),'Evaluation changed after replay')
        checked(args.root,p['group'])
        if group is None:group,seed=p['group'],p['seed']
        require((group,seed)==(p['group'],p['seed']),'One group/seed checkpoint selection at a time')
        path=Path(p['model']['adapter']);name=path.name
        require(name.startswith('checkpoint-'),'Select actual epoch checkpoints, not final alias')
        from tableqa.domain_training import checkpoint_identity
        require(checkpoint_identity(path)==p['checkpoint_files'],'Checkpoint changed since evaluation')
        step=int(name.split('-')[-1]);candidates.append((r['accuracy'],-step,p))
    require(bool(candidates) and not args.output.exists(),'Candidates required and output must be new')
    chosen=max(candidates,key=lambda row:row[:2])[2]
    trained=load(args.root/'models'/group/f'seed-{seed}'/'verification.json')
    require({Path(row[2]['model']['adapter']).name for row in candidates}==
            {name for name in trained['checkpoints'] if name.startswith('checkpoint-')},
            'All completed epoch checkpoints must be evaluated; no subset selection')
    save(args.output,{'group':group,'seed':seed,'selected':chosen['model']['adapter'],
                     'checkpoint_files':chosen['checkpoint_files'],'selection':'original development accuracy; earlier step on tie',
                     'candidate_evaluations':[str(p) for p in args.evaluations],'formal_test':False,'default_changed':False})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='phase',required=True)
    packet=sub.add_parser('packets');packet.add_argument('--episodes',type=Path,required=True);packet.add_argument('--blocked',type=Path,required=True);packet.add_argument('--official-train',type=Path,required=True)
    packet.add_argument('--attempts',type=int,choices=[100,500,1000],default=100);packet.add_argument('--pilot-root',type=Path)
    build_parser=sub.add_parser('build');build_parser.add_argument('--config',type=Path,default=Path('configs/domain_contrastive_sft_v1.json'));build_parser.add_argument('--output',type=Path)
    for phase in ['preflight','train']:
        p=sub.add_parser(phase);p.add_argument('--group',choices=GROUPS,required=True);p.add_argument('--seed',type=int,choices=[42,43,44],default=42);p.add_argument('--tokenizer')
    ev=sub.add_parser('evaluate');ev.add_argument('--root',type=Path,required=True);ev.add_argument('--group',choices=GROUPS,required=True)
    ev.add_argument('--seed',type=int,choices=[42,43,44],default=42);ev.add_argument('--checkpoint',type=Path,required=True)
    ev.add_argument('--samples',type=Path,required=True);ev.add_argument('--output',type=Path,required=True);ev.add_argument('--official',type=Path)
    ve=sub.add_parser('verify');ve.add_argument('--root',type=Path,required=True);ve.add_argument('--output',type=Path,required=True)
    ve.add_argument('--tokenizer');ve.add_argument('--official',type=Path)
    se=sub.add_parser('select');se.add_argument('--root',type=Path,required=True);se.add_argument('--evaluations',type=Path,nargs='+',required=True);se.add_argument('--output',type=Path,required=True)
    for p in [packet,build_parser,*[sub.choices[n] for n in ['preflight','train']]]:p.add_argument('--root',type=Path,required=True)
    args=parser.parse_args()
    if args.phase=='packets':packets(args)
    elif args.phase=='build':build(args)
    elif args.phase=='evaluate':evaluate(args)
    elif args.phase=='verify':verify(args)
    elif args.phase=='select':select(args)
    else:run(args)


if __name__=='__main__':main()

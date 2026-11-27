"""CPU冻结原Wiki/Tab开发各100题的同方法固定QA验证，不读取确认/test。"""
import argparse
from pathlib import Path
import shutil

from tableqa.data import digest,read_jsonl
from tableqa.evidence_context import answer,messages,identity
from tableqa.accuracy_repair import qa_messages
from tableqa.representation import restored_rows
from tableqa.models import ReplayModel
from scripts.run_accuracy_study import cfg
from scripts.run_fixed_context_qa import load,save,sha,require


def main(workspace,output):
    from transformers import AutoTokenizer
    require(not output.exists(),'Preserve prior development freeze')
    training=workspace/'runs/source-context-pilot-ready-20261123'
    parent=load(training/'proposal.json')
    require(identity(cfg())==parent['candidate'],'Do not tune the validated candidate')
    cache=workspace/'runs/hitab-extension-20261117/qa-tokenizer'
    for n in ['tokenizer.json','tokenizer_config.json','vocab.json','merges.txt']:
        require(sha(cache/n)==parent['base_files'][n],'Tokenizer changed')
    tok=AutoTokenizer.from_pretrained(cache,local_files_only=True)
    samples=[];records=[];rows=[]
    for ds in ['wikitq','tabfact']:
        base=workspace/'runs/teacher-contract-v3b-20261116/final-verified'/ds
        source=read_jsonl(base/'samples.jsonl');predictions=read_jsonl(base/'baseline/predictions.jsonl')
        protocol=load(base/'protocol.json')
        require(protocol['qa_model']==parent['qa_models'][ds] and protocol['qa_adapter_hash']==parent['adapter_hashes'][ds],
                'Retained model or original baseline differs')
        plans=workspace/'runs/accuracy-repair-goal-20261113/completed-512-artifacts-20261115/development'/ds/'R2/plan'
        indexed={v['sample_hash']:v['preparation'] for v in [load(f) for f in plans.glob('*.json')]}
        require(len(source)==len(predictions)==len(indexed)==100,'Original100 coverage required')
        for s,q in zip(source,predictions):
            require(s['split']=='validation' and s['dataset']==ds and q['id']==s['id'],'Original source order differs')
            plan=indexed[digest(s)];require(q['common_preparation_hash']==digest(plan),'Original QA used another plan')
            r={'sample_hash':digest(s),'preparation':plan,'prediction':q}
            row={'dataset':ds,'id':s['id'],'prepared':plan['status']=='prepared'}
            if row['prepared']:
                retained=restored_rows(s,plan)
                require(qa_messages(s,retained,'template')==q['initial_messages'],'Original QA prompt differs')
                visible=messages(s,retained,'template')
                count=len(tok.apply_chat_template(visible,tokenize=True,add_generation_prompt=True))
                row.update(input_tokens=count,over3584=count>3584,messages_hash=digest(visible))
            fixture={'answer':['synthetic']} if s['task']=='short' else {'answer':0}
            v=answer(s,plan,ReplayModel([fixture]),cfg())
            require(v['status']==('ok' if row['prepared'] else 'failed'),'Synthetic QA boundary differs')
            samples.append(s);records.append(r);rows.append(row)
    output.mkdir(parents=True)
    save(output/'samples.json',samples);save(output/'baseline-records.json',records)
    manifest={}
    for folder in ['tableqa','scripts']:
        for f in sorted((workspace/folder).rglob('*.py')):
            n=f.relative_to(workspace).as_posix();target=output/'source'/n
            target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(f,target);manifest[n]=sha(target)
    save(output/'source/source-manifest.json',manifest)
    p={k:parent[k] for k in ['qa_models','base_files','adapter_hashes']}
    p.update(method='fixed-plan-full-source-context-original-development-v1',candidate=identity(cfg()),
        source_manifest_hash=digest(manifest),files={n:sha(output/n) for n in ['samples.json','baseline-records.json']},
        validated_train_proposal_hash=parent['proposal_hash'],new_teacher_calls=0,weight_training=False,
        confirmation_test_used=False,default_changed=False,
        max_new_qa_attempts=sum(2-r['preparation']['metrics']['repairs'] for r in records if r['preparation']['status']=='prepared'))
    p['proposal_hash']=digest(p);save(output/'proposal.json',p)
    report={'scope':'CPU original development preflight; synthetic closed loop only','n':200,'new_model_calls':0,
        'candidate_unchanged_from_training':True,'candidate_module_sha256':sha(workspace/'tableqa/evidence_context.py'),
        'max_qa_attempts':p['max_new_qa_attempts'],'groups':{ds:{'prepared':sum(v['prepared'] for v in rows if v['dataset']==ds),
        'input_max':max(v.get('input_tokens',0) for v in rows if v['dataset']==ds),
        'over3584':sum(v.get('over3584',False) for v in rows if v['dataset']==ds)} for ds in ['wikitq','tabfact']}}
    save(output/'cpu-preflight.json',report);save(output/'cpu-inputs.json',rows)
    print(p['proposal_hash'],report['groups'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--workspace',type=Path,default=Path('.'))
    parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    main(args.workspace.resolve(),args.output.resolve())

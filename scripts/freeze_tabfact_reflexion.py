"""新train100五配置冻结与真实token CPU预检；本入口绝不启动GPU。"""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import shutil

from tableqa.data import digest,read_jsonl,write_jsonl
from tableqa.fresh_training_sources import select_sources
from tableqa.models import ReplayModel
from tableqa.tabfact_reflexion import VARIANTS,spec
from scripts.run_fixed_context_qa import sha
from scripts.run_r2_training_pilot import pipeline


def freeze(output):
    from transformers import AutoTokenizer
    repo=Path(__file__).resolve().parents[1]
    if output.exists():raise ValueError('Preserve prior freeze')
    pool_dir=repo/'runs/accuracy-repair-goal-20261113/official-qa-pool-4096-v2-verified/tabfact'
    pool_path=pool_dir/'source-samples.jsonl';pool=read_jsonl(pool_path)
    pool_protocol=json.loads((pool_dir/'protocol.json').read_text(encoding='utf-8'))
    if len(pool)!=4096 or digest(pool)!=pool_protocol['sources_hash']:raise ValueError('Verified pool differs')
    blocked_paths=[repo/'runs/teacher-contract-v3b-20261116/final-verified/tabfact/samples.jsonl',
        repo/'runs/r2-training-pilot-ready-20261123/samples.json',
        repo/'runs/tabfact-reflexion-preflight-20261129/samples.jsonl']
    blocked=[]
    for p in blocked_paths:blocked.extend(json.loads(p.read_text(encoding='utf-8')) if p.suffix=='.json' else read_jsonl(p))
    samples,selection=select_sources(pool,blocked,count=100,seed='tabfact-five-strategy-train-20261130',dataset='tabfact')
    parent=json.loads((repo/'runs/r2-training-pilot-ready-20261123/proposal.json').read_text(encoding='utf-8'))
    toks={};token_files={}
    for role in ('teacher','qa'):
        folder=repo/'runs/hitab-extension-20261117'/('teacher-tokenizer' if role=='teacher' else 'qa-tokenizer')
        token_files[role]={n:sha(folder/n) for n in ('tokenizer.json','tokenizer_config.json','vocab.json','merges.txt')}
        if any(parent['model_files'][role][n]!=h for n,h in token_files[role].items()):raise ValueError('Tokenizer differs')
        toks[role]=AutoTokenizer.from_pretrained(folder,local_files_only=True)
    cases=[];proposals={}
    for arm in VARIANTS:
        proposal=deepcopy(parent);proposal.update(method='tabfact-reflexion-fewshot-train-pilot-v1',variant=arm)
        prep,qa,cfg=pipeline(proposal)
        arm_cases=[]
        for sample in samples:
            marker='CPU_ABSENT_'+digest(sample['id'])
            assert all(str(r[0]).casefold()!=marker.casefold() for r in sample['table']['rows'])
            ops=[{'op':'Select_key_rows','mode':'filter','column':'c0','cmp':'eq','value':marker,'type':'text'},
                 {'op':'Generate_key_rows_abstract'}]
            p=prep(sample,ReplayModel([{'operations':ops},{'operations':ops}]),cfg)
            q=qa(sample,p,ReplayModel([{'answer':0}]),cfg)
            if p['status']!='prepared' or q['status']!='ok':raise ValueError('CPU entry failed')
            phases=[]
            for e in p['generation_trace']+q['generation_trace']:
                ids=toks['qa' if e['phase']=='qa' else 'teacher'].apply_chat_template(e['messages'],tokenize=True,add_generation_prompt=True)
                phases.append({'phase':e['phase'],'messages_hash':digest(e['messages']),'ids_hash':digest(ids),'tokens':len(ids)})
            arm_cases.append({'arm':arm,'id':sample['id'],'phases':phases})
        counts=[r['phases'][0]['tokens'] for r in arm_cases];cases+=arm_cases
        proposal.update(samples_hash=digest(samples),groups={'tabfact':{'attempts':100,'n_tables':len({s['table_id'] for s in samples}),
            'first_input_max':max(counts),'first_input_over3584':sum(n>3584 for n in counts)}},
            models={**parent['models'],'qa':{'tabfact':parent['models']['qa']['tabfact']}},
            adapter_identities={'tabfact':parent['adapter_identities']['tabfact']},
            max_new_calls=100*(cfg.max_repairs+2),max_repairs_per_question=cfg.max_repairs,
            source_inputs={str(pool_path.relative_to(repo)):sha(pool_path)},strategy_spec=spec(cfg,arm),
            selection=selection,scope='new train100 five-strategy feasibility only; all seen by QA4096; no training/dev/test')
        proposal.pop('proposal_hash',None);proposals[arm]=proposal
    output.mkdir(parents=True);manifest={}
    for folder in ('tableqa','scripts','configs','tests'):
        for path in sorted((repo/folder).rglob('*')):
            if path.is_file() and path.suffix in ('.py','.json'):
                name=path.relative_to(repo).as_posix();dest=output/'source'/name;dest.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(path,dest);manifest[name]=sha(dest)
    write_jsonl(output/'cpu-cases.jsonl',cases)
    (output/'source/source-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    for arm,p in proposals.items():
        p['source_manifest_hash']=digest(manifest);p['proposal_hash']=digest(p)
        folder=output/arm;(folder/'source').mkdir(parents=True)
        (folder/'source/source-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
        for name,value in [('proposal.json',p),('samples.json',samples),('authorization.json',{'approved':True,'proposal_hash':p['proposal_hash'],
            'basis':'User requested reflection/fewshot continuation and broad bounded accuracy experiments','training':False})]:
            (folder/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    protocol={'method':'tabfact-five-strategy-train-v1','selection':selection,'samples_hash':digest(samples),
        'arm_proposals':{a:p['proposal_hash'] for a,p in proposals.items()},'cases_hash':digest(cases),
        'source_manifest_hash':digest(manifest),'blocked_inputs':{str(p.relative_to(repo)):sha(p) for p in blocked_paths},
        'canonical_pool_sha256':sha(pool_path),'canonical_pool_remote':'/memory/tableqa/runs/accuracy-qa-scale-4096-20261115/tabfact/source-samples.jsonl',
        'max_attempts':1800,'no_warmup':True,'weight_training':False,'dev_confirmation_test':False,
        'all_sources_seen_by_qa_training':True,'default_changed':False}
    protocol['protocol_hash']=digest(protocol)
    (output/'pair-protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'protocol':protocol['protocol_hash'],'selection':selection,'source_files':len(manifest),
        'first_inputs':{a:p['groups']['tabfact'] for a,p in proposals.items()},'new_generations':0},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);freeze(p.parse_args().output)

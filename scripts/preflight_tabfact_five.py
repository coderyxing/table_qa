"""服务器只做身份/来源/真实token检查，成功写凭证，绝不调用真实模型。"""
import argparse
import json
from pathlib import Path

from tableqa.data import digest,read_jsonl
from tableqa.models import ReplayModel
from tableqa.tabfact_reflexion import VARIANTS
from scripts.run_fixed_context_qa import sha
from scripts.run_r2_training_pilot import inputs,pipeline


def preflight(root):
    from transformers import AutoTokenizer
    protocol=json.loads((root/'pair-protocol.json').read_text())
    body=dict(protocol);expected=body.pop('protocol_hash')
    if digest(body)!=expected or protocol['max_attempts']!=1800:raise ValueError('Protocol differs')
    if (root/'server-preflight.json').exists():raise ValueError('Preserve previous preflight')
    pool_path=Path(protocol['canonical_pool_remote'])
    if sha(pool_path)!=protocol['canonical_pool_sha256']:raise ValueError('Verified canonical training pool changed')
    pool={s['id']:s for s in read_jsonl(pool_path)}
    cases=read_jsonl(root/'cpu-cases.jsonl')
    if digest(cases)!=protocol['cases_hash']:raise ValueError('CPU cases differ')
    proposals={a:inputs(root/a)[0] for a in VARIANTS};p=proposals['baseline'];toks={}
    for role in ('teacher','qa'):
        model=p['models']['teacher'] if role=='teacher' else p['models']['qa']['tabfact']
        for name,h in p['model_files'][role].items():
            if sha(Path(model['model'])/name)!=h:raise ValueError('Retained model differs: '+name)
        toks[role]=AutoTokenizer.from_pretrained(model['model'],local_files_only=True)
    adapter=Path(p['models']['qa']['tabfact']['adapter'])
    if digest({n:sha(adapter/n) for n in ('adapter_config.json','adapter_model.safetensors')})!=p['adapter_identities']['tabfact']:
        raise ValueError('Retained adapter differs')
    checked=0;canonical=None
    for arm in VARIANTS:
        proposal,samples=inputs(root/arm)
        if proposal['proposal_hash']!=protocol['arm_proposals'][arm]:raise ValueError('Wrong arm proposal')
        if canonical is None:canonical=samples
        if samples!=canonical or any(s!=pool.get(s['id']) for s in samples):raise ValueError('Canonical source mismatch')
        if any(proposal[k]!=p[k] for k in ('models','model_files','adapter_identities')):raise ValueError('Models differ')
        prep,qa,cfg=pipeline(proposal,root/arm)
        for sample in samples:
            marker='CPU_ABSENT_'+digest(sample['id'])
            ops=[{'op':'Select_key_rows','mode':'filter','column':'c0','cmp':'eq','value':marker,'type':'text'},
                 {'op':'Generate_key_rows_abstract'}]
            prepared=prep(sample,ReplayModel([{'operations':ops},{'operations':ops}]),cfg)
            prediction=qa(sample,prepared,ReplayModel([{'answer':0}]),cfg)
            if prepared['status']!='prepared' or prediction['status']!='ok':raise ValueError('CPU closure failed')
            actual=[]
            for e in prepared['generation_trace']+prediction['generation_trace']:
                ids=toks['qa' if e['phase']=='qa' else 'teacher'].apply_chat_template(e['messages'],tokenize=True,add_generation_prompt=True)
                actual.append({'phase':e['phase'],'messages_hash':digest(e['messages']),'ids_hash':digest(ids),'tokens':len(ids)})
            expected_case=next(c for c in cases if c['arm']==arm and c['id']==sample['id'])
            if actual!=expected_case['phases']:raise ValueError('CPU message/inputIDs differ')
            checked+=1
    result={'passed':True,'protocol_hash':expected,'source_configurations_checked':checked,
        'verified_canonical_pool_exact':True,'retained_weights_and_adapter_verified':True,
        'new_model_generations':0,'weight_training':False}
    (root/'server-preflight.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);preflight(p.parse_args().root)

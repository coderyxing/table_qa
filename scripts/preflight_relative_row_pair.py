"""两组新训练来源试跑的服务器CPU预检：身份、官方来源、首轮token逐字绑定。"""
import argparse
import json
from pathlib import Path

from tableqa.data import adapt, digest, read_jsonl
from tableqa.fresh_training_sources import table_identity
from tableqa.models import ReplayModel
from scripts.run_fixed_context_qa import sha, require, save
from scripts.run_r2_training_pilot import inputs, pipeline


def preflight(root, official_tables):
    from transformers import AutoTokenizer
    protocol=json.loads((root/'pair-protocol.json').read_text(encoding='utf-8'))
    body=dict(protocol);expected_protocol_hash=body.pop('protocol_hash')
    require(digest(body)==expected_protocol_hash,'Pair protocol changed')
    require(protocol['max_new_calls']==600 and protocol['weight_training'] is False,
            'Pair scope changed')
    candidate_arm='title' if protocol['method']=='page-title-new-train-pair-v1' else 'relative'
    arms=('baseline',candidate_arm)
    candidate=json.loads((root/'cpu-preflight.json').read_text(encoding='utf-8'))
    require(digest(candidate)==protocol['cpu_preflight_hash'],'CPU preparation changed')
    proposals={};sources={}
    for arm in arms:
        proposal,samples=inputs(root/arm)
        require(proposal['proposal_hash']==protocol['arm_proposals'][arm], 'Arm identity differs')
        proposals[arm]=proposal;sources[arm]=samples
    require(sources['baseline']==sources[candidate_arm],'Source order differs')
    p=proposals['baseline']
    isolation=json.loads((root/'isolation-identities.json').read_text(encoding='utf-8'))
    require(digest(isolation)==protocol['isolation_hash'],'Isolation metadata differs')
    require(all(s['id'] not in {v['id'] for v in isolation} and
        all(table_identity(s)[k] not in {v[k] for v in isolation}
            for k in ('table_id','structure','cell_bag')) for s in sources['baseline']),
        'Selected sources overlap previously used tables')
    require(all(p[k]==proposals[candidate_arm][k] for k in ('models','model_files','adapter_identities')),
            'Models differ between paired arms')
    for role in ('teacher','qa'):
        model=p['models']['teacher'] if role=='teacher' else p['models']['qa']['wikitq']
        for name,h in p['model_files'][role].items():
            require(sha(Path(model['model'])/name)==h,'Retained weight or config changed: '+name)
    adapter=Path(p['models']['qa']['wikitq']['adapter'])
    require(digest({n:sha(adapter/n) for n in ('adapter_config.json','adapter_model.safetensors')})
            ==p['adapter_identities']['wikitq'],'Retained adapter differs')
    train=official_tables/'data/random-split-1-train.tsv'
    require(sha(train)==protocol['official_train_tsv_sha256'],'Official train TSV changed')
    for name,h in protocol['official_table_files'].items():
        require(sha(official_tables/name)==h,'Official table CSV changed: '+name)
    canonical={s['id']:s for s in adapt('wikitq',train,'train',official_tables)}
    require(all(s==canonical[s['id']] for s in sources['baseline']),'Canonical official source differs')
    tokenizer=AutoTokenizer.from_pretrained(p['models']['teacher']['model'],local_files_only=True)
    checked={}
    if candidate_arm=='title':
        cases=read_jsonl(root/'cpu-cases.jsonl')
        require(digest(cases)==protocol['cpu_cases_hash'],'Title preflight cases changed')
    for arm in arms:
        prepare,answer,cfg=pipeline(proposals[arm],root/arm);counts=[]
        records=cases if candidate_arm=='title' else candidate['initial_prompt_preflight'][arm]['messages']
        require(len(records)==100,'First-prompt coverage differs')
        for s,record in zip(sources[arm],records):
            prepared=prepare(s,ReplayModel([{'operations':[{'op':'Generate_key_rows_abstract'}]}]),cfg)
            require(prepared['status']=='prepared','CPU fixture failed')
            msg=prepared['generation_trace'][0]['messages']
            ids=tokenizer.apply_chat_template(msg,tokenize=True,add_generation_prompt=True)
            if candidate_arm=='title':
                expected=record[arm]
                require(record['id']==s['id'] and expected['first_plan_messages_hash']==digest(msg)
                    and expected['first_plan_input_ids_hash']==digest(ids)
                    and expected['first_plan_tokens']==len(ids),'Server title plan/token IDs differ')
                qa=answer(s,prepared,ReplayModel([{'answer':['CPU_FIXTURE_ONLY']}]),cfg)
                require(qa['status']=='ok' and digest(qa['initial_messages'])==expected['whole_table_fixture_qa_messages_hash'],
                        'Server title QA message differs')
            else:
                require(record=={'id':s['id'],'messages_hash':digest(msg),
                    'input_ids_hash':digest(ids),'input_tokens':len(ids)},'Server first prompt/token IDs differ')
            counts.append(len(ids))
        checked[arm]={'sources':len(counts),'max_first_input':max(counts),
                      'over3584':sum(n>3584 for n in counts)}
    result={'passed':True,'protocol_hash':expected_protocol_hash,'official_train_sources_rebuilt':100,
            'retained_model_files_verified':True,'retained_adapter_verified':True,
            'first_input_messages_and_ids_exact':True,'arms':checked,
            'overbudget_sources_retained':True,'new_model_generations':0,
            'weight_training_started':False}
    require(not (root/'server-preflight.json').exists(),'Preserve prior preflight')
    save(root/'server-preflight.json',result)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True)
    p.add_argument('--official-tables',type=Path,required=True);a=p.parse_args()
    print(json.dumps(preflight(a.root.resolve(),a.official_tables.resolve()),ensure_ascii=False))

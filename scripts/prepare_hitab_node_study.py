"""新train100的三组真实CPU入口/预算预检，不运行模型或评测dev。

先按身份选来源，保留超限题。三组为原选列、增加左轴目录控制、
目录加精确节点能力；另做研究者固定路径见证，不把它当模型选对。
"""
import argparse
import json
from pathlib import Path

from tableqa.data import digest,read_jsonl,write_jsonl
from tableqa.fresh_training_sources import select_sources
from tableqa.hitab import HiTabSource,fingerprints
from tableqa.hitab_schema_first import prepare as old_prepare,answer as old_answer,identity as old_identity
from tableqa.hitab_node_pipeline import prepare,answer,identity,node_catalog
from tableqa.models import ReplayModel
from scripts.run_accuracy_study import cfg
from scripts.run_fixed_context_qa import sha

SEED='hitab-left-nodes-new-train-study-20261130'


def preflight(output, *, protected_metadata=False):
    from transformers import AutoTokenizer
    repo=Path(__file__).resolve().parents[1]
    if output.exists():raise ValueError('Preserve previous node-study preparation')
    candidate_prepare,candidate_answer,candidate_identity=prepare,answer,identity
    seed=SEED;collector_method='hitab-left-node-train-study-v1'
    if protected_metadata:
        from tableqa.hitab_protected_pipeline import prepare as candidate_prepare,answer as candidate_answer,identity as candidate_identity
        seed='hitab-protected-projection-fresh-train-20261201'
        collector_method='hitab-protected-projection-train-study-v1'
    raw=repo/'runs/hitab-extension-20261117/raw'
    parent=json.loads((repo/'runs/hitab-schema-validation-ready-v2-20261130/original/proposal.json').read_text(encoding='utf-8'))
    registration=json.loads((repo/'runs/hitab-schema-validation-ready-v2-20261130/study-protocol.json').read_text(encoding='utf-8'))
    raw_hashes={}
    for name,h in registration['raw_file_sha256'].items():
        if sha(raw/name)!=h:raise ValueError('Official raw source changed')
        raw_hashes[name]=h
    blocked=[];bindings={}
    blocked_paths=('runs/hitab-official-qa-candidate-20261118/sources.jsonl',
                'runs/hitab-qa-scale-4096-ready-20261123/sources.jsonl',
                'runs/hitab-extension-20261117/development/samples.jsonl',
                'runs/hitab-extension-20261117/confirmation/samples.jsonl',
                'runs/hitab-schema-study-cpu-20261130/samples.jsonl',
                'runs/hitab-schema-study-cpu-v2-20261130/samples.jsonl',
                'runs/hitab-schema-validation-execution-20261130/final-verified/original/samples.json')
    if protected_metadata:
        # v1/v2使用同一100题；绑定已完整归档的v2，整表排除这批研究来源。
        blocked_paths+=('runs/hitab-node-study-v2-execution-20261201/final-verified/selected/samples.json',)
        for version in ('hitab-node-study-execution-20261130','hitab-node-study-v2-execution-20261201'):
            archive=repo/'runs'/version/'final-verified'
            manifest=json.loads((archive/'artifact-manifest.json').read_text(encoding='utf-8'))
            if sha(archive/'selected/samples.json')!=manifest['selected/samples.json']:
                raise ValueError('Prior node research source changed')
        original=json.loads((repo/'runs/hitab-node-study-execution-20261130/final-verified/selected/samples.json').read_text(encoding='utf-8'))
        repeated=json.loads((repo/blocked_paths[-1]).read_text(encoding='utf-8'))
        if original!=repeated:raise ValueError('Prior node v1/v2 source identity differs')
    for rel in blocked_paths:
        path=repo/rel
        rows=json.loads(path.read_text(encoding='utf-8')) if path.suffix=='.json' else read_jsonl(path)
        blocked.extend(rows);bindings[rel]=sha(path)
    train=HiTabSource(raw,'train');dev=HiTabSource(raw,'validation')
    if protected_metadata:
        # 只核对禁用来源的官方身份和原表指纹，题面/参考不参与选择。
        table_cache={}
        for item in blocked:
            reader=train if item['split']=='train' else dev
            tid=item['table_id'].removeprefix('hitab:')
            if str(reader.records[item['id']]['table_id'])!=tid:raise ValueError('Blocked official ID/table differs')
            if tid not in table_cache:table_cache[tid]=fingerprints(reader.raw_table(tid))
            if item['_source_fingerprints']!=table_cache[tid]:raise ValueError('Blocked original table fingerprints differ')
    banned={k:{s['_source_fingerprints'][k] for s in blocked} for k in ('structure','cell_bag')}
    for tid in sorted(dev.table_ids):
        fp=fingerprints(dev.raw_table(tid))
        for k in banned:banned[k].add(fp[k])
    banned_tables={s['table_id'].removeprefix('hitab:') for s in blocked}|dev.table_ids
    pool=[]
    for uid,r in train.records.items():
        if str(r['table_id']) in banned_tables:continue
        s=train.sample(uid)
        if any(s['_source_fingerprints'][k] in banned[k] for k in banned):continue
        pool.append(s)
    samples,selection=select_sources(pool,blocked,count=100,seed=seed,dataset='hitab')
    toks={};token_hashes={}
    for role in ('teacher','qa'):
        folder=repo/'runs/hitab-extension-20261117'/('teacher-tokenizer' if role=='teacher' else 'qa-tokenizer')
        token_hashes[role]={n:sha(folder/n) for n in ('tokenizer.json','tokenizer_config.json','vocab.json','merges.txt')}
        if any(parent['model_files'][role][n]!=h for n,h in token_hashes[role].items()):raise ValueError('Retained tokenizer identity differs')
        toks[role]=AutoTokenizer.from_pretrained(folder,local_files_only=True)
    cases=[];fixture_cases=[];configuration=cfg()

    def measure(p,q):
        entries=[]
        for e,role in [(e,'teacher') for e in p['generation_trace']]+[(e,'qa') for e in q['generation_trace']]:
            ids=toks[role].apply_chat_template(e['messages'],tokenize=True,add_generation_prompt=True)
            entries.append({'phase':e['phase'],'role':role,'messages_hash':digest(e['messages']),
                'input_ids_hash':digest(ids),'tokens':len(ids)})
        return entries

    for sample in samples:
        catalog=node_catalog(sample);projection={'op':'Delete_unrelated_column',
            'keep_columns':[c['id'] for c in catalog['columns']]}
        candidate_projection=(dict(projection,keep_columns=[f'c{i}' for i in range(sample['_hitab']['raw_width'])])
                              if protected_metadata else projection)
        end={'operations':[{'op':'Generate_key_rows_abstract'}]}
        row={'id':sample['id'],'table_id':sample['table_id'],'arms':{}};qa_messages=[];schema_inputs=[]
        for arm in ('selected','catalog_only','nodes'):
            chosen=projection if arm=='selected' else candidate_projection
            plans=ReplayModel([{'operations':[chosen]},end]);qa=ReplayModel([{'answer':['CPU_FIXTURE_ONLY']}])
            if arm=='selected':p=old_prepare(sample,plans,configuration);q=old_answer(sample,p,qa,configuration)
            else:p=candidate_prepare(sample,plans,configuration,arm);q=candidate_answer(sample,p,qa,configuration,arm)
            if p['status']!='prepared' or q['status']!='ok':raise ValueError('Actual CPU whole-table pipeline failed')
            if protected_metadata and arm!='selected':
                if (p['projection_binding']['automatically_retained_metadata']!=
                        [f"c{sample['_hitab']['raw_width']}",f"c{sample['_hitab']['raw_width']+1}"]):
                    raise ValueError('Actual candidate did not exercise metadata binding')
            row['arms'][arm]=measure(p,q);qa_messages.append(q['initial_messages'])
            if arm!='selected':schema_inputs.append(p['generation_trace'][0]['messages'][1]['content'])
        if any(m!=qa_messages[0] for m in qa_messages):raise ValueError('QA differs for identical evidence')
        if protected_metadata:
            a,b=[json.loads(v) for v in schema_inputs]
            # 目录数据完全相同，只允许回复schema声明1步或可选第2步节点操作。
            a.pop('response_schema');b.pop('response_schema')
            if a!=b:raise ValueError('Protected node/catalog public data differs')
        elif schema_inputs[0]!=schema_inputs[1]:raise ValueError('Node/catalog control input differs')
        cases.append(row)
        # 研究者按目录中首个最长祖先链作见证，不按问题/参考/分数选择。
        paths=[]
        for i,item in enumerate(catalog['left_nodes']):
            chain=[];index=i
            while index!=-1:
                cell,_,parent_index=catalog['left_nodes'][index];chain.append(cell);index=parent_index
            paths.append(list(dict.fromkeys(reversed(chain))))
        if not paths:
            fixture_cases.append({'id':sample['id'],'status':'no_left_nodes','question_answered':False});continue
        cells=min(paths,key=lambda p:(-len(p),tuple(p)))
        first={'operations':[candidate_projection,{'op':'Select_key_rows','mode':'left_nodes','node_cells':cells}]}
        p=candidate_prepare(sample,ReplayModel([first,end]),configuration,'nodes')
        q=candidate_answer(sample,p,ReplayModel([{'answer':['CPU_FIXTURE_ONLY']}]),configuration,'nodes')
        if p['status']!='prepared' or q['status']!='ok':raise ValueError('Actual CPU node-prefix/QA replay failed')
        fixture_cases.append({'id':sample['id'],'status':'fixture_executed','node_cells':cells,
            'phases':measure(p,q),'selected_row_ids':p['trace'][1]['after']['row_ids'],
            'question_answered':False,'semantic_adequacy_proven':False})
    def summary(rows,arm=None):
        data=[r['arms'][arm] if arm else r['phases'] for r in rows]
        return {phase:{'max':max(e['tokens'] for entries in data for e in entries if e['phase']==phase),
            'over3584':sum(e['tokens']>3584 for entries in data for e in entries if e['phase']==phase)}
            for phase in sorted({e['phase'] for entries in data for e in entries})}
    report={'scope':'new train100 CPU fixtures and actual tokenizers; no model plans/QA/scoring',
        'selection':selection,'samples_hash':digest(samples),'blocked_input_sha256':bindings,'raw_file_sha256':raw_hashes,
        'tokenizer_sha256':token_hashes,'methods':{'selected':old_identity(configuration),
            'catalog_only':candidate_identity(configuration,'catalog_only'),'nodes':candidate_identity(configuration,'nodes')},
        'whole_table_fixture_budget':{arm:summary(cases,arm) for arm in ('selected','catalog_only','nodes')},
        'researcher_path_fixture_budget':summary([r for r in fixture_cases if r['status']=='fixture_executed']),
        'all_official_dev_tables_and_consumed_validation_excluded':True,'same_qa_for_same_evidence':True,
        'same_catalog_payload_for_catalog_only_and_nodes':not protected_metadata,'new_model_generations':0,
        'weight_training':False,'default_changed':False,'model_selected_paths':False,
        'future_repair_and_qa_inputs_unknown':True,'runtime_freeze_server_preflight_pending':True,
        'researcher_fixture_is_not_model_recovery_or_accuracy':True}
    if protected_metadata:
        report.update(collector_method=collector_method,protected_metadata=True,
            prior_node_v1_v2_research_tables_excluded=True,blocked_official_identity_and_fingerprints_checked=True,
            candidate_fixture_requests_raw_columns_only=True,same_public_catalog_data_except_reply_schema=True)
    output.mkdir(parents=True);write_jsonl(output/'samples.jsonl',samples);write_jsonl(output/'cases.jsonl',cases)
    write_jsonl(output/'path-fixtures.jsonl',fixture_cases)
    (output/'preflight.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'selection':selection,'samples_hash':digest(samples),'whole_table_budget':report['whole_table_fixture_budget'],
        'researcher_path_budget':report['researcher_path_fixture_budget'],'new_model_generations':0},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);preflight(p.parse_args().output)

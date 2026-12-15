"""复核CPU预检的实际批量入口与两个tokenizer，不加载模型或覆盖旧凭证。"""
import argparse
import json
from pathlib import Path

from tableqa.data import digest,read_jsonl
from tableqa.hitab import HiTabSource
from tableqa.hitab_node_pipeline import identity
from tableqa.hitab_schema_first import identity as selected_identity
from tableqa.models import ReplayModel
from scripts.run_accuracy_study import cfg
from scripts.run_r2_training_pilot import pipeline
from scripts.run_fixed_context_qa import sha


def verify(root, *, protected_metadata=False):
    from transformers import AutoTokenizer
    repo=Path(__file__).resolve().parents[1];target=root/'runtime-entry-verification.json'
    if target.exists():raise ValueError('Preserve previous runtime CPU proof')
    report=json.loads((root/'preflight.json').read_text(encoding='utf-8'));samples=read_jsonl(root/'samples.jsonl')
    if len(samples)!=100 or digest(samples)!=report['samples_hash']:raise ValueError('Fixed source coverage differs')
    candidate_identity=identity;collector_method='hitab-left-node-train-study-v1'
    if protected_metadata:
        from tableqa.hitab_protected_pipeline import identity as candidate_identity
        collector_method='hitab-protected-projection-train-study-v1'
        if report.get('collector_method')!=collector_method or not report.get('protected_metadata'):
            raise ValueError('Protected projection preflight required')
    actual={'selected':selected_identity(cfg()),'catalog_only':candidate_identity(cfg(),'catalog_only'),'nodes':candidate_identity(cfg(),'nodes')}
    if actual!=report['methods']:raise ValueError('Method changed after token preflight')
    for name,h in report['blocked_input_sha256'].items():
        if sha(repo/name)!=h:raise ValueError('Blocked source changed '+name)
    raw=repo/'runs/hitab-extension-20261117/raw'
    for name,h in report['raw_file_sha256'].items():
        if sha(raw/name)!=h:raise ValueError('Official raw source differs')
    source=HiTabSource(raw,'train')
    for s in samples:
        if source.sample(s['id'])!=s:raise ValueError('Official source reconstruction differs')
    old512=repo/'runs/hitab-official-qa-candidate-20261118'
    if digest(read_jsonl(old512/'sources.jsonl'))!=json.loads((old512/'training-protocol.json').read_text(encoding='utf-8'))['sources_hash']:
        raise ValueError('Original512 source identity differs')
    old4096=repo/'runs/hitab-qa-scale-4096-ready-20261123'
    if sha(old4096/'sources.jsonl')!=json.loads((old4096/'protocol.json').read_text(encoding='utf-8'))['files']['sources.jsonl']:
        raise ValueError('Original4096 source identity differs')
    for directory in ('hitab-schema-study-cpu-20261130','hitab-schema-study-cpu-v2-20261130'):
        old=repo/'runs'/directory
        if digest(read_jsonl(old/'samples.jsonl'))!=json.loads((old/'preflight.json').read_text(encoding='utf-8'))['samples_hash']:
            raise ValueError('Previous CPU study source identity differs')
    consumed=repo/'runs/hitab-schema-validation-execution-20261130/final-verified'
    manifest=json.loads((consumed/'artifact-manifest.json').read_text(encoding='utf-8'))
    if sha(consumed/'original/samples.json')!=manifest['original/samples.json']:
        raise ValueError('Consumed validation archive source changed')
    if protected_metadata:
        for version in ('hitab-node-study-execution-20261130','hitab-node-study-v2-execution-20261201'):
            archived=repo/'runs'/version/'final-verified'
            manifest=json.loads((archived/'artifact-manifest.json').read_text(encoding='utf-8'))
            if sha(archived/'selected/samples.json')!=manifest['selected/samples.json']:
                raise ValueError('Prior node study source changed')
    toks={}
    for role in ('teacher','qa'):
        directory=repo/'runs/hitab-extension-20261117'/('teacher-tokenizer' if role=='teacher' else 'qa-tokenizer')
        for name,h in report['tokenizer_sha256'][role].items():
            if sha(directory/name)!=h:raise ValueError('Recorded tokenizer differs')
        toks[role]=AutoTokenizer.from_pretrained(directory,local_files_only=True)
    cases=read_jsonl(root/'cases.jsonl');fixtures=read_jsonl(root/'path-fixtures.jsonl')
    if [s['id'] for s in samples]!=[r['id'] for r in cases] or [s['id'] for s in samples]!=[r['id'] for r in fixtures]:
        raise ValueError('Fixture source order/coverage differs')
    def phases(a,b):
        result=[]
        for e,role in [(e,'teacher') for e in a['generation_trace']]+[(e,'qa') for e in b['generation_trace']]:
            ids=toks[role].apply_chat_template(e['messages'],tokenize=True,add_generation_prompt=True)
            result.append({'phase':e['phase'],'role':role,'messages_hash':digest(e['messages']),'input_ids_hash':digest(ids),'tokens':len(ids)})
        return result
    counts={};fixture_count=0
    for arm in ('selected','catalog_only','nodes'):
        prep,qa,settings=pipeline({'method':collector_method,'variant':arm,'groups':{'hitab':{}}})
        for sample,expected,fixture in zip(samples,cases,fixtures):
            project={'op':'Delete_unrelated_column','keep_columns':[f'c{i}' for i in range(len(sample['table']['headers']))]}
            if protected_metadata and arm!='selected':
                project['keep_columns']=[f'c{i}' for i in range(sample['_hitab']['raw_width'])]
            end={'operations':[{'op':'Generate_key_rows_abstract'}]}
            a=prep(sample,ReplayModel([{'operations':[project]},end]),settings)
            b=qa(sample,a,ReplayModel([{'answer':['CPU_FIXTURE_ONLY']}]),settings)
            if a['status']!='prepared' or b['status']!='ok' or phases(a,b)!=expected['arms'][arm]:
                raise ValueError('Actual pipeline whole-table messages/token IDs differ')
            if arm=='nodes' and fixture['status']=='fixture_executed':
                first=[project,{'op':'Select_key_rows','mode':'left_nodes','node_cells':fixture['node_cells']}]
                a=prep(sample,ReplayModel([{'operations':first},end]),settings)
                b=qa(sample,a,ReplayModel([{'answer':['CPU_FIXTURE_ONLY']}]),settings)
                if a['status']!='prepared' or b['status']!='ok' or phases(a,b)!=fixture['phases']:
                    raise ValueError('Actual node prefix messages/token IDs differ')
                fixture_count+=1
        counts[arm]=len(samples)
    result={'official_train_sources_reconstructed':100,'samples_hash':digest(samples),
        'source_pool512_4096_and_old_research_and_consumed_dev_identity_checked':True,
        'batch_pipeline_whole_table_record_pairs_verified':counts,'batch_node_prefix_record_pairs_verified':fixture_count,
        'all_messages_hash_exact':True,'all_actual_token_ids_exact':True,'new_model_generations':0,'default_changed':False,
        'runtime_entry_sha256':sha(repo/'scripts/run_r2_training_pilot.py'),'verifier_sha256':sha(Path(__file__))}
    if protected_metadata:result.update(collector_method=collector_method,protected_metadata=True)
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True);verify(p.parse_args().root)

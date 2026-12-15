"""将已验CPU三组固定为新train100有界采集包，不启动GPU。"""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import shutil

from tableqa.data import digest,read_jsonl
from tableqa.fresh_training_sources import table_identity
from tableqa.hitab_node_pipeline import identity
from tableqa.hitab_schema_first import identity as old_identity
from scripts.run_accuracy_study import cfg
from scripts.run_fixed_context_qa import sha,save
from scripts.run_r2_training_pilot import inputs,attempt_limit

ARMS=('selected','catalog_only','nodes')


def freeze(preflight,output, *, protected_metadata=False):
    repo=Path(__file__).resolve().parents[1]
    if output.exists():raise ValueError('Preserve previous node-study freeze')
    report=json.loads((preflight/'preflight.json').read_text(encoding='utf-8'))
    verified=json.loads((preflight/'runtime-entry-verification.json').read_text(encoding='utf-8'))
    samples=read_jsonl(preflight/'samples.jsonl')
    candidate_identity=identity;collector_method='hitab-left-node-train-study-v1'
    study_method='hitab-left-node-three-arm-train-v1'
    if protected_metadata:
        from tableqa.hitab_protected_pipeline import identity as candidate_identity
        collector_method='hitab-protected-projection-train-study-v1'
        study_method='hitab-protected-projection-three-arm-train-v1'
        if (report.get('collector_method')!=collector_method or verified.get('collector_method')!=collector_method
                or not report.get('protected_metadata') or not verified.get('protected_metadata')
                or not verified.get('all_actual_token_ids_exact')
                or not report.get('prior_node_v1_v2_research_tables_excluded')):
            raise ValueError('Explicit protected metadata CPU proof required')
    if (len(samples)!=100 or digest(samples)!=report['samples_hash'] or digest(samples)!=verified['samples_hash']
            or not verified['all_messages_hash_exact'] or verified['runtime_entry_sha256']!=sha(repo/'scripts/run_r2_training_pilot.py')
            or verified['batch_pipeline_whole_table_record_pairs_verified']!={a:100 for a in ARMS}
            or verified['batch_node_prefix_record_pairs_verified']!=100):raise ValueError('Actual CPU runtime verification differs')
    if not report['all_official_dev_tables_and_consumed_validation_excluded']:raise ValueError('Full isolation required')
    specs={arm:old_identity(cfg()) if arm=='selected' else candidate_identity(cfg(),arm) for arm in ARMS}
    # 先核对全部变体，避免工作区升级后用旧预检写出部分“已批准”目录。
    if specs!=report['methods']:raise ValueError('Pipeline changed since CPU preflight; no partial freeze may be written')
    parent=json.loads((repo/'runs/hitab-schema-validation-ready-v2-20261130/original/proposal.json').read_text(encoding='utf-8'))
    blocked=[]
    for name,h in report['blocked_input_sha256'].items():
        path=repo/name
        if sha(path)!=h:raise ValueError('Blocked input changed '+name)
        rows=json.loads(path.read_text(encoding='utf-8')) if path.suffix=='.json' else read_jsonl(path)
        blocked.extend({'id':s['id'],'split':s['split'],'table_id':s['table_id'],
            'raw_fingerprints':s['_source_fingerprints'],'canonical_identity':table_identity(s)} for s in rows)
    if len(blocked)!=report['selection']['blocked_source_count']:raise ValueError('Blocked coverage differs')
    output.mkdir(parents=True);manifest={}
    for directory in ('tableqa','scripts','configs','tests'):
        for path in sorted((repo/directory).rglob('*')):
            if path.is_file() and path.suffix in ('.py','.json'):
                name=path.relative_to(repo).as_posix();dest=output/'source'/name
                dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,dest);manifest[name]=sha(dest)
    save(output/'source/source-manifest.json',manifest);save(output/'blocked-identities.json',blocked)
    raw=repo/'runs/hitab-extension-20261117/raw'
    for name,h in report['raw_file_sha256'].items():
        if sha(raw/name)!=h:raise ValueError('Official raw source changed')
        dest=output/'raw'/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(raw/name,dest)
    for name in ('preflight.json','cases.jsonl','path-fixtures.jsonl','runtime-entry-verification.json'):
        shutil.copyfile(preflight/name,output/('cpu-'+name))
    proposals={}
    for arm in ARMS:
        spec=specs[arm]
        p={'method':collector_method,'variant':arm,'groups':{'hitab':{'attempts':100,
            'n_tables':len({s['table_id'] for s in samples})}},'samples_hash':digest(samples),'strategy_spec':spec,
            'source_manifest_hash':digest(manifest),'models':deepcopy(parent['models']),
            'model_files':deepcopy(parent['model_files']),'adapter_identities':deepcopy(parent['adapter_identities']),
            'max_new_calls':400,'max_repairs_per_question':1,'source_selection':report['selection'],
            'scope':'fixed new train100 three-arm node feasibility; no weight training, expansion, dev/confirmation/test',
            'model_summary_enabled':False,'default_changed':False}
        if attempt_limit(p)!=4:raise ValueError('Registered budget differs')
        p['proposal_hash']=digest(p);proposals[arm]=p
        folder=output/arm;save(folder/'proposal.json',p);save(folder/'samples.json',samples)
        save(folder/'source/source-manifest.json',manifest)
        save(folder/'authorization.json',{'approved':True,'proposal_hash':p['proposal_hash'],
            'basis':'User requested continued bounded accuracy experiments toward the active goal; source/model/budget fixed',
            'weight_training':False,'dev_confirmation_test':False})
        inputs(folder)
    protocol={'method':study_method,'samples_hash':digest(samples),
        'arm_proposals':{a:p['proposal_hash'] for a,p in proposals.items()},'source_manifest_hash':digest(manifest),
        'max_attempts':1200,'seed':report['selection']['seed'],'source_selection':report['selection'],
        'blocked_identities_sha256':sha(output/'blocked-identities.json'),
        'raw_file_sha256':report['raw_file_sha256'],'no_warmup':True,'weight_training':False,
        'default_changed':False,'server_cpu_preflight_pending':True,'gpu_started':False}
    if protected_metadata:protocol['protected_first_projection']=True
    protocol['protocol_hash']=digest(protocol);save(output/'study-protocol.json',protocol)
    print(json.dumps({'protocol_hash':protocol['protocol_hash'],'source_files':len(manifest),
        'sources':100,'tables':len({s['table_id'] for s in samples}),'max_attempts':1200,'gpu_started':False}))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--preflight',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();freeze(a.preflight,a.output)

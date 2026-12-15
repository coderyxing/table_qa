"""冻结已通过CPU预检的HiTab三组训练侧验证；此入口不启动GPU。"""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import shutil

from tableqa.data import digest,read_jsonl
from tableqa.hitab_pipeline import identity as original_identity
from tableqa.hitab_schema_first import identity
from scripts.run_accuracy_study import cfg
from scripts.run_fixed_context_qa import sha,save
from scripts.run_r2_training_pilot import inputs,attempt_limit


def freeze(preflight,output,validation=False):
    repo=Path(__file__).resolve().parents[1]
    if output.exists():raise ValueError('Preserve previous freeze')
    report=json.loads((preflight/'preflight.json').read_text(encoding='utf-8'))
    samples=read_jsonl(preflight/'samples.jsonl')
    if len(samples)!=100 or digest(samples)!=report['samples_hash']:raise ValueError('CPU sources changed')
    if validation:
        if (report['method_changed_after_train_study'] or report['test_read']
                or not report['confirmation_not_used_for_further_prompt_or_checkpoint_selection']
                or len({s['table_id'] for s in samples})!=100):raise ValueError('Independent validation registration differs')
    elif not report['all_official_dev_table_fingerprints_excluded']:raise ValueError('Full dev isolation required')
    for name,h in report['blocked_input_sha256'].items():
        if sha(repo/name)!=h:raise ValueError('Blocked identity changed')
    retained=json.loads((repo/'configs/retained_method_20261123.json').read_text(encoding='utf-8'))
    parent=json.loads((repo/'runs/r2-training-pilot-ready-20261123/proposal.json').read_text(encoding='utf-8'))
    output.mkdir(parents=True);manifest={}
    for directory in ('tableqa','scripts','configs','tests'):
        for path in sorted((repo/directory).rglob('*')):
            if path.is_file() and path.suffix in ('.py','.json'):
                name=path.relative_to(repo).as_posix();dest=output/'source'/name
                dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,dest);manifest[name]=sha(dest)
    save(output/'source/source-manifest.json',manifest)
    # 附带官方训练源和原始评分器，服务器可重新构造100题并验签，不依赖可变共享缓存。
    raw=repo/'runs/hitab-extension-20261117/raw'
    for name in ('data/train_samples.jsonl','data/dev_samples.jsonl','data/tables.zip','qa/table/utils.py','qa/datadump/utils.py'):
        dest=output/'raw'/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(raw/name,dest)
    shutil.copyfile(preflight/'preflight.json',output/'cpu-preflight.json')
    shutil.copyfile(preflight/'cases.jsonl',output/'cpu-cases.jsonl')
    if validation:
        blocked={}
        for name in report['blocked_input_sha256']:
            for s in read_jsonl(repo/name):
                row={k:s[k] for k in ('id','table_id','_source_fingerprints')}
                blocked[digest(row)]=row
        save(output/'blocked-identities.json',[blocked[k] for k in sorted(blocked)])
    proposals={}
    for arm in (('original','selected') if validation else ('original','all_columns','selected')):
        strategy=original_identity(cfg()) if arm=='original' else identity(cfg(),arm)
        if strategy!=report['methods'][arm]:raise ValueError('Method changed since CPU preflight')
        p={'method':'hitab-schema-independent-validation-v1' if validation else 'hitab-schema-three-arm-train-pilot-v1','variant':arm,
            'groups':{'hitab':{'attempts':100,'n_tables':len({s['table_id'] for s in samples})}},
            'samples_hash':digest(samples),'source_manifest_hash':digest(manifest),'strategy_spec':strategy,
            'models':{'teacher':deepcopy(retained['teacher_model']),'qa':{'hitab':deepcopy(retained['qa_models']['hitab'])}},
            'model_files':parent['model_files'],'adapter_identities':{'hitab':retained['qa_adapter_hashes']['hitab']},
            'max_new_calls':300 if arm=='original' else 400,'max_repairs_per_question':1,
            'scope':('fixed new official dev100 independent validation; no training/test/old confirmation; no retuning' if validation
                else 'fixed new train100 three-arm feasibility; no training/dev/confirmation/test; not representative dev accuracy'),
            'source_selection':report['selection'],'model_summary_enabled':False,'default_changed':False}
        if validation:p['validation_registration']={'cpu_preflight_sha256':sha(preflight/'preflight.json'),
            'adoption_rule':report['adoption_rule'],'no_further_prompt_or_checkpoint_selection':True}
        if p['max_new_calls']!=attempt_limit(p)*100:raise ValueError('Attempt bound differs')
        p['proposal_hash']=digest(p);proposals[arm]=p
        folder=output/arm;save(folder/'proposal.json',p);save(folder/'samples.json',samples)
        save(folder/'source/source-manifest.json',manifest)
        save(folder/'authorization.json',{'approved':True,'proposal_hash':p['proposal_hash'],
            'basis':('User requested continued broad accuracy work; fixed independent validation of preselected schema candidate' if validation
                else 'User requested continued broad accuracy work and schema-first strategy; bounded train feasibility only'),
            'weight_training':False,'test_used':False,'new_validation_only':validation})
        # inputs实际检查刚冻结的来源、方法和全部源码；没有模型加载或生成。
        inputs(folder)
    protocol={'method':'hitab-schema-independent-validation-study-v1' if validation else 'hitab-schema-three-arm-train-study-v1','samples_hash':digest(samples),
        'arm_proposals':{a:p['proposal_hash'] for a,p in proposals.items()},'source_manifest_hash':digest(manifest),
        'max_attempts':700 if validation else 1100,'model_weights_trained':False,'no_warmup':True,
        'server_cpu_preflight_pending':True,'gpu_started':False,'default_changed':False,
        'raw_file_sha256':{p.relative_to(output/'raw').as_posix():sha(p) for p in (output/'raw').rglob('*') if p.is_file()}}
    if validation:protocol['blocked_identities_sha256']=sha(output/'blocked-identities.json')
    protocol['protocol_hash']=digest(protocol);save(output/'study-protocol.json',protocol)
    print(json.dumps({'protocol_hash':protocol['protocol_hash'],'source_files':len(manifest),
        'sources':100,'tables':len({s['table_id'] for s in samples}),'max_attempts':protocol['max_attempts'],'gpu_started':False}))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--preflight',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--validation',action='store_true')
    a=p.parse_args();freeze(a.preflight,a.output,a.validation)

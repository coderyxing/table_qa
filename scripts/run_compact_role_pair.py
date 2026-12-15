"""同一新 train100 的原声明／紧凑声明配对研究，最多800次真实尝试。

冻结时核对公共来源与模型完全相同；执行时只调用各自冻结入口。
终态必须两组完整 token／执行重放成功。禁止续跑或覆盖已有结果。
"""
import argparse
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import time

from scripts.run_component_train_pilot import load, save, require, sha
from scripts.run_role_train_study import freeze as freeze_arm, declaration_protocol
from tableqa.data import digest

METHOD='role-compact-paired-train100-v1'
ARMS=('expanded','compact_ranges')
SEED='role-condition-compact-fresh-tabfact-train-20261202'


def freeze(workspace,root):
    require(not root.exists(),'Preserve existing paired study')
    sources=workspace/'runs/p0-compact-role-training-sources-20261202'
    selection=load(sources/'report.json')
    require(selection['selected']==100 and selection['selection']['seed']==SEED,'Wrong source selection')
    # 两组预检必须先齐全且与当前源绑定，避免第二组失败留下看似完整的冻结。
    for arm in ARMS:
        cpu=workspace/f'runs/p0-compact-role-preflight-{arm}-20261202'
        pre=load(cpu/'report.json')
        require(pre.get('declaration_protocol','expanded')==arm and
                pre['samples_hash']==selection['samples_hash'],'Paired CPU/source binding changed')
        for name,expected in pre['source_sha256'].items():require(sha(workspace/name)==expected,'CPU code changed: '+name)
    root.mkdir(parents=True)
    for arm in ARMS:
        freeze_arm(workspace,root/arm,sources=sources,
                   cpu=workspace/f'runs/p0-compact-role-preflight-{arm}-20261202',protocol=arm)
    protocols={arm:load(root/arm/'protocol.json') for arm in ARMS}
    for field in ('samples_hash','teacher','qa','model_files','qa_adapter_hash','questions','max_attempts',
                  'one_shared_repair','no_warmup','selection_seed','source_manifest_hash'):
        require(protocols['expanded'][field]==protocols['compact_ranges'][field],'Paired treatment confounded: '+field)
    value={'method':METHOD,'arms':{a:protocols[a]['protocol_hash'] for a in ARMS},
           'samples_hash':selection['samples_hash'],'same_sources':100,'max_attempts':800,
           'weight_training':False,'dev_confirmation_test':False,'automatic_adoption':False,
           'selection_seed':SEED,'effect':'declaration transport and its explicit prompt instructions',
           'human_semantic_review_required':True,'weak_answer_match_is_qualified_trace_upper_bound':True}
    registration=workspace/'docs/p0-compact-role-pair-protocol-20261202.md'
    shutil.copyfile(registration,root/'registration.md')
    value['registration_sha256']=sha(root/'registration.md')
    save(root/'paired-protocol.json',{**value,'protocol_hash':digest(value)})


def bootstrap(root):
    value=load(root/'paired-protocol.json');body=dict(value);expected=body.pop('protocol_hash')
    require(digest(body)==expected and value['method']==METHOD,'Paired protocol changed')
    require(sha(root/'registration.md')==value['registration_sha256'],'Paired registration changed')
    require(value['same_sources']==100 and value['max_attempts']==800 and value['selection_seed']==SEED and
            not value['weight_training'] and not value['dev_confirmation_test'] and not value['automatic_adoption'],
            'Paired scope changed')
    require(set(value['arms'])==set(ARMS),'Exactly two paired arms required')
    samples=[];protocols=[]
    for arm in ARMS:
        protocol=load(root/arm/'protocol.json');unsigned=dict(protocol);expected=unsigned.pop('protocol_hash')
        require(digest(unsigned)==expected==value['arms'][arm],'Frozen arm changed')
        require(declaration_protocol(protocol)==arm,'Paired declaration protocol changed')
        require(protocol['max_attempts']==400 and protocol['questions']==100 and protocol['one_shared_repair'] and
                not protocol['weight_training'] and not protocol['dev_confirmation_test'] and
                not protocol['automatic_adoption'] and protocol['selection_seed']==SEED,'Frozen arm scope changed')
        rows=load(root/arm/'samples.json');require(digest(rows)==protocol['samples_hash']==value['samples_hash'],
                                                'Paired sources changed')
        samples.append(rows);protocols.append(protocol)
    require(samples[0]==samples[1] and len(samples[0])==100,'Identical paired sources required')
    for field in ('teacher','qa','model_files','qa_adapter_hash','source_manifest_hash'):
        require(protocols[0][field]==protocols[1][field],'Paired models/source changed')
    return value


def run(root):
    protocol=bootstrap(root)
    require(not (root/'paired-queue-status.json').exists() and not (root/'terminal-status.json').exists(),
            'Never restart an existing paired queue')
    for arm in ARMS:
        require(not (root/arm/'results').exists(),'Never rerun completed or partial arm')
        pre=load(root/arm/'server-preflight.json')
        require(pre['protocol_hash']==protocol['arms'][arm] and pre['official_sources_rebuilt']==100 and
                pre['model_and_adapter_files_verified'] and pre['actual_entry_message_token_pairs_verified']==300,
                'Both server preflights required before any generation')
    for arm in ARMS:
        script=root/arm/'source/scripts/run_role_train_study.py'
        for mode in ('run','verify'):
            save(root/'paired-queue-status.json',{'arm':arm,'mode':mode,'time':time.time()})
            environment=dict(os.environ)
            environment['PYTHONPATH']=str(root/arm/'source')
            result=subprocess.run([sys.executable,'-X','utf8','-B',str(script),mode,'--root',str(root/arm)],
                                  cwd=root/arm/'source',env=environment)
            require(result.returncode==0,'Paired arm failed: '+arm+'/'+mode)
    attempts=0
    for arm in ARMS:
        expected='role_train100_replayed' if arm=='expanded' else 'compact_role_train100_replayed'
        terminal=load(root/arm/'terminal-status.json');proof=load(root/arm/'independent-replay.json')
        require(terminal['phase']==expected and terminal['exit_code']==0 and proof['records_replayed']==100 and
                proof['actual_tokens_messages_execution_verified'] and not proof['training_approved'],
                'Full arm replay terminal required')
        attempts+=proof['attempts']
    require(attempts<=800,'Paired total budget exceeded')
    save(root/'terminal-status.json',{'phase':'compact_role_pair200_replayed','exit_code':0,
                                    'attempts':attempts,'time':time.time()})


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('freeze','check','run'));parser.add_argument('--root',type=Path,required=True)
    args=parser.parse_args();root=args.root.resolve()
    if args.mode=='freeze':freeze(Path(__file__).resolve().parents[1],root)
    elif args.mode=='check':print(json.dumps(bootstrap(root),ensure_ascii=False))
    else:run(root)

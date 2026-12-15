"""只读重算官方训练／评测原表指纹；不读取评测题面答案、不创建监督。

使用原v6冻结的数据归一化库逐表加载，释放上一张完整矩阵；保存原文件SHA、
行列数与实际指纹。该CPU任务可能影响并行推理耗时，不能混作正式效率测量。
"""
import argparse
from collections import defaultdict
import gc
import hashlib
import json
import os
from pathlib import Path
import sys
import time


def sha(path):
    result=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(8*1024*1024),b''):result.update(block)
    return result.hexdigest()


def save(path,value):
    temporary=path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
    temporary.replace(path)


def audit(root,library,tables):
    os.environ['CUDA_VISIBLE_DEVICES']='';os.environ['HF_HUB_OFFLINE']='1'
    manifest=json.loads((root/'input-sha256.json').read_text())
    for name,expected in manifest.items():
        if sha(root/name)!=expected:raise ValueError('Audit input changed: '+name)
    library_manifest=json.loads((library/'input-manifest.json').read_text())
    for name,expected in library_manifest.items():
        if sha(library/name)!=expected:raise ValueError('Frozen v6 library/input changed: '+name)
    sys.path.insert(0,str(library/'source'))
    from tableqa.chapter4 import load_parquet_table,original_path
    from tableqa.data import table_fingerprint,digest
    if not Path(sys.modules['tableqa'].__file__).resolve().is_relative_to((library/'source').resolve()):
        raise ValueError('Wrong table normalization library')
    identities=json.loads((root/'identities.json').read_text())
    selected=json.loads((root/'selected-identities.json').read_text())
    source_report=json.loads((root/'source-selection-report.json').read_text())
    lookup={r['id']:r for r in identities}
    if len(lookup)!=len(identities) or len(selected)!=100 or len({r['id'] for r in selected})!=100:
        raise ValueError('Exact official identities and selected train100 required')
    if any(r!=lookup.get(r['id']) or r['split']!='train' for r in selected):raise ValueError('Selected source changed')
    by_table={};splits=defaultdict(set)
    for row in identities:
        if row['dataset']!='databench' or row['split'] not in ('train','validation','test'):
            raise ValueError('Wrong official identity')
        tid=row['table_id'];fp=row['table_fingerprint']
        if tid in by_table and by_table[tid]!=fp:raise ValueError('Conflicting table fingerprint')
        by_table[tid]=fp;splits[row['split']].add(tid)
    output=root/'tables'
    if output.exists():raise FileExistsError('Never overwrite partial or complete table audit')
    output.mkdir();records={}
    for index,(tid,expected) in enumerate(sorted(by_table.items())):
        path=original_path(tables,tid);matrix=load_parquet_table(path);actual=table_fingerprint(matrix)
        record={'table_id':tid,'sha256':sha(path),'expected_fingerprint':expected,'actual_fingerprint':actual,
                'rows':len(matrix['rows']),'columns':len(matrix['headers']),'matches':actual==expected}
        save(output/(tid+'.json'),record)
        if actual!=expected:raise ValueError('Raw Parquet differs from prepared official manifest: '+tid)
        records[tid]=record;del matrix;gc.collect()
        save(root/'progress.json',{'completed':index+1,'total':len(by_table),'last_table_id':tid,'time':time.time()})
    evaluation=splits['validation']|splits['test'];evaluation_fp={records[t]['actual_fingerprint'] for t in evaluation}
    selected_tables={r['table_id'] for r in selected}
    overlaps={'table_id':len(selected_tables&evaluation),
              'actual_fingerprint':len({records[t]['actual_fingerprint'] for t in selected_tables}&evaluation_fp)}
    result={'official_table_count':len(records),'split_table_counts':{k:len(v) for k,v in splits.items()},
        'selected_sources':100,'selected_tables':len(selected_tables),'samples_hash':source_report['samples_hash'],
        'selected_identity_hash':digest(selected),'selected_eval_overlap':overlaps,
        'all_prepared_fingerprints_reproduced':True,'frozen_library_payloads_verified':len(library_manifest),
        'input_sha256':manifest,'actual_parquet_files':records,'eval_question_or_reference_read':False,
        'actual_model_token_ids_verified':False,'new_model_calls':0,'weight_training':False,
        'concurrent_with_P0_inference':True,'formal_latency_measurement':False,'automatic_training_approval':False}
    save(root/'report.json',result)
    if any(overlaps.values()):raise ValueError('Selected training tables overlap evaluation')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True);parser.add_argument('--library',type=Path,required=True)
    parser.add_argument('--tables',type=Path,required=True)
    args=parser.parse_args();root=args.root.resolve()
    if (root/'launch-observation.json').exists():raise ValueError('Never restart existing CPU audit')
    save(root/'launch-observation.json',{'pid':os.getpid(),
        'start_ticks':Path('/proc/self/stat').read_text().rsplit(')',1)[1].split()[19],'time':time.time()})
    try:
        result=audit(root,args.library.resolve(),args.tables.resolve())
        save(root/'terminal.json',{'phase':'chapter4_source_tables_verified','exit_code':0,'time':time.time()})
        print(json.dumps({k:result[k] for k in ('official_table_count','split_table_counts','selected_sources',
            'selected_tables','selected_eval_overlap','new_model_calls')}),flush=True)
    except BaseException as exc:
        save(root/'terminal.json',{'phase':'failed','exit_code':1,'error':repr(exc),'time':time.time()})
        raise

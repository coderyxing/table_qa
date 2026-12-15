"""固定共同训练100题的完整原表长度；无裁剪、无模型生成、无官方评分。

使用冻结库的complete_input_tokens与原3B tokenizer。大表按原顺序完整
序列化；内存失败记unknown，不冒充长表，也不替换来源或按长度挑题。
"""
import argparse
import gc
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import time


def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(8*1024*1024),b''):h.update(chunk)
    return h.hexdigest()


def text_sha(text):
    """分段哈希已有完整字符串，不再复制整份大表UTF-8缓冲区。"""
    h=hashlib.sha256()
    for offset in range(0,len(text),1024*1024):h.update(text[offset:offset+1024*1024].encode('utf-8'))
    return h.hexdigest()


def measure(sample,tokenizer,complete_input_tokens):
    """仅观察真实完整模板调用；参考答案不进入该模板。"""
    class Observed:
        calls=0;proof=None
        def apply_chat_template(self,messages,**kwargs):
            self.calls+=1
            if kwargs!={'tokenize':True,'add_generation_prompt':True}:
                raise ValueError('Unexpected complete-table template settings')
            proof=[{'role':m['role'],'content_sha256':text_sha(m['content'])} for m in messages]
            ids=tokenizer.apply_chat_template(messages,**kwargs)
            h=hashlib.sha256()
            for offset in range(0,len(ids),32768):
                chunk=ids[offset:offset+32768];h.update(struct.pack('<'+'I'*len(chunk),*chunk))
            self.proof={'messages':proof,'input_ids_uint32_le_sha256':h.hexdigest(),'input_tokens':len(ids)}
            return ids
    observer=Observed();started=time.perf_counter()
    try:
        n=complete_input_tokens(sample,observer)
    except (MemoryError,OverflowError) as exc:
        return {'complete_input_tokens':None,'length_group':'unknown','error':type(exc).__name__,
            'actual_template_calls':observer.calls,'proof':None,'cpu_seconds':time.perf_counter()-started}
    if observer.calls!=1 or observer.proof['input_tokens']!=n:raise ValueError('Exact original length entry required')
    return {'complete_input_tokens':n,'length_group':'short' if n<=3584 else 'long','error':None,
        'actual_template_calls':1,'proof':observer.proof,'cpu_seconds':time.perf_counter()-started}


def audit(root,library,parent,tables):
    read=lambda p:json.loads(p.read_text())
    for name,value in read(root/'input-sha256.json').items():
        if sha(root/name)!=value:raise ValueError('Length audit package changed')
    if sha(library/'input-sha256.json')!='c796e7d43e85983e120aa7b2e863dd0bd9083d810827a812752367d87a09ed72':
        raise ValueError('Wrong original first-request manifest')
    if sha(parent/'report.json')!='9352e4e8f8cc9778b72d30a062c4ccb53604189c09b745960fbea6610a1c797b':
        raise ValueError('Wrong original raw-table audit')
    manifest=read(library/'input-sha256.json')
    for name,value in manifest.items():
        if sha(library/name)!=value:raise ValueError('Frozen normalization/template/tokenizer changed')
    sys.path.insert(0,str(library/'source'))
    from tableqa.data import digest
    from tableqa.chapter4 import load_parquet_table,original_path
    from tableqa.longtable import complete_input_tokens,INPUT_LIMIT
    from transformers import AutoTokenizer
    if INPUT_LIMIT!=3584 or not Path(sys.modules['tableqa.longtable'].__file__).resolve().is_relative_to((library/'source').resolve()):
        raise ValueError('Wrong complete-table library')
    samples=read(library/'sources/samples.json');raw=read(parent/'report.json');terminal=read(parent/'terminal.json')
    if (len(samples)!=100 or digest(samples)!='db8a3ea54e22b35eba89a10b99c914db885c36028a967fd5f00b0ef9c516fbce' or
            raw['samples_hash']!=digest(samples) or any(raw['selected_eval_overlap'].values()) or
            terminal['phase']!='chapter4_source_tables_verified' or terminal['exit_code']!=0):
        raise ValueError('Original isolated common train100 required')
    cache=library/'source/runs/hitab-extension-20261117/qa-tokenizer'
    for name,entry in read(cache/'verification.json')['files'].items():
        if sha(cache/name)!=entry['sha256']:raise ValueError('Pinned tokenizer changed')
    tokenizer=AutoTokenizer.from_pretrained(str(cache),local_files_only=True,trust_remote_code=False)
    output=root/'lengths.jsonl'
    if output.exists():raise FileExistsError('Never restart a partial or complete length audit')
    current=None;table=None;table_error=None;counts={'short':0,'long':0,'unknown':0}
    with output.open('x') as stream:
        for index,sample in sorted(enumerate(samples),key=lambda pair:(pair[1]['table_id'],pair[0])):
            tid=sample['table_id']
            if tid!=current:
                table=None;gc.collect();path=original_path(tables,tid)
                if sha(path)!=raw['actual_parquet_files'][tid]['sha256']:raise ValueError('Original Parquet changed')
                current=tid;table_error=None
                try:table=load_parquet_table(path)
                except (MemoryError,OverflowError) as exc:table_error=type(exc).__name__
            measured=(measure({**sample,'table':table},tokenizer,complete_input_tokens) if table_error is None else
                {'complete_input_tokens':None,'length_group':'unknown','error':'table_load_'+table_error,
                 'actual_template_calls':0,'proof':None,'cpu_seconds':None})
            record={'source_index':index,'id':sample['id'],'table_id':tid,
                'original_parquet_sha256':raw['actual_parquet_files'][tid]['sha256'],**measured}
            counts[record['length_group']]+=1;stream.write(json.dumps(record)+'\n');stream.flush();gc.collect()
            (root/'progress.json').write_text(json.dumps({'completed':sum(counts.values()),'total':100,
                'last_source_index':index,'last_table_id':tid,'time':time.time()}))
    report={'sources':100,'tables':len({s['table_id'] for s in samples}),'samples_hash':digest(samples),
        'counts':counts,'input_budget':3584,'generation_reservation':512,'total_budget':4096,
        'template':'frozen tableqa.longtable.complete_input_tokens -> answer phase/full table',
        'tokenizer_role':'original_3B_student','truncated':False,'source_selection_before_length':True,
        'all_complete_lengths_measured':counts['unknown']==0,'real_model_calls':0,'training_approved':False,
        'official_answers_scored':False,'local_replay_claimed':False,'concurrent_with_P0_inference':True,
        'formal_efficiency_measurement':False,'trace_sha256':sha(output),'frozen_payloads_verified':len(manifest),
        'input_sha256':read(root/'input-sha256.json')}
    (root/'report.json').write_text(json.dumps(report,indent=2)+'\n');return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('root','library','parent','tables'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();root=args.root.resolve()
    if (root/'launch.json').exists():raise FileExistsError('Never restart prior length audit')
    # 独立CPU任务设置32GiB地址空间硬限，避免影响并行GPU进程的宿主内存。
    import resource
    resource.setrlimit(resource.RLIMIT_AS,(32*1024**3,32*1024**3));os.nice(10)
    (root/'launch.json').write_text(json.dumps({'pid':os.getpid(),
        'start_ticks':Path('/proc/self/stat').read_text().rsplit(')',1)[1].split()[19],
        'unix':time.time(),'address_space_limit_bytes':32*1024**3}))
    try:
        result=audit(root,args.library.resolve(),args.parent.resolve(),args.tables.resolve())
        phase='chapter4_complete_lengths_measured' if result['all_complete_lengths_measured'] else 'chapter4_complete_lengths_partial'
        (root/'terminal.json').write_text(json.dumps({'phase':phase,'exit_code':0,'unix':time.time()}))
        print(json.dumps(result),flush=True)
    except BaseException as exc:
        (root/'terminal.json').write_text(json.dumps({'phase':'failed','exit_code':1,'error':repr(exc),'unix':time.time()}))
        raise

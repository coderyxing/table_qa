"""独立CPU验收表示消融：逐条重建消息、执行、成本与官方分数。

必须在真实队列结束后运行。不调用生成模型，不修改原始记录；独立重算报告
写到cpu-verification子目录。tokenizer只验证真实提示长度，不模拟模型效果。
"""
import argparse
import csv
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys

from tableqa.data import adapt, digest, read_jsonl, table_fingerprint
from tableqa.experiments import settings
from tableqa.inference import context, system_prompt
from tableqa.models import ContextLimitError
from tableqa.operation_language import FOUR_TYPES
from tableqa.core import TableState
from tableqa.representation import (ARMS, answer_arm, audit_description,
    generate_descriptions, restored_rows, template_rows)
from tableqa.row_abstracts import predict_row_qa


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


class Recorded:
    """只接受由被验收函数重新生成的原消息；异常与返回值均绑定到原轨迹。"""
    def __init__(self, trace, tokenizer, failure=None):
        self.trace, self.tokenizer, self.failure, self.cursor = trace, tokenizer, failure, 0

    def generate(self, messages):
        assert self.cursor < len(self.trace), 'Replay generated an unexpected call'
        entry = self.trace[self.cursor]
        self.cursor += 1
        assert entry['messages'] == messages, 'Visible input differs from frozen computation'
        count = len(self.tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True))
        response = entry['response']
        if response is None:
            if count > 3584:
                raise ContextLimitError(count,3584)
            name, _, message = entry['error'].partition(': ')
            exceptions = {'RuntimeError':RuntimeError,'ValueError':ValueError,'OSError':OSError,
                          'TypeError':TypeError,'StopIteration':StopIteration}
            assert name in exceptions, 'Backend exception needs explicit replay support: ' + name
            raise exceptions[name](message)
        assert response['backend'] == 'local' and not response['cache_hit']
        assert response['input_tokens'] == count <= 3584
        assert 0 < response['output_tokens'] <= 512
        return deepcopy(response)

    def finished(self):
        assert self.cursor == len(self.trace), 'Frozen calls were not fully consumed'


def stable_equal(actual, expected, keys):
    for key in keys:
        assert actual.get(key) == expected.get(key), key


def trace_equal(actual, expected):
    assert len(actual) == len(expected)
    for left,right in zip(actual,expected):
        stable_equal(left,right,['phase','messages','response','accepted','error'])


def metric_equal(actual, expected):
    stable_equal(actual,expected,['model_calls','repairs','input_tokens','output_tokens',
                                 'input_context_overflow','output_limit_hits'])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--source',type=Path,required=True)
    args=parser.parse_args();root=args.root.resolve()
    if (root/'cpu-verification/report.json').exists():
        raise ValueError('Preserve the previous verification')
    assert load(root/'queue-status.json')['phase']=='complete'
    source=args.source.resolve()
    # 本文件可以在源码冻结后部署；其自身摘要由最终归档清单另行绑定。
    for name,sha in load(source/'source-manifest.json').items():
        assert hashlib.sha256((source/name).read_bytes()).hexdigest()==sha,name
    for item in load(root/'download-manifest.json')['files']:
        assert hashlib.sha256((root/'raw'/item['path']).read_bytes()).hexdigest()==item['sha256']
    from transformers import AutoTokenizer
    teacher_tok=AutoTokenizer.from_pretrained(load(root/'teacher-config.json')['model'],local_files_only=True)
    qa_tok=AutoTokenizer.from_pretrained(load(root/'qa-config.json')['model'],local_files_only=True)
    protocol=load(root/'protocol.json');samples=read_jsonl(root/'samples.jsonl')
    assert digest(load(source/'source-manifest.json'))==protocol['source_manifest_sha256']
    for role in ('teacher','qa'):
        assert load(root/(role+'-config.json'))==protocol[role+'_config']
    assert len(samples)==protocol['n']==100
    assert digest(samples)==protocol['samples_sha256']
    assert len({s['table_id'] for s in samples})==len({table_fingerprint(s['table']) for s in samples})==100
    assert all(s['split']=='validation' and s['dataset']=='wikitq' for s in samples)
    with (root/'raw/data/random-split-1-train.tsv').open(encoding='utf-8') as handle:
        train=list(csv.DictReader(handle,delimiter='\t'))
    assert not {s['id'] for s in samples}&{s['id'] for s in train}
    assert not {s['table_id'] for s in samples}&{s['context'] for s in train}
    cfg=settings(**protocol['settings'])
    all_dev=adapt('wikitq',root/'raw/data/random-split-1-dev.tsv','validation',root/'raw')
    lookup={s['id']:s for s in all_dev}
    assert all(lookup[s['id']]==s for s in samples)
    # 只用ID、表ID和可见初始长度，独立复算最终选题顺序。
    per_table={}
    for sample in all_dev:
        rank=digest([protocol['seed'],'question',sample['id']])
        if sample['table_id'] not in per_table or rank<per_table[sample['table_id']][0]:
            per_table[sample['table_id']]=(rank,sample)
    ordered=sorted((p[1] for p in per_table.values()),key=lambda s:digest([protocol['seed'],'table',s['table_id']]))
    audit={s['id']:s for s in read_jsonl(root/'selection-audit.jsonl')}
    eligible=[];fingerprints=set()
    for s in ordered:
        messages=[{'role':'system','content':system_prompt('A4',operation_protocol=FOUR_TYPES)},
                  {'role':'user','content':context(s,TableState.from_table(s['table']),[],
                     'A4',True,True,1,operation_protocol=FOUR_TYPES)}]
        counts=[len(t.apply_chat_template(messages,tokenize=True,add_generation_prompt=True)) for t in (teacher_tok,qa_tok)]
        assert counts==audit[s['id']]['initial_tokens_teacher_qa']
        fp=table_fingerprint(s['table'])
        if max(counts)<=3584 and fp not in fingerprints:
            eligible.append(s);fingerprints.add(fp)
    assert eligible[:100]==samples and len(eligible)==protocol['eligible_distinct_tables']
    spec=importlib.util.spec_from_file_location('frozen_study',source/'scripts/run_representation_study.py')
    study=importlib.util.module_from_spec(spec);spec.loader.exec_module(study)
    assert len(list((root/'teacher').glob('*.json')))==100
    aggregates={arm:read_jsonl(root/(arm+'-predictions.jsonl')) for arm in ARMS}
    for arm in ARMS:
        assert len(aggregates[arm])==100
        assert [p['id'] for p in aggregates[arm]]==[s['id'] for s in samples]
        assert len(list((root/'qa'/arm).glob('*.json')))==100
    preparation_count=0;summary_rows=0;qa_count=0;backend_calls=0
    for index,sample in enumerate(samples):
        name=study.filename(index,sample)
        saved=load(root/'teacher'/name)
        assert saved['sample_hash']==digest(sample) and saved['protocol_hash']==digest(protocol)
        p=saved['preparation'];replay=Recorded(p['generation_trace'],teacher_tok,p['failure'])
        rebuilt=predict_row_qa(sample,replay,cfg,preparation_only=True);replay.finished()
        stable_equal(rebuilt,p,['status','answer','failure','operations','operation_chain','trace','errors','evidence'])
        trace_equal(rebuilt['generation_trace'],p['generation_trace']);metric_equal(rebuilt['metrics'],p['metrics'])
        rows=restored_rows(sample,p) if p['status']=='prepared' else []
        assert rows==saved['rows']
        preparation_count+=p['status']=='prepared'
        summary=saved['summary'];replay=Recorded(summary['generation_trace'],teacher_tok,summary['failure'])
        rebuilt=generate_descriptions(sample,p,replay,cfg);replay.finished()
        stable_equal(rebuilt,summary,['status','descriptions','failure'])
        trace_equal(rebuilt['generation_trace'],summary['generation_trace']);metric_equal(rebuilt['metrics'],summary['metrics'])
        summary_rows+=len(summary['descriptions'])
        backend_calls+=p['metrics']['model_calls']+summary['metrics']['model_calls']
        for arm in ARMS:
            prediction=load(root/'qa'/arm/name)
            assert prediction==aggregates[arm][index], 'Scored aggregate differs from saved per-question prediction'
            replay=Recorded(prediction['generation_trace'],qa_tok,prediction['failure'])
            rebuilt=answer_arm(sample,p,summary,arm,replay,cfg);replay.finished()
            stable_equal(rebuilt,prediction,['id','dataset','status','answer','failure','initial_messages',
                                             'common_preparation_hash','summary_hash'])
            trace_equal(rebuilt['generation_trace'],prediction['generation_trace'])
            metric_equal(rebuilt['metrics'],prediction['metrics'])
            assert prediction['training_approved'] is False
            parts=[p['metrics'],prediction['metrics']['qa']]
            if arm=='model':parts.insert(1,summary['metrics'])
            assert prediction['metrics']['common_preparation']==p['metrics']
            assert prediction['metrics']['summary']==(summary['metrics'] if arm=='model' else None)
            for field in ('model_seconds','total_seconds'):
                assert abs(prediction['metrics'][field]-sum(part[field] for part in parts))<1e-8
            qa_count+=1;backend_calls+=prediction['metrics']['qa']['model_calls']
    jobs=study.review_inputs(root,samples)
    assert {p.stem for p in (root/'review').glob('*.json')}==set(jobs)
    assert {p.name for p in (root/'calibration').glob('*.json')}=={f'{i}.json' for i in range(8)}
    for key,job in jobs.items():
        saved=load(root/'review'/(key+'.json'))
        assert saved['id']==job['sample']['id'] and saved['assignments']==job['assignments']
        actual=saved['result'];replay=Recorded(actual['generation_trace'],teacher_tok,actual['failure'])
        rebuilt=audit_description(job['sample'],job['row'],job['text'],replay);replay.finished()
        stable_equal(rebuilt,actual,['source_hash','text_hash','judgment','failure','reviewer_type','human_review'])
        trace_equal(rebuilt['generation_trace'],actual['generation_trace']);metric_equal(rebuilt['metrics'],actual['metrics'])
    # 校准的期望标签只用于离线核算，也重新核对审计模型真正收到的固定输入。
    calibration_texts=['City = Alpha; Count (units) = 2','The City is Alpha; Count (units) is 2.',
        'Count (units) = 2; City = Alpha','City: Alpha. Count (units): 2.',
        'City = Beta; Count (units) = 2','City = Alpha; Count (units) = 999',
        'City = Alpha','City = Alpha; Count (units) = 2; this is the unique highest row.']
    calibration_row={'row_id':'r0','fields':[{'column':'c0','header':'City','value':'Alpha'},
                                          {'column':'c1','header':'Count (units)','value':2}]}
    for index,text in enumerate(calibration_texts):
        saved=load(root/'calibration'/f'{index}.json')
        assert saved['expected']==(index<4)
        actual=saved['result'];replay=Recorded(actual['generation_trace'],teacher_tok,actual['failure'])
        rebuilt=audit_description({'question':'Which city?'},calibration_row,text,replay);replay.finished()
        stable_equal(rebuilt,actual,['source_hash','text_hash','judgment','failure'])
        trace_equal(rebuilt['generation_trace'],actual['generation_trace']);metric_equal(rebuilt['metrics'],actual['metrics'])
    # 明确复制输入到独立目录再重算，绝不覆盖真实队列生成的原报告。
    independent=root/'cpu-verification/independent-report'
    independent.mkdir(parents=True,exist_ok=False)
    for name in ['raw','teacher','qa','review','calibration']:
        shutil.copytree(root/name,independent/name)
    for name in ['samples.jsonl']+[a+'-predictions.jsonl' for a in ARMS]:
        shutil.copy2(root/name,independent/name)
    study.report(independent,protocol,samples)
    assert load(independent/'report.json')==load(root/'report.json')
    for arm in ARMS:
        assert load(independent/'official'/arm/'scores.json')==load(root/'official'/arm/'scores.json')
    result={'passed':True,'n':len(samples),'independent_tables':100,'preparations_replayed':len(samples),
            'prepared':preparation_count,'summary_rows_replayed':summary_rows,
            'arm_predictions_replayed':qa_count,'inference_calls_verified':backend_calls,
            'AI_review_jobs_replayed':len(jobs),'official_scores_and_report_exactly_recomputed':True,
            'AI_calibration_items_replayed':8,
            'human_review':False,'formal_test':False}
    (root/'cpu-verification/report.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result),flush=True)
    supplementary=root/'analyze_representation_study.py'
    if supplementary.exists():
        subprocess.run([sys.executable,'-B',str(supplementary),'--root',str(root)],check=True)


if __name__=='__main__':main()

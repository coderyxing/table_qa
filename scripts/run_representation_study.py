"""冻结并执行第三章开发表示消融；各阶段可按同一绑定安全续跑。

顺序：freeze → teacher(32B公共计划/逐行摘要) → qa(同一3B三组)
→ audit(32B盲审文本) → report(官方判分与配对区间)。不训练，不访问test。
"""
import argparse
from collections import Counter
from dataclasses import asdict
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import sys

from tableqa.core import TableState
from tableqa.data import adapt, digest, read_jsonl, table_fingerprint, write_jsonl
from tableqa.evaluation import paired_bootstrap, quantile
from tableqa.experiments import settings
from tableqa.inference import context, system_prompt
from tableqa.models import make_model
from tableqa.operation_language import FOUR_TYPES
from tableqa.representation import (ARMS, answer_arm, audit_description,
    generate_descriptions, restored_rows, template_rows)
from tableqa.row_abstracts import predict_row_qa


def save(path, value):
    """同目录临时文件后原子提交；完成文件是续跑的最小单位。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(path)


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def filename(index, sample):
    return f"{index:04d}-{digest([sample['dataset'], sample['id']])[:12]}.json"


def config(root, role):
    return load(root / (role + '-config.json'))


def freeze(root, raw, n, seed):
    """仅按题面身份、表和输入长度选题；每表一题，不用参考答案或既有成绩。"""
    if (root / 'protocol.json').exists():
        raise ValueError('Freeze already exists; preserve it')
    from transformers import AutoTokenizer
    import csv
    for role in ('teacher', 'qa'):
        backend = config(root, role)
        if backend.get('backend') != 'local' or backend.get('cache') or backend.get('adapter'):
            raise ValueError('Use uncached, unadapted local bases for this development comparison')
    dev = raw / 'data/random-split-1-dev.tsv'
    with (raw / 'data/random-split-1-train.tsv').open(encoding='utf-8') as handle:
        train = list(csv.DictReader(handle, delimiter='\t'))
    samples = adapt('wikitq', dev, 'validation', raw)
    assert not {s['table_id'] for s in samples} & {s['context'] for s in train}
    assert not {s['id'] for s in samples} & {s['id'] for s in train}
    cfg = settings('A4', operation_protocol=FOUR_TYPES, compact=True, max_repairs=1)
    tokenizers = [AutoTokenizer.from_pretrained(config(root, role)['model'], local_files_only=True)
                  for role in ('teacher', 'qa')]
    per_table = {}
    for sample in samples:
        key = digest([seed, 'question', sample['id']])
        current = per_table.get(sample['table_id'])
        if current is None or key < current[0]:
            per_table[sample['table_id']] = (key, sample)
    candidates = sorted((v[1] for v in per_table.values()),
                        key=lambda s: digest([seed, 'table', s['table_id']]))
    checked, eligible, fingerprints = [], [], set()
    for sample in candidates:
        messages = [{'role':'system','content':system_prompt('A4', operation_protocol=FOUR_TYPES)},
                    {'role':'user','content':context(sample,TableState.from_table(sample['table']),[],
                         'A4', True, True, 1, operation_protocol=FOUR_TYPES)}]
        tokens = [len(tok.apply_chat_template(messages, tokenize=True, add_generation_prompt=True))
                  for tok in tokenizers]
        fingerprint = table_fingerprint(sample['table'])
        reason = 'input_over_budget' if max(tokens) > 3584 else ('duplicate_table_content' if fingerprint in fingerprints else None)
        checked.append({'id':sample['id'],'table_id':sample['table_id'],
                        'initial_tokens_teacher_qa':tokens,'excluded':reason})
        if not reason:
            fingerprints.add(fingerprint)
            eligible.append(sample)
    if len(eligible) < n:
        raise ValueError('Insufficient independent in-budget development tables')
    selected = eligible[:n]
    manifest = load(Path(__file__).resolve().parents[1] / 'source-manifest.json')
    protocol = {'study':'representation-dev-v1','development_only':True,'n':n,'seed':seed,
        'upstream':load(root/'upstream-commit.json'), 'dataset':'wikitq','split':'validation',
        'selection':'one hash-selected question per hash-ranked official split-1 dev table; initial prompts fit both tokenizers; no answer/score filter',
        'official_dev_questions':len(samples),'official_dev_tables':len(per_table),
        'eligible_distinct_tables':len(eligible),'exclusions':dict(Counter(r['excluded'] for r in checked if r['excluded'])),
        'official_train_table_id_overlap':0,'official_train_question_id_overlap':0,
        'historical_trained_adapters_used':False,'historical_training_content_audit':'not available on GPU14; only unadapted public bases used',
        'samples_sha256':digest(selected),'source_manifest_sha256':digest(manifest),
        'settings':asdict(cfg),'arms':list(ARMS),'teacher_config':config(root,'teacher'),'qa_config':config(root,'qa'),
        'budgets':{'input_tokens_per_call':3584,'generation_tokens_per_call':512,
            'preparation_operations':8,'shared_repairs_per_arm':1,'summary_calls':64,
            'same_upper_limits':True,'equal_realized_compute':False},
        'cost_policy':'common preparation charged to every hypothetical pipeline; actual experiment computes it once; summary charged only to model; offline audit and warmup excluded and separately recorded',
        'failure_policy':'all selected questions remain in every arm; also report prepared subset and common QA-call subset without selecting on scores',
        'statistics':'10000 paired table bootstrap resamples; one question per distinct table; single greedy seed; not seed variance',
        'review':'one independent-prompt 32B AI critic, blind to answer/reference/arm; same public base as generator; not human ground truth; eight controlled calibration items',
        'adoption_gate':'development support only if model beats both controls with pairwise CI lower>0, mean end-to-end latency <=2x template, and no higher AI-flagged factual error rate; any missing review/calibration failure means inconclusive',
        'not_training_data':True}
    write_jsonl(root/'samples.jsonl', selected)
    write_jsonl(root/'selection-audit.jsonl', checked)
    save(root/'protocol.json', protocol)
    print(json.dumps({'frozen':True,'n':n,'eligible_tables':len(eligible),'exclusions':protocol['exclusions']}),flush=True)


def binding(root):
    """每阶段重新验证样本、源码、配置身份，拒绝续跑到不同实验。"""
    protocol = load(root/'protocol.json')
    samples = read_jsonl(root/'samples.jsonl')
    assert digest(samples) == protocol['samples_sha256']
    source = Path(__file__).resolve().parents[1]
    manifest = load(source/'source-manifest.json')
    assert digest(manifest) == protocol['source_manifest_sha256']
    for name, sha in manifest.items():
        assert hashlib.sha256((source/name).read_bytes()).hexdigest() == sha, name
    for role in ('teacher','qa'):
        assert config(root,role) == protocol[role+'_config']
    return protocol, samples, settings(**protocol['settings'])


def warmup(model, root, phase):
    """单独保存合成预热，避免将加载／预热时间混入开发推理计时。"""
    response=model.generate([{'role':'system','content':'Return exactly {"answer":["warmup"]}.'},
                             {'role':'user','content':'Synthetic warmup. Return the requested JSON.'}])
    save(root/(phase+'-warmup.json'),response)


def teacher(root, protocol, samples, cfg):
    """公共计划只执行一次；模型摘要失败也保留该题的公共行供另外两组回答。"""
    model = make_model(config(root,'teacher'))
    warmup(model,root,'teacher')
    for index, sample in enumerate(samples):
        path=root/'teacher'/filename(index,sample)
        if path.exists():
            assert load(path)['sample_hash']==digest(sample)
            continue
        preparation=predict_row_qa(sample,model,cfg,preparation_only=True)
        summary=generate_descriptions(sample,preparation,model,cfg)
        rows=restored_rows(sample,preparation) if preparation['status']=='prepared' else []
        result={'sample_hash':digest(sample),'protocol_hash':digest(protocol),
                'preparation':preparation,'rows':rows,'summary':summary}
        save(path,result)
        save(root/'progress.json',{'phase':'teacher','completed':index+1,'planned':len(samples)})
        print(json.dumps({'phase':'teacher','i':index+1,'id':sample['id'],'status':preparation['status'],
                          'rows':len(rows),'summary':summary['status']},ensure_ascii=False),flush=True)


def qa(root, protocol, samples, cfg):
    """按六种排列轮换三组运行顺序；使用同一未适配3B、相同提示和解码预算。"""
    assert len(list((root/'teacher').glob('*.json')))==len(samples)
    model=make_model(config(root,'qa'))
    warmup(model,root,'qa')
    orders=list(itertools.permutations(ARMS))
    for index,sample in enumerate(samples):
        common=load(root/'teacher'/filename(index,sample))
        assert common['sample_hash']==digest(sample) and common['protocol_hash']==digest(protocol)
        for arm in orders[index%len(orders)]:
            path=root/'qa'/arm/filename(index,sample)
            if path.exists():continue
            result=answer_arm(sample,common['preparation'],common['summary'],arm,model,cfg)
            save(path,result)
        save(root/'progress.json',{'phase':'qa','completed':index+1,'planned':len(samples)})
        print(json.dumps({'phase':'qa','i':index+1,'id':sample['id']},ensure_ascii=False),flush=True)
    for arm in ARMS:
        write_jsonl(root/(arm+'-predictions.jsonl'),[load(root/'qa'/arm/filename(i,s)) for i,s in enumerate(samples)])


def review_inputs(root, samples):
    """生成盲审任务；相同来源和相同文本只审一次，保留组与行的离线映射。"""
    jobs={}
    for index,sample in enumerate(samples):
        item=load(root/'teacher'/filename(index,sample))
        for arm,descriptions in [('template',template_rows(item['rows'])),('model',item['summary']['descriptions'])]:
            rows={r['row_id']:r for r in item['rows']}
            for description in descriptions:
                row=rows[description['row_id']]
                key=digest([sample['id'],row,description['text']])
                jobs.setdefault(key,{'sample':sample,'row':row,'text':description['text'],'assignments':[]})['assignments'].append(arm)
    return jobs


def audit(root, protocol, samples):
    """离线事实审计不影响答案筛选；全部失败与未知保留在审计覆盖率中。"""
    assert all((root/(arm+'-predictions.jsonl')).exists() for arm in ARMS)
    model=make_model(config(root,'teacher'))
    warmup(model,root,'audit')
    calibration=[]
    for index in range(8):
        row={'row_id':'r0','fields':[{'column':'c0','header':'City','value':'Alpha'},
                                    {'column':'c1','header':'Count (units)','value':2}]}
        faithful=['City = Alpha; Count (units) = 2','The City is Alpha; Count (units) is 2.',
                  'Count (units) = 2; City = Alpha','City: Alpha. Count (units): 2.']
        corrupted=['City = Beta; Count (units) = 2','City = Alpha; Count (units) = 999',
                   'City = Alpha','City = Alpha; Count (units) = 2; this is the unique highest row.']
        text=(faithful+corrupted)[index]
        path=root/'calibration'/f'{index}.json'
        if not path.exists():
            save(path,{'expected':index<4,'result':audit_description({'question':'Which city?'} ,row,text,model)})
        calibration.append(load(path))
    jobs=review_inputs(root,samples)
    for index,(key,job) in enumerate(sorted(jobs.items())):
        path=root/'review'/(key+'.json')
        if path.exists():continue
        result=audit_description(job['sample'],job['row'],job['text'],model)
        save(path,{'id':job['sample']['id'],'assignments':job['assignments'],'result':result})
        save(root/'progress.json',{'phase':'audit','completed':index+1,'planned':len(jobs)})
        print(json.dumps({'phase':'audit','i':index+1,'planned':len(jobs)},ensure_ascii=False),flush=True)
    save(root/'audit-complete.json',{'jobs':len(jobs),'calibration':len(calibration)})


def report(root, protocol, samples):
    """官方算法判分；失败进入分母，并分别展示条件子组与缺失成本。"""
    common=[load(root/'teacher'/filename(i,s)) for i,s in enumerate(samples)]
    prepared=[i for i,item in enumerate(common) if item['preparation']['status']=='prepared']
    predictions={arm:read_jsonl(root/(arm+'-predictions.jsonl')) for arm in ARMS}
    score_lists={}
    for arm in ARMS:
        command=[sys.executable,'-B',str(Path(__file__).with_name('evaluate_wtq_official.py')),
            str(root/'samples.jsonl'),str(root/(arm+'-predictions.jsonl')),str(root/'official'/arm),
            '--evaluator',str(root/'raw/evaluator.py'),'--tagged',str(root/'raw/tagged/data')]
        subprocess.run(command,check=True,stdout=subprocess.PIPE,text=True)
        scores=load(root/'official'/arm/'scores.json')
        lookup={r['id']:r['score'] for r in scores['scores']}
        score_lists[arm]=[lookup[s['id']] for s in samples]
    result={'development_only':True,'formal_test':False,'n':len(samples),'tables':len({s['table_id'] for s in samples}),
            'prepared_n':len(prepared),'arms':{},'paired':{},'AI_review':{},'protocol_hash':digest(protocol)}
    for arm,rows in predictions.items():
        assert [p['id'] for p in rows]==[s['id'] for s in samples]
        def average(field,part=None):
            values=[(p['metrics'][part] if part else p['metrics'])[field] for p in rows]
            known=[v for v in values if v is not None]
            return {'mean_all':sum(known)/len(values) if len(known)==len(values) else None,
                    'known_n':len(known),'known_sum':sum(known)}
        times=[p['metrics']['total_seconds'] for p in rows]
        success=[p['metrics']['total_seconds'] for p in rows if p['status']=='ok']
        result['arms'][arm]={'correct':sum(score_lists[arm]),'accuracy':sum(score_lists[arm])/len(samples),
            'prepared_accuracy':sum(score_lists[arm][i] for i in prepared)/len(prepared) if prepared else None,
            'success':sum(p['status']=='ok' for p in rows),'qa_attempted':sum(p['metrics']['qa']['model_calls']>0 for p in rows),
            'input_context_failures':sum(p['metrics']['input_context_overflow'] for p in rows),
            'cost':{field:average(field) for field in ('model_calls','input_tokens','output_tokens','model_seconds','total_seconds')},
            'qa_cost':{field:average(field,'qa') for field in ('model_calls','input_tokens','output_tokens','model_seconds','total_seconds')},
            'p50_seconds':quantile(times,.5),'p95_seconds':quantile(times,.95),
            'successful_p50_seconds':quantile(success,.5) if success else None,
            'successful_p95_seconds':quantile(success,.95) if success else None}
    for control in ('table','template'):
        result['paired']['model_minus_'+control]=paired_bootstrap(score_lists[control],score_lists['model'],10000,2052)
    common_qa=[i for i in range(len(samples)) if all(predictions[a][i]['metrics']['qa']['model_calls']>0 for a in ARMS)]
    result['common_qa_n']=len(common_qa)
    result['common_qa_accuracy']={a:sum(score_lists[a][i] for i in common_qa)/len(common_qa) if common_qa else None for a in ARMS}
    expected_rows=sum(len(c['rows']) for c in common)
    generated_rows=sum(len(c['summary']['descriptions']) for c in common)
    result['model_description_coverage']={'expected_rows':expected_rows,'generated_rows':generated_rows,
        'row_coverage':generated_rows/expected_rows if expected_rows else None,
        'summary_complete_questions':sum(c['preparation']['status']=='prepared' and c['summary']['status']=='ok' for c in common),
        'mechanical_field_coverage_on_accepted_descriptions':1.0 if generated_rows else None,
        'semantic_correctness_proven':False}
    for arm in ('template','model'):
        reviews=[load(root/'review'/(key+'.json'))['result'] for key,j in review_inputs(root,samples).items() if arm in j['assignments']]
        judgments=[r['judgment'] for r in reviews if r['judgment'] is not None]
        flags=sum(not j['supported'] for j in judgments)
        result['AI_review'][arm]={'total_descriptions':len(reviews),'reviewed':len(judgments),
            'flagged':flags,'flag_rate_reviewed':flags/len(judgments) if judgments else None,
            'unknown':len(reviews)-len(judgments),'human_review':False}
    calibration=[load(p) for p in sorted((root/'calibration').glob('*.json'))]
    result['AI_calibration']={'n':len(calibration),'correct':sum(c['result']['judgment'] is not None and c['result']['judgment']['supported']==c['expected'] for c in calibration)}
    # 实际实验只支付一次公共前缀；不能把三条假设管线相加后冒称实际消耗。
    inference_parts=[item[k]['metrics'] for item in common for k in ('preparation','summary')]
    inference_parts += [p['metrics']['qa'] for arm in ARMS for p in predictions[arm]]
    review_parts=[load(p)['result']['metrics'] for p in (root/'review').glob('*.json')]
    review_parts += [c['result']['metrics'] for c in calibration]
    result['actual_experiment_cost']={}
    for name,parts in [('inference',inference_parts),('offline_AI_audit',review_parts)]:
        result['actual_experiment_cost'][name]={}
        for field in ('model_calls','input_tokens','output_tokens','model_seconds','total_seconds'):
            values=[p[field] for p in parts]
            known=[v for v in values if v is not None]
            result['actual_experiment_cost'][name][field]={'known_sum':sum(known),'known_n':len(known),
                                                          'parts':len(values),'complete':len(known)==len(values)}
    template_time=result['arms']['template']['cost']['total_seconds']['mean_all']
    model_time=result['arms']['model']['cost']['total_seconds']['mean_all']
    ai=result['AI_review']
    result['adoption_gate']={'both_pairwise_ci_positive':all(v['ci95'][0]>0 for v in result['paired'].values()),
        'latency_within_2x_template':model_time<=2*template_time,
        'AI_review_complete_and_calibrated':all(v['unknown']==0 for v in ai.values()) and result['AI_calibration']=={'n':8,'correct':8},
        'no_higher_AI_flag_rate':ai['model']['flag_rate_reviewed'] is not None and ai['template']['flag_rate_reviewed'] is not None and ai['model']['flag_rate_reviewed']<=ai['template']['flag_rate_reviewed']}
    result['development_gate_passed']=all(result['adoption_gate'].values())
    save(root/'report.json',result)
    text=['# 第三章开发集表示消融','',f"固定{len(samples)}题／{result['tables']}张表，公共计划成功{len(prepared)}题。单个greedy种子，非正式test。",'',
          '| 表示 | 官方正确/全量 | 全量准确率 | 准备成功子组准确率 | QA尝试 | 均值端到端秒 | P50/P95秒 |',
          '|---|---:|---:|---:|---:|---:|---:|']
    for arm,a in result['arms'].items():
        conditional=f"{a['prepared_accuracy']:.1%}" if a['prepared_accuracy'] is not None else 'N/A'
        text.append(f"| {arm} | {a['correct']}/{len(samples)} | {a['accuracy']:.1%} | {conditional} | {a['qa_attempted']} | {a['cost']['total_seconds']['mean_all']:.3f} | {a['p50_seconds']:.3f}/{a['p95_seconds']:.3f} |")
    text+=['','配对原表bootstrap 95%区间（模型摘要减对照）：']
    for key,value in result['paired'].items():text.append(f"- {key}: {value['difference_b_minus_a']:.3%}, CI={value['ci95']}")
    text+=['',f"AI事实审计：{json.dumps(result['AI_review'],ensure_ascii=False)}。校准：{result['AI_calibration']}。这是独立提示的同底座AI判断，不能当作真人事实错误率。",'',
        f"行级覆盖：{result['model_description_coverage']}。缺失摘要不剔除该题。",'',
        f"预设开发采用门槛：{result['adoption_gate']}；通过={result['development_gate_passed']}。未通过时保留模型摘要为待改进实验条件，不据此开展正式收益声明。",'',
        '各组预算上限相同，实际计算不等量；model组额外摘要成本已计入。公共计划在实际实验只生成一次，在各假设管线的端到端成本中各计一次。离线AI审计与预热不计推理成本。完整token、失败、已知成本覆盖率和条件子组见report.json。']
    (root/'report.md').write_text('\n'.join(text)+'\n',encoding='utf-8')
    save(root/'progress.json',{'phase':'complete','n':len(samples)})
    print(json.dumps({'report_complete':True,'accuracy':{a:v['accuracy'] for a,v in result['arms'].items()},'gate_passed':result['development_gate_passed']}),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=['freeze','teacher','qa','audit','report'])
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--n',type=int,default=100)
    parser.add_argument('--seed',type=int,default=2052)
    args=parser.parse_args();root=args.root.resolve()
    if args.phase=='freeze':freeze(root,root/'raw',args.n,args.seed);return
    protocol,samples,cfg=binding(root)
    if args.phase=='teacher':teacher(root,protocol,samples,cfg)
    elif args.phase=='qa':qa(root,protocol,samples,cfg)
    elif args.phase=='audit':audit(root,protocol,samples)
    else:report(root,protocol,samples)


if __name__=='__main__':main()

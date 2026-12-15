"""只用已核验缓存离线拆分few-shot阶段；未知保留，不生成新答案。"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys


def diagnose(output):
    if output.exists():raise ValueError('Preserve prior stage diagnostic')
    repo=Path(__file__).resolve().parents[1];base=repo/'runs/tabfact-five-execution-20261130';root=base/'final-verified'
    proof=json.loads((base/'local-independent-replay.json').read_text(encoding='utf-8'))
    if proof.get('plan_records_replayed')!=500 or proof.get('qa_records_replayed')!=500 or not proof.get('official_and_paired_report_exact'):
        raise ValueError('Complete independent replay required')
    manifest=json.loads((root/'archive-manifest.json').read_text(encoding='utf-8'))
    for name,h in manifest.items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest()!=h:raise ValueError('Archive differs')
    # 新分析工具独立加载；消息构造/执行全部使用原归档源码。
    spec=importlib.util.spec_from_file_location('diagnostic_exact_cache',repo/'tableqa/exact_message_cache.py')
    cache=importlib.util.module_from_spec(spec);spec.loader.exec_module(cache)
    sys.path.insert(0,str(root/'source'));sys.path.append(str(repo/'runs/hitab-tokenizer-runtime'))
    from transformers import AutoTokenizer
    from tableqa.data import digest
    from tableqa.inference import public,parse
    from tableqa.row_abstracts import validate_answer
    from tableqa.representation import restored_rows
    from tableqa.tabfact_reflexion import _qa_messages
    proposal=json.loads((root/'baseline/proposal.json').read_text(encoding='utf-8'))
    folder=repo/'runs/hitab-extension-20261117/qa-tokenizer'
    for name in ('tokenizer.json','tokenizer_config.json','vocab.json','merges.txt'):
        if hashlib.sha256((folder/name).read_bytes()).hexdigest()!=proposal['model_files']['qa'][name]:raise ValueError('Tokenizer changed')
    tok=AutoTokenizer.from_pretrained(folder,local_files_only=True)
    model={k:proposal[k] for k in ('models','model_files','adapter_identities')}
    # 仅QA身份；规划器身份不影响同源、同QA模型的精确消息查找。
    model={'qa':model['models']['qa'],'qa_files':model['model_files']['qa'],'adapters':model['adapter_identities']}
    samples=json.loads((root/'baseline/samples.json').read_text(encoding='utf-8'));records={};entries=[]
    for arm in ('baseline','budget2','fewshot','reflection','both'):
        p=json.loads((root/arm/'proposal.json').read_text(encoding='utf-8'))
        if p['models']['qa']!=model['qa'] or p['model_files']['qa']!=model['qa_files'] or p['adapter_identities']!=model['adapters']:
            raise ValueError('QA models differ')
        records[arm]=[]
        for i,s in enumerate(samples):
            row=json.loads((root/arm/'results'/f'{i:03d}.json').read_text(encoding='utf-8'));records[arm].append(row)
            if row['sample_hash']!=digest(s):raise ValueError('Source differs')
            q=row['prediction'];trace=q['generation_trace']
            if len(trace)!=1 or not trace[0]['accepted'] or trace[0]['response'] is None:continue
            e=trace[0];ids=tok.apply_chat_template(e['messages'],tokenize=True,add_generation_prompt=True)
            if ids!=e['response']['input_token_ids']:raise ValueError('Actual input IDs differ')
            answer=validate_answer(parse(e['response']['text']),'verification')
            if q['status']!='ok' or answer!=q['answer']:raise ValueError('Cached answer invalid')
            entries.append({'key':cache.fingerprint(digest(public(s)),model,e['messages'],ids),'answer':answer,'origin':f'{arm}/{i:03d}'})
    cases=[];summary={}
    for name,plan_arm,qa_variant in [('plan_examples_only','fewshot','baseline'),('qa_examples_only','baseline','fewshot')]:
        counts={'matched':0,'missing':0,'conflicting':0,'upstream_failure':0};known_correct=0
        baseline_correct=fewshot_correct=0
        for i,s in enumerate(samples):
            p=records[plan_arm][i]['preparation']
            if p['status']!='prepared':result={'status':'upstream_failure','cache_sources':[]}
            else:
                messages=_qa_messages(public(s),restored_rows(s,p),'template',qa_variant)
                ids=tok.apply_chat_template(messages,tokenize=True,add_generation_prompt=True)
                result=cache.lookup(entries,digest(public(s)),model,messages,ids)
            counts[result['status']]+=1
            # gold只在匹配完成之后计分，绝不参与cache key/来源选择。
            if result['status']=='matched':
                known_correct+=result['answer']==s['reference']
                for arm in ('baseline','fewshot'):
                    original=records[arm][i]['prediction']
                    value=original['status']=='ok' and original['answer']==s['reference']
                    if arm=='baseline':baseline_correct+=value
                    else:fewshot_correct+=value
            cases.append({'diagnostic':name,'id':s['id'],**result})
        unknown=counts['missing']+counts['conflicting']
        summary[name]={'counts':counts,'known_correct':known_correct,'unknown_answers':unknown,
            'matched_subset_original_baseline_correct':baseline_correct,
            'matched_subset_original_fewshot_correct':fewshot_correct,
            'full100_accuracy_identification_bounds':[known_correct/100,(known_correct+unknown)/100],
            'complete_accuracy_measured':unknown==0,'not_a_new_gpu_experiment':True}
    output.mkdir(parents=True)
    (output/'cases.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in cases),encoding='utf-8')
    result={'scope':'post-hoc cache-based stage diagnosis on existing train100; not new performance measurement',
            'summary':summary,'new_model_calls':0,'reference_used_for_cache_selection':False,'default_changed':False}
    (output/'report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);diagnose(p.parse_args().output)

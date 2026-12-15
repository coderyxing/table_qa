"""独立数值视图新训练来源CPU预检；不启动GPU、不按格式支持挑题。"""
import argparse
from dataclasses import replace
import json
from pathlib import Path

from tableqa.accuracy_repair import prepare as base_prepare, answer as base_answer
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.fresh_training_sources import select_sources
from tableqa.models import ReplayModel
from tableqa.numeric_view_pipeline import prepare as numeric_prepare, answer as numeric_answer, identity
from tableqa.operation_language import FOUR_TYPES_NUMERIC
from scripts.audit_numeric_views import table_profiles
from scripts.run_accuracy_study import cfg
from scripts.run_fixed_context_qa import sha


def prepare(output, tokenizer_path):
    """先按身份固定100题，再看预算/格式；超限和不适用来源均保留。"""
    from transformers import AutoTokenizer
    repo = Path(__file__).resolve().parents[1]
    if output.exists():raise ValueError('Preserve prior numeric-view cohort')
    pool_dir = repo/'runs/accuracy-repair-goal-20261113/official-qa-pool-4096-v2-verified/wikitq'
    pool = read_jsonl(pool_dir/'source-samples.jsonl')
    protocol = json.loads((pool_dir/'protocol.json').read_text(encoding='utf-8'))
    if len(pool)!=4096 or digest(pool)!=protocol['sources_hash']:raise ValueError('Official train pool differs')
    previous = json.loads((repo/'runs/page-title-pair-cpu-20261127/preflight.json').read_text(encoding='utf-8'))
    blocked_paths = [repo/p for p in previous['blocked_input_sha256']]
    blocked_paths.append(repo/'runs/page-title-pair-v2-ready-20261127/baseline/samples.json')
    bindings = {};blocked = []
    for path in blocked_paths:
        rows = json.loads(path.read_text(encoding='utf-8')) if path.suffix=='.json' else read_jsonl(path)
        blocked.extend({k:s[k] for k in ('id','dataset','table_id','table')} for s in rows)
        bindings[str(path.relative_to(repo))] = sha(path)
    samples, selection = select_sources(pool,blocked,count=100,seed='numeric-view-new-train-pair-20261127')
    model = json.loads((repo/'runs/r2-training-pilot-ready-20261123/proposal.json').read_text(encoding='utf-8'))
    token_files = {n:sha(tokenizer_path/n) for n in ('tokenizer.json','tokenizer_config.json','vocab.json','merges.txt')}
    if any(model['model_files']['teacher'][n]!=h for n,h in token_files.items()):raise ValueError('Teacher tokenizer differs')
    tok = AutoTokenizer.from_pretrained(tokenizer_path,local_files_only=True)
    settings = cfg();candidate_settings = replace(settings,operation_protocol=FOUR_TYPES_NUMERIC)
    cases = []
    for sample in samples:
        row = {'id':sample['id'],'table_id':sample['table_id']};messages = {}
        for arm, configuration in [('baseline',settings),('numeric',candidate_settings)]:
            plan_model = ReplayModel([{'operations':[{'op':'Generate_key_rows_abstract'}]}])
            qa_model = ReplayModel([{'answer':['CPU_FIXTURE_ONLY']}])
            if arm=='baseline':
                p = base_prepare(sample,plan_model,configuration,'R2')
                q = base_answer(sample,p,qa_model,configuration,'R2')
            else:
                p = numeric_prepare(sample,plan_model,configuration)
                q = numeric_answer(sample,p,qa_model,configuration)
            if p['status']!='prepared' or q['status']!='ok':raise ValueError('Actual CPU fixture entry failed')
            msg = p['generation_trace'][0]['messages'];ids = tok.apply_chat_template(msg,tokenize=True,add_generation_prompt=True)
            messages[arm]=(msg,q['initial_messages'])
            row[arm]={'first_plan_tokens':len(ids),'first_plan_messages_hash':digest(msg),
                      'first_plan_input_ids_hash':digest(ids),'whole_table_fixture_qa_messages_hash':digest(q['initial_messages'])}
        if messages['baseline'][1]!=messages['numeric'][1]:raise ValueError('Numeric candidate unexpectedly changes QA messages')
        a=json.loads(messages['baseline'][0][1]['content']);b=json.loads(messages['numeric'][0][1]['content'])
        a.pop('prompt_version');b.pop('prompt_version')
        if a!=b:raise ValueError('Numeric candidate unexpectedly changes visible table or question')
        # 格式覆盖在选题之后统计，不能将无支持的题排除或替换。
        row['format_profiles']=table_profiles(sample['table'])
        cases.append(row)
    summary={arm:{'max_first_plan':max(r[arm]['first_plan_tokens'] for r in cases),
                  'first_plan_over3584':sum(r[arm]['first_plan_tokens']>3584 for r in cases)} for arm in ('baseline','numeric')}
    result={'scope':'CPU-only source, actual entry-message and tokenizer preflight; not GPU freeze or accuracy',
            'selection':selection,'samples_hash':digest(samples),'cases_hash':digest(cases),
            'blocked_input_sha256':bindings,'teacher_tokenizer_files':token_files,
            'candidate_method':identity(candidate_settings),'initial_prompt_preflight':summary,
            'sources_with_any_matching_cell':sum(bool(c['format_profiles']) for c in cases),
            'sources_with_uniform_complete_column':sum(any(p['one_format_covers_all_rows'] for p in c['format_profiles']) for c in cases),
            'same_visible_source_data_except_protocol_version':True,'fixture_qa_messages_exact':True,
            'synthetic_plan_fixture_records':200,'synthetic_qa_fixture_records':200,
            'new_model_generations':0,'weight_training':False,'gpu_started':False,'default_changed':False,
            'overbudget_policy':'retain every selected question; never replace or truncate',
            'actual_qa_budget_depends_on_future_model_plan':True,
            'format_support_is_not_question_correctability':True,'future_gpu_scope_not_frozen':True}
    output.mkdir(parents=True)
    write_jsonl(output/'samples.jsonl',samples);write_jsonl(output/'cases.jsonl',cases)
    (output/'preflight.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ('selection','initial_prompt_preflight','sources_with_any_matching_cell','sources_with_uniform_complete_column','new_model_generations')},ensure_ascii=False))
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--tokenizer',type=Path,required=True)
    a=p.parse_args();prepare(a.output,a.tokenizer)

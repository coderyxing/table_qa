"""逐字核对恢复接口与100历史R2计划/91QA；不生成新模型预测。"""
import hashlib
import json
from pathlib import Path

from tableqa.r2_messages import plan_messages,qa_messages,method_spec
from tableqa.r2_legacy_prompts import TEACHER_SYSTEM,QA_SYSTEM,PLAN_INSTRUCTION
from tableqa.data import digest


def main():
    root=Path(__file__).resolve().parents[1];out=root/'runs/r2-interface-restoration-20261119'
    if (out/'verification.json').exists():raise ValueError('Preserve existing restoration evidence')
    sample_path=root/'runs/teacher-contract-v3b-20261116/final-verified/fetaqa/samples.jsonl'
    qa_path=root/'runs/teacher-contract-v3b-20261116/final-verified/fetaqa/baseline/predictions.jsonl'
    samples=[json.loads(l) for l in sample_path.read_text(encoding='utf-8').splitlines()]
    qa={r['id']:r for r in [json.loads(l) for l in qa_path.read_text(encoding='utf-8').splitlines()]}
    directory=root/'runs/accuracy-repair-goal-20261113/development-fetaqa-verified/development/fetaqa/R2/plan'
    records={r['preparation']['id']:r for r in [json.loads(p.read_text(encoding='utf-8')) for p in sorted(directory.glob('*.json'))]}
    if not (len(samples)==len(qa)==len(records)==100):raise ValueError('Exact original development coverage required')
    rows=[];qa_count=0
    for sample in samples:
        prep=records[sample['id']]['preparation'];old_plan=prep['generation_trace'][0]['messages']
        if old_plan[0]['content']!=TEACHER_SYSTEM or json.loads(old_plan[1]['content'])['instruction']!=PLAN_INSTRUCTION:
            raise ValueError('Historical teacher asset changed')
        rebuilt=plan_messages(sample)
        if rebuilt!=old_plan:raise ValueError('Plan message bytes differ: '+sample['id'])
        pred=qa[sample['id']]
        if pred['common_preparation_hash']!=digest(prep):raise ValueError('Historical QA source binding changed')
        matched_qa=None
        if prep['status']=='prepared':
            if pred['initial_messages'][0]['content']!=QA_SYSTEM:raise ValueError('Historical QA asset changed')
            restored,_=qa_messages(sample,prep['operation_chain'])
            if restored!=pred['initial_messages']:raise ValueError('QA message bytes differ: '+sample['id'])
            matched_qa=True;qa_count+=1
        rows.append({'id':sample['id'],'sample_hash':digest(sample),'plan_messages_exact':True,
                     'qa_messages_exact':matched_qa,'upstream_status':prep['status']})
    # 原型只给raw headers/rows；此处只证明接口差异，不推断它造成多少错题。
    prototype=root/'runs/row-structure-pair-execution-20261119/final-verified/results/component'
    prototype_rows=[]
    for path in sorted(prototype.glob('*.json')):
        record=json.loads(path.read_text(encoding='utf-8'))
        entry=record['generation_trace'][0];payload=json.loads(entry['messages'][1]['content'])
        table=payload['sample']['table']
        prototype_rows.append({'id':record['id'],'header_form':'list_of_names' if isinstance(table['headers'],list) else 'other',
             'explicit_column_id_mapping_present':'original_headers' in table or 'columns' in table,
             'explicit_row_ids_present':'row_ids' in table,
             'complete_r2_teacher_rules_present':'Never guess a numeric conversion' in entry['messages'][0]['content'],
             'qa_is_historical_single_task':next((e['messages'][0]['content']==QA_SYSTEM for e in record['generation_trace'] if e['phase']=='qa'),None)})
    result={'method':method_spec(),'historical_plan_messages_exact':len(rows),'historical_qa_messages_exact':qa_count,
            'historical_upstream_failures_retained':100-qa_count,'new_model_calls':0,'accuracy_improvement_proven':False,
            'scope':'message byte compatibility and prototype interface audit; not old-library execution identity',
            'asset_hashes':{'teacher':digest(TEACHER_SYSTEM),'qa':digest(QA_SYSTEM),'instruction':digest(PLAN_INSTRUCTION)},
            'source_hashes':{p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in
                 ['tableqa/r2_messages.py','tableqa/r2_legacy_prompts.py','scripts/audit_r2_interface.py']},
            'historical_rows':rows,'prototype_rows':prototype_rows}
    out.mkdir(exist_ok=True);(out/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k not in ['historical_rows','prototype_rows','source_hashes']},ensure_ascii=False))


if __name__=='__main__':main()

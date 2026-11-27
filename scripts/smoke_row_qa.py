"""在本地真实模型上验证第三章 v2 的两个合成实例，不作为数据集成绩。

用法：python scripts/smoke_row_qa.py --config MODEL.json --tokenizer LOCAL_3B --output NEW_DIR
不下载模型，不访问测试集，不复用已有输出目录，也不把合成记录加入正式训练池。
"""
import argparse
import json
from pathlib import Path
import time

from tableqa.chapter3 import teacher_prediction
from tableqa.cli import metadata, save
from tableqa.core import TableState
from tableqa.data import example, write_jsonl
from tableqa.distillation import build_records
from tableqa.evaluation import diagnostic_score
from tableqa.inference import context, system_prompt
from tableqa.models import make_model
from tableqa.operation_language import FOUR_TYPES
from tableqa.quality import audit_trajectory
from tableqa.training import encode_record


def fixtures():
    """覆盖多行列表和跨行聚合；参考答案只留在评测/监督侧。"""
    return [
        example('wikitq', 'train', 'synthetic:rowqa:1', 'synthetic-rowqa-list',
                ['City', 'Year', 'Sales (units)'],
                [['Hangzhou', 2023, 300], ['Nanjing', 2023, 250]],
                'Which cities have sales of at least 200 units in 2023?',
                ['Hangzhou', 'Nanjing'], synthetic=True),
        example('wikitq', 'train', 'synthetic:rowqa:2', 'synthetic-rowqa-sum',
                ['City', 'Year', 'Sales (units)'],
                [['Hangzhou', 2023, 100], ['Hangzhou', 2023, 200],
                 ['Nanjing', 2023, 250], ['Nanjing', 2022, 400]],
                'Which city has the highest total sales in 2023?', ['Hangzhou'], synthetic=True),
    ]


def main():
    """先预检真实 tokenizer，再加载教师；逐题保存原始结果和所有失败。"""
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('config', 'tokenizer', 'output'):
        parser.add_argument('--' + option, required=True)
    args = parser.parse_args()
    root = Path(args.output)
    if root.exists() and any(root.iterdir()):
        raise ValueError('Preserve the previous smoke run; use a new output directory')
    root.mkdir(parents=True, exist_ok=True)
    config = json.loads(Path(args.config).read_text(encoding='utf-8'))
    if config.get('backend', 'local') != 'local' or config.get('cache'):
        raise ValueError('This smoke requires a real uncached local model')
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(args.tokenizer, local_files_only=True)
    samples = fixtures()
    initial = []
    for sample in samples:
        messages = [{'role': 'system', 'content': system_prompt('A4', operation_protocol=FOUR_TYPES)},
                    {'role': 'user', 'content': context(sample, TableState.from_table(sample['table']), [],
                     'A4', operation_protocol=FOUR_TYPES)}]
        count = len(tok.apply_chat_template(messages, tokenize=True, add_generation_prompt=True))
        if count > 3584:
            raise ValueError('Synthetic initial prompt exceeds the student input budget')
        initial.append({'id': sample['id'], 'student_input_tokens': count})
    save(root/'preflight.json', {'operation_protocol': FOUR_TYPES, 'initial_prompts': initial,
                               'student_tokenizer': args.tokenizer, 'synthetic_data': True})
    write_jsonl(root/'samples.jsonl', samples)
    save(root/'run.json', {**metadata(config), 'operation_protocol': FOUR_TYPES,
                          'synthetic_data': True, 'fixture_only': False, 'student_tokenizer': args.tokenizer})
    model = make_model(config)
    predictions, audits, records, budgets = [], [], [], []
    started = time.perf_counter()
    for sample in samples:
        pred = teacher_prediction(sample, model, 'dynamic', {})
        predictions.append(pred)
        quality = audit_trajectory(sample, pred)
        row = {'id': sample['id'], 'status': pred['status'], 'answer': pred['answer'],
               'synthetic_answer_match': diagnostic_score(pred, sample), 'quality': quality,
               'phase_calls': pred['metrics']['phase_calls'], 'model_calls': pred['metrics']['model_calls']}
        audits.append(row)
        # 编译或预算检查出错时，也保留刚完成的真实模型回复。
        write_jsonl(root/'predictions.jsonl', predictions)
        write_jsonl(root/'audit.jsonl', audits)
        if quality['decision'].startswith('accepted_'):
            compiled = build_records(sample, pred['operations'], 'B2', operation_protocol=FOUR_TYPES,
                                     prediction=pred)
            for record in compiled:
                encoded = encode_record(record, tok, 4096)
                prefix = tok.apply_chat_template(record['messages'], tokenize=True, add_generation_prompt=True)
                full = tok.apply_chat_template(record['messages'] + [{'role':'assistant','content':record['target']}],
                                               tokenize=True, add_generation_prompt=False)
                if (full[:len(prefix)] != prefix or len(full) > 4096 or len(prefix) > 3584
                        or len(encoded['input_ids']) - len(prefix) > 512):
                    raise ValueError('Training chat-template prefix or sequence budget mismatch')
                budgets.append({'id':record['id'],'stage':record['stage'],
                                'input_tokens':len(prefix),'full_tokens':len(full),
                                'encoded_tokens':len(encoded['input_ids'])})
            records.extend(compiled)
        write_jsonl(root/'predictions.jsonl', predictions)
        write_jsonl(root/'audit.jsonl', audits)
        write_jsonl(root/'records.jsonl', records)
        save(root/'progress.json', {'attempted':len(predictions),'planned':len(samples),
                                   'complete':len(predictions)==len(samples)})
        print(json.dumps(row, ensure_ascii=False), flush=True)
    passed = sum(a['synthetic_answer_match'] == 1 and a['quality']['decision'].startswith('accepted_') for a in audits)
    report = {'real_model':True,'synthetic_data':True,'fixture_only':False,'formal_dataset_score':False,
              'operation_protocol':FOUR_TYPES,'attempted':len(samples),'passed':passed,
              'records':len(records),'record_budgets':budgets,'all_records_fit':bool(budgets) and all(b['full_tokens']<=4096 for b in budgets),
              'elapsed_without_loading_seconds':time.perf_counter()-started,
              'model_calls':sum(p['metrics']['model_calls'] for p in predictions),
              'input_tokens':sum(p['metrics']['input_tokens'] for p in predictions)
                             if all(p['metrics']['input_tokens'] is not None for p in predictions) else None,
              'output_tokens':sum(p['metrics']['output_tokens'] for p in predictions)
                              if all(p['metrics']['output_tokens'] is not None for p in predictions) else None}
    save(root/'report.json', report)
    print(json.dumps({'completed':True,'passed':passed,'attempted':len(samples),'records':len(records)},ensure_ascii=False),flush=True)


if __name__ == '__main__':
    main()

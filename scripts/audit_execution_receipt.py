"""只核对原三集开发输入和执行证据；不读确认/test，不调用模型。"""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path

from tableqa.data import digest
from tableqa.execution_receipt import replay_receipt, qa_messages, method_spec


def main(workspace, output):
    from transformers import AutoTokenizer
    base = workspace/'runs/teacher-contract-v3b-20261116/final-verified'
    repair = workspace/'runs/accuracy-repair-goal-20261113'
    inputs = {}

    def read(path):
        raw = path.read_bytes()
        inputs[path.relative_to(workspace).as_posix()] = hashlib.sha256(raw).hexdigest()
        if path.suffix == '.jsonl':
            return [json.loads(x) for x in raw.decode('utf-8').splitlines() if x.strip()]
        return json.loads(raw)

    cache = workspace/'runs/hitab-extension-20261117/qa-tokenizer'
    for name, item in read(cache/'verification.json')['files'].items():
        assert hashlib.sha256((cache/name).read_bytes()).hexdigest() == item['sha256']
    tokenizer = AutoTokenizer.from_pretrained(str(cache), local_files_only=True, trust_remote_code=False)
    count = lambda messages: len(tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True))
    assert not output.exists(), 'Preserve previous input audit'
    report = {'method': method_spec(), 'scope': 'original development only; CPU data consistency and readout audit',
              'new_model_calls': 0, 'confirmation_read': False, 'test_read': False, 'groups': {}}
    all_cases = []
    for ds in ['wikitq', 'tabfact', 'fetaqa']:
        sources = read(base/ds/'samples.jsonl')
        predictions = read(base/ds/'baseline/predictions.jsonl')
        protocol = read(base/ds/'protocol.json')
        assert len(sources) == len(predictions) == 100 and digest(sources) == protocol['samples_hash']
        assert digest(predictions) == protocol['baseline_predictions_hash']
        history = 'development-fetaqa-verified' if ds == 'fetaqa' else 'completed-512-artifacts-20261115'
        plan_root = repair/history/'development'/ds/'R2/plan'
        plans = {item['preparation']['id']: item for p in sorted(plan_root.glob('*.json')) for item in [read(p)]}
        assert set(plans) == {s['id'] for s in sources}
        stats = Counter(); raw_files = set(); lengths = []
        for sample, prediction in zip(sources, predictions):
            uid = sample['id'];item = plans[uid];prep = item['preparation']
            assert sample['split'] in ('validation', 'dev') and prediction['id'] == uid
            assert item['sample_hash'] == digest(sample) and prediction['common_preparation_hash'] == digest(prep)
            case = {'dataset': ds, 'id': uid, 'sample_hash': digest(sample),
                    'preparation_hash': digest(prep), 'prediction_hash': digest(prediction)}
            # 仅打开这100道已用题实际引用的CSV，不遍历新表或打开完整dev标签源。
            if ds in ('wikitq', 'tabfact'):
                raw_root = (workspace/'runs/chapter3-representation-dev-20261112/raw' if ds == 'wikitq'
                            else workspace/'runs/chapter3-representation-extensions-20261112/raw-tabfact/data/all_csv')
                path = (raw_root/sample['table_id']).resolve()
                assert path.is_relative_to(raw_root.resolve())
                if path.exists():
                    inputs[path.relative_to(workspace).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
                    raw_files.add(path)
                    kwargs = {'escapechar': '\\'} if ds == 'wikitq' else {'delimiter': '#'}
                    with path.open(encoding='utf-8', newline='') as stream:
                        matrix = list(csv.reader(stream, **kwargs))
                    exact = matrix == [sample['table']['headers']]+sample['table']['rows']
                    assert exact, 'Raw/canonical matrix differs: '+uid
                    stats['raw_question_records_exact'] += 1
                    case['raw_csv_matrix_exact'] = True
                else:
                    stats['raw_file_missing'] += 1
                    case['raw_csv_matrix_exact'] = None
            if prep['status'] != 'prepared':
                stats['preparation_failed'] += 1
                case['status'] = 'original_preparation_failure_preserved'
                all_cases.append(case);continue
            receipt, state, trace = replay_receipt(sample, prep)
            stats['prepared_replayed'] += 1
            payload = json.loads(prediction['initial_messages'][1]['content'])
            assert payload.get('table_title', '') == sample.get('title', '')
            stats['qa_title_exact'] += 1
            stats['nonempty_source_titles'] += bool(sample.get('title'))
            grouped = any(op['op'] == 'group_aggregate' for op in prep['operations'])
            missing = [f'c{i}' for i in range(len(sample['table']['headers'])) if f'c{i}' not in state.columns]
            stats['nonaggregate_missing_columns'] += bool(state.rows and not grouped and missing)
            case.update(status='prepared', receipt=receipt, final_columns=state.columns,
                        missing_original_columns=missing, grouped=grouped,
                        original_table_title_exact=True)
            if ds == 'tabfact':
                case['original_official_correct_offline_only'] = int(prediction['status']=='ok' and prediction['answer']==sample['reference'])
            if ds in ('wikitq', 'tabfact'):
                new, _, replayed = qa_messages(sample, prep, 'template')
                assert replayed == trace and new[0] == prediction['initial_messages'][0]
                data = json.loads(new[1]['content']);data.pop('execution_receipt', None)
                assert digest(data) == digest(payload), 'Primary QA evidence changed'
                length = count(new);lengths.append(length)
                case.update(receipt_qa_messages=new, receipt_qa_tokens=length,
                            qa_changed=new != prediction['initial_messages'])
                stats['qa_system_and_primary_payload_exact'] += 1
                stats['receipt_added'] += case['qa_changed']
                stats['receipt_qa_over3584'] += length > 3584
            all_cases.append(case)
        report['groups'][ds] = {**dict(stats), 'distinct_raw_files_checked': len(raw_files),
                                'max_receipt_qa_tokens': max(lengths) if lengths else None}
    report.update(raw_matrix_check_limit='reader consistency with frozen canonical data; no claim of independent official-parser equivalence',
                  receipt_limit='same QA input can still represent different truths if the teacher discarded the needed comparison population',
                  accuracy_improvement_proven=False, human_review_complete=0, training_approved=0,
                  input_manifest_hash=digest(inputs))
    output.mkdir(parents=True)
    for name, data in [('verification.json', report), ('input-manifest.json', inputs), ('cases.json', all_cases)]:
        (output/name).write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, default=Path('.'));parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args();main(args.workspace.resolve(), args.output.resolve())

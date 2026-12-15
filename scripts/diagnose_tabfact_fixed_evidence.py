"""Replay TabFact QA with independently checked evidence from the original table."""

import argparse
import json
from pathlib import Path
import subprocess

from tableqa.accuracy_repair import official_qa_record, qa_messages
from tableqa.core import TableState
from tableqa.data import digest, read_jsonl
from tableqa.domain_objective import encode_parts
from tableqa.domain_training import checkpoint_identity
from tableqa.evaluation import diagnostic_score
from tableqa.inference import parse, public
from tableqa.row_abstracts import source_rows


# Zero-based indices in the frozen development sample. Each pair records the
# original row numbers and columns sufficient to assess the statement.
EVIDENCE = {
    8: ([16], [1, 5]),
    14: ([10], [1, 2]),
    15: ([3], [3, 4]),
    21: ([3, 11], [2, 3]),
    25: ([1], [0, 1, 5]),
    26: ([1, 4], [0, 2, 3, 6, 7]),
    50: ([1, 12, 18], [0, 2, 3]),
    95: (range(23), [0, 4]),
}
SAMPLE_HASH = 'f0e5660593bfcd3c33d3db6147ca1e8668337121b6d0e56f17ee7dc3fdb557a6'
GPU0 = 'GPU-3fef85e4-6d70-b157-1d50-d40d2ad0efbe'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write(path, value):
    with path.open('x', encoding='utf-8') as handle:
        json.dump(value, handle, ensure_ascii=True, indent=2)
        handle.write('\n')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def device_available():
    result = subprocess.check_output(
        ['nvidia-smi', '--query-compute-apps=gpu_uuid,pid', '--format=csv,noheader'],
        text=True,
    )
    return all(line.split(',')[0].strip() != GPU0 for line in result.splitlines())


def build(root):
    from transformers import AutoTokenizer

    batch = root / 'seed42-original-development'
    selected = batch / 'evaluations/B2/checkpoint-10'
    samples = read_jsonl(batch / 'samples.jsonl')
    require(len(samples) == 100 and digest(samples) == SAMPLE_HASH, 'Development source changed')
    protocol = read(selected / 'protocol.json')
    proof = read(selected / 'independent-replay.json')
    report = read(selected / 'report.json')
    predictions = read_jsonl(selected / 'predictions.jsonl')
    model = protocol['model']
    require(protocol['group'] == 'B2' and protocol['seed'] == 42 and
            protocol['samples_hash'] == SAMPLE_HASH and proof['passed'] is True,
            'Wrong evaluation protocol')
    require(proof['protocol_hash'] == digest(protocol) and proof['report_hash'] == digest(report) and
            proof['predictions_hash'] == digest(predictions), 'Evaluation or replay proof changed')
    require(checkpoint_identity(Path(model['adapter'])) == protocol['checkpoint_files'], 'Adapter changed')
    tokenizer = AutoTokenizer.from_pretrained(model['model'], local_files_only=True)
    cases = []
    for index, (row_ids, columns) in EVIDENCE.items():
        sample = samples[index]
        case = read(selected / f'case-{index:03}.json')
        require(case['binding'] == digest([protocol, sample]) and case['prediction'] == predictions[index],
                f'Case binding changed at {index}')
        original = case['prediction']['initial_messages']
        visible = public(sample)
        rows = source_rows(visible, TableState.from_table(sample['table']), [])
        new_rows = [
            {**rows[i], 'fields': [rows[i]['fields'][j] for j in columns]}
            for i in row_ids
        ]
        replacement = qa_messages(visible, new_rows, 'template')
        old_payload, new_payload = (json.loads(x[1]['content']) for x in (original, replacement))
        for payload in (old_payload, new_payload):
            require(set(payload) == {'phase', 'question', 'task', 'table_title', 'empty_result', 'evidence'},
                    'Unexpected QA fields')
        prompt_fields = ('phase', 'question', 'task', 'table_title')
        require(original[0] == replacement[0] and
                all(old_payload[key] == new_payload[key] for key in prompt_fields) and original != replacement,
                f'Comparison changes more than evidence or reuses the same evidence at {index}')
        prompts = {'original': original, 'verified': replacement}
        budgets = {
            arm: len(tokenizer.apply_chat_template(prompt, tokenize=True, add_generation_prompt=True))
            for arm, prompt in prompts.items()
        }
        require(all(0 < n <= min(model['max_input_tokens'], 4096 - model['max_new_tokens'])
                    for n in budgets.values()), f'Prompt over budget at {index}')
        cases.append({'index': index, 'id': sample['id'], 'prompts': prompts, 'input_tokens': budgets,
                      'source_rows': list(row_ids), 'source_columns': columns})

    records = read_jsonl(root / 'payload/training-data/B0.jsonl')
    require(len(records) == len({row['sample']['id'] for row in records}) == 71,
            'Answer-only pilot requires the same 71 sources')
    answer_budget = []
    for item in records:
        sample = item['sample']
        record = official_qa_record(sample, None)
        target = record['target']
        encoded = encode_parts(record['messages'], target, [(0, len(target), 4, 1, False)], tokenizer)
        input_tokens, target_tokens = encoded['prompt_tokens'], encoded['target_tokens']
        answer_budget.append({'id': sample['id'], 'input_tokens': input_tokens, 'target_tokens': target_tokens,
                              'passed': input_tokens <= 3584 and target_tokens <= 512 and
                              input_tokens + target_tokens <= 4096})
    return {'sample_hash': SAMPLE_HASH, 'model': model, 'checkpoint_files': protocol['checkpoint_files'],
            'cases': cases, 'max_qa_calls': 2 * len(cases), 'answer_only_budget': answer_budget}


def run(root, frozen, output):
    import os
    import torch
    from tableqa.models import make_model

    require(os.environ.get('CUDA_VISIBLE_DEVICES') == GPU0 and device_available() and
            torch.cuda.device_count() == 1, 'Single assigned GPU0 must be idle')
    manifest = read(frozen)
    require(manifest == build(root), 'Frozen diagnostic inputs changed')
    output.mkdir()
    model = make_model(manifest['model'])
    samples = read_jsonl(root / 'seed42-original-development/samples.jsonl')
    records = []
    for case in manifest['cases']:
        sample = samples[case['index']]
        require(sample['id'] == case['id'], 'Scoring sample mismatch')
        row = {'index': case['index'], 'id': case['id'], 'arms': {}}
        for arm, prompt in case['prompts'].items():
            response = model.generate(prompt)
            require(response['input_tokens'] == case['input_tokens'][arm], 'Token budget replay differs')
            try:
                value = parse(response['text'])
                answer = value['answer']
                require(set(value) == {'answer'} and type(answer) is int and answer in (0, 1),
                        'Invalid TabFact answer')
            except (ValueError, KeyError, TypeError):
                answer = None
            prediction = {'status': 'failed' if answer is None else 'ok', 'answer': answer}
            row['arms'][arm] = {'response': response, 'answer': answer,
                                'correct': diagnostic_score(prediction, sample)}
        write(output / f"case-{case['index']:03}.json", row)
        records.append(row)
    require(len(records) * 2 == manifest['max_qa_calls'], 'Incomplete diagnostic coverage')
    counts = {arm: sum(row['arms'][arm]['correct'] for row in records) for arm in ('original', 'verified')}
    write(output / 'report.json', {'manifest_hash': digest(manifest), 'counts': counts, 'rows': records})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('freeze', 'run'))
    parser.add_argument('root', type=Path)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.stage == 'freeze':
        manifest = build(args.root)
        if args.manifest.exists():
            require(read(args.manifest) == manifest, 'Existing manifest differs')
        else:
            write(args.manifest, manifest)
        print(json.dumps(manifest))
    else:
        require(args.output is not None, 'Output directory required')
        run(args.root, args.manifest, args.output)


if __name__ == '__main__':
    main()

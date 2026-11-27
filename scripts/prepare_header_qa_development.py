"""仅准备待批准的原开发固定计划QA对照；只做CPU，不提供自动推理阶段。

训练侧规则保持冻结，回到早已使用过的原开发100题检查消息/预算。
这不是确认集，也不能据其重新选择规则。基线分数直接引用历史报告；
没有新模型输出或判分，最终执行范围必须由用户另行选择。
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from tableqa.accuracy_repair import qa_messages
from tableqa.data import digest, table_fingerprint
from tableqa.header_qa_candidate import METHOD, transform_messages
from tableqa.inference import public
from tableqa.representation import restored_rows
from scripts.check_column_context_budget import verify_tokenizer


OLD = Path('runs/teacher-contract-v3b-20261116/final-verified/fetaqa')
PLANS = Path('runs/accuracy-repair-goal-20261113/development-fetaqa-verified/development/fetaqa/R2/plan')
TRAIN_CPU = Path('runs/header-structure-cpu-20261119')
CODE = ['tableqa/column_context.py', 'tableqa/header_structure.py', 'tableqa/compact_column_context.py',
        'tableqa/header_qa_candidate.py', 'scripts/prepare_header_qa_development.py']


def require(condition, message):
    if not condition:
        raise ValueError(message)


def prepare(workspace, output):
    files = {}
    def read(path):
        full = workspace / path; raw = full.read_bytes()
        files[path.as_posix()] = hashlib.sha256(raw).hexdigest()
        if path.suffix == '.jsonl':
            return [json.loads(x) for x in raw.decode('utf-8').splitlines() if x.strip()]
        return json.loads(raw)
    training_protocol = read(TRAIN_CPU / 'protocol.json')
    compact_protocol = read(TRAIN_CPU / 'compact-protocol.json')
    training_verified = read(TRAIN_CPU / 'verification.json')
    require(training_verified['passed'] is True, 'Training CPU candidate not verified')
    for name, sha in {**training_protocol['code_hashes'], **compact_protocol['code_hashes']}.items():
        require(hashlib.sha256((workspace / name).read_bytes()).hexdigest() == sha, 'Frozen training-side code changed')
    old = read(OLD / 'protocol.json')
    samples, baseline = read(OLD / 'samples.jsonl'), read(OLD / 'baseline/predictions.jsonl')
    require(old['samples_hash'] == digest(samples) and old['baseline_predictions_hash'] == digest(baseline),
            'Historical sample/prediction identity changed')
    require(len(samples) == len(baseline) == 100 and
            [s['id'] for s in samples] == [p['id'] for p in baseline] and
            all(s['dataset'] == 'fetaqa' and s['split'] == 'validation' for s in samples),
            'Original development only, full ordered coverage required')
    prep_index = {}
    for path in sorted((workspace / PLANS).glob('*.json')):
        item = read(path.relative_to(workspace)); prep = item['preparation']
        require(prep['id'] not in prep_index, 'Duplicate shared preparation')
        prep_index[prep['id']] = item
    require(set(prep_index) == {s['id'] for s in samples}, 'Incomplete shared preparations')
    from transformers import AutoTokenizer
    tokroot = workspace / 'runs/hitab-extension-20261117/qa-tokenizer'
    tok_identity = verify_tokenizer(tokroot)
    tokenizer = AutoTokenizer.from_pretrained(tokroot, local_files_only=True)
    messages, rows, preps = [], [], []
    for s, b in zip(samples, baseline):
        item = prep_index[s['id']]; prep = item['preparation']; preps.append(prep)
        require(item['sample_hash'] == digest(s) and b['common_preparation_hash'] == digest(prep), 'Shared preparation differs')
        require(type(prep['metrics']['repairs']) is int and 0 <= prep['metrics']['repairs'] <= 1, 'Invalid shared repair accounting')
        row = {'id': s['id'], 'table_fingerprint': table_fingerprint(s['table']),
               'preparation_status': prep['status'], 'plan_repairs_used': prep['metrics']['repairs'],
               'new_qa_calls': 0 if prep['status'] != 'prepared' else 1,
               'qa_repair_slots': 0 if prep['status'] != 'prepared' else 1 - prep['metrics']['repairs']}
        if prep['status'] != 'prepared':
            require(b['status'] == 'failed' and not b.get('initial_messages'), 'Unexpected baseline QA after upstream failure')
            row['applicability'] = 'upstream_failure_retained'
        else:
            original = qa_messages(public(s), restored_rows(s, prep), 'table')
            require(original == b['initial_messages'], 'Reconstructed old QA messages differ')
            trace = [g for g in b['generation_trace'] if g.get('phase') == 'qa']
            old_n = len(tokenizer.apply_chat_template(original, tokenize=True, add_generation_prompt=True))
            require(trace and trace[0]['messages'] == original and trace[0]['response']['input_tokens'] == old_n,
                    'Historical first QA token calibration differs')
            candidate, info = transform_messages(public(s), original)
            stripped = {'dataset': s['dataset'], 'task': s['task'], 'table': s['table'], 'question': s['question']}
            require(transform_messages(stripped, original)[0] == candidate, 'Private supervision changes candidate messages')
            new_n = len(tokenizer.apply_chat_template(candidate, tokenize=True, add_generation_prompt=True))
            row.update(applicability=info['applicability'], context_added=info['context_added'],
                       original_input_tokens=old_n, candidate_input_tokens=new_n,
                       candidate_over_3584=new_n > 3584, messages_changed=candidate != original,
                       original_messages_hash=digest(original), candidate_messages_hash=digest(candidate))
            messages.append({'id': s['id'], 'messages': candidate, 'initial_message_hash': digest(candidate),
                             'preparation_hash': digest(prep), 'execution_approved': False})
        rows.append(row)
    first_calls = sum(r['new_qa_calls'] for r in rows)
    repair_calls = sum(r['qa_repair_slots'] for r in rows)
    proposal = {'method': METHOD, 'scope': 'one fixed original-development QA context contrast',
                'execution_approved': False, 'new_model_calls_started': 0, 'training': False,
                'new_teacher_calls': 0, 'confirmation_used': False, 'test_used': False,
                'original_development_read': True, 'n': 100,
                'tables': len({r['table_fingerprint'] for r in rows}),
                'samples_hash': digest(samples), 'baseline_hash': digest(baseline), 'preparations_hash': digest(preps),
                'expected_messages_hash': digest(messages), 'expected_rows_hash': digest(rows),
                'parent_training_method_hash': compact_protocol['method_hash'],
                'settings': old['settings'], 'qa_model': old['qa_model'], 'qa_adapter_hash': old['qa_adapter_hash'],
                'frozen_execution_library_hash': old['source_hash'],
                'baseline_metrics': old['baseline']['metrics'],
                'model_precision': 'bfloat16', 'do_sample': False, 'seed': 42,
                'input_limit': 3584, 'generation_limit': 512, 'max_question_repairs_including_teacher': 1,
                'applicability_counts': dict(Counter(r['applicability'] for r in rows)),
                'first_qa_calls': first_calls, 'maximum_additional_qa_repairs': repair_calls,
                'maximum_qa_attempts_excluding_one_warmup': first_calls + repair_calls,
                'initial_candidate_input_tokens': sum(r.get('candidate_input_tokens', 0) for r in rows),
                'maximum_initial_input_tokens': max(r.get('candidate_input_tokens', 0) for r in rows),
                'initial_over_budget': sum(r.get('candidate_over_3584', False) for r in rows),
                'conservative_qa_input_token_cap': sum(r.get('candidate_input_tokens', 0) for r in rows) + 3584 * repair_calls,
                'conservative_qa_output_token_cap': 512 * (first_calls + repair_calls),
                'warmup': 'at most one separate tiny fixed JSON request; log actual tokens and time',
                'unsupported_state_policy': 'unchanged baseline prompt with explicit not-applicable label; not an answer-dependent fallback',
                'primary_metric': 'failure-inclusive corpus SacreBLEU 2.4.3, tok13a smooth exp',
                'secondary_metrics': ['ROUGE-1/2/L', 'schema failures', 'calls/tokens/latency', 'context applicability'],
                'paired_bootstrap': {'unit': 'original table fingerprint', 'repeats': 10000, 'seed': 2086, 'confidence': .95},
                'acceptance': 'report point estimate and CI; do not claim reliable benefit unless lower CI >0; no automatic training or independent confirmation',
                'source_files': files, 'code_hashes': {n: hashlib.sha256((workspace / n).read_bytes()).hexdigest() for n in CODE},
                'tokenizer_identity': tok_identity,
                'remote_requirements_before_loading_model': ['user authorization', 'check GPU/process status without restarting old jobs',
                    'rehash frozen 8a execution library, nine base runtime files and expected LoRA identity',
                    'rebuild all expected QA messages exactly before generation'],
                'required_after_generation': ['retain all 100 records including nine shared preparation failures',
                    'exact real-tokenizer replay of every QA attempt', 'table-paired primary/secondary report',
                    'separate actual model cost from reused teacher cost', 'complete local verified archive']}
    proposal['method_hash'] = digest(proposal)
    output.mkdir(parents=True, exist_ok=True)
    path = output / 'proposal.json'
    if path.exists():
        require(json.loads(path.read_text(encoding='utf-8')) == proposal, 'Preserve existing frozen proposal')
    else:
        path.write_text(json.dumps(proposal, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    for name, values in [('expected-messages.jsonl', messages), ('cpu-applicability.jsonl', rows)]:
        (output / name).write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in values), encoding='utf-8')
    print(json.dumps({k: proposal[k] for k in ['method_hash', 'applicability_counts', 'first_qa_calls',
          'maximum_additional_qa_repairs', 'initial_candidate_input_tokens', 'maximum_initial_input_tokens',
          'initial_over_budget', 'conservative_qa_input_token_cap', 'conservative_qa_output_token_cap']}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--workspace', type=Path, default=Path('.'))
    p.add_argument('--output', type=Path, default=Path('runs/header-qa-development-proposal-20261119'))
    a = p.parse_args()
    prepare(a.workspace.resolve(), a.output.resolve())

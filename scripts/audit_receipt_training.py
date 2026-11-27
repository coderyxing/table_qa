"""核对执行范围候选与已选QA权重的训练输入差异；只读旧训练及原开发文件。"""
import argparse
import hashlib
import json
from pathlib import Path

from tableqa.accuracy_repair import official_qa_record
from tableqa.data import digest
from tableqa.execution_receipt import method_spec
from scripts.run_accuracy_study import cfg


def main(workspace, output):
    if output.exists():
        raise ValueError('Preserve the previous training audit')
    inputs = {}

    def load(path):
        raw = path.read_bytes()
        inputs[path.relative_to(workspace).as_posix()] = hashlib.sha256(raw).hexdigest()
        text = raw.decode('utf-8')
        return ([json.loads(line) for line in text.splitlines() if line.strip()]
                if path.suffix == '.jsonl' else json.loads(text))

    old = workspace/'runs/teacher-contract-v3b-20261116/final-verified'
    audit = load(workspace/'runs/input-execution-audit-20261123/verification.json')
    cases = load(workspace/'runs/input-execution-audit-20261123/cases.json')
    groups = {}
    for ds in ('wikitq', 'tabfact'):
        root = (workspace/'runs/accuracy-repair-goal-20261113/completed-512-artifacts-20261115/official-qa-sft/wikitq'
                if ds == 'wikitq' else workspace/'runs/accuracy-qa-scale-4096-20261115/frozen-inputs/tabfact')
        sources = load(root/'source-samples.jsonl')
        records = load(root/'records.jsonl')
        protocol = load(old/ds/'protocol.json')
        assert len(sources) == len(records) == (512 if ds == 'wikitq' else 4096)
        assert len({s['id'] for s in sources}) == len(sources)
        exact = no_receipt = 0
        for source, record in zip(sources, records):
            assert source['split'] == record['split'] == 'train'
            assert source['id'] == record['id'] and record['source_sample_hash'] == digest(source)
            rebuilt = official_qa_record(source, cfg())
            assert record['messages'] == rebuilt['messages'] and record['target'] == rebuilt['target']
            exact += 1
            no_receipt += 'execution_receipt' not in json.loads(record['messages'][1]['content'])
        selected = [c for c in cases if c['dataset'] == ds]
        assert len(selected) == 100
        # 固定QA对照保留原失败，只对可准备题新增QA；剩余全题修复预算另行核实。
        groups[ds] = {
            'selected_qa_model': protocol['qa_model'],
            'selected_adapter_hash': protocol['qa_adapter_hash'],
            'official_train_sources': len(sources),
            'training_messages_and_targets_rebuilt_exact': exact,
            'training_records_without_execution_receipt': no_receipt,
            'original_development_questions': len(selected),
            'prepared_receipt_inputs': audit['groups'][ds]['prepared_replayed'],
            'preserved_preparation_failures': audit['groups'][ds]['preparation_failed'],
            'max_receipt_input_tokens': audit['groups'][ds]['max_receipt_qa_tokens'],
            'interpretation': 'new QA input field was absent from this adapter training; benefit requires measurement',
        }
    report = {'method': method_spec(), 'groups': groups, 'new_model_calls': 0,
              'confirmation_read': False, 'test_read': False,
              'accuracy_improvement_proven': False, 'default_changed': False,
              'input_manifest_hash': digest(inputs)}
    # 绑定实际CPU候选源码，避免只记录方法名却遗漏后续边界/预算修复。
    code = {}
    for relative in ('tableqa/execution_receipt.py', 'scripts/audit_receipt_training.py',
                     'tests/test_execution_receipt.py'):
        code[relative] = hashlib.sha256((workspace/relative).read_bytes()).hexdigest()
    report['source_files'] = code
    output.mkdir(parents=True)
    for name, value in [('verification.json', report), ('input-manifest.json', inputs)]:
        (output/name).write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, default=Path('.'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    main(args.workspace.resolve(), args.output.resolve())

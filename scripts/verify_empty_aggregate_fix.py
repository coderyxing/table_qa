"""CPU复现空行域校验漏洞；以既有冻结包中的源码为修改前对照。"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import types
import zipfile

from tableqa import core


def main():
    root = Path(__file__).resolve().parents[1]
    output = root / 'runs/aggregate-validation-fix-20261119'
    output.mkdir(parents=True, exist_ok=True)
    archive = root / 'runs/header-structure-cpu-20261119/evidence.zip'
    # 历史包只读加载，不覆盖工作树，也不改旧实验身份。
    with zipfile.ZipFile(archive) as z:
        matches = [n for n in z.namelist() if n.endswith('tableqa/core.py')]
        if len(matches) != 1:
            raise ValueError(f'Expected one archived core, found {matches}')
        old_source = z.read(matches[0])
    old = types.ModuleType('tableqa._aggregate_before_fix')
    sys.modules[old.__name__] = old
    exec(compile(old_source, matches[0], 'exec'), old.__dict__)
    cases = [
        ('unsupported_function', {'op': 'group_aggregate', 'by': ['c0'],
                                 'aggregations': [{'fn': 'median', 'column': 'c1', 'as': 'n'}]}),
        ('missing_numeric_column', {'op': 'group_aggregate', 'by': ['c0'],
                                   'aggregations': [{'fn': 'sum', 'as': 'n'}]}),
        ('invalid_extreme_direction', {'op': 'select', 'mode': 'extreme', 'column': 'c1', 'which': 'middle'}),
    ]
    results = []
    for name, operation in cases:
        row = {'case': name, 'operation': operation}
        for label, module in [('before', old), ('after', core)]:
            state = module.TableState.from_table({'headers': ['Group', 'Value'], 'rows': []})
            before = state.signature()
            try:
                result = module.execute(state, operation)
                row[label] = {'accepted': True, 'rows': result.rows}
            except module.ExecutionError as exc:
                row[label] = {'accepted': False, 'error': str(exc)}
            row[label]['input_unchanged'] = state.signature() == before
        if not (row['before']['accepted'] and not row['after']['accepted']):
            raise AssertionError(row)
        if not all(row[label]['input_unchanged'] for label in ['before', 'after']):
            raise AssertionError('Source state mutated')
        results.append(row)
    replay = json.loads((output / 'development-replay/summary.json').read_text(encoding='utf-8'))
    counts = replay['current_cpu_prepared_trace_replays']
    if sum(counts.values()) != 816:
        raise AssertionError(counts)
    report = {
        'before_core_sha256': hashlib.sha256(old_source).hexdigest(),
        'after_core_sha256': hashlib.sha256(Path(core.__file__).read_bytes()).hexdigest(),
        'before_archive_sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
        'cases': results, 'prepared_trace_replays': counts,
        'replayed_prepared_total': sum(counts.values()),
        'new_model_calls': 0, 'accuracy_improvement_proven': False,
        'scope': 'low-level empty-domain validation; no evidence of benchmark accuracy gain',
    }
    (output / 'verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()

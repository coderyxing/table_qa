"""完整独立重放后审计节点试跑的接口错误；不重新生成、不推断语义正确。"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path


ARMS = ('selected', 'catalog_only', 'nodes')


def projection_contract(response):
    """只识别实际响应中的投影字段，不用错误字符串猜模型写了什么。"""
    if response is None:
        return None
    try:
        value = json.loads(response['text'])
    except (KeyError, TypeError, ValueError):
        return None
    if not isinstance(value, dict) or not isinstance(value.get('operations'), list):
        return None
    for op in value['operations']:
        if isinstance(op, dict) and op.get('op') == 'Delete_unrelated_column':
            return {'keep_columns_present': 'keep_columns' in op,
                    'columns_present': 'columns' in op}
    return None


def audit(base):
    """先确认原件SHA和300+300真实重放凭证，再做不涉及参考答案的描述统计。"""
    def load(p):
        return json.loads(p.read_text(encoding='utf-8'))
    target = base / 'node-interface-diagnostic.json'
    if target.exists():
        raise ValueError('Preserve previous interface diagnostic')
    proof = load(base / 'local-independent-replay.json')
    if (proof.get('plan_records_replayed') != 300 or proof.get('qa_records_replayed') != 300
            or not proof.get('actual_token_ids_decode_messages_execution_verified')
            or not proof.get('official_replay_totals_exact') or proof.get('new_model_calls') != 0):
        raise ValueError('Full independent replay required')
    root = base / 'final-verified'
    manifest = load(root / 'artifact-manifest.json')
    for name, expected in manifest.items():
        path = (root / name).resolve()
        if not path.is_relative_to(root.resolve()) or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError('Original payload differs: ' + name)
    terminal = load(root / 'terminal.json')
    if terminal.get('phase') != 'hitab_left_node_three_replayed' or terminal.get('exit_code') != 0:
        raise ValueError('Real three-arm terminal required')
    groups = {}
    for arm in ARMS:
        rows = sorted((root / arm / 'results').glob('*.json'))
        if [p.name for p in rows] != [f'{i:03d}.json' for i in range(100)]:
            raise ValueError('Exact100 coverage required')
        errors = Counter(); cases = []; bad_sources = set(); recovered = set()
        for path in rows:
            record = load(path); prep = record['preparation']
            for event_index, event in enumerate(prep['generation_trace']):
                if event.get('error'):
                    errors[(event['phase'], event['error'])] += 1
                if event['phase'] != 'schema_columns':
                    continue
                fields = projection_contract(event.get('response'))
                wrong = bool(fields and (fields['columns_present'] or not fields['keep_columns_present']))
                if wrong:
                    bad_sources.add(prep['id'])
                    # 有后续首轮通过只表示字段修复；不等于最终计划或答案正确。
                    if any(e['phase'] == 'schema_columns' and e['accepted']
                           for e in prep['generation_trace'][event_index + 1:]):
                        recovered.add(prep['id'])
                cases.append({'id': prep['id'], 'event_index': event_index,
                              'accepted': event['accepted'], 'projection_fields': fields,
                              'wrong_projection_field_observed': wrong, 'error': event.get('error')})
        groups[arm] = {'sample_count': 100, 'schema_attempts': len(cases),
                       'sources_with_wrong_projection_field': len(bad_sources),
                       'sources_with_later_accepted_schema': len(recovered),
                       'errors': [{'phase': phase, 'error': error, 'attempts': count}
                                  for (phase, error), count in sorted(errors.items())],
                       'schema_cases': cases}
    result = {'scope': 'descriptive interface audit only; no semantic or causal accuracy claim',
              'archive_sha256': proof['archive_sha256'], 'groups': groups,
              'new_model_calls': 0, 'default_changed': False, 'automatic_rerun': False}
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, required=True)
    result = audit(parser.parse_args().base)
    print(json.dumps({a: {k: v for k, v in group.items() if k not in ('errors', 'schema_cases')}
                      for a, group in result['groups'].items()}))

"""离线诊断 FeTaQA 标注证据的直接可见覆盖；不向推理注入标注。

highlighted_cells 沿用原始 table_array 坐标，其第零行是表头；规范
table.rows 已移除表头，因此行坐标减一。聚合来源可被计算读取但不再
直接可见，本诊断不把读取来源或派生数字当成原单元格仍然可见。
"""
import argparse
import json
from collections import Counter
from pathlib import Path


def coverage(sample, prediction):
    """按稳定行列 ID 核对直接可见单元格；覆盖不等于答案语义正确。"""
    assert sample['dataset'] == prediction['dataset'] == 'fetaqa'
    assert str(sample['id']) == str(prediction['id'])
    gold = set()
    header_annotations = 0
    for row, column in sample.get('highlighted_cells', []):
        if not (0 <= row <= len(sample['table']['rows']) and
                0 <= column < len(sample['table']['headers'])):
            raise ValueError('Highlighted coordinate outside original table_array')
        if row == 0:
            header_annotations += 1
        else:
            gold.add((f'r{row-1}', f'c{column}'))
    messages = prediction.get('initial_messages') or []
    payload = json.loads(messages[1]['content']) if len(messages) > 1 else {}
    evidence = payload.get('evidence', {})
    if evidence and evidence.get('format') != 'table':
        raise ValueError('This diagnostic requires table QA evidence')
    columns = [c['column'] for c in evidence.get('columns', [])]
    visible = set()
    for row in evidence.get('rows', []):
        if len(row['values']) != len(columns):
            raise ValueError('QA row width does not match columns')
        visible.update((row['row_id'], c) for c in columns)
    missing = sorted(gold - visible)
    return {'id': sample['id'], 'status': prediction['status'],
            'annotated_data_cells': len(gold), 'header_annotations': header_annotations,
            'directly_visible_annotated_cells': len(gold & visible),
            'all_annotated_data_cells_visible': not missing if gold else None,
            'missing_coordinates': missing,
            'original_rows': len(sample['table']['rows']),
            'qa_rows': len(evidence.get('rows', [])), 'qa_columns': len(columns),
            'derived_columns': [c for c in columns if not c.startswith('c') or not c[1:].isdigit()],
            'empty_result': payload.get('empty_result'),
            'interpretation': 'direct visibility only; missing may be justified by computation; coverage does not prove correctness'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--arm', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    def read(path):
        return [json.loads(s) for s in path.read_text(encoding='utf8').splitlines()]
    samples = read(args.root/'samples.jsonl')
    predictions = read(args.root/args.arm/'predictions.jsonl')
    if len(samples) != len(predictions):
        raise ValueError('Incomplete prediction coverage')
    rows = [coverage(s, p) for s, p in zip(samples, predictions)]
    summary = dict(Counter('all_visible' if r['all_annotated_data_cells_visible'] is True
                          else 'some_missing' if r['all_annotated_data_cells_visible'] is False
                          else 'no_annotation' for r in rows))
    result = {'n': len(rows), 'arm': args.arm, 'summary': summary,
              'scope': 'offline development diagnostic; labels never enter inference; failures included',
              'rows': rows}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf8')
    print(json.dumps({'n': len(rows), 'summary': summary}))


if __name__ == '__main__':
    main()

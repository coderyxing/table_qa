"""CPU复现开发案例中的计算与证据矛盾；不生成新QA答案或新准确率。

这里的修订计划由研究者离线构造，仅定位错误。它们不是模型输出，
不能进入开发成绩、确认集选路或未经审核的训练监督。日期解析仅用于
这一已知格式案例的交叉核对，绝不放宽通用number解析器。
"""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path

from tableqa.core import TableState, run_plan
from tableqa.data import digest
from tableqa.operation_language import FOUR_TYPES, decode_operations


def reproduce(workspace, output):
    root = workspace / 'runs/development-offline-diagnosis-20261119'
    cases_path = root / 'cases.jsonl'
    cases = [json.loads(x) for x in cases_path.read_text(encoding='utf-8').splitlines()]
    cases = {(r['dataset'], r['id']): r for r in cases if r['variant'] == 'R2'}
    sources = {}
    for ds in ['wikitq', 'tabfact', 'fetaqa']:
        path = workspace / f'runs/teacher-contract-v3b-20261116/final-verified/{ds}/samples.jsonl'
        for s in map(json.loads, path.read_text(encoding='utf-8').splitlines()):
            assert s['split'] == 'validation'
            assert digest(s) == cases[ds, s['id']]['sample_hash']
            sources[ds, s['id']] = s
    results = []

    def run(ds, ident, ops, finding):
        sample, original = sources[ds, ident], cases[ds, ident]
        state, trace = run_plan(TableState.from_table(sample['table']), decode_operations(ops, FOUR_TYPES))
        result = {'dataset': ds, 'id': ident, 'finding': finding,
                  'sample_hash': digest(sample), 'original_prediction': original['answer'],
                  'original_qa_evidence': original['final_qa_evidence'],
                  'researcher_proposed_operations': ops, 'cpu_final_state': state.view(),
                  'cpu_trace': trace, 'new_qa_prediction': False, 'accuracy_gain_claimed': False}
        results.append(result)
        return state

    end = {'op': 'Generate_key_rows_abstract'}
    count = {'op': 'Groupby_or_sortby_column', 'mode': 'groupby', 'by': [],
             'aggregations': [{'fn': 'count', 'as': 'record_count'}]}
    # “多少球员”不需按每位球员分组后再由3B手数16条文本。
    run('wikitq', 'nt-4347', [count, end], 'Global row count is directly executable; original QA manually counted groups incorrectly.')
    # 先保留所有国家分组，再计分组数；最大组的频数不是不同国家数。
    run('tabfact', '2-18594233-5.html.csv:0', [
        {'op': 'Groupby_or_sortby_column', 'mode': 'groupby', 'by': ['c2'],
         'aggregations': [{'fn': 'count', 'as': 'participants'}]}, count, end],
        'Distinct-country count must preserve every category before counting groups.')
    # 相同列两个不同eq是AND；in保留两个比较实体，不做不支持的自由代码运算。
    run('tabfact', '2-12032042-1.html.csv:0', [
        {'op': 'Select_key_rows', 'mode': 'filter', 'column': 'c0', 'cmp': 'in',
         'value': ['tristan gommendy', 'will power'], 'type': 'text'}, end],
        'A comparison requires both entities; original successive equalities emptied the table.')

    s = sources['wikitq', 'nt-9495']
    dates = [(datetime.strptime(row[0], '%B %d, %Y'), i, row[0]) for i, row in enumerate(s['table']['rows'])]
    chronological = min(dates)
    lexical = min((row[0], i) for i, row in enumerate(s['table']['rows']))
    results.append({'dataset': 'wikitq', 'id': s['id'], 'finding': 'Text ordering is not chronology for month-name dates.',
                    'sample_hash': digest(s), 'chronological_first': {'row': chronological[1], 'date': chronological[2],
                    'competition': s['table']['rows'][chronological[1]][5]},
                    'lexical_first': {'row': lexical[1], 'date': lexical[0]},
                    'diagnostic_known_format_only': True, 'production_date_parser_added': False,
                    'new_qa_prediction': False, 'accuracy_gain_claimed': False})
    # 原最终证据直接可见两个USB模型；只核对字段，不把此统计接入QA回答。
    s = sources['wikitq', 'nt-6736']
    row = next(row for row in s['table']['rows'] if row[0] == 'Docking Cable')
    fields = [{'column': f'c{i}', 'header': s['table']['headers'][i], 'value': v}
              for i, v in enumerate(row) if i and 'usb' in v.casefold()]
    results.append({'dataset': 'wikitq', 'id': s['id'], 'finding': 'The relevant entities are columns, not four replacement-note cells.',
                    'sample_hash': digest(s), 'usb_model_fields': fields,
                    'observed_field_count': len(fields), 'original_prediction': cases['wikitq', s['id']]['answer'],
                    'new_qa_prediction': False, 'accuracy_gain_claimed': False})

    # 三个已逐例核对的二级表头案例。这里只展示原坐标文本丢失，绝不把
    # 所有第一数据行猜作表头，亦不把参考中的总数解释为可见行的总数。
    for ident in ['11878', '17620', '1773']:
        s, original = sources['fetaqa', ident], cases['fetaqa', ident]
        evidence = original['final_qa_evidence']
        columns = [c['column'] for c in evidence['columns']]
        context = [{'source_cell': f'r0:{c}', 'parent_header': s['table']['headers'][int(c[1:])],
                    'raw_subheader_value': s['table']['rows'][0][int(c[1:])]}
                   for c in columns]
        results.append({'dataset': 'fetaqa', 'id': ident,
                        'finding': 'Known subheader row is filtered away; stable column IDs disambiguate identity but not Apps/Goals or Actual Votes/Percentage semantics.',
                        'sample_hash': digest(s), 'source_subheader_row': 'r0',
                        'subheader_directly_visible_in_qa': any(r['row_id'] == 'r0' for r in evidence['rows']),
                        'source_column_context': context, 'final_qa_columns': evidence['columns'],
                        'header_detection_scope': 'three individually inspected cases; no generic first-row rule',
                        'new_qa_prediction': False, 'accuracy_gain_claimed': False})

    payload = {'scope': 'selected original-development CPU demonstrations, not a benchmark or model prediction',
               'reference_answers_used_for_execution': False, 'new_model_calls': 0,
               'confirmation_read': False, 'test_read': False, 'examples': results,
               'cases_sha256': hashlib.sha256(cases_path.read_bytes()).hexdigest(),
               'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'examples': len(results), 'new_model_calls': 0}))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--workspace', type=Path, default=Path('.'))
    p.add_argument('--output', type=Path, default=Path('runs/development-offline-diagnosis-20261119/cpu-demonstrations.json'))
    a = p.parse_args()
    reproduce(a.workspace.resolve(), a.output.resolve())

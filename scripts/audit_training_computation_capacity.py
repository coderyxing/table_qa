"""训练侧复合数值能力盘点；不修改四类接口，不生成模型监督或答案。"""
import hashlib
import json
from pathlib import Path
import re
from collections import Counter

from tableqa.core import TableState, ExecutionError, run_plan, number
from tableqa.data import digest
from tableqa.operation_language import decode_operations, FOUR_TYPES
from tableqa.semantic_columns import extract_span


# 仅形状盘点：同样的形状也可能是比分、范围或日期，绝不自动赋予胜负含义。
PAIR = re.compile(r'^\s*[0-9]{1,4}\s*(?P<sep>[–−-])\s*[0-9]{1,4}(?:\s*\([.0-9%]+\))?\s*$')


def synthetic_capacity():
    table = {'headers': ['Season', 'Record'], 'rows': [['A', '8–3'], ['B', '11–4']]}
    aggregate = [{'op': 'Groupby_or_sortby_column', 'mode': 'groupby', 'by': [],
                  'aggregations': [{'fn':'sum', 'column':'c1', 'as':'record_sum'}]},
                 {'op':'Generate_key_rows_abstract'}]
    state = TableState.from_table(table); before = state.signature()
    try:
        run_plan(state, decode_operations(aggregate, FOUR_TYPES))
    except ExecutionError as exc:
        direct_sum = {'accepted': False, 'error': str(exc), 'source_unchanged': before == state.signature()}
    else:
        raise AssertionError('Compound cell unexpectedly summed as a scalar')
    # 证明既有底层复制能力不等于四类公开协议已支持；不能偷偷插入derive。
    extraction = {'op':'derive', 'as':'first_component', 'expression':
                  {'op':'extract', 'args':[{'col':'c1'}], 'rule':'split', 'delimiter':'–', 'index':0}}
    try:
        decode_operations([extraction], FOUR_TYPES)
    except ExecutionError as exc:
        public_derive = {'accepted':False, 'error':str(exc)}
    else:
        raise AssertionError('Unexpected fifth public operation')
    copies = [extract_span(row[1], 'split', index=i, delimiter='–') for row in table['rows'] for i in [0,1]]
    assert [c['value'] for c in copies] == ['8','3','11','4']
    assert direct_sum['source_unchanged']
    return {'direct_four_type_sum':direct_sum, 'derive_in_four_types':public_derive,
            'existing_low_level_copy_spans':copies,
            'researcher_component_sums':[19,7],
            'sums_are_model_output':False,
            'conclusion':'component extraction exists at low level but is not exposed by the four-type protocol'}


def main():
    root = Path(__file__).resolve().parents[1]
    source = root/'runs/accuracy-qa-scale-4096-20261115/final-verified/fetaqa/source-samples.jsonl'
    source_sha = hashlib.sha256(source.read_bytes()).hexdigest()
    if source_sha != '8a36f6e22a58298ba264403add3baae50d56e9846a4737809e2bee226e9ae3b7':
        raise ValueError('Training source changed')
    samples = [json.loads(l) for l in source.read_text(encoding='utf-8').splitlines()]
    if len(samples)!=4096 or any(s['dataset']!='fetaqa' or s['split']!='train' for s in samples):
        raise ValueError('Expected original 4096 training sources')
    tables = {digest(s['table']):s['table'] for s in samples}
    hits=[]; separators=Counter(); scalar_failures=0
    for identity,table in sorted(tables.items()):
        for r,row in enumerate(table['rows']):
            for c,value in enumerate(row):
                match = PAIR.fullmatch(value) if isinstance(value,str) else None
                if not match:
                    continue
                separators[match['sep']]+=1
                try:
                    number(value)
                except ExecutionError:
                    scalar_failures+=1
                # 无题目/参考/高亮/答案；仅保留公开原表定位与原始片段。
                hits.append({'table_hash':identity, 'row_id':f'r{r}', 'column_id':f'c{c}',
                             'header':table['headers'][c], 'value':value,
                             'semantic_kind':'unreviewed; may be record, score, range or date'})
    header_candidates = [h for h in hits if re.search(r'\b(overall|record|conference)\b', h['header'], re.I)]
    report={'source_sha256':source_sha, 'training_questions':len(samples), 'unique_tables':len(tables),
            'shape_candidate_cells':len(hits), 'tables_with_candidates':len({h['table_hash'] for h in hits}),
            'separators':dict(separators), 'scalar_parser_rejections':scalar_failures,
            'semantic_record_count':None, 'shape_does_not_prove_record_semantics':True,
            'header_cue_cells':len(header_candidates),
            'header_cue_tables':len({h['table_hash'] for h in header_candidates}),
            'candidate_header_counts':dict(Counter(h['header'] for h in hits)),
            'new_model_calls':0, 'new_training_records':0, 'benchmark_read':False,
            'capacity':synthetic_capacity(), 'candidates':hits,
            'source_hashes':{p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in
                             ['scripts/audit_training_computation_capacity.py','tableqa/core.py',
                              'tableqa/operation_language.py','tableqa/semantic_columns.py']}}
    output=root/'runs/training-computation-capacity-20261119';output.mkdir(parents=True,exist_ok=True)
    (output/'audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ['candidates','source_hashes']},ensure_ascii=False))


if __name__=='__main__':
    main()

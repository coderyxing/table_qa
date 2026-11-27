"""只用已盘点训练单元格验收显式分量候选；不生成监督或模型答案。"""
import hashlib
import json
from pathlib import Path
import re
from collections import Counter

from tableqa.component_aggregation import parse_component, execute_component_groupby, METHOD
from tableqa.core import TableState, ExecutionError, execute
from tableqa.data import digest


def main():
    root=Path(__file__).resolve().parents[1]
    source=root/'runs/accuracy-qa-scale-4096-20261115/final-verified/fetaqa/source-samples.jsonl'
    if hashlib.sha256(source.read_bytes()).hexdigest()!='8a36f6e22a58298ba264403add3baae50d56e9846a4737809e2bee226e9ae3b7':
        raise ValueError('Training source changed')
    samples=[json.loads(l) for l in source.read_text(encoding='utf-8').splitlines()]
    if any(s['split']!='train' for s in samples):raise ValueError('Train only')
    tables={digest(s['table']):s['table'] for s in samples}
    survey=json.loads((root/'runs/training-computation-capacity-20261119/audit.json').read_text(encoding='utf-8'))
    selected=[h for h in survey['candidates'] if re.search(r'\b(overall|record|conference)\b',h['header'],re.I)]
    counts=Counter(); fixture=None
    for h in selected:
        table=tables[h['table_hash']];r=int(h['row_id'][1:]);c=int(h['column_id'][1:])
        if table['rows'][r][c]!=h['value']:raise ValueError('Cell identity changed')
        delimiter=next(ch for ch in ('–','−','-') if ch in h['value'])
        # 研究者声明分量仅做机械验收，标签不推断胜负。
        specs=[{'delimiter':delimiter,'parts':2,'index':i,'label':f'component_{i}'} for i in (0,1)]
        try:
            values=[parse_component(h['value'],spec) for spec in specs]
        except ExecutionError:
            counts['rejected_complete_tuple_policy']+=1
            continue
        for _,span in values:
            if h['value'][span['start']:span['end']]!=span['value']:raise AssertionError('Copy mismatch')
        counts['accepted_cells']+=1
        counts['verified_spans']+=2
        if fixture is None:
            # 用原表状态及真实行列ID，不用重新编号的伪原表；选择单行只是CPU演示。
            state=TableState.from_table(table)
            state=execute(state,
                {'op':'select','mode':'first','n':r+1})
            state=execute(state,
                {'op':'select','mode':'last','n':1})
            op={'op':'Groupby_or_sortby_column','mode':'groupby','by':[],
                'aggregations':[{'fn':'sum','column':h['column_id'],'as':f'part_{i}','component':spec} for i,spec in enumerate(specs)]}
            result,audit=execute_component_groupby(state,op)
            fixture={'table_hash':h['table_hash'],'selected_row':h['row_id'],
                     'operation':op,'result':result.view(),'audit':audit,
                     'scope':'researcher-selected single training row; not a teacher trajectory or approved row domain'}
    if len(selected)!=1872 or counts['accepted_cells']+counts['rejected_complete_tuple_policy']!=1872:
        raise AssertionError('Coverage mismatch')
    output=root/'runs/component-aggregation-cpu-20261119';output.mkdir(parents=True,exist_ok=True)
    report={'method':METHOD,'training_cells_checked':len(selected),'counts':dict(counts),
            'fixture':fixture,'new_model_calls':0,'new_training_records':0,'benchmark_read':False,
            'semantics_and_domain_verified':False,'default_pipeline_changed':False,
            'source_hashes':{p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in
                ['tableqa/component_aggregation.py','scripts/verify_component_aggregation_cpu.py','tableqa/core.py']}}
    (output/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('fixture','source_hashes')},ensure_ascii=False))


if __name__=='__main__':main()

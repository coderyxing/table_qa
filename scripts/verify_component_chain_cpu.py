"""用真实train表验证完整候选链，研究者指定范围，不作为教师轨迹。"""
import hashlib
import json
from pathlib import Path

from tableqa.component_chain import METHOD, run_component_chain
from tableqa.core import TableState
from tableqa.data import digest


def main():
    root=Path(__file__).resolve().parents[1]
    source=root/'runs/accuracy-qa-scale-4096-20261115/final-verified/fetaqa/source-samples.jsonl'
    source_sha=hashlib.sha256(source.read_bytes()).hexdigest()
    if source_sha!='8a36f6e22a58298ba264403add3baae50d56e9846a4737809e2bee226e9ae3b7':
        raise ValueError('Training source changed')
    samples=[json.loads(l) for l in source.read_text(encoding='utf-8').splitlines()]
    if len(samples)!=4096 or any(s['split']!='train' for s in samples):raise ValueError('Train only')
    identity='00b9b1c029a171e14ad2359b3067b8e01a105caddaa02fa3ba3f0492f4ea02fa'
    table=next(s['table'] for s in samples if digest(s['table'])==identity)
    plan=[{'op':'Select_key_rows','mode':'filter','column':'c1','cmp':'eq','value':'Wichita'},
          {'op':'Delete_unrelated_column','keep_columns':['c0','c1','c2']},
          {'op':'Groupby_or_sortby_column','mode':'groupby','by':[],
           'aggregations':[{'fn':'sum','column':'c2','as':label,'component':
            {'delimiter':'–','parts':2,'index':i,'label':label}} for i,label in enumerate(['wins','losses'])]},
          {'op':'Generate_key_rows_abstract'}]
    original=TableState.from_table(table);before=original.signature()
    result,trace=run_component_chain(original,plan)
    again,replayed=run_component_chain(TableState.from_table(table),plan)
    if result.signature()!=again.signature() or trace!=replayed:raise AssertionError('Replay mismatch')
    if original.signature()!=before:raise AssertionError('Source mutated')
    if trace[2]['component_audit']['input_row_ids']!=['r1','r3','r4']:raise AssertionError('Wrong domain')
    # 独立从公开原表这三个行坐标读出分量，不依赖候选返回值生成期望。
    values=[[int(n) for n in table['rows'][i][2].split('–')] for i in [1,3,4]]
    expected={'wins':sum(v[0] for v in values),'losses':sum(v[1] for v in values)}
    if result.rows!=[expected] or table['rows'][5][2]!=f"{expected['wins']}–{expected['losses']}":
        raise AssertionError('Independent season sum/subtotal mismatch')
    if result.lineage['g0']['wins']!={'r1:c2','r3:c2','r4:c2'}:raise AssertionError('Wrong value lineage')
    report={'method':METHOD,'scope':'researcher CPU chain on one official train table; not an original benchmark question',
            'source_sha256':source_sha,'table_hash':identity,'public_table':table,'operations':plan,
            'result':result.view(),'trace':trace,'independent_expected':expected,
            'subtotal_consistency_source':'r5:c2; excluded from aggregate value lineage',
            'new_training_records':0,'new_model_calls':0,'benchmark_read':False,
            'model_can_select_this_plan_proven':False,'source_unchanged':True,'replay_exact':True,
            'code_hashes':{p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in
                ['tableqa/component_chain.py','tableqa/component_aggregation.py','tableqa/core.py',
                 'scripts/verify_component_chain_cpu.py']}}
    output=root/'runs/component-chain-cpu-20261119';output.mkdir(parents=True,exist_ok=True)
    (output/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:report[k] for k in ['method','result','independent_expected','source_unchanged','replay_exact','new_model_calls']},ensure_ascii=False))


if __name__=='__main__':main()

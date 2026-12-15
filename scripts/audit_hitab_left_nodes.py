"""官方训练原表的左轴结构覆盖与精确节点CPU演练；不接收问题/参考。

以原表ID为分母，同时报告内容别名数量；训练/dev整表重叠独立列出。
每张适用表只按坐标顺序选一个最深路径作程序见证，不代表模型能选对。
"""
import argparse
from collections import Counter,defaultdict
import json
from pathlib import Path

from tableqa.core import TableState
from tableqa.data import digest,write_jsonl
from tableqa.hitab import HiTabSource,axis_paths,encode_table,fingerprints
from tableqa.hitab_left_nodes import select_left_nodes
from scripts.run_fixed_context_qa import sha


def profile(raw):
    """仅消费表级左树及原单元格，既不传题面也不以答案定义支持题。"""
    paths=axis_paths(raw['left_root'],raw['texts'])
    same_column=any(any(n['cell'].split(':')[1]==p[-1]['cell'].split(':')[1]
                        and n['cell']!=p[-1]['cell'] for n in p[:-1]) for p in paths)
    labels=defaultdict(set);strings=set()
    for p in paths:
        labels[json.dumps(p[-1]['value'],ensure_ascii=False,sort_keys=True)].add(tuple(n['cell'] for n in p[:-1]))
        if isinstance(p[-1]['value'],str) and len(p[-1]['value'].strip())>=2:
            strings.add(p[-1]['value'].strip().casefold())
    # 至少两字符、完整标签不同；这里只做结构风险计数，不改变contains语义。
    collisions=sorted((a,b) for a in strings for b in strings if a!=b and a in b)
    deepest=min(paths,key=lambda p:(-len(p),tuple(n['cell'] for n in p))) if paths else []
    return {'left_paths':len(paths),'max_depth':max(map(len,paths),default=0),
        'nested_left_paths':any(len(p)>1 for p in paths),'same_raw_column_ancestor_descendant':same_column,
        'labels_with_distinct_parent_paths':sum(len(v)>1 for v in labels.values()),
        'substring_collision_pairs':len(collisions),'substring_examples':collisions[:5],
        'fixture_node_cells':list(dict.fromkeys(n['cell'] for n in deepest)),
        'fixture_endpoint_row':int(deepest[-1]['cell'].split(':')[0][1:]) if deepest else None}


def audit(output):
    repo=Path(__file__).resolve().parents[1]
    if output.exists():raise ValueError('Preserve previous training structure audit')
    raw=repo/'runs/hitab-extension-20261117/raw'
    registration=json.loads((repo/'runs/hitab-schema-validation-ready-v2-20261130/study-protocol.json').read_text(encoding='utf-8'))
    hashes={}
    for name,h in registration['raw_file_sha256'].items():
        if sha(raw/name)!=h:raise ValueError('Official raw identity differs '+name)
        hashes[name]=h
    train=HiTabSource(raw,'train');dev=HiTabSource(raw,'validation')
    dev_fps=[fingerprints(dev.raw_table(tid)) for tid in sorted(dev.table_ids)]
    blocked={k:{fp[k] for fp in dev_fps} for k in ('structure','cell_bag')}
    rows=[];seen_structures=set();seen_bags=set()
    for tid in sorted(train.table_ids):
        table=train.raw_table(tid);fp=fingerprints(table)
        row={'table_id':'hitab:'+tid,'fingerprints':fp,'raw_public_table_hash':digest(table)}
        if tid in dev.table_ids or any(fp[k] in blocked[k] for k in blocked):
            rows.append({**row,'status':'excluded_official_dev_overlap'});continue
        seen_structures.add(fp['structure']);seen_bags.add(fp['cell_bag'])
        try:
            info=profile(table);row.update(profile=info,status='profiled')
            if info['nested_left_paths']:
                canonical,metadata=encode_table(table)
                sample={'dataset':'hitab','table':canonical,'_hitab':metadata}
                state=TableState.from_table(canonical);before=state.signature()
                result,evidence=select_left_nodes(sample,state,info['fixture_node_cells'])
                if 'r'+str(info['fixture_endpoint_row']) not in result.row_ids or state.signature()!=before:
                    raise ValueError('Original endpoint lost or input state mutated')
                row['cpu_fixture']={'passed':True,'selected_rows':len(result.row_ids),
                    'read_cells':len(evidence['read_cells']),'original_endpoint_retained':True,'input_state_preserved':True}
        except (ValueError,KeyError,TypeError,RuntimeError) as exc:
            row.update(status='failed',error={'type':type(exc).__name__,'message':str(exc)})
        rows.append(row)
    eligible=[r for r in rows if r['status']!='excluded_official_dev_overlap']
    profiled=[r for r in eligible if r['status']=='profiled']
    result={'scope':'all official train table structures, no question/answer or model calls; not accuracy',
        'raw_file_sha256':hashes,'official_train_table_ids':len(train.table_ids),'official_dev_table_ids':len(dev.table_ids),
        'statuses':dict(Counter(r['status'] for r in rows)),'eligible_table_id_denominator':len(eligible),
        'eligible_unique_structures':len(seen_structures),'eligible_unique_cell_bags':len(seen_bags),
        'nested_left_tables':sum(r['profile']['nested_left_paths'] for r in profiled),
        'same_column_ancestor_tables':sum(r['profile']['same_raw_column_ancestor_descendant'] for r in profiled),
        'repeated_label_parent_tables':sum(r['profile']['labels_with_distinct_parent_paths']>0 for r in profiled),
        'substring_collision_tables':sum(r['profile']['substring_collision_pairs']>0 for r in profiled),
        'nested_table_cpu_fixtures_passed':sum(r.get('cpu_fixture',{}).get('passed',False) for r in profiled),
        'cpu_fixture_selection':'coordinate-first deepest observed path; researcher witness, not question-conditioned model choice',
        'new_model_generations':0,'default_changed':False,'training_approved':False,'model_protocol_registered':False,
        'source_sha256':sha(Path(__file__)),'selector_sha256':sha(repo/'tableqa/hitab_left_nodes.py')}
    output.mkdir(parents=True);write_jsonl(output/'cases.jsonl',rows)
    (output/'report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);audit(p.parse_args().output)

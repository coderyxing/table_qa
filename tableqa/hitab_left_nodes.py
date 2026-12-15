"""HiTab精确左轴来源单元格筛选的独立CPU原型，尚未接入模型协议。

未来可作为Select_key_rows的显式参数候选；本模块不注册第五操作，
不修改通用contains，不改默认core/提示。筛选语义是：同一条左轴路径
包含全部指定来源坐标。跨分支的分别命中不等于同一路径匹配。
"""
from copy import deepcopy
import json
import re

from .core import ExecutionError
from .data import digest
from .hitab import restore_table,axis_paths

VERSION='hitab-exact-left-node-cpu-v1'


def select_left_nodes(sample,state,node_cells,*,track_evidence=True):
    """从当前可访问原行中选后代，保持原值、顺序、稳定坐标及lineage。

    node_cells指官方左树节点的原单元格坐标，不是文本别名或排序后位置。
    当前域必须仍为该canonical表的投影/筛选/排序结果；拒绝聚合行、
    被篡改值/lineage和已交接状态。不会复活先前删除行或从参考答案选行。
    所有检查先完成，输出使用深拷贝，任何失败均不修改调用者状态。
    """
    if sample.get('dataset')!='hitab':raise ExecutionError('Exact left nodes require HiTab')
    if state.answered or state.abstracts_ready:raise ExecutionError('Cannot filter after answer or handoff')
    raw=restore_table(sample['table'],sample['_hitab'])
    width=sample['_hitab']['raw_width'];path_column=f'c{width}'
    if path_column not in state.columns:raise ExecutionError('Original left-path column is unavailable')
    all_columns={f'c{i}' for i in range(width+2)}
    if len(set(state.columns))!=len(state.columns) or not set(state.columns)<=all_columns:
        raise ExecutionError('Exact left nodes require unmodified original columns')
    if (len(state.row_ids)!=len(state.rows) or len(set(state.row_ids))!=len(state.row_ids)
            or set(state.lineage)!=set(state.row_ids)):
        raise ExecutionError('Current rows and lineage are inconsistent')
    paths=axis_paths(raw['left_root'],raw['texts'])
    valid_nodes={node['cell'] for path in paths for node in path}
    if (not isinstance(node_cells,list) or not node_cells
            or any(not isinstance(c,str) for c in node_cells)
            or len(set(node_cells))!=len(node_cells) or not set(node_cells)<=valid_nodes):
        raise ExecutionError('Distinct nonempty original left-node cells required')
    requested=set(node_cells);selected=[];read_cells=set()
    for index,(rid,row) in enumerate(zip(state.row_ids,state.rows)):
        match=re.fullmatch(r'r(0|[1-9][0-9]*)',rid)
        if not match or int(match[1])>=len(sample['table']['rows']):
            raise ExecutionError('Aggregated or foreign rows cannot use left nodes')
        original=sample['table']['rows'][int(match[1])]
        if set(row)!=set(state.columns) or set(state.lineage[rid])!=set(state.columns):
            raise ExecutionError('Current cell domain differs')
        for column in state.columns:
            expected=original[int(column[1:])];value=row[column]
            # 0、False、空串、None不因Python宽松相等而混为原始同值。
            if type(value) is not type(expected) or value!=expected or state.lineage[rid][column]!={rid+':'+column}:
                raise ExecutionError('Current values or original cell lineage changed')
        row_paths=json.loads(original[width])
        node_sets=[{node['cell'] for node in path} for path in row_paths]
        if any(requested<=nodes for nodes in node_sets):selected.append(index)
        if track_evidence:
            read_cells.update(state.lineage[rid][path_column])
            read_cells.update(cell for nodes in node_sets for cell in nodes)
    result=deepcopy(state)
    result.rows=[result.rows[i] for i in selected]
    result.row_ids=[result.row_ids[i] for i in selected]
    result.lineage={rid:result.lineage[rid] for rid in result.row_ids}
    if track_evidence:result.evidence.update(read_cells)
    audit={'version':VERSION,'node_cells':list(node_cells),'match':'all-on-one-original-left-path',
        'public_table_hash':digest({'table':sample['table'],'metadata':sample['_hitab']}),
        'input_row_ids':list(state.row_ids),'selected_row_ids':list(result.row_ids),
        'read_cells':sorted(read_cells),'model_protocol_registered':False,'training_approved':False}
    return result,audit

"""独立CPU候选：Select_key_rows的显式多路径析取能力，未接模型。

每个node_paths子列表要求同一原左轴路径包含全部节点，子列表之间
取OR。不能将旧node_cells扁平列表猜测成OR，不改其原有AND语义。
只在当前可访问原行域中筛选，保留原序、值、类型及来源，不选择答案。
"""
from copy import deepcopy

from .core import ExecutionError
from .data import digest
from .hitab_left_nodes import select_left_nodes


VERSION = 'hitab-disjunctive-left-paths-cpu-v1'


def select_left_paths(sample, state, node_paths, *, track_evidence=True):
    """组内AND、组间OR；重叠/重复组不会重复返回同一原行。

    复用已严格验证的单路径选择，逐组记录真实命中。全部组成功验证
    后才构造返回状态；后组出错不会提交前组结果或修改调用者状态。
    父节点可以匹配父行及后代，不擅自删除表头、总计或非叶行。
    """
    if (not isinstance(node_paths, list) or not node_paths
            or any(not isinstance(path, list) or not path for path in node_paths)):
        raise ExecutionError('Explicit nonempty node_paths groups required; no wildcard group')
    selected = set(); read_cells = set(); audits = []
    for index, path in enumerate(node_paths):
        try:
            matched, audit = select_left_nodes(sample, state, path, track_evidence=track_evidence)
        except ExecutionError as exc:
            exc.clause_index = index
            raise
        selected.update(matched.row_ids)
        read_cells.update(audit['read_cells'])
        audits.append(audit)

    # 从原调用域按原序取并集，不拼接各组结果，也不按相同值去重不同原行。
    result = deepcopy(state)
    indices = [i for i, row_id in enumerate(state.row_ids) if row_id in selected]
    result.rows = [result.rows[i] for i in indices]
    result.row_ids = [result.row_ids[i] for i in indices]
    result.lineage = {row_id: result.lineage[row_id] for row_id in result.row_ids}
    if track_evidence:
        result.evidence.update(read_cells)
    audit = {'version': VERSION, 'node_paths': deepcopy(node_paths),
             'match': 'any-group-with-all-nodes-on-one-original-left-path',
             'public_table_hash': digest({'table': sample['table'], 'metadata': sample['_hitab']}),
             'input_row_ids': list(state.row_ids), 'selected_row_ids': list(result.row_ids),
             'clause_audits': audits, 'read_cells': sorted(read_cells),
             'model_protocol_registered': False, 'training_approved': False}
    return result, audit

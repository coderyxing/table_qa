"""独立CPU协议适配器：四类公开操作内增加精确左轴节点参数模式。

不修改默认协议注册表/core，不提供模型推理入口。已有四类参数仍交给
原FOUR_TYPES解析；只有显式版本的left_nodes模式由本模块处理。
"""
from copy import deepcopy

from .core import ExecutionError,run_plan,validate_plan
from .hitab_left_nodes import select_left_nodes
from .operation_language import FOUR_TYPES,decode_operations,encode_operations

PROTOCOL='four-types-hitab-left-nodes-v1'
NODE_SCHEMA='''Optional Select_key_rows mode in this explicit HiTab protocol:
{"op":"Select_key_rows","mode":"left_nodes","node_cells":["r3:c0","r8:c0"]}
Use actual original LEFT-axis node cell IDs visible in the supplied hierarchy.
All listed nodes must occur on ONE original left path. IDs are not row offsets.
This selects current rows whose path contains every node; it never restores rows.
Parent rows may also match. Do not assume every selected row is a data observation.
For alternatives across branches, retain sufficient rows and use other permitted
operations; do not AND incompatible branches. Never guess missing node IDs.
'''


def decode_chain(operations,protocol=PROTOCOL):
    """独立显式解析；拒绝空链、未知字段、额外类型和含混节点集合。"""
    if protocol!=PROTOCOL:raise ExecutionError('Explicit HiTab left-node protocol required')
    if not isinstance(operations,list) or not operations or len(operations)>8:
        raise ExecutionError('One to eight operations required')
    result=[]
    for i,op in enumerate(operations):
        try:
            if isinstance(op,dict) and op.get('op')=='Select_key_rows' and op.get('mode')=='left_nodes':
                cells=op.get('node_cells')
                if (set(op)!={'op','mode','node_cells'} or not isinstance(cells,list) or not cells
                        or any(not isinstance(c,str) or not c for c in cells) or len(set(cells))!=len(cells)):
                    raise ExecutionError('left_nodes requires only distinct nonempty node_cells')
                result.append({'op':'hitab_left_nodes','node_cells':list(cells)})
            else:result.extend(decode_operations([op],FOUR_TYPES))
        except ExecutionError as exc:
            exc.operation_index=i;raise
    return result


def encode_chain(operations):
    """统一公开历史表示；新参数只出现在原Select_key_rows类型下。"""
    public=[]
    for op in operations:
        if op.get('op')=='hitab_left_nodes':
            if set(op)!={'op','node_cells'}:raise ExecutionError('Unknown left-node atomic fields')
            public.append({'op':'Select_key_rows','mode':'left_nodes','node_cells':deepcopy(op['node_cells'])})
        else:public.extend(encode_operations([op],FOUR_TYPES))
    decode_chain(public)  # 监督/历史若将来使用，必须与输入解析具有相同边界。
    return public


def run_chain(sample,state,operations,*,dependency=True,evidence=True,protocol=PROTOCOL):
    """真实执行整个块；任一步失败均不给调用者返回部分提交状态。

    依赖预检用仅读取路径列、不创建列的静态代理声明，不执行代理筛选。
    因而前置投影删掉后续路径列仍会在原位置被拒绝，而实际行选择只由
    精确节点函数完成。trace记真实操作、前后值/坐标和节点来源审计。
    """
    atomic=decode_chain(operations,protocol);path_column=f"c{sample['_hitab']['raw_width']}"
    dependencies=[{'op':'filter','column':path_column,'cmp':'eq','value':None,'type':'text'}
        if op['op']=='hitab_left_nodes' else op for op in atomic]
    if dependency:validate_plan(state,dependencies)
    current=deepcopy(state);trace=[]
    for i,op in enumerate(atomic):
        try:
            if i and op.get('requires_feedback'):
                raise ExecutionError('Feedback-dependent operation must begin a new block')
            if op['op']=='hitab_left_nodes':
                before=current
                current,audit=select_left_nodes(sample,current,op['node_cells'],track_evidence=evidence)
                trace.append({'operation':deepcopy(op),'before':before.view(),'after':current.view(),
                    'evidence':sorted(current.evidence),'left_node_audit':audit})
            else:
                current,steps=run_plan(current,[op],dependency=dependency,evidence=evidence)
                trace.extend(steps)
        except ExecutionError as exc:
            exc.operation_index=i;raise
    return current,trace

"""独立CPU候选：模型选择原表列，程序显式保护两列派生结构元数据。

这是新的投影契约，不是对旧v2错误计划的宽松解析。旧执行器、提示和
评分均不变；由独立hitab_protected_pipeline显式调用，不接入默认方法。
只允许用于完整原表的首次投影，
不补原表左轴列、不补度量列、不猜问题条件、不恢复已删除的行或列。
"""
from .core import ExecutionError, TableState, run_plan
from .data import digest
from .hitab import restore_table
from .operation_language import FOUR_TYPES, decode_operations


VERSION = 'hitab-protected-metadata-projection-cpu-v1'


def compile_projection(sample, operation):
    """将新契约的显式列请求绑定到可重放原子操作，并记录实际保留域。

    keep_columns仍严格使用四类操作字段；仅程序派生的路径/行类型列
    被自动保留。调用方必须声明新版本并保存requested/effective审计，
    不能把编译后的列选择冒充模型原始输出或旧方法成功轨迹。
    """
    if sample.get('dataset') != 'hitab':
        raise ExecutionError('Protected metadata projection is HiTab-only')
    raw = restore_table(sample['table'], sample['_hitab'])
    width = sample['_hitab']['raw_width']
    atomic = decode_operations([operation], FOUR_TYPES)[0]
    if atomic['op'] != 'project' or atomic.get('requires_feedback'):
        raise ExecutionError('First-stage projection only; no feedback flag')
    requested = list(atomic['columns'])
    known = {f'c{i}' for i in range(width + 2)}
    if not set(requested) <= known:
        raise ExecutionError('Unknown original column ID')

    # 原表左轴列承载真实标签/单位，仍由模型显式保留；绝不自动补齐。
    raw_axis = set()
    stack = [raw['left_root']]
    while stack:
        node = stack.pop()
        if node['column_index'] >= 0:
            raw_axis.add(f"c{node['column_index']}")
        stack.extend(node.get('children', []))
    missing = sorted(raw_axis - set(requested))
    if missing:
        raise ExecutionError('Missing original left-axis columns: ' + ','.join(missing))

    metadata = [f'c{width}', f'c{width + 1}']
    retained = [column for column in metadata if column not in requested]
    effective = requested + retained
    audit = {'contract_version': VERSION, 'requested_columns': requested,
             'effective_columns': effective, 'protected_metadata_columns': metadata,
             'automatically_retained_metadata': retained,
             'original_raw_columns_added': [],
             'source_table_hash': digest({'table': sample['table'], '_hitab': sample['_hitab']}),
             'old_v2_plan_repaired': False, 'semantic_verification': 'not_proven',
             'training_approved': False}
    return {'op': 'project', 'columns': effective}, audit


def execute_projection(sample, operation, *, dependency=True, evidence=True):
    """仅在完整原表的新状态执行首次投影；异常不会修改调用者样本。"""
    atomic, audit = compile_projection(sample, operation)
    initial = TableState.from_table(sample['table'])
    result, trace = run_plan(initial, [atomic], dependency=dependency, evidence=evidence)
    trace[0]['protected_projection_audit'] = audit
    return result, trace, audit

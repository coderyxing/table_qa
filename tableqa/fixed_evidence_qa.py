"""固定证据的教师QA诊断：只接收原模型已见消息，一题至多一次新生成。

不生成计划、不修改证据、不恢复摘要，不用参考答案选择路径。它是原生
32B与已适配3B的对照，不能解释为只改变参数量的严格因果实验。
"""
from copy import deepcopy
from time import perf_counter

from .data import digest
from .models import ContextLimitError
from .row_abstracts import CallLedger, _validated_call, validate_answer

METHOD = 'fixed-evidence-native-teacher-qa-v1'


def predict(case, model):
    """保留原计划失败；仅验证新答案类型，不按gold修正或回退。"""
    ledger = CallLedger(model)
    start = perf_counter();failure = None;answer = None
    messages = deepcopy(case['messages'])
    if messages is None:
        if not isinstance(case.get('upstream_failure'), dict) or not case['upstream_failure']:
            raise ValueError('Missing evidence must retain an explicit upstream failure')
        failure = deepcopy(case['upstream_failure'])
    else:
        try:
            answer = _validated_call(ledger, messages, 'qa',
                lambda value: validate_answer(value, case['task']), max_repairs=0)
        except (ValueError, KeyError, TypeError, RuntimeError, OSError, StopIteration) as exc:
            failure = {'type': type(exc).__name__, 'message': str(exc)}
            ledger.metrics['input_context_overflow'] += int(isinstance(exc, ContextLimitError))
    for key, known in ledger.known.items():
        if not known:
            ledger.metrics[key] = None
    ledger.metrics['total_seconds'] = perf_counter()-start
    return {'id': case['id'], 'dataset': case['dataset'], 'task': case['task'],
            'status': 'failed' if failure else 'ok', 'answer': answer, 'failure': failure,
            'failure_stage': ('preparation' if messages is None else 'qa') if failure else None,
            'metrics': {'qa': ledger.metrics}, 'generation_trace': ledger.trace,
            'initial_messages': messages, 'method': METHOD, 'case_hash': digest(case),
            'source_preparation_hash': case['source_preparation_hash'],
            'new_teacher_plan_calls': 0, 'training_approved': False}

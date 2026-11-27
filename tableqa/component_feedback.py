"""固定短错误码反馈；完整异常只记审计，避免错误字符串挤占表格预算。"""
import json
from .component_messages import dump

VERSION = 'component-coded-feedback-v2'
CODES = ('JSON_FORMAT','PLAN_SCHEMA','QA_SCHEMA','TUPLE_SHAPE','COLUMN_REFERENCE',
         'DEPENDENCY','OPERATION_BUDGET','TERMINATION','FEEDBACK_BOUNDARY','PARAMETER',
         'NUMERIC_VALUE','COMPONENT_DELIMITER')


def feedback(exc):
    """错误码含义直接可读，步骤号保留；不根据参考答案推测修复。"""
    text=str(exc).lower()
    code=('JSON_FORMAT' if isinstance(exc,json.JSONDecodeError) or 'json' in text else
          'PLAN_SCHEMA' if 'exactly operations' in text else
          'QA_SCHEMA' if 'qa_schema' in text else
          'COMPONENT_DELIMITER' if 'component delimiter' in text else
          'TUPLE_SHAPE' if 'tuple' in text or 'component requires a bounded string' in text else
          'NUMERIC_VALUE' if 'numeric' in text or 'number' in text else
          'DEPENDENCY' if 'dependency' in text else
          'COLUMN_REFERENCE' if 'column' in text else
          'OPERATION_BUDGET' if '1 to 8' in text else
          'TERMINATION' if 'boundary' in text or 'terminate' in text else
          'FEEDBACK_BOUNDARY' if 'feedback' in text else 'PARAMETER')
    result={'code':code}
    step=getattr(exc,'operation_index',None)
    if type(step) is int and 0<=step<=7:result['step']=step
    return result


def repair_messages(initial, exc):
    """紧凑格式与首轮一致；只增加一条固定结构反馈，不追加失败输出。"""
    payload=json.loads(initial[1]['content'])
    payload['repair_feedback']=feedback(exc)
    return [dict(initial[0]),{'role':'user','content':dump(payload)}]

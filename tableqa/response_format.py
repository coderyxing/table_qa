"""可审计的 JSON 外壳清理候选；不改答案内容、类型或官方评分。

只剥离完整代码围栏、单元素对象数组，并可补全已闭合字符串之外缺失的
容器结束符。不猜字符、不截取答案、不修复截断字符串或多个候选。
旧解析器保持原样；调用者须显式选择本版本并保存原输出和审计。
"""
import hashlib
import json
import re

from .core import ExecutionError

VERSION = 'bounded-json-envelope-v1'


def _unique_pairs(items):
    """拒绝重复键，避免修复器悄悄选取后一个答案或操作参数。"""
    value = {}
    for key, item in items:
        if key in value:
            raise ExecutionError('Duplicate JSON key')
        value[key] = item
    return value


def _reject_constant(value):
    raise ExecutionError('Nonfinite JSON constant')


def _container_suffix(text):
    """跟踪引号和转义，只返回唯一容器后缀；不处理缺失值或语义内容。"""
    stack = []; quoted = escaped = False
    for char in text:
        if quoted:
            if escaped:
                escaped = False
            elif char == '\\':
                escaped = True
            elif char == '"':
                quoted = False
            continue
        if char == '"':
            quoted = True
        elif char in '[{':
            stack.append(']' if char == '[' else '}')
            if len(stack) > 64:
                raise ExecutionError('JSON container depth exceeds bound')
        elif char in ']}':
            if not stack or stack.pop() != char:
                raise ExecutionError('Mismatched JSON closing delimiter')
    if quoted or escaped:
        raise ExecutionError('Cannot repair an unterminated JSON string')
    if len(stack) > 8:
        raise ExecutionError('Missing JSON container suffix exceeds bound')
    return ''.join(reversed(stack))


def decode_response(text, *, output_limit_hit=None):
    """返回 {value,audit}。结果仍须通过原任务/操作 schema，格式不证明真值。"""
    if not isinstance(text, str) or len(text) > 65536:
        raise ExecutionError('Expected bounded response text')
    if output_limit_hit is not None and type(output_limit_hit) is not bool:
        raise ExecutionError('output_limit_hit must be boolean or unavailable')
    raw = text
    text = text.strip()
    actions = []
    if text.startswith('```'):
        match = re.fullmatch(r'```(?:json)?[ \t]*\r?\n(.*?)\r?\n```', text, flags=re.DOTALL)
        if not match:
            raise ExecutionError('Expected one complete JSON code fence')
        text = match[1].strip()
        actions.append('remove_complete_json_fence')
    options = {'object_pairs_hook':_unique_pairs, 'parse_constant':_reject_constant}
    possible_suffix = _container_suffix(text)
    suffix = ''
    try:
        value = json.loads(text, **options)
    except json.JSONDecodeError:
        if output_limit_hit:
            raise ExecutionError('Cannot complete JSON after known output-token truncation')
        if not possible_suffix:
            raise ExecutionError('Invalid JSON without a missing container suffix')
        suffix = possible_suffix
        try:
            value = json.loads(text + suffix, **options)
        except json.JSONDecodeError as exc:
            raise ExecutionError('Missing suffix alone cannot repair JSON') from exc
        actions.append('append_unique_container_suffix')
    if isinstance(value, list):
        if len(value) != 1 or not isinstance(value[0], dict):
            raise ExecutionError('Only a singleton object array can be unwrapped')
        value = value[0]
        actions.append('unwrap_singleton_object_array')
    if not isinstance(value, dict):
        raise ExecutionError('Expected one JSON object')
    # 也拒绝解析溢出的1e999；不把它保存成非标准Infinity。
    json.dumps(value, ensure_ascii=False, allow_nan=False)
    return {'value':value, 'audit':{'protocol':VERSION,
            'raw_sha256':hashlib.sha256(raw.encode('utf-8')).hexdigest(),
            'actions':actions, 'appended_suffix':suffix,
            'output_limit_hit':output_limit_hit,
            'answer_type_coercion':False, 'answer_content_normalization':False,
            'semantic_correctness':'not_proven'}}

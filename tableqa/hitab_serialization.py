"""HiTab 公共提示的可逆压缩，避免反复转义路径JSON与重复结点键。

不改变 canonical 表、执行器或监督记录。只压缩已知结构列和表头；
普通单元格即使长得像路径JSON也保持原值。每次编码立即反解核对。
"""
from copy import deepcopy
import json
import re

VERSION = 'hitab-structural-arrays-v1'
LEGEND = ('Header arrays are [raw_column, top_paths, optional_left_header_cells]. '
          'Each path is an ordered list of [original_cell_coordinate, original_value] nodes. '
          '@left_header_paths values are path arrays, not text measures. Other cells are unchanged.')


def dump(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':'))


def nodes(value, decode=False):
    if decode:
        return [{'cell': cell, 'value': text} for cell, text in value]
    if any(set(item) != {'cell', 'value'} for item in value):
        raise ValueError('Unexpected HiTab path node')
    return [[item['cell'], item['value']] for item in value]


def header(value, decode=False):
    if decode:
        if not isinstance(value, list):
            return value
        result = 'raw '+value[0]+'; top paths='+dump([nodes(p, True) for p in value[1]])
        return result + ('; left header cells='+dump(nodes(value[2], True)) if len(value)==3 else '')
    match = re.fullmatch(r'raw (c\d+); top paths=(.*)', value)
    if not match:
        return value
    # 表头原值也可能包含分隔符文本，不能用split切断JSON字符串内容。
    paths, end = json.JSONDecoder().raw_decode(match[2])
    suffix = match[2][end:]
    result = [match[1], [nodes(p) for p in paths]]
    if suffix:
        marker = '; left header cells='
        if not suffix.startswith(marker):
            raise ValueError('Unexpected HiTab header suffix')
        result.append(nodes(json.loads(suffix[len(marker):])))
    return result


def _convert(payload, width, decode=False):
    """只根据当前实际列ID定位结构列，分组／投影后仍不误改其他值。"""
    result = deepcopy(payload)
    def convert_rows(columns, rows):
        if f'c{width}' not in columns:
            return
        index = columns.index(f'c{width}')
        for row in rows:
            # 合法聚合可把输出命名为原结构列ID；此时结果是数值而非路径。
            if decode and isinstance(row[index], list):
                row[index] = dump([nodes(p, True) for p in row[index]])
            elif not decode and isinstance(row[index], str):
                row[index] = [nodes(p) for p in json.loads(row[index])]
    if 'state' in result:
        state = result['state']
        # original_headers 中只有固定原始列模式；重放时派生列名不经过此编码。
        state['original_headers'] = {key: header(value, decode)
                                    for key, value in state['original_headers'].items()}
        convert_rows(state['columns'], state['rows'])
    if 'evidence' in result and isinstance(result['evidence'], dict):
        evidence = result['evidence']
        if evidence.get('format') != 'table':
            raise ValueError('HiTab compression requires table evidence')
        for column in evidence['columns']:
            column['header'] = header(column['header'], decode)
        convert_rows([col['column'] for col in evidence['columns']],
                     [row['values'] for row in evidence['rows']])
    return result


def restore_payload(payload, width):
    result = deepcopy(payload)
    encoding = result.pop('structure_encoding')
    if encoding != {'version': VERSION, 'legend': LEGEND}:
        raise ValueError('Unknown HiTab structural encoding')
    return _convert(result, width, decode=True)


def compact_payload(payload, width):
    result = _convert(payload, width)
    result['structure_encoding'] = {'version': VERSION, 'legend': LEGEND}
    if restore_payload(result, width) != payload:
        raise ValueError('HiTab prompt compression changed table information')
    return result

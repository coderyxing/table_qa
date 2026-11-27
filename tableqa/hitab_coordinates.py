"""仅压缩公开层次路径的重复值，保留原矩阵、坐标和路径顺序。

路径结点改存原坐标；值从当前原格或显式header_values取回。缺失的表头
值仍保留一次，不从私有标注补充。编码立即完整反解核对，不裁剪长表。
"""
from copy import deepcopy
import re

from .hitab_serialization import VERSION as ARRAY_VERSION, LEGEND as ARRAY_LEGEND, dump

VERSION='hitab-structural-coordinates-v1'
LEGEND=('Header arrays are [raw_column, top_paths, optional_left_header_cells]. '
        'Paths contain original rN:cM coordinates. Resolve each node value from the current '
        'original cell, merged anchor, or header_values when that cell is absent. '
        'Original matrix values and row/column IDs are unchanged.')


def _paths(payload,width):
    """返回结构专用的可变路径容器；普通数据单元格不参与递归改写。"""
    paths=[]
    def headers(values):
        for h in values:
            if isinstance(h,list):
                paths.extend(h[1])
                if len(h)==3:paths.append(h[2])
    def rows(columns,values):
        if f'c{width}' in columns:
            index=columns.index(f'c{width}')
            for row in values:
                if isinstance(row[index],list):paths.extend(row[index])
    if 'state' in payload:
        state=payload['state'];headers(state['original_headers'].values());rows(state['columns'],state['rows'])
    if isinstance(payload.get('evidence'),dict):
        evidence=payload['evidence'];headers(c['header'] for c in evidence['columns'])
        rows([c['column'] for c in evidence['columns']],[r['values'] for r in evidence['rows']])
    return paths


def _visible_values(payload,width):
    values={}
    def put(cell,value):
        if cell in values and dump(values[cell])!=dump(value):
            raise ValueError('Conflicting public values for one original coordinate')
        values[cell]=value
    def rows(columns,ids,items):
        for rid,row in zip(ids,items):
            if not re.fullmatch(r'r\d+',rid):continue
            for c,value in zip(columns,row):
                if re.fullmatch(r'c\d+',c) and int(c[1:])<width:put(rid+':'+c,value)
    if 'state' in payload:
        s=payload['state'];rows(s['columns'],s['row_ids'],s['rows'])
    if isinstance(payload.get('evidence'),dict):
        e=payload['evidence'];rows([c['column'] for c in e['columns']],
            [r['row_id'] for r in e['rows']],[r['values'] for r in e['rows']])
    for region in payload['hierarchical_structure']['merged_regions']:
        if 'anchor_value' in region:put(region['anchor_cell'],region['anchor_value'])
    return values


def restore(payload,width):
    result=deepcopy(payload)
    if result.pop('structure_encoding')!={'version':VERSION,'legend':LEGEND}:
        raise ValueError('Unknown HiTab coordinate encoding')
    extra=result.pop('header_values');values=_visible_values(result,width)
    if set(extra)&set(values):raise ValueError('External header value duplicates a visible original cell')
    values.update(extra)
    referenced=set()
    for path in _paths(result,width):
        restored=[]
        for cell in path:
            if cell not in values:raise ValueError('Unknown header coordinate')
            referenced.add(cell);restored.append([cell,deepcopy(values[cell])])
        path[:]=restored
    if set(extra)-referenced:raise ValueError('Unreferenced external header value')
    result['structure_encoding']={'version':ARRAY_VERSION,'legend':ARRAY_LEGEND}
    return result


def compact(payload,width):
    """输入为已验收的结构数组表示，输出能逐字段恢复该输入的坐标表示。"""
    if payload.get('structure_encoding')!={'version':ARRAY_VERSION,'legend':ARRAY_LEGEND}:
        raise ValueError('Coordinate packing requires the known structural array format')
    result=deepcopy(payload);values=_visible_values(result,width);extra={}
    for path in _paths(result,width):
        refs=[]
        for cell,value in path:
            if cell in values:
                if dump(values[cell])!=dump(value):raise ValueError('Header path value differs from original cell')
            elif cell in extra:
                if dump(extra[cell])!=dump(value):raise ValueError('Conflicting repeated header value')
            else:extra[cell]=deepcopy(value)
            refs.append(cell)
        path[:]=refs
    result['header_values']=extra
    result['structure_encoding']={'version':VERSION,'legend':LEGEND}
    if restore(result,width)!=payload:raise ValueError('Coordinate packing changed public table information')
    return result

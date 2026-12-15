"""独立CPU行域编解码：无损保留原行ID、顺序、空集与未知，不接默认模型接口。"""
from copy import deepcopy
import json
import re

VERSION='source-row-domain-ranges-cpu-v1'


def decode(value,row_count):
    if type(row_count) is not int or row_count<0:raise ValueError('Actual source row count required')
    if value is None:return None
    if isinstance(value,list):
        rows=[]
        for rid in value:
            if not isinstance(rid,str) or not re.fullmatch(r'r(0|[1-9][0-9]*)',rid) or int(rid[1:])>=row_count:
                raise ValueError('Noncanonical or unknown original row ID')
            rows.append(rid)
    elif isinstance(value,dict) and set(value)=={'ranges'} and isinstance(value['ranges'],list):
        rows=[]
        for bounds in value['ranges']:
            if (not isinstance(bounds,list) or len(bounds)!=2 or any(type(i) is not int for i in bounds)
                or not 0<=bounds[0]<=bounds[1]<row_count or len(rows)+bounds[1]-bounds[0]+1>row_count):
                raise ValueError('Invalid bounded original row range')
            rows.extend(f'r{i}' for i in range(bounds[0],bounds[1]+1))
    else:raise ValueError('Explicit row list, null or exact ranges object required')
    if len(set(rows))!=len(rows):raise ValueError('Duplicate or overlapping original rows')
    return rows


def encode(rows,row_count):
    rows=decode(rows,row_count)
    if rows is None or not rows:return rows
    ranges=[]
    for rid in rows:
        i=int(rid[1:])
        if ranges and i==ranges[-1][1]+1:ranges[-1][1]=i
        else:ranges.append([i,i])
    packed={'ranges':ranges}
    compact=lambda value:json.dumps(value,separators=(',',':'),ensure_ascii=False)
    return packed if len(compact(packed))<len(compact(rows)) else rows


def transform(declaration,row_count,*,unpack=False):
    result=deepcopy(declaration)
    if not isinstance(result.get('domains'),list):raise ValueError('Domains list required')
    for domain in result['domains']:
        if not isinstance(domain,dict):raise ValueError('Domain object required')
        for side in ('input_rows','output_rows'):
            if side not in domain:raise ValueError('Both domain sides must remain explicit')
            domain[side]=(decode if unpack else encode)(domain[side],row_count)
    return result

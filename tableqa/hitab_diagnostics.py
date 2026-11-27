"""仅离线分析HiTab标注证据的最终可见性，绝不参与计划或QA提示。

公式引用不等于唯一合法解法：缺少原格不自动判错，聚合可用派生值。
最终字段lineage与最终直接可见单元格分别报告，不用累计读取记录冒充可见。
"""
import json
import re

from .hitab import source_cells
from .hitab_serialization import restore_payload, header
from .representation import restored_rows


def evidence_coverage(sample, preparation, messages):
    """原坐标无偏移；未知／越界标注显式列出，不默认为零错误或忽略整题。"""
    height=sample['_hitab']['raw_height'];width=sample['_hitab']['raw_width']
    table=sample['table']['rows'];reference=set();invalid=[]
    mapping=sample.get('_supervision',{}).get('reference_cells_map')
    if isinstance(mapping,dict):
        for key,value in mapping.items():
            match=re.fullmatch(r'\(\s*(\d+)\s*,\s*(\d+)\s*\)',value) if isinstance(value,str) else None
            if match and 0<=int(match[1])<height and 0<=int(match[2])<width:
                reference.add(f'r{int(match[1])}:c{int(match[2])}')
            else:invalid.append({'key':key,'coordinate':value})
    else:invalid.append({'reason':'reference_cells_map_missing_or_not_dictionary'})
    visible=set();lineage=set()
    def retain(cell,value):
        match=re.fullmatch(r'r(\d+):c(\d+)',cell)
        if match:
            r,c=map(int,match.groups())
            if (0<=r<height and 0<=c<width and
                json.dumps(table[r][c],ensure_ascii=False)==json.dumps(value,ensure_ascii=False)):
                visible.add(cell)
    if preparation['status']=='prepared':
        rows=restored_rows(sample,preparation)
        lineage={cell for row in rows for item in row['source_cells'] for cell in source_cells(sample,item)
                 if cell.startswith('r')}
    if messages is not None:
        payload=json.loads(messages[1]['content'])
        if 'structure_encoding' in payload:payload=restore_payload(payload,width)
        evidence=payload['evidence'];columns=evidence['columns']
        for column in columns:
            packed=header(column['header'])
            if isinstance(packed,list):
                for path in packed[1]:
                    for cell,value in path:retain(cell,value)
                if len(packed)==3:
                    for cell,value in packed[2]:retain(cell,value)
        for row in evidence['rows']:
            match=re.fullmatch(r'r(\d+)',row['row_id'])
            for column,value in zip(columns,row['values']):
                col=re.fullmatch(r'c(\d+)',column['column'])
                if match and col and int(col[1])<width:
                    retain(f"r{int(match[1])}:c{int(col[1])}",value)
                if column['header']=='@left_header_paths':
                    for path in json.loads(value):
                        for node in path:retain(node['cell'],node['value'])
        for region in payload['hierarchical_structure']['merged_regions']:
            if 'anchor_value' in region:retain(region['anchor_cell'],region['anchor_value'])
    return {'id':sample['id'],'preparation_status':preparation['status'],
        'visibility_scope':'initial QA payload; backend acceptance must be checked separately',
        'evidence_payload_available':messages is not None,
        'annotation_status':'invalid_or_incomplete' if invalid else 'available' if reference else 'empty',
        'invalid_annotations':invalid,'reference_cells':sorted(reference),
        'directly_visible':sorted(reference & visible),'final_field_lineage':sorted(reference & lineage),
        'missing_directly_visible':sorted(reference-visible),
        'all_references_directly_visible':reference<=visible if reference and not invalid else None,
        'interpretation':'offline coverage only; missing is not semantic error; lineage is not direct visibility'}

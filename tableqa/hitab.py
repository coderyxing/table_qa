"""HiTab独立数据适配：保留完整原矩阵，显式描述双轴路径与合并来源。

原格rN:cM保持坐标不变，只在原列之后追加两个结构特征列。任何表头
计数都不用于删行／裁列；原树、合并信息及其余表级字段可逐字还原。
问答标注单独保存，public_structure绝不读取标注字段。
"""
from copy import deepcopy
from functools import lru_cache
import hashlib
import io
import json
from pathlib import Path
import re
import zipfile

from .core import TableState
from .data import digest, read_jsonl


VERSION='hitab-grid-paths-v1'
SUPERVISION_KEYS=('sub_sentence','aggregation','linked_cells','answer_formulas','reference_cells_map')


def _dump(value):
    return json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(',',':'))


def axis_paths(root,texts):
    """按原树遍历每个真实结点；保留坐标，不把合并覆盖的空格复制为新值。"""
    h,w=len(texts),len(texts[0])
    result=[];stack=[(root,[],frozenset(),True)]
    while stack:
        node,path,ancestors,is_root=stack.pop()
        if not isinstance(node,dict) or id(node) in ancestors:
            raise ValueError('Invalid or cyclic HiTab header tree')
        r,c=node.get('row_index'),node.get('column_index')
        if type(r) is not int or type(c) is not int:
            raise ValueError('Header coordinates must be integers')
        if is_root:
            if (r,c)!=(-1,-1):raise ValueError('Expected virtual HiTab root')
        else:
            if not (0<=r<h and 0<=c<w):raise ValueError('Header coordinate outside matrix')
            path=path+[{'cell':f'r{r}:c{c}','value':texts[r][c]}]
            result.append(path)
        children=node.get('children',[])
        if not isinstance(children,list):raise ValueError('Header children must be a list')
        for child in reversed(children):stack.append((child,path,ancestors|{id(node)},False))
    return result


def _position(path):
    return tuple(map(int,re.fullmatch(r'r(\d+):c(\d+)',path[-1]['cell']).groups()))


def _maximal(paths):
    """同一行／列只省略已被更长路径覆盖的前缀，祖先仍在完整路径内。"""
    return [p for p in paths if not any(len(q)>len(p) and q[:len(p)]==p for q in paths)]


def encode_table(raw):
    """生成可执行矩阵和可还原元数据；保留表头行、总计行、空串及零。"""
    texts=raw.get('texts')
    if not isinstance(texts,list) or not texts or not isinstance(texts[0],list) or not texts[0]:
        raise ValueError('Nonempty HiTab text matrix required')
    h,w=len(texts),len(texts[0])
    if any(not isinstance(row,list) or len(row)!=w for row in texts):
        raise ValueError('Ragged HiTab matrix')
    _dump(raw)  # 拒绝非JSON／非有限值，但不改写任何原始值。
    top=axis_paths(raw['top_root'],texts);left=axis_paths(raw['left_root'],texts)
    for region in raw.get('merged_regions',[]):
        values=[region.get(k) for k in ['first_row','last_row','first_column','last_column']]
        if any(type(v) is not int for v in values):raise ValueError('Invalid merged coordinates')
        a,b,c,d=values
        # 官方部分表保留裁剪前的合并终点；保留原范围而非拒绝整表，
        # 只在公开视图中计算与现存矩阵的交集，绝不补造矩阵外单元格。
        if not (0<=a<=b and 0<=c<=d):raise ValueError('Invalid merged range order')
    top_rows={_position(p)[0] for p in top};left_rows={_position(p)[0] for p in left}
    left_columns={_position(p)[1] for p in left}
    headers=[]
    for c in range(w):
        paths=_maximal([path for path in top if _position(path)[1]==c])
        header=f'raw c{c}; top paths='+_dump(paths)
        if c in left_columns:
            # 左轴列的维度名通常位于左上角，不属于top_root；只从纯表头
            # 行取名，不按不可靠的header count把第一条数据复制进列名。
            cells={f'r{r}:c{c}':texts[r][c] for r in sorted(top_rows-left_rows) if texts[r][c]!=''}
            for region in raw.get('merged_regions',[]):
                a,b,l,d=[region[k] for k in ['first_row','last_row','first_column','last_column']]
                if a in top_rows-left_rows and l<=c<=d and texts[a][l]!='':cells[f'r{a}:c{l}']=texts[a][l]
            if cells:header+='; left header cells='+_dump([{'cell':cell,'value':value} for cell,value in cells.items()])
        headers.append(header)
    headers+=['@left_header_paths','@axis_presence']
    rows=[]
    for r,row in enumerate(texts):
        paths=_maximal([p for p in left if _position(p)[0]==r])
        role=('both_axes' if r in top_rows and r in left_rows else 'left_axis_row' if r in left_rows
              else 'top_header_row' if r in top_rows else 'unclassified_row')
        rows.append(deepcopy(row)+[_dump(paths),role])
    table={'headers':headers,'rows':rows};TableState.from_table(table)
    metadata={'version':VERSION,'raw_width':w,'raw_height':h,
              'synthetic_columns':[f'c{w}',f'c{w+1}'],
              'raw_auxiliary':deepcopy({k:v for k,v in raw.items() if k!='texts'})}
    return table,metadata


def restore_table(table,metadata):
    """完整还原并重编码比对，防止只切掉附加列却忽略结构特征被篡改。"""
    if metadata['version']!=VERSION:raise ValueError('Unknown HiTab adapter version')
    w,h=metadata['raw_width'],metadata['raw_height']
    if len(table['rows'])!=h or any(len(row)!=w+2 for row in table['rows']):
        raise ValueError('Changed canonical HiTab shape')
    raw={**deepcopy(metadata['raw_auxiliary']),'texts':[deepcopy(row[:w]) for row in table['rows']]}
    rebuilt,meta=encode_table(raw)
    if rebuilt!=table or meta!=metadata:raise ValueError('Canonical HiTab structure does not reconstruct')
    return raw


def fingerprints(raw):
    """结构指纹加保守的非空单元格多重集，阻挡改ID／重排的同内容别名。"""
    return {'structure':digest({k:raw.get(k) for k in ['texts','top_root','left_root','merged_regions']}),
            'cell_bag':digest(sorted(_dump(value) for row in raw['texts'] for value in row if value!=''))}


def source_cells(sample,canonical_cell):
    """解析canonical来源；结构特征标为结构，不冒充原表中的额外单元格。"""
    match=re.fullmatch(r'r(\d+):c(\d+)',canonical_cell)
    if not match:raise ValueError('Expected original canonical cell coordinate')
    r,c=map(int,match.groups());metadata=sample['_hitab'];w=metadata['raw_width']
    if not 0<=r<metadata['raw_height'] or not 0<=c<w+2:raise ValueError('Canonical source outside table')
    if c<w:return [canonical_cell]
    if c==w:
        paths=json.loads(sample['table']['rows'][r][w])
        return sorted({node['cell'] for path in paths for node in path})
    return [f'structure:axis-presence:r{r}']


def public_structure(sample,rows=None):
    """只暴露表级公开合并关系；选后只保留相关合并锚点，不暴露其他数值行。"""
    metadata=sample['_hitab'];w=metadata['raw_width'];texts=sample['table']['rows']
    selected=None
    if rows is not None:
        selected={cell for row in rows for item in row['source_cells'] for cell in source_cells(sample,item)
                  if cell.startswith('r')}
    regions=[]
    for region in metadata['raw_auxiliary'].get('merged_regions',[]):
        a,b,c,d=[region[k] for k in ['first_row','last_row','first_column','last_column']]
        end_row=min(b,metadata['raw_height']-1);end_col=min(d,w-1)
        visible=a<=end_row and c<=end_col
        if selected is not None and not any(f'r{r}:c{col}' in selected for r in range(a,end_row+1) for col in range(c,end_col+1)):
            continue
        item={'range':[a,b,c,d],'anchor_cell':f'r{a}:c{c}'}
        if visible:item['anchor_value']=texts[a][c]
        else:item['anchor_available']=False
        if b>=metadata['raw_height'] or d>=w:
            item['visible_intersection']=[a,end_row,c,end_col] if visible else None
        regions.append(item)
    return {'protocol':VERSION,'raw_shape':[metadata['raw_height'],w],
            'original_coordinates':'rN:cM preserved; final two columns are derived structure features',
            'merged_regions':regions,'merge_values_materialized':False}


class HiTabSource:
    """仅打开train/dev题文件及其引用的raw表成员，不解析test样本或其他表。"""
    def __init__(self,raw_root,split):
        if split not in {'train','validation'}:raise ValueError('HiTab extension currently permits train/dev only')
        self.root=Path(raw_root);self.split=split
        path=self.root/'data'/('train_samples.jsonl' if split=='train' else 'dev_samples.jsonl')
        records=read_jsonl(path);self.records={str(r['id']):r for r in records}
        if len(records)!=len(self.records):raise ValueError('Duplicate HiTab question ID')
        self.table_ids={str(r['table_id']) for r in records}
        self.opened_members=set()
        self._archive=None
        self.archive_sha256=None

    @lru_cache(maxsize=128)
    def raw_table(self,table_id):
        if not table_id or any(ch in table_id for ch in '/\\') or table_id in {'.','..'}:
            raise ValueError('Invalid HiTab table ID')
        if table_id not in self.table_ids:raise ValueError('Table is not referenced by this train/dev split')
        name='tables/raw/'+table_id+'.json'
        if self._archive is None:
            # 固定8.8MB表包的内存快照，避免每张表重读数千项中央目录；
            # 不持有Windows文件句柄，也不打开未被本划分引用的成员。
            content=(self.root/'data/tables.zip').read_bytes()
            self.archive_sha256=hashlib.sha256(content).hexdigest()
            self._archive=zipfile.ZipFile(io.BytesIO(content))
        raw=json.loads(self._archive.read(name))
        self.opened_members.add(name)
        return raw

    def sample(self,uid):
        """规范化不改变官方答案；非题面标注只保存在监督侧私有键。"""
        record=self.records[str(uid)];tid=str(record['table_id']);raw=self.raw_table(tid)
        table,metadata=encode_table(raw)
        if restore_table(table,metadata)!=raw:raise ValueError('HiTab raw roundtrip failed')
        return {'dataset':'hitab','task':'short','split':self.split,'id':str(record['id']),
                'table_id':'hitab:'+tid,'title':raw.get('title',''),'question':record['question'],
                'table':table,'reference':deepcopy(record['answer']),'_hitab':metadata,
                '_source_fingerprints':fingerprints(raw),
                '_supervision':{k:deepcopy(record[k]) for k in SUPERVISION_KEYS if k in record}}

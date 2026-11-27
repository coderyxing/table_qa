"""只读提取官方HTML中的国旗替代文本；不加入任何推理或默认配置。

只有固定Git对象、单个无合并/嵌套的矩形表以及全部单元格文本与
规范CSV逐格一致时才返回旁路注释。未支持的结构显式拒绝，不猜
行列位置、国家别名或答案，也不改写原始单元格。
"""
import hashlib
from html.parser import HTMLParser
import re

from .data import table_fingerprint
from .wikitq_context import OFFICIAL_COMMIT, OFFICIAL_REPOSITORY, metadata_path


class _FlagTable(HTMLParser):
    """收集单表文本与图标；不渲染HTML、不访问任何链接。"""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows=[];self.cell=None;self.depth=0;self.tables=0;self.in_row=False

    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=='table':
            self.depth+=1;self.tables+=1
            if self.depth!=1 or self.tables!=1:raise ValueError('Only one non-nested table is supported')
        if self.depth!=1:return
        if tag in ('script','style'):raise ValueError('Executable/style content inside table is unsupported')
        if tag=='tr':
            if self.in_row:raise ValueError('Overlapping HTML rows')
            self.in_row=True;self.rows.append([])
        if tag in ('th','td'):
            if not self.in_row or self.cell is not None:raise ValueError('Invalid HTML cell boundary')
            if any(attrs.get(k,'1')!='1' for k in ('rowspan','colspan')):
                raise ValueError('Merged cells require a separately validated alignment protocol')
            self.cell={'text':'','flags':[]}
        if tag=='br' and self.cell is not None:self.cell['text']+=' '
        if tag=='img' and self.cell is not None and 'Flag_of_' in attrs.get('src',''):
            alt=attrs.get('alt')
            if not isinstance(alt,str) or not alt.strip():raise ValueError('Flag lacks an explicit accessible label')
            self.cell['flags'].append(alt)

    def handle_data(self,data):
        if self.cell is not None:self.cell['text']+=data

    def handle_endtag(self,tag):
        if self.depth!=1:return
        if tag in ('td','th'):
            if self.cell is None:raise ValueError('Unmatched HTML cell close')
            self.rows[-1].append(self.cell);self.cell=None
        if tag=='tr':
            if not self.in_row or self.cell is not None:raise ValueError('Unclosed HTML cell')
            self.in_row=False
        if tag=='table':
            if self.in_row or self.cell is not None:raise ValueError('Unclosed HTML row')
            self.depth-=1


def extract_flag_annotations(sample, raw, registry):
    """返回带来源的旁路数据；调用方不得冒称已改善模型或覆盖任意HTML。

    注册表的预期SHA须来自独立核验的官方Git tree，不能自造哈希来
    证明来源。此工具没有模型入口，复杂合法计划不会因此被硬拦截。
    """
    if sample.get('dataset')!='wikitq' or not isinstance(raw,bytes):
        raise ValueError('WikiTQ source and exact HTML bytes required')
    metadata_path(sample['table_id'])  # 复用严格官方CSV路径白名单。
    path=sample['table_id'][:-4]+'.html'
    if (not isinstance(registry,dict) or registry.get('repository')!=OFFICIAL_REPOSITORY
            or registry.get('commit')!=OFFICIAL_COMMIT or not isinstance(registry.get('files'),dict)):
        raise ValueError('Verified official HTML registry required')
    blob=hashlib.sha1(b'blob '+str(len(raw)).encode('ascii')+b'\0'+raw).hexdigest()
    if registry['files'].get(path)!=blob:raise ValueError('Official HTML blob identity differs')
    parser=_FlagTable();parser.feed(raw.decode('utf-8'));parser.close()
    if parser.tables!=1 or parser.depth or parser.in_row or parser.cell is not None:
        raise ValueError('Incomplete single HTML table')
    canonical=[sample['table']['headers'],*sample['table']['rows']]
    if len(parser.rows)!=len(canonical) or any(len(a)!=len(b) for a,b in zip(parser.rows,canonical)):
        raise ValueError('HTML/CSV matrix shapes differ')
    normalize=lambda s:re.sub(r'\s+',' ',str(s)).strip()
    if any(normalize(a['text'])!=normalize(b) for row,values in zip(parser.rows,canonical)
           for a,b in zip(row,values)):
        raise ValueError('HTML/CSV cell text differs beyond whitespace')
    annotations=[{'row_id':None if ri==0 else f'r{ri-1}','column':f'c{ci}','alt':alt}
        for ri,row in enumerate(parser.rows) for ci,cell in enumerate(row) for alt in cell['flags']]
    return {'protocol':'wikitq-html-flag-source-audit-v1','table_id':sample['table_id'],
        'canonical_table_fingerprint':table_fingerprint(sample['table']),
        'source':{'repository':OFFICIAL_REPOSITORY,'commit':OFFICIAL_COMMIT,'path':path,
                  'git_blob_sha1':blob,'sha256':hashlib.sha256(raw).hexdigest()},
        'annotations':annotations,'all_cells_aligned':True,'normalization':'whitespace-only',
        'inference_enabled':False,'training_approved':False}

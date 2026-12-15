"""逐步域/见证的类型化共享表：只引用模型已经输出的值，不从执行器补答案。

完整域仍是审核与核验的真值格式。wire 的 r/u/c/e 分别保存原行序列、物理
单位、列序列、源格映射，s 每步为 [输入行,输出行,输入单位,输出单位,输入列,
输出列,源格] 七个引用。不同池不能串用；组数、顺序与空集原样保留。
"""
from copy import deepcopy

from .domain_supervision import canonical, require
from .row_domain_codec import decode as decode_rows

VERSION='typed-domain-refs-v1'
FULL='full-v1'
FORMATS=(FULL,VERSION)
RULES='''Return operations and step_domains. step_domains is exactly
{"codec":"typed-domain-refs-v1","r":[],"u":[],"c":[],"e":[],"s":[]}.
r stores original row lists or {"ranges":[[start,end],...]}; [] is empty, not unknown.
u stores {"source_rows":r_index} (one physical unit per ordered row) or
{"groups":[r_index,...]} (one unit per group, keeping group order and multiplicity).
c stores column-ID lists. e stores {original_column:r_index} source-cell maps.
s has one entry per operation: [input_r,output_r,input_u,output_u,input_c,output_c,e].
All indices are zero-based into their named pool. Output each shared value once.
No missing/forward pool entries, no executor-filled values, hashes, or answer.
Pools describe the actual chain. Preserve physical units/order, not just row unions.
'''


def pack(domains):
    """按首次出现顺序intern，不做选行、删步、见证推断或语义压缩。"""
    wire={'codec':VERSION,'r':[],'u':[],'c':[],'e':[],'s':[]};indexes={k:{} for k in 'ruce'}
    def intern(kind,value):
        key=canonical(value)
        if key not in indexes[kind]:
            indexes[kind][key]=len(wire[kind]);wire[kind].append(deepcopy(value))
        return indexes[kind][key]
    def unit(value):
        require(isinstance(value,dict) and set(value) in ({'source_rows'},{'groups'}),'Exact physical-unit shape required')
        encoded={'source_rows':intern('r',value['source_rows'])} if 'source_rows' in value else {
            'groups':[intern('r',v) for v in value['groups']]}
        return intern('u',encoded)
    for index,domain in enumerate(domains):
        require(set(domain)=={'step','input_rows','output_rows','witness'} and type(domain['step']) is int and
                domain['step']==index,'Consecutive explicit step indices required')
        w=domain['witness']
        require(set(w)=={'input_units','output_units','input_columns','output_columns','source_cells'},'Exact witness fields required')
        entry=[intern('r',domain['input_rows']),intern('r',domain['output_rows']),
               unit(w['input_units']),unit(w['output_units']),intern('c',w['input_columns']),intern('c',w['output_columns']),
               intern('e',{c:intern('r',rows) for c,rows in w['source_cells'].items()})]
        wire['s'].append(entry)
    return wire


def unpack(wire, row_count):
    """仅展开wire中的显式值，拒绝缺失、bool索引、越界和未使用数据。

    不接受sample或operations，因而解码不可能偷用实际执行结果补齐见证。
    """
    require(isinstance(wire,dict) and set(wire)=={'codec','r','u','c','e','s'} and wire['codec']==VERSION,'Exact typed reference envelope required')
    require(all(isinstance(wire[k],list) for k in 'ruces') and 1<=len(wire['s'])<=8,'Bounded complete step list required')
    used={k:set() for k in 'ruce'}
    def ref(kind,index):
        require(type(index) is int and 0<=index<len(wire[kind]),'Invalid '+kind+' pool reference')
        used[kind].add(index)
        return wire[kind][index]
    def rows(index):
        value=ref('r',index)
        require(decode_rows(value,row_count) is not None,'Unknown domain cannot be decoded as empty')
        return deepcopy(value)
    def units(index):
        value=ref('u',index)
        require(isinstance(value,dict) and set(value) in ({'source_rows'},{'groups'}),'Exact physical-unit shape required')
        if 'source_rows' in value:return {'source_rows':rows(value['source_rows'])}
        require(isinstance(value['groups'],list) and len(value['groups'])<=row_count+1,'Invalid group list')
        return {'groups':[rows(r) for r in value['groups']]}
    def columns(index):
        value=ref('c',index)
        require(isinstance(value,list) and all(isinstance(c,str) and c for c in value) and len(set(value))==len(value),'Invalid column list')
        return deepcopy(value)
    def cells(index):
        value=ref('e',index)
        require(isinstance(value,dict) and all(isinstance(c,str) and c.startswith('c') and c[1:].isdigit() for c in value),'Original-column cell map required')
        return {c:rows(r) for c,r in value.items()}
    result=[]
    for step,entry in enumerate(wire['s']):
        require(isinstance(entry,list) and len(entry)==7,'Seven typed references per step required')
        a,b,c,d,e,f,g=entry
        result.append({'step':step,'input_rows':rows(a),'output_rows':rows(b),
                       'witness':{'input_units':units(c),'output_units':units(d),
                                  'input_columns':columns(e),'output_columns':columns(f),'source_cells':cells(g)}})
    require(all(used[k]==set(range(len(wire[k]))) for k in used),'Unused pool value; do not hide unsupported metadata')
    return result


def expand_envelope(value,row_count):
    require(isinstance(value,dict) and set(value)=={'operations','step_domains'},'Exact joint envelope required')
    return {'operations':deepcopy(value['operations']),'step_domains':unpack(value['step_domains'],row_count)}

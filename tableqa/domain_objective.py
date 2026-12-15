"""无 RL 的序列对比、行域与过程监督目标；Torch 为延迟可选依赖。

提示与目标分开编码，目标内部用真实 fast-tokenizer offset 绑定类别。
跨 JSON 字段边界的 token 按最大字符重叠分配，平局按较早片段，不重复计数。
负链只计算操作对象的似然，不做正向交叉熵，也不靠答案或行域识别负例。
"""
from .domain_supervision import GROUPS, METHOD, canonical, require
from .operation_language import decode_operations, FOUR_TYPES

PARTS={1:'operation',2:'domain',3:'witness',4:'answer'}


def _reference_parts(record,atomic,add):
    """共享token只监督一次；B4采用引用它的步骤的最大权重，引用槽仍逐步监督。"""
    from .domain_codec import pack
    wire=pack(record['positive']['step_domains'])
    weights={kind:[1]*len(wire[kind]) for kind in 'ruce'}
    step_weights=[2 if record['group']=='B4' and op['op'] in {'filter','select','sort','group_aggregate'} else 1 for op in atomic]
    for step,w in zip(wire['s'],step_weights):
        a,b,c,d,e,f,g=step
        refs={'r':[a,b],'u':[c,d],'c':[e,f],'e':[g]}
        for unit in [wire['u'][c],wire['u'][d]]:
            refs['r']+=([unit['source_rows']] if 'source_rows' in unit else unit['groups'])
        refs['r']+=list(wire['e'][g].values())
        for kind,indices in refs.items():
            for index in indices:weights[kind][index]=max(weights[kind][index],w)
    add(',"step_domains":{"codec":'+canonical(wire['codec']),2)
    for kind,part in [('r',2),('u',3),('c',3),('e',3)]:
        add(',"'+kind+'":[',part)
        for i,value in enumerate(wire[kind]):
            if i:add(',',part)
            add(canonical(value),part,weights[kind][i])
        add(']',part)
    add(',"s":[',2)
    for i,step in enumerate(wire['s']):
        if i:add(',',2)
        add('[',2,step_weights[i])
        for j,index in enumerate(step):
            if j:add(',',2 if j<2 else 3,step_weights[i])
            add(str(index),2 if j<2 else 3,step_weights[i])
        add(']',3,step_weights[i])
    add(']}',2)


def target_parts(record, *, negative=False):
    """构建完整 JSON 及字符片段；对比 mask 只覆盖 operations 内的对象。"""
    joint=record['group'] in {'B2','B3','B4'} and not negative
    ops=record['negative_operations'] if negative else record['positive']['operations']
    atomic=decode_operations(ops,FOUR_TYPES)
    text=''; spans=[]
    def add(value,part=1,weight=1,score=False):
        nonlocal text
        start=len(text);text+=value;spans.append((start,len(text),part,weight,score))
    add('{"operations":[')
    for i,(op,internal) in enumerate(zip(ops,atomic)):
        if i:add(',')
        weight=2 if record['group']=='B4' and internal['op'] in {'filter','select','sort','group_aggregate'} else 1
        add(canonical(op),weight=weight,score=True)
    add(']')
    wire_format=record.get('domain_wire_format','full-v1')
    from .domain_codec import FORMATS,VERSION
    require(wire_format in FORMATS,'Unknown domain wire format')
    if joint and wire_format==VERSION:
        _reference_parts(record,atomic,add)
    elif joint:
        add(',"step_domains":[',2)
        for i,domain in enumerate(record['positive']['step_domains']):
            if i:add(',',2)
            weight=2 if record['group']=='B4' and atomic[i]['op'] in {'filter','select','sort','group_aggregate'} else 1
            add('{"step":'+str(i)+',"input_rows":'+canonical(domain['input_rows'])+
                ',"output_rows":'+canonical(domain['output_rows'])+',"witness":',2,weight)
            add(canonical(domain['witness']),3,weight)
            add('}',2,weight)
        add(']',2)
    add('}')
    return text,spans


def encode_parts(messages, target, spans, tokenizer):
    """先核对真实预算；不截断任何正链、负链、行域或答案目标。"""
    prefix=tokenizer.apply_chat_template(messages,tokenize=False,add_generation_prompt=True)
    x=tokenizer.encode(prefix,add_special_tokens=False)
    encoded=tokenizer(target,add_special_tokens=False,return_offsets_mapping=True)
    y=encoded['input_ids']
    require(bool(x) and bool(y),'Empty training prompt/target')
    require(len(x)<=3584 and len(y)+1<=512 and len(x)+len(y)+1<=4096,'Training context/target over budget; no truncation')
    tags=[];weights=[];scores=[];crossed=0
    for start,end in encoded['offset_mapping']:
        overlaps=[(max(0,min(end,b)-max(start,a)),i,p,w,s) for i,(a,b,p,w,s) in enumerate(spans)]
        positive=[item for item in overlaps if item[0]>0]
        require(bool(positive),'Tokenizer target offset has no supervised character')
        crossed+=int(len(positive)>1)
        _,_,part,weight,score=max(positive,key=lambda item:(item[0],-item[1]))
        tags.append(part);weights.append(weight);scores.append(int(score))
    y=y+[tokenizer.eos_token_id]
    last=4 if all(s[2]==4 for s in spans) else 1
    return {'input_ids':x+y,'attention_mask':[1]*(len(x)+len(y)),
            'labels':[-100]*len(x)+y,'parts':[0]*len(x)+tags+[last],
            'weights':[0.]*len(x)+weights+[1.], 'score_mask':[0]*len(x)+scores+[0],
            'prompt_tokens':len(x),'target_tokens':len(y),'cross_field_tokens':crossed}


def encode_episode(record, tokenizer):
    """同一 episode 容纳计划、可选负链及 QA；不会将答案接到规划提示。"""
    require(record.get('schema')==METHOD and record.get('human_approved') is True,'Approved domain supervision record required')
    require(record.get('group') in GROUPS,'Unknown group')
    text,spans=target_parts(record)
    positive=encode_parts(record['messages'],text,spans,tokenizer)
    negative=None
    if record['group'] in {'B1','B3','B4'}:
        text,spans=target_parts(record,negative=True)
        negative=encode_parts(record['messages'],text,spans,tokenizer)
    answer=record['qa_target']
    qa=encode_parts(record['qa_messages'],answer,[(0,len(answer),4,1,False)],tokenizer)
    sample=record['sample']
    return {'group':record['group'],'source_key':[sample['dataset'],sample['id']],
            'positive':positive,'negative':negative,'qa':qa,'packet_hash':record['packet_hash']}


def token_losses(logits, encoded):
    """自回归移位与既有训练一致；prompt 的 -100 不贡献梯度。"""
    import torch
    import torch.nn.functional as F
    labels=torch.tensor(encoded['labels'],device=logits.device)[1:]
    require(logits.ndim==3 and logits.shape[0]==1 and logits.shape[1]==len(encoded['labels']),'Microbatch1 sequence shape required')
    return F.cross_entropy(logits[0,:-1].float(),labels,reduction='none',ignore_index=-100)


def component_loss(logits, encoded):
    """每种监督分别按权重总和归一，防止长行域吞没短操作或答案。"""
    import torch
    losses=token_losses(logits,encoded)
    parts=torch.tensor(encoded['parts'][1:],device=logits.device)
    weights=torch.tensor(encoded['weights'][1:],device=logits.device)
    result={}
    for part,name in PARTS.items():
        mask=parts.eq(part);denominator=weights[mask].sum()
        if mask.any():
            require(bool(denominator>0),'Nonpositive supervision weight')
            result[name]=(losses[mask]*weights[mask]).sum()/denominator
    return result


def operation_score(logits, encoded):
    """平均操作 token 对数似然；不评分域、见证、答案或 JSON 外壳。"""
    import torch
    mask=torch.tensor(encoded['score_mask'][1:],device=logits.device,dtype=torch.bool)
    require(bool(mask.any()),'Nonempty operation score mask required')
    return -token_losses(logits,encoded)[mask].mean()


def contrastive_loss(positive_score, negative_score, margin=.2):
    import torch.nn.functional as F
    return F.softplus(margin+negative_score-positive_score)


def episode_loss(model, episode):
    """共享一个模型，无参考模型、rollout、奖励模型或额外编码器。"""
    import torch
    device=model.get_input_embeddings().weight.device
    def forward(encoded):
        ids=torch.tensor([encoded['input_ids']],device=device)
        return model(input_ids=ids,attention_mask=torch.ones_like(ids)).logits
    positive_logits=forward(episode['positive'])
    components=component_loss(positive_logits,episode['positive'])
    components.update(component_loss(forward(episode['qa']),episode['qa']))
    loss=sum(components.values())
    if episode['negative'] is not None:
        pos=operation_score(positive_logits,episode['positive'])
        neg=operation_score(forward(episode['negative']),episode['negative'])
        components['contrastive']=contrastive_loss(pos,neg)
        loss=loss+.1*components['contrastive']
    return loss,components

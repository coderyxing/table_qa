"""只从模型实际可见的虚构QA消息核验答案，不读取构造源表或参考字段。

这是离线合成数据验收器，不参与真实题推理、不修正模型答案。
仅支持已登记六类模板，未知模板报错，不能用于批准真实教师链。
"""
import json
import re


def visible_answer(record, family):
    payload=json.loads(record['messages'][1]['content']);q=payload['question']
    if payload['task']!='short' or payload['evidence']['format']!='row_text':
        raise ValueError('Unexpected synthetic QA representation')
    if any(k in payload for k in ['reference','operations','oracle_answer']):
        raise ValueError('Hidden supervision in visible input')
    fields=[]
    for row in payload['evidence']['rows']:
        pairs=[v.split(' = ',1) for v in row['text'].split('; ')]
        if any(len(v)!=2 for v in pairs):raise ValueError('Ambiguous synthetic fields')
        if len({v[0] for v in pairs})!=len(pairs):raise ValueError('Duplicate synthetic field')
        fields.append(dict(pairs))
    if family=='row_count' and q=='How many entries are in the supplied evidence?':
        value=len(fields)
    elif family=='group_sum' and q=='How many original entries do all the shown groups represent in total?':
        values=[re.fullmatch(r'count\(rows\) = (\d+)',f['total']) for f in fields]
        if any(v is None for v in values):raise ValueError('Not a group count')
        value=sum(int(v.group(1)) for v in values)
    elif family=='filtered_scalar' and re.fullmatch(r'How many entries have Measure at least \d+\?',q):
        # 标量count的字段名不能证明题面谓词已经被执行。原v2审核只
        # 抄count，误把“构造程序正确”当成“QA可见信息充分”。必须有
        # 完整、明确标记的源列，独立核对条件与计数；此门槛不作用于推理。
        source=payload.get('source_measure_values')
        if (not isinstance(source,dict) or source.get('column')!='Measure' or
                source.get('scope')!='complete_source_column' or not isinstance(source.get('values'),list)
                or any(type(v)is not int for v in source['values'])):
            raise ValueError('Filtered count lacks visible source-domain evidence')
        if len(fields)!=1:raise ValueError('Missing unique executed scalar')
        match=re.fullmatch(r'count\(rows\) = (\d+)',fields[0]['total'])
        if match is None:raise ValueError('Not a scalar count')
        threshold=int(re.fullmatch(r'How many entries have Measure at least (\d+)\?',q).group(1))
        value=sum(v>=threshold for v in source['values'])
        if value!=int(match.group(1)):raise ValueError('Executed count conflicts with visible predicate domain')
    elif family=='cross_column_count':
        match=re.fullmatch(r'How many Measure columns of (Synth\d+) have value (\d+)\?',q)
        if match is None or len(fields)!=1 or fields[0]['Entity']!=match.group(1):
            raise ValueError('Cross-column question differs')
        values=[int(v) for k,v in fields[0].items() if re.fullmatch(r'Measure\d+',k)]
        value=sum(v==int(match.group(2)) for v in values)
    elif family=='difference' and q=='What is the absolute difference between the two Measure values?':
        if len(fields)!=2:raise ValueError('Expected two difference operands')
        value=abs(int(fields[0]['Measure'])-int(fields[1]['Measure']))
    elif family=='verbatim_entity':
        match=re.fullmatch(r'Which Entity has Measure (\d+)\?',q)
        if match is None:raise ValueError('Entity question differs')
        matches=[f['Entity'] for f in fields if int(f['Measure'])==int(match.group(1))]
        if len(matches)!=1:raise ValueError('Entity not uniquely supported')
        value=matches[0]
    else:raise ValueError('Unregistered synthetic question template')
    return [str(value)]


def audit(record,family):
    expected=visible_answer(record,family)
    target=json.loads(record['target'])
    if target!={'answer':expected}:raise ValueError('Target not supported by visible evidence')
    return expected


def exact_replay_indices(lengths,count,total):
    """仅按监督长度选固定数量回放项；位集DP精确匹配token，不看成绩。

    每个来源最多被选一次作为追加回放；调用者必须记录真实重复曝光。
    """
    if not 0<count<=len(lengths) or total<0 or any(type(v)is not int or v<1 for v in lengths):
        raise ValueError('Invalid replay budget')
    mask=(1<<(total+1))-1;states=[1]+[0]*count;history=[states[:]]
    for i,length in enumerate(lengths):
        for k in range(min(count,i+1),0,-1):states[k]|=(states[k-1]<<length)&mask
        history.append(states[:])
    if not ((states[count]>>total)&1):raise ValueError('No exact count/token replay control exists')
    chosen=[];k=count;remaining=total
    for i in range(len(lengths),0,-1):
        if (history[i-1][k]>>remaining)&1:continue
        chosen.append(i-1);remaining-=lengths[i-1];k-=1
        if k==0:break
    if k or remaining:raise ValueError('Replay reconstruction failed')
    return sorted(chosen)

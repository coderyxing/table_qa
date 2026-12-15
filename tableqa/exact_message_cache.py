"""离线反事实诊断的精确缓存匹配；不按金标择路，不推断缺失回答。"""
import hashlib
import json


def fingerprint(source_hash, model_identity, messages, input_ids):
    """来源、权重/解码身份、完整角色消息及真实token均进入键。"""
    if not isinstance(source_hash,str) or not source_hash or not model_identity:
        raise ValueError('Explicit source and model identities required')
    if not isinstance(messages,list) or not messages or not isinstance(input_ids,list) or not input_ids:
        raise ValueError('Actual nonempty messages and input IDs required')
    body=[source_hash,model_identity,messages,input_ids]
    return hashlib.sha256(json.dumps(body,ensure_ascii=False,sort_keys=True,allow_nan=False).encode()).hexdigest()


def lookup(entries, source_hash, model_identity, messages, input_ids):
    """相同输入若曾返回不同答案则标记冲突，绝不挑正确的那个。

    调用方必须先核验归档、实际token及成功schema；本函数只匹配，不认证
    任意外部记录。未命中或冲突时不返回替代答案，也不当零分。
    """
    key=fingerprint(source_hash,model_identity,messages,input_ids)
    matched=[r for r in entries if r['key']==key]
    if not matched:return {'status':'missing','cache_sources':[]}
    answers={json.dumps(r['answer'],ensure_ascii=False,sort_keys=True,allow_nan=False) for r in matched}
    sources=[r['origin'] for r in matched]
    if len(answers)!=1:return {'status':'conflicting','cache_sources':sources}
    return {'status':'matched','answer':matched[0]['answer'],'cache_sources':sources}

"""联合操作/行域学生的显式推理入口；元数据偏差只告警，不增加修复预算。"""
from functools import partial

from .accuracy_repair import answer as base_answer
from .accuracy import repair_feedback
from .data import digest
from .domain_supervision import METHOD, GROUPS, transform, verify_envelope, require,plan_messages
from .inference import parse,public
from .row_abstracts import predict_row_qa


def audit(sample, result, group):
    """只从原响应及真实执行重建告警；缓存字段不是可信核验依据。"""
    audit={'policy':'warning-only','status':'not_applicable','semantic_approval':False}
    if group in {'B2','B3','B4'}:
        audit['status']='upstream_failed'
        if result['status']=='prepared':
            accepted=[e for e in result['generation_trace'] if e['accepted']]
            try:
                require(len(accepted)==1,'Complete-chain response required')
                value=parse(accepted[0]['response']['text'])
                wire_format=result.get('domain_wire_format','full-v1')
                if wire_format!='full-v1':
                    from .domain_codec import VERSION,expand_envelope
                    require(wire_format==VERSION,'Unknown domain wire format')
                    value=expand_envelope(value,len(sample['table']['rows']))
                require(verify_envelope(sample,value)==result['operations'],'Joint operations differ from execution')
                audit.update(status='matched',declared=value['step_domains'])
            except (ValueError,KeyError,TypeError) as exc:
                audit.update(status='warning',reason=str(exc))
    return audit


def prepare(sample, model, cfg, group, *, wire_format='full-v1'):
    require(group in GROUPS,'Unknown domain group')
    plan_messages(sample,cfg,group,wire_format=wire_format)  # 调用前校验协议和共享修复配置。
    result=predict_row_qa(sample,model,cfg,preparation_only=True,
                          prompt_transform=partial(transform,group=group,wire_format=wire_format),feedback_builder=repair_feedback)
    if wire_format!='full-v1':result['domain_wire_format']=wire_format
    result.update(domain_method=METHOD,domain_group=group,domain_audit=audit(sample,result,group),
                  training_approved=False)
    result['domain_binding']=digest([METHOD,group,vars(cfg),public(sample),result])
    return result


def answer(sample, preparation, model, cfg, group, *, wire_format='full-v1'):
    unbound={k:v for k,v in preparation.items() if k!='domain_binding'}
    require(preparation.get('domain_wire_format','full-v1')==wire_format,'Joint wire format differs')
    require(preparation.get('domain_method')==METHOD and preparation.get('domain_group')==group and
            preparation.get('domain_binding')==digest([METHOD,group,vars(cfg),public(sample),unbound]),
            'Joint preparation method/source differs')
    require(preparation['domain_audit']==audit(sample,preparation,group),'Joint audit changed')
    result=base_answer(sample,preparation,model,cfg,'R2')
    result.update(domain_method=METHOD,domain_group=group,domain_audit=preparation['domain_audit'])
    return result

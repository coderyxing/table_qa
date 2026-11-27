"""HiTab教师候选：修正旧摘要交接描述，并可逆压缩重复结构值。

QA继续使用S0训练时的旧表示与提示，不改四类操作、执行器或修复预算。
独立方法标识，不能用本模块重写已经结束的旧版本分数。
"""
import json
from copy import deepcopy

from .accuracy import repair_feedback
from .data import digest
from .hitab_coordinates import compact, VERSION
from .hitab_pipeline import plan_messages as original_messages, identity as original_identity
from .hitab_pipeline import answer as original_answer
from .hitab_serialization import dump
from .operation_language import ROW_OPERATION_SCHEMA
from .row_abstracts import predict_row_qa

METHOD='hitab-teacher-coordinate-context-v3'
OLD_CONTRACT=ROW_OPERATION_SCHEMA.split('{"op":"Generate_key_rows_abstract"}',1)[1].split('Only the four operation names',1)[0]
NEW_CONTRACT='''
This finishes preparation and hands all retained evidence to QA. No row-description stage runs.
Do not emit answers, assertions, generated text or values. Optional columns must list ALL current columns in order.
Do not delete needed evidence merely to shorten the context.
'''
PATH_RULE='Filter @left_header_paths with contains and original header text; execution retains the original textual paths.'


def compress_messages(messages,width):
    result=deepcopy(messages)
    if result[0]['content'].count(OLD_CONTRACT)!=1:
        raise ValueError('Expected exactly one known legacy abstraction contract')
    result[0]['content']=result[0]['content'].replace(OLD_CONTRACT,NEW_CONTRACT)+'\n'+PATH_RULE
    payload=json.loads(result[1]['content'])
    result[1]['content']=dump(compact(payload,width))
    return result


def identity(cfg):
    return {'method':METHOD,'base_pipeline':original_identity(cfg),'plan_serialization':VERSION,
        'contract_hash':digest(NEW_CONTRACT),'path_rule_hash':digest(PATH_RULE),'qa_changed':False}


def prepare(sample,model,cfg):
    result=predict_row_qa(sample,model,cfg,preparation_only=True,
        prompt_transform=lambda _s,m:compress_messages(original_messages(sample,m),sample['_hitab']['raw_width']),
        feedback_builder=repair_feedback)
    result.update(method=METHOD,method_hash=digest(identity(cfg)))
    return result


def answer(sample,preparation,model,cfg):
    result=original_answer(sample,preparation,model,cfg)
    result.update(method=METHOD,method_hash=digest(identity(cfg)))
    return result

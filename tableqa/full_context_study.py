"""FeTaQA公开章节标题的全管线诊断，不混入其他工作树修复。

可独立加载到原8a冻结库之外，教师及QA均只新增同一公开字段。
与旧QA-only对照分开标识，不改执行器、权重、操作或一次修复预算。
"""
import json

from .accuracy import repair_feedback
from .accuracy_repair import transform_plan, spec
from .context_study import answer_with_section
from .data import digest
from .row_abstracts import predict_row_qa

METHOD='fetaqa-plan-and-qa-section-v1'


def clean_source(sample, section_title):
    """显式参数只接受字符串，旧public是否支持section都不影响精确干预。"""
    if sample['dataset']!='fetaqa':raise ValueError('Full section diagnostic is FeTaQA-only')
    if section_title is not None and not isinstance(section_title,str):
        raise ValueError('Public section title must be a string or null')
    clean=dict(sample);clean.pop('section_title',None)
    return clean


def plan_messages(sample,messages,section_title):
    clean=clean_source(sample,section_title)
    result=transform_plan(clean,messages,'R2')
    if section_title:
        payload=json.loads(result[1]['content']);payload['section_title']=section_title
        result[1]['content']=json.dumps(payload,ensure_ascii=False,allow_nan=False)
    return result


def identity(cfg):
    return {'method':METHOD,'teacher_spec':spec('R2',cfg),'qa_spec':spec('R2',cfg),
        'public_context_protocol':'fetaqa-page-section-v1',
        'intervention':'section_title visible in both plan and QA; no other prompt change',
        'model_summaries':False,'new_training':False}


def prepare(sample,model,cfg,section_title):
    clean=clean_source(sample,section_title)
    value=predict_row_qa(clean,model,cfg,preparation_only=True,
        prompt_transform=lambda s,m:plan_messages(s,m,section_title),feedback_builder=repair_feedback)
    value.update(method=METHOD,method_hash=digest(identity(cfg)))
    return value


def answer(sample,preparation,model,cfg,section_title):
    clean=clean_source(sample,section_title)
    value=answer_with_section(clean,preparation,model,cfg,section_title)
    value.update(method=METHOD,method_hash=digest(identity(cfg)))
    return value

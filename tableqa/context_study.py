"""固定教师准备与QA权重，单独检验公开章节标题是否改善回答。

此模块可独立冻结到旧8a库之外；不用更新执行器、旧提示或既有训练记录，
避免把当前工作树的其他修复混入章节标题的单因素对照。
"""
import json
from .accuracy import repair_feedback
from .accuracy_repair import qa_messages, spec
from .data import digest
from .representation import answer_arm
from .row_abstracts import CallLedger


def messages(sample, rows, arm, section_title):
    """先重建旧R2提示，只新增一个公开上下文字段，绝不传参考或标注。"""
    if section_title is not None and not isinstance(section_title,str):
        raise ValueError('Public section title must be a string or null')
    original = dict(sample)
    original.pop('section_title',None)
    result = qa_messages(original,rows,arm)
    if section_title:
        payload = json.loads(result[1]['content'])
        payload['section_title'] = section_title
        result[1]['content'] = json.dumps(payload,ensure_ascii=False,allow_nan=False)
    return result


def answer_with_section(sample, preparation, model, cfg, section_title):
    """只回答FeTaQA，保留既有准备失败与整题一次修复预算。"""
    if sample['dataset'] != 'fetaqa':
        raise ValueError('Section-context diagnostic is FeTaQA-only')
    empty = CallLedger(None).metrics; empty['total_seconds'] = 0.
    value = answer_arm(sample,preparation,{'status':'disabled','descriptions':[],'metrics':empty},
        'table',model,cfg,message_builder=lambda s,rows,arm:messages(s,rows,arm,section_title),
        feedback_builder=repair_feedback)
    value.update(method='fetaqa-section-readout-v1',teacher_variant='R2',qa_preset='R2',
        public_context_protocol='fetaqa-page-section-v1',method_hash=digest({
            'qa_spec':spec('R2',cfg),'public_context_protocol':'fetaqa-page-section-v1',
            'intervention':'QA-visible section_title only; fixed teacher preparation'}))
    return value

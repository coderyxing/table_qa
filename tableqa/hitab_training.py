"""HiTab 官方训练答案监督，独立于尚未审核的教师操作链。

完整原表→答案的 S0 记录只读取 train；与推理共用 QA 提示函数。
参考答案仅写 target，不按答案删行或补充模型输入，不生成模型摘要。
"""
import json

from .core import TableState
from .data import digest
from .hitab_pipeline import identity, qa_messages
from .inference import public
from .operation_language import FOUR_TYPES
from .row_abstracts import source_rows, validate_answer


def official_qa_record(sample, cfg):
    """拒绝开发／确认来源；绑定规范样本与提示协议，不给予链监督批准。"""
    if sample.get('dataset') != 'hitab' or sample.get('split') != 'train':
        raise ValueError('HiTab official QA supervision requires train sources only')
    validate_answer({'answer': sample['reference']}, 'short')
    rows = source_rows(public(sample), TableState.from_table(sample['table']), [])
    method = {'pipeline': identity(cfg), 'supervision': 'S0-official-full-table-answer'}
    return {'dataset':'hitab', 'id':sample['id'], 'split':'train', 'kind':'answer',
        'stage':'qa', 'group':'S0', 'messages':qa_messages(sample, rows),
        'target':json.dumps({'answer':sample['reference']}, ensure_ascii=False, allow_nan=False),
        'operation_protocol':FOUR_TYPES, 'research_method':'hitab-official-qa-only-v1',
        'training_method_hash':digest(method), 'source_sample_hash':digest(sample),
        'supervision_source':'official_train_answer', 'teacher_chain_supervision':False,
        'model_summaries':False}

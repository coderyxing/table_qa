"""仅供官方 FeTaQA 训练题的双视图 QA 监督，不构造操作链标签。

原表和标注行使用同一问题、官方答案与提示。标注只决定训练输入，
评测依旧使用模型选出的关键行；此模块禁止接收开发或测试划分。
"""
from copy import deepcopy
from .accuracy_repair import official_qa_record, qa_messages
from .core import TableState
from .data import digest
from .inference import public
from .row_abstracts import source_rows


def paired_qa_records(sample, cfg, anchor, header_only_policy='error'):
    """每道来源题严格产生两个答案记录，保留相同 id 以正确统计曝光。"""
    if sample['dataset'] != 'fetaqa' or sample['split'] != 'train':
        raise ValueError('Paired QA views require official FeTaQA train sources')
    original = official_qa_record(sample, cfg)
    if header_only_policy not in {'error', 'full'}:
        raise ValueError('Unknown header-only annotation policy')
    if original != anchor:
        raise ValueError('Anchor record does not match original official QA source')
    selected = set()
    for row, column in sample.get('highlighted_cells', []):
        if not (0 <= row <= len(sample['table']['rows']) and
                0 <= column < len(sample['table']['headers'])):
            raise ValueError('Annotation outside original table_array')
        if row > 0:
            selected.add(f'r{row-1}')
    header_only = not selected and bool(sample.get('highlighted_cells'))
    if not selected and not (header_only and header_only_policy == 'full'):
        raise ValueError('No annotated data rows; do not silently replace the view')
    rows = source_rows(public(sample), TableState.from_table(sample['table']), [])
    # 只有调用方显式冻结 full 策略时，表头单独标注的训练题才重复原表。
    # 这不是推理回退，也不把它记作成功定位了标注关键行。
    selected_rows = rows if header_only else [row for row in rows if row['row_id'] in selected]
    identity = digest({'variant': 'official-fetaqa-paired-qa-v1',
                       'base_method': original['training_method_hash'],
                       'views': ['full', 'annotated_rows_all_columns'],
                       'header_only_policy': header_only_policy,
                       'supervision': 'official_train_answer_only'})
    output = []
    second_view = 'header_only_full_table' if header_only else 'annotated_rows_all_columns'
    for view, visible in [('full', rows), (second_view, selected_rows)]:
        record = deepcopy(original)
        record.update(messages=qa_messages(sample, visible, 'table'),
                      training_method_hash=identity,
                      training_variant='official-fetaqa-paired-qa-v1', training_view=view,
                      header_only_policy=header_only_policy,
                      teacher_chain_supervision=False)
        output.append(record)
    return output

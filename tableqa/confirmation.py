"""按题冻结未见表上的确认题；题数与独立表数明确分开。

旧 select_confirmation 保留其每表一题语义供历史复现。此策略只按
公开身份哈希取题，不读取参考答案或按输入长度筛题；评测须按表重采样。
"""
import re
from .data import digest, table_fingerprint


def select_questions(candidates, prior, train_index, n=100, seed=2078):
    """允许同一未见表的不同问题，但排除训练／历史评测表及重复题。"""
    if type(n) is not int or n < 1:
        raise ValueError('Positive question count required')
    excluded_ids = {s['table_id'] for s in prior} | set(train_index['table_ids'])
    excluded_fp = {table_fingerprint(s['table']) for s in prior} | set(train_index['fingerprints'])
    old_questions = {(s['dataset'], str(s['id'])) for s in prior}
    identities = set(); eligible = []
    for sample in candidates:
        if sample['split'] != 'validation':
            raise ValueError('Confirmation requires validation, never train or test')
        key = (sample['dataset'], str(sample['id']))
        if key in identities:
            raise ValueError('Duplicate candidate question ID')
        identities.add(key)
        fp = table_fingerprint(sample['table'])
        if (key in old_questions or sample['table_id'] in excluded_ids or fp in excluded_fp):
            continue
        # 正文仅用于去重，同一表中仅标点／空白不同的题不能重复充数。
        question = re.sub(r'\W+', '', sample['question'].casefold())
        eligible.append((digest([seed,'question',*key]), sample, fp, question))
    selected = []; seen = set()
    for _, sample, fp, question in sorted(eligible, key=lambda row: row[0]):
        identity = (sample['dataset'], fp, question)
        if identity in seen:
            continue
        seen.add(identity); selected.append(sample)
    available = len(selected)
    if available < n:
        raise ValueError(f'Only {available} unseen-table questions, need {n}')
    selected = selected[:n]
    audit = {'questions': n, 'available_questions': available,
             'available_table_fingerprints': len({row[2] for row in eligible}),
             'selected_table_ids': len({s['table_id'] for s in selected}),
             'selected_table_fingerprints': len({table_fingerprint(s['table']) for s in selected}),
             'seed': seed, 'sampling_unit': 'question', 'bootstrap_unit': 'table',
             'answer_or_length_filtering': False,
             'method': 'unseen-table-question-hash-v1', 'samples_hash': digest(selected)}
    return selected, audit

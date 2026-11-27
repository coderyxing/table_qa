"""从已验收的官方训练池固定新来源，不按题型、答案或预算挑题。

题目与整表隔离分开检查。内容指纹额外忽略表头与单元格排列，
以保守排除改名/重排的同内容表；这不是语义相似性或官方来源证明。
"""
import json

from .data import digest, table_fingerprint


def table_identity(sample):
    """只读取公开表格，保留值类型和重复次数，忽略表头形成第二道查重。"""
    table = sample['table']
    cells = sorted(json.dumps(v, ensure_ascii=False, sort_keys=True)
                   for row in table['rows'] for v in row)
    return {'table_id': sample['table_id'], 'structure': table_fingerprint(table),
            'cell_bag': digest(cells)}


def select_sources(pool, blocked, *, count, seed, dataset='wikitq'):
    """先隔离整个来源表，再按预定身份哈希取题；不重选超限或失败题。

    pool 的官方来源须由调用方独立验证。本函数不把 split=train 当成
    官方真实性证明；同题重复或非训练来源直接拒绝，避免分母充数。
    """
    if type(count) is not int or count <= 0 or not isinstance(seed, str) or not seed:
        raise ValueError('Positive source count and explicit nonempty seed required')
    if any(s.get('dataset') != dataset or s.get('split') != 'train' for s in pool):
        raise ValueError('Pool must contain only the requested train dataset')
    if len({s['id'] for s in pool}) != len(pool):
        raise ValueError('Duplicate source IDs in training pool')
    blocked = [s for s in blocked if s['dataset'] == dataset]
    banned_ids = {s['id'] for s in blocked}
    identities = [table_identity(s) for s in blocked]
    banned = {k: {x[k] for x in identities} for k in ('table_id', 'structure', 'cell_bag')}
    eligible = []
    for sample in pool:
        ident = table_identity(sample)
        if sample['id'] not in banned_ids and all(ident[k] not in banned[k] for k in banned):
            eligible.append(sample)
    eligible.sort(key=lambda s: (digest([seed, dataset, s['id']]), s['id']))
    if len(eligible) < count:
        raise ValueError('Insufficient isolated sources; never relax isolation silently')
    selected = eligible[:count]
    return selected, {'dataset': dataset, 'seed': seed, 'pool_count': len(pool),
        'blocked_source_count': len(blocked), 'eligible_count': len(eligible),
        'selected_count': len(selected), 'selected_tables': len({s['table_id'] for s in selected}),
        'selection_key': 'sha256 JSON [seed,dataset,id], id tie breaker',
        'selection_uses_reference_or_question_or_token_budget': False,
        'overlap_source_id': 0, 'overlap_table_id': 0, 'overlap_structure': 0,
        'overlap_cell_bag': 0, 'official_source_authenticity_verified_here': False}

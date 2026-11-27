"""训练结构分析提出的保守表头候选规则，尚未接入默认推理。

只检查公开矩阵。数字、占位符或普通实体首行不会仅因位于r0就被认作
表头。候选要求重复父表头被不同短文本细化，并有镜像锚点或跨父组重复
子标签模式，以及后续数值单元格对比。结构证据不能证明全部语义角色；
返回的是候选，不是人工批准，更不能声称发现即正确。
"""
from collections import defaultdict
from copy import deepcopy
import re

from .column_context import _table, declaration, attach_to_qa
from .data import digest


VERSION = 'header-structure-candidate-v1'
DEFAULT_CONFIG = {'version': VERSION, 'max_label_chars': 64, 'lookahead_rows': 3,
                  'minimum_numeric_cells': 2}


def normalized(value):
    """归一化仅用于模式比较；不会替换输出中的原单元格文本。"""
    return re.sub(r'\s+', ' ', value.strip()).casefold()


def validate_config(config):
    if (not isinstance(config, dict) or set(config) != set(DEFAULT_CONFIG) or
            config['version'] != VERSION or
            any(type(config[k]) is not int or config[k] <= 0 for k in
                ['max_label_chars', 'lookahead_rows', 'minimum_numeric_cells'])):
        raise ValueError('Invalid explicit header-structure configuration')


def infer_structure(sample, config=None):
    """无题目、答案、ID或标注输入的确定性候选检测；不支持时明确弃权。"""
    config = DEFAULT_CONFIG if config is None else config
    validate_config(config)
    table = _table(sample)
    parent = [normalized(h) for h in table['headers']]
    result = {'version': VERSION, 'config_hash': digest(config),
              'ordered_table_hash': digest(table), 'status': 'abstain',
              'reason': None, 'context_rows': [], 'evidence': {},
              'semantic_role_proven': False, 'human_reviewed': False}
    def abstain(reason):
        result['reason'] = reason
        return result
    if not table['rows']:
        return abstain('no_original_rows')
    if len(set(parent)) == len(parent):
        return abstain('no_repeated_parent_header')
    first = table['rows'][0]
    for value in first:
        if (not isinstance(value, str) or not value.strip() or len(value.strip()) > config['max_label_chars'] or
                any(c.isdigit() for c in value) or normalized(value) in {'-', '--', '—', '–', 'n/a', 'na', 'null'} or
                not (any(c.isalpha() for c in value) or value.strip() in {'%', '±'})):
            return abstain('first_row_not_all_short_non_numeric_labels')
    child = [normalized(v) for v in first]
    # 只考虑连续父组；不把远处恰好同名的两列猜成一个合并表头。
    groups = []
    for i, value in enumerate(parent):
        if groups and groups[-1]['parent'] == value:
            groups[-1]['columns'].append(i)
        else:
            groups.append({'parent': value, 'columns': [i]})
    refined = [g for g in groups if len(g['columns']) > 1 and
               len({child[i] for i in g['columns']}) > 1]
    if not refined:
        return abstain('no_distinct_children_in_contiguous_parent_group')
    singletons = [g['columns'][0] for g in groups if len(g['columns']) == 1]
    anchors = [i for i in singletons if child[i] == parent[i]]
    patterns = defaultdict(set)
    for group in refined:
        patterns[tuple(child[i] for i in group['columns'])].add(group['parent'])
    repeated_patterns = [list(pattern) for pattern, parents in patterns.items() if len(parents) >= 2]
    if singletons:
        if len(anchors) != len(singletons):
            return abstain('unmirrored_singleton_looks_like_ordinary_data')
        rule = 'mirrored_singletons_and_refined_parent'
    elif repeated_patterns:
        rule = 'same_child_pattern_under_distinct_parents'
    else:
        return abstain('no_singleton_anchor_or_cross_parent_child_pattern')
    refined_columns = sorted({i for g in refined for i in g['columns']})
    numeric_cells = []
    for rid, row in enumerate(table['rows'][1:1 + config['lookahead_rows']], start=1):
        for column in refined_columns:
            value = row[column]
            if type(value) in {int, float} or (isinstance(value, str) and any(c.isdigit() for c in value)):
                numeric_cells.append(f'r{rid}:c{column}')
    if len(numeric_cells) < config['minimum_numeric_cells']:
        return abstain('insufficient_numeric_body_contrast')
    result.update(status='candidate', reason=rule, context_rows=[0],
                  evidence={'mirrored_columns': [f'c{i}' for i in anchors],
                            'refined_parent_groups': [{'parent': g['parent'], 'columns': [f'c{i}' for i in g['columns']]}
                                                      for g in refined],
                            'repeated_child_patterns': repeated_patterns,
                            'numeric_body_cells': numeric_cells})
    return result


def candidate_messages(messages, sample, config=None):
    """显式CPU候选入口：弃权时原提示不变；候选不转为训练批准。

    检测通过后仍沿用列上下文模块的原行列/原值检查。聚合或文本证据不在
    当前候选能力范围内，直接报错，不能将它们的失败静默算成规则弃权。
    """
    result = infer_structure(sample, config)
    if result['status'] == 'abstain':
        return deepcopy(messages), result
    declared = declaration(sample, result['context_rows'])
    return attach_to_qa(messages, sample, declared), result

"""只读训练池格式覆盖审计：不读题意作路由、不调用模型或批准链。"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from tableqa.core import ExecutionError
from tableqa.data import digest, read_jsonl, table_fingerprint, write_jsonl
from tableqa.numeric_views import UNITS, parse_numeric_view


def table_profiles(table):
    """只接收表，报告可完整解析的单元格/列；不接收参考、题目或预测。"""
    unit_pattern = re.compile(r'\s('+'|'.join(re.escape(u) for u in sorted(UNITS, key=len, reverse=True))+r')\s*$')
    results = []
    for i, header in enumerate(table['headers']):
        formats = Counter(); rejected = 0
        for row in table['rows']:
            value = row[i]
            match = unit_pattern.search(value) if isinstance(value,str) else None
            spec = ({'kind':'hash_rank'} if isinstance(value,str) and value.lstrip().startswith('#') else
                    {'kind':'unit_suffix','unit':match[1]} if match else None)
            if spec is None:
                rejected += 1
                continue
            try:
                parse_numeric_view(value, spec)
            except ExecutionError:
                rejected += 1
                continue
            formats[json.dumps(spec, sort_keys=True)] += 1
        if formats:
            results.append({'column_id':f'c{i}', 'header':header, 'rows':len(table['rows']),
                            'matched_formats':dict(formats), 'unmatched_cells':rejected,
                            'one_format_covers_all_rows':len(formats)==1 and rejected==0})
    return results


def audit(pool_path, protocol_path, output):
    """先认证既有官方训练池，再仅按表内容去重；完整保留不支持的表。"""
    if output.exists():
        raise ValueError('Preserve prior numeric-view audit')
    samples = read_jsonl(pool_path)
    protocol = json.loads(protocol_path.read_text(encoding='utf-8'))
    if len(samples)!=4096 or digest(samples)!=protocol['sources_hash'] or any(
            s['dataset']!='wikitq' or s['split']!='train' for s in samples):
        raise ValueError('Verified WikiTQ train pool required')
    tables = {}
    identities = {}
    for sample in samples:
        fingerprint = table_fingerprint(sample['table'])
        if sample['table_id'] in identities and identities[sample['table_id']] != fingerprint:
            raise ValueError('One table ID has inconsistent contents')
        identities[sample['table_id']] = fingerprint
        tables.setdefault(fingerprint, {'table_id':sample['table_id'], 'table':sample['table']})
    cases = []
    for fingerprint, item in sorted(tables.items()):
        cases.append({'table_id':item['table_id'], 'table_fingerprint':fingerprint,
                      'columns':table_profiles(item['table'])})
    result = {'source_samples':len(samples), 'source_pool_hash':digest(samples),
              'distinct_content_tables':len(cases),
              'tables_with_any_matching_cell':sum(bool(c['columns']) for c in cases),
              'columns_with_any_matching_cell':sum(len(c['columns']) for c in cases),
              'uniform_complete_columns':sum(x['one_format_covers_all_rows'] for c in cases for x in c['columns']),
              'matched_cells':sum(sum(x['matched_formats'].values()) for c in cases for x in c['columns']),
              'new_model_calls':0, 'default_changed':False, 'training_approved':False,
              'semantic_correctness_verified':False, 'accuracy_gain_measured':False,
              'scope':'Training-table format coverage only; no question eligibility or correctability claim'}
    output.mkdir(parents=True)
    write_jsonl(output/'cases.jsonl', cases)
    (output/'verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n',encoding='utf-8')
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pool',type=Path,required=True)
    p.add_argument('--protocol',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a = p.parse_args()
    print(json.dumps(audit(a.pool,a.protocol,a.output),ensure_ascii=False))

"""完成本轮GPU生成后制作事实盲审清单，不改变预测或自动填写人工结论。

公开包只含公开题表、随机A/B答案和空白表；方法、原ID、参考、分数与
预测摘要放在包外私有映射。失败题仍留在100题清单，答案以null呈现。
"""
from copy import deepcopy
import argparse
import hashlib
import json
from pathlib import Path
import random
import zipfile

from tableqa.data import digest


def build(samples, baseline, candidate, seed=2087):
    expected = [s['id'] for s in samples]
    if (len(set(expected)) != len(expected) or expected != [p['id'] for p in baseline] or
            expected != [p['id'] for p in candidate]):
        raise ValueError('Blind review requires exact paired coverage; no failures may be dropped')
    cases, labels, private = [], [], []
    order = list(range(len(samples))); rng = random.Random(seed); rng.shuffle(order)
    for n, i in enumerate(order):
        s, a, b = samples[i], baseline[i], candidate[i]
        if s['dataset'] != 'fetaqa' or s['split'] != 'validation':
            raise ValueError('Only original FeTaQA development review is authorized')
        arms = [('baseline', a), ('candidate', b)]
        if rng.getrandbits(1):
            arms.reverse()
        case_id = f'FHC-{n+1:03d}'
        case = {'case_id': case_id, 'question': s['question'], 'table_title': s.get('title', ''),
                'table': deepcopy(s['table'])}
        mapping = {'case_id': case_id, 'source_id': s['id'], 'reference_private': s['reference'],
                   'sample_hash': digest(s)}
        label = {'case_id': case_id, 'review_complete': False, 'human_reviewer': None, 'signed_at': None}
        for name, (method, pred) in zip(['A', 'B'], arms):
            if pred['status'] == 'ok' and (not isinstance(pred['answer'], str) or not pred['answer'].strip()):
                raise ValueError('Successful freeform answer must be a nonempty string')
            case['answer_' + name] = pred['answer'] if pred['status'] == 'ok' else None
            mapping[name] = {'method': method, 'prediction_hash': digest(pred), 'status': pred['status']}
            label[name] = {'supported': None, 'added_facts': [], 'omitted_facts': [], 'numeric_entity_issues': []}
        mapping['public_case_hash'] = digest(case)
        cases.append(case); labels.append(label); private.append(mapping)
    return cases, labels, private


def main(args):
    root = args.root.resolve()
    def read(name):
        return [json.loads(x) for x in (root / name).read_text(encoding='utf-8').splitlines() if x.strip()]
    samples = read('freeze-evidence/samples.jsonl')
    baseline, candidate = read('baseline-predictions.jsonl'), read('candidate-predictions.jsonl')
    if len(samples) != 100:
        raise ValueError('Original 100-question package required')
    cases, labels, private = build(samples, baseline, candidate)
    output = root / 'factual-review'; output.mkdir(exist_ok=True)
    def text_rows(name, values):
        (output / name).write_text(''.join(json.dumps(x, ensure_ascii=False) + '\n' for x in values), encoding='utf-8')
    text_rows('cases.jsonl', cases); text_rows('human-labels.jsonl', labels)
    text_rows('private-mapping.jsonl', private)
    (output / 'README.md').write_text('''# 事实盲审清单

请逐题仅据问题和公开表格检查A/B答案：新增无依据事实、必要事实遗漏、数值和实体关系错误。不要把表述不同本身当事实错误。null表示本题未产生合法答案，仍保留在清单中。

human-labels.jsonl为空白模板。完成相应审核后填写supported及问题列表，写明真人审核者与时间，再将review_complete设为true。空问题列表不表示已通过审核；未签认记录不得当人工结论。材料不包含参考答案、方法、规模或成绩。
''', encoding='utf-8')
    archive = output / 'reviewer-package.zip'
    names = ['cases.jsonl', 'human-labels.jsonl', 'README.md']
    manifest = {n: hashlib.sha256((output / n).read_bytes()).hexdigest() for n in names}
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as z:
        for n in names:
            z.write(output / n, n)
        z.writestr('manifest.json', json.dumps(manifest, indent=2))
    with zipfile.ZipFile(archive) as z:
        if set(z.namelist()) != set(names) | {'manifest.json'}:
            raise ValueError('Private material entered reviewer package')
        for n, sha in manifest.items():
            if hashlib.sha256(z.read(n)).hexdigest() != sha:
                raise ValueError('Review package readback mismatch')
    metadata = {'n': 100, 'reviewer_package_sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
                'private_mapping_sha256': hashlib.sha256((output / 'private-mapping.jsonl').read_bytes()).hexdigest(),
                'baseline_predictions_hash': digest(baseline), 'candidate_predictions_hash': digest(candidate),
                'human_reviewed': 0, 'fact_consistency_verified': False}
    (output / 'package-verification.json').write_text(json.dumps(metadata, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(metadata))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=Path('runs/header-qa-development-execution-20261119'))
    main(p.parse_args())

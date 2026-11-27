"""R2混合分量试跑的离线验收；完成、计算和文字变化均不当正确率。"""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import zipfile

from tableqa.data import digest
from scripts.analyze_row_structure_pair import summarize, blind_cases, require


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def frozen_inputs(root, require_authorization=False):
    """分析前再次核验冻结输入，不只相信可重新计算的proposal哈希。"""
    root = root.resolve()
    manifest = load(root/'input-manifest.json')
    identity = digest(manifest)
    require(identity == load(root/'freeze.json')['input_manifest_hash'], 'Frozen manifest differs')
    for name, expected in manifest.items():
        path = (root/name).resolve()
        require(path.is_relative_to(root) and hashlib.sha256(path.read_bytes()).hexdigest() == expected,
                'Frozen input changed: '+name)
    if require_authorization:
        approval = load(root/'authorization.json')
        require(approval.get('approved') is True and approval.get('input_manifest_hash') == identity
                and approval.get('proposal_hash') == load(root/'proposal.json')['proposal_hash'],
                'Real result lacks bound scope authorization')


def validated_rows(sources, rows, proposal, replay, synthetic=False):
    """实际记录必须与独立重放绑定；失败不能删除，未审阅不能批准训练。"""
    unsigned = dict(proposal)
    expected = unsigned.pop('proposal_hash')
    require(digest(unsigned) == expected, 'Proposal changed')
    require(len(sources) == len(rows) == 20 and len({s['public_sample']['id'] for s in sources}) == 20,
            'All20questions including failures are required')
    require(replay['complete_replay'] and replay['questions'] == 20 and replay['proposal_hash'] == expected,
            'Complete bound replay required')
    require(replay['record_hashes'] == [digest(r) for r in rows], 'Records changed after replay')
    require(proposal['samples_hash'] == digest(sources), 'Frozen sources differ')
    for source, row in zip(sources, rows):
        require(row['id'] == source['public_sample']['id'] and row['sample_hash'] == digest(source['public_sample'])
                and row['original_train_source_hash'] == source['source_sample_hash'], 'Source/order binding differs')
        require(row['method'] == proposal['method'] and row['plan_variant'] == proposal['plan_variant']
                and row['feedback_version'] == proposal['feedback_version'], 'Mixed method records')
        require(row['status'] in ('ok', 'failed') and not row['training_approved'], 'Unreviewed record approved or invalid status')
        require((row['status'] == 'ok' and isinstance(row['answer'], str) and row['answer'].strip())
                or (row['status'] == 'failed' and row['answer'] is None), 'Invalid answer/status pair')
        require(row['metrics']['model_calls'] == len(row['generation_trace']) <= 3
                and 0 <= row['metrics']['repairs'] <= 1, 'Shared call budget differs')
        if not synthetic:
            require(all(not str((e.get('response') or {}).get('backend', '')).startswith('CPU-')
                        for e in row['generation_trace']), 'Synthetic answers cannot become human review cases')
    require(sum(r['metrics']['model_calls'] for r in rows) <= 60, 'Batch call budget exceeded')


def build(sources, baseline, candidate, base_proposal, proposal, base_replay, replay, synthetic=False):
    validated_rows(sources, baseline, base_proposal, base_replay)
    validated_rows(sources, candidate, proposal, replay, synthetic)
    require(base_proposal['plan_variant'] == 'r2_compatible' and proposal['plan_variant'] == 'r2_mixed',
            'Wrong comparison variants')
    binding = proposal['comparison_baseline']
    require(binding['proposal_hash'] == base_proposal['proposal_hash']
            and binding['record_hashes'] == [digest(r) for r in baseline], 'Wrong bound baseline')
    # 旧诊断工具的内部arm名仅作适配，输出与私有映射全部恢复真实方法和记录hash。
    aliases = {'component': baseline, 'row_structure': candidate}
    adapted = {}
    for arm, rows in aliases.items():
        adapted[arm] = [{**deepcopy(r), 'arm': arm, 'plan_variant': arm} for r in rows]
    pair = {'arm_methods': {arm: rows[0]['method'] for arm, rows in aliases.items()},
            'feedback_version': proposal['feedback_version']}
    require(base_proposal['feedback_version'] == proposal['feedback_version'], 'Feedback differs')
    report = summarize(sources, adapted, pair)
    report['arms'] = {rows[0]['plan_variant']: report['arms'][arm] for arm, rows in aliases.items()}
    for case, a, b in zip(report['cases'], baseline, candidate):
        case['record_hashes'] = {'r2_compatible': digest(a), 'r2_mixed': digest(b)}
    for rows in [baseline, candidate]:
        stats = report['arms'][rows[0]['plan_variant']]
        stats['executed_component_plans'] = sum(any('component_audit' in step for step in r['execution_trace']) for r in rows)
        stats['declared_zero_events'] = sum(
            e.get('value_origin') == 'declared_missing_component'
            for r in rows for step in r['execution_trace']
            for e in step.get('component_audit', {}).get('extractions', []))
    report.update(scope='CPU synthetic preview only' if synthetic else 'same20train; descriptive diagnostic only',
                  baseline_cost_reused=True, new_model_calls=0, human_review_complete=0, training_approved=0)
    if synthetic:
        return report, None, None, None
    cases, labels, private = blind_cases(sources, adapted, pair, seed=2093)
    by_id = {r['id']: i for i, r in enumerate(baseline)}
    for label, mapping in zip(labels, private):
        i = by_id[mapping['source_id']]
        for name in ('A', 'B'):
            original = aliases[mapping[name]['arm']][i]
            mapping[name]['arm'] = original['plan_variant']
            mapping[name]['record_hash'] = digest(original)
            label[name].update(computation_used_correctly=None, missing_zero_semantics_supported=None)
    return report, cases, labels, private


def main(args):
    root, base, output = args.root.resolve(), args.baseline.resolve(), args.output.resolve()
    frozen_inputs(root, require_authorization=not args.synthetic)
    frozen_inputs(base, require_authorization=True)
    proposal, base_proposal = load(root/'proposal.json'), load(base/'proposal.json')
    base_report = base/'independent-replay.json'
    require(hashlib.sha256(base_report.read_bytes()).hexdigest() == proposal['comparison_baseline']['replay_sha256'],
            'Bound baseline replay bytes changed')
    sources = load(root/'public-samples.json')
    require(sources == load(base/'public-samples.json'), 'Comparison question sets differ')
    directory = root/('cpu-smoke' if args.synthetic else 'results')
    replay_path = root/('cpu-smoke/verification.json' if args.synthetic else 'independent-replay.json')
    baseline = [load(base/'results'/f'{i:02d}.json') for i in range(20)]
    candidate = [load(directory/f'{i:02d}.json') for i in range(20)]
    report, cases, labels, private = build(sources, baseline, candidate, base_proposal, proposal,
                                          load(base_report), load(replay_path), args.synthetic)
    require(not output.exists(), 'Preserve previous diagnostic output')
    output.mkdir(parents=True)
    write = lambda name, value: (output/name).write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    write('summary.json', report)
    if cases is not None:
        for name, value in [('cases.json', cases), ('human-labels.json', labels), ('private-mapping.json', private)]:
            write(name, value)
        (output/'review-instructions.md').write_text(
            '仅据公开原表、问题和实际证据审核。方法A/B随机隐藏，null失败保留。核对行域、各问题部分、计算结果引用、额外事实、漏答及缺失补零是否合理。'
            '所有人审字段待填，空问题列表不代表通过；未真人签认不得报告人工事实一致性。不要将私有映射发给盲审者。\n', encoding='utf-8')
        names = ['cases.json', 'human-labels.json', 'review-instructions.md']
        manifest = {n: hashlib.sha256((output/n).read_bytes()).hexdigest() for n in names}
        with zipfile.ZipFile(output/'reviewer-package.zip', 'w', zipfile.ZIP_DEFLATED) as z:
            for n in names:
                z.write(output/n, n)
            z.writestr('manifest.json', json.dumps(manifest, indent=2))
        with zipfile.ZipFile(output/'reviewer-package.zip') as z:
            require(set(z.namelist()) == set(names) | {'manifest.json'}, 'Private data in review package')
            for n, h in manifest.items():
                require(hashlib.sha256(z.read(n)).hexdigest() == h, 'Review archive changed')
    print(json.dumps({k: report[k] for k in ('n', 'scope', 'qa_completion_transitions', 'accuracy_improvement_proven')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--synthetic', action='store_true')
    main(parser.parse_args())

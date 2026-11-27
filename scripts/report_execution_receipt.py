"""独立统计固定计划QA对照；官方判分与按表bootstrap，无模型生成。

--baseline-self-check仅将旧基线与自身比较，验证统计链路，不能称候选有效。
真实统计前重新验收全部真实token/消息/执行结果，不信任旧通过标志。
"""
import argparse
from collections import Counter
from pathlib import Path
import subprocess
import sys

from tableqa.clustered import paired_accuracy
from tableqa.data import digest, write_jsonl
from tableqa.evaluation import diagnostic_score
from scripts.run_execution_receipt import DATASETS, inputs, verify
from scripts.run_fixed_context_qa import load, save, sha, require


def aggregate_qa(rows):
    """只合计QA阶段；旧教师成本复用，不能把它加入新端到端耗时。"""
    fields = ('model_calls', 'repairs', 'input_tokens', 'output_tokens', 'model_seconds',
              'total_seconds', 'input_context_overflow', 'output_limit_hits')
    result = {}
    for key in fields:
        values = [r['metrics']['qa'][key] for r in rows]
        result[key] = None if any(v is None for v in values) else sum(values)
    return result


def replay_preserving_archive(root, cache):
    """旧验收器会写报告；保留下载原字节，本机报告单独返回归档。

    Windows写入换行与Linux不同，不能把语义相同误当作字节相同。
    失败时同样恢复原报告，避免破坏服务器下载清单的SHA绑定。
    """
    path = root/'independent-replay.json'
    original = path.read_bytes()
    try:
        verify(root, cache)
        return load(path)
    finally:
        path.write_bytes(original)


def compare(samples, baseline, candidate, a, b):
    """身份与分数严格逐题对齐，失败不删题，改对/改错与文字变化分开。"""
    require(len(samples) == len(baseline) == len(candidate) == len(a) == len(b), 'Exact paired coverage required')
    require(len({(s['dataset'], s['id']) for s in samples}) == len(samples), 'Duplicate questions')
    for s, old, new, av, bv in zip(samples, baseline, candidate, a, b):
        require((old['dataset'], old['id']) == (new['dataset'], new['id']) == (s['dataset'], s['id']),
                'Prediction order/identity differs')
        require(old['status'] == 'ok' or av == 0, 'Failed baseline received credit')
        require(new['status'] == 'ok' or bv == 0, 'Failed candidate received credit')
    paired = paired_accuracy(samples, a, b, repeats=10000, seed=2078)
    counts = Counter()
    for old, new, av, bv in zip(baseline, candidate, a, b):
        counts['corrected'] += av == 0 and bv == 1
        counts['regressed'] += av == 1 and bv == 0
        counts['answer_changed'] += old['answer'] != new['answer']
        counts['baseline_failed'] += old['status'] != 'ok'
        counts['candidate_failed'] += new['status'] != 'ok'
        counts['new_failures'] += old['status'] == 'ok' and new['status'] != 'ok'
    return {'paired': paired, 'counts': dict(counts),
            'baseline_qa_cost': aggregate_qa(baseline), 'candidate_qa_cost': aggregate_qa(candidate),
            'cost_scope': 'QA only; baseline is historical; teacher reused; not a measured new end-to-end latency',
            'primary_point_estimate_improved': paired['difference_b_minus_a'] > 0,
            'reliable_positive_difference_in_this_comparison': paired['ci95'][0] > 0,
            'independent_confirmation': False, 'automatic_adoption': False}


def main(workspace, root, output, cache, baseline_self_check=False):
    require(not output.exists(), 'Preserve previous statistics')
    proposal, cases = inputs(root)
    local_replay = None
    if not baseline_self_check:
        require(cache is not None, 'Real statistics require tokenizer for independent replay')
        local_replay = replay_preserving_archive(root, cache)
    official = workspace/'runs/chapter3-representation-dev-20261112/raw'
    old_scores = load(workspace/'runs/teacher-contract-v3b-20261116/final-verified/wikitq/baseline/official/scores.json')
    require(sha(official/'evaluator.py') == old_scores['source_sha256'], 'Official evaluator differs')
    require({p.name: sha(p) for p in (official/'tagged/data').glob('*.tagged')}
            == old_scores['tagged_files_sha256'], 'Official canonical targets differ')
    output.mkdir(parents=True)
    if local_replay is not None:
        save(output/'independent-replay-local.json', local_replay)
    groups, bindings = {}, {}
    for ds in DATASETS:
        selected = [c for c in cases if c['dataset'] == ds]
        samples = [c['sample'] for c in selected]
        baseline = [c['baseline'] for c in selected]
        candidate = (baseline if baseline_self_check else
                     [load(root/'results'/f"{ds}-{c['index']:03d}.json") for c in selected])
        work = output/ds;work.mkdir()
        write_jsonl(work/'samples.jsonl', samples)
        values = []
        for name, rows in [('baseline', baseline), ('candidate', candidate)]:
            path = work/(name+'.jsonl');write_jsonl(path, rows)
            if ds == 'wikitq':
                destination = work/(name+'-official')
                # 从冻结源码目录以模块启动，保证tableqa可导入；显式UTF-8避免
                # Windows子进程默认代码页损坏中文路径或错误日志。
                command = [sys.executable, '-X', 'utf8', '-B', '-m', 'scripts.evaluate_wtq_official',
                           str(work/'samples.jsonl'), str(path), str(destination),
                           '--evaluator', str(official/'evaluator.py'), '--tagged', str(official/'tagged/data')]
                completed = subprocess.run(command, cwd=root/'source', text=True, encoding='utf-8', capture_output=True)
                (work/(name+'-official.log')).write_text(completed.stdout+completed.stderr, encoding='utf-8')
                require(completed.returncode == 0, 'Official scoring failed; see log')
                scored = load(destination/'scores.json')
                require([(s['dataset'], s['id']) for s in scored['scores']]
                        == [(s['dataset'], s['id']) for s in samples], 'Official score order differs')
                vector = [s['score'] for s in scored['scores']]
                if name == 'baseline':
                    require(scored == old_scores, 'Historical official baseline did not reproduce exactly')
            else:
                vector = [diagnostic_score(r, s) for r, s in zip(rows, samples)]
            values.append(vector)
        groups[ds] = compare(samples, baseline, candidate, *values)
        bindings[ds] = {'samples': digest(samples), 'baseline': digest(baseline), 'candidate': digest(candidate)}
    report = {'proposal_hash': proposal['proposal_hash'], 'groups': groups, 'bindings': bindings,
              'statistics_source_sha256': sha(Path(__file__)), 'baseline_self_check_only': baseline_self_check,
              'new_model_calls': 0, 'confirmation_read': False, 'test_read': False,
              'candidate_effect_measured': not baseline_self_check}
    save(output/'report.json', report)
    print({ds: {'a': v['paired']['a'], 'b': v['paired']['b'], 'ci95': v['paired']['ci95']}
           for ds, v in groups.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--workspace', type=Path, default=Path('.'))
    parser.add_argument('--tokenizer-cache', type=Path)
    parser.add_argument('--baseline-self-check', action='store_true')
    args = parser.parse_args()
    main(args.workspace.resolve(), args.root.resolve(), args.output.resolve(),
         args.tokenizer_cache.resolve() if args.tokenizer_cache else None, args.baseline_self_check)

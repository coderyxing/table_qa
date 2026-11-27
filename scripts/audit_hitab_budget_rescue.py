"""仅原HiTab100开发题：先按真实输入长度定路由，再重放已有真实分支。

这是缓存上的开发策略分析，非新增GPU实验；不读取确认/test，不按答案选路。
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from tableqa.budget_rescue import route, prepare, answer, identity
from tableqa.clustered import paired_accuracy
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.hitab_evaluation import OfficialHiTabScorer
from scripts.run_accuracy_study import cfg
from scripts.run_representation_study import filename
from scripts.verify_representation_study import Recorded, stable_equal, trace_equal, metric_equal


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main(workspace, output):
    from transformers import AutoTokenizer
    require(not output.exists(), 'Preserve previous policy analysis')
    root = workspace/'runs/hitab-teacher-context-v3-20261118/final-verified'
    hashes = {}

    def read(path, lines=False):
        hashes[path.relative_to(workspace).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
        return read_jsonl(path) if lines else load(path)

    protocol = read(root/'protocol.json');old_report = read(root/'report.json')
    verified = read(root/'verification.json')
    require(verified['passed'] is True and verified['report_hash'] == digest(old_report), 'Prior report not verified')
    samples = read(root/'samples.jsonl', True)
    require(len(samples) == 100 and digest(samples) == protocol['samples_hash'], 'Original development differs')
    tokenizers = {}
    for role in ('teacher', 'qa'):
        cache = workspace/'runs/hitab-extension-20261117'/(role+'-tokenizer')
        for name, entry in read(cache/'verification.json')['files'].items():
            require(hashlib.sha256((cache/name).read_bytes()).hexdigest() == entry['sha256'], 'Tokenizer differs')
        tokenizers[role] = AutoTokenizer.from_pretrained(str(cache), local_files_only=True, trust_remote_code=False)
    # 先固定100题路由，之后才打开两组答案；路由文件不含任何gold/score。
    routes = [{'id': s['id'], **route(s, cfg(), tokenizers['teacher'])} for s in samples]
    output.mkdir(parents=True);save(output/'routes-before-scoring.json', routes)
    baseline = read(root/'baseline.jsonl', True)
    base_preps = read(root/'baseline-preparations.jsonl', True)
    candidate = read(root/'predictions.jsonl', True)
    require(len(baseline) == len(base_preps) == len(candidate) == 100, 'Exact original coverage required')
    require(digest(baseline) == protocol['baseline_hash']
            and digest(candidate) == old_report['candidate_predictions_hash'], 'Prior prediction binding differs')
    chosen, records, paired = [], [], []
    for i, (sample, choice, old, base, short) in enumerate(zip(samples, routes, baseline, base_preps, candidate)):
        require(sample['split'] in ('dev', 'validation') and sample['dataset'] == 'hitab', 'Original dev only')
        require(old['common_preparation_hash'] == digest(base), 'Baseline preparation differs')
        alternative = read(root/'plan'/filename(i, sample))['value']
        require(short['common_preparation_hash'] == digest(alternative), 'Alternative preparation differs')
        # 原输入长度和首轮消息也必须对齐历史，不能把新协议当旧缓存重放。
        require(digest(base['generation_trace'][0]['messages']) == choice['original_messages_hash'],
                'Original first messages differ')
        selected_p, selected_q = (alternative, short) if choice['branch'] == 'compact' else (base, old)
        teacher = Recorded(selected_p['generation_trace'], tokenizers['teacher'])
        rebuilt = prepare(sample, teacher, cfg(), tokenizers['teacher']);teacher.finished()
        stable_equal(rebuilt, selected_p, ['status', 'operations', 'operation_chain', 'failure', 'errors', 'evidence', 'trace'])
        trace_equal(rebuilt['generation_trace'], selected_p['generation_trace']);metric_equal(rebuilt['metrics'], selected_p['metrics'])
        qa = Recorded(selected_q['generation_trace'], tokenizers['qa'])
        prediction = answer(sample, rebuilt, qa, cfg());qa.finished()
        stable_equal(prediction, selected_q, ['status', 'answer', 'failure', 'failure_stage', 'upstream_failure', 'initial_messages'])
        trace_equal(prediction['generation_trace'], selected_q['generation_trace']);metric_equal(prediction['metrics'], selected_q['metrics'])
        chosen.append(prediction)
        records.append({'id': sample['id'], 'route': choice, 'original_preparation_hash': digest(selected_p),
                        'original_prediction_hash': digest(selected_q), 'rebuilt_prediction_hash': digest(prediction)})
    scorer = OfficialHiTabScorer(workspace/'runs/hitab-extension-20261117/raw')
    a = [scorer.score(p['answer'], s['reference'], status=p['status']) for p, s in zip(baseline, samples)]
    b = [scorer.score(p['answer'], s['reference'], status=p['status']) for p, s in zip(chosen, samples)]
    require(sum(a)/100 == .47, 'Original baseline no longer reproduces')
    for sample, choice, av, bv in zip(samples, routes, a, b):
        paired.append({'id': sample['id'], 'branch': choice['branch'], 'baseline_score': av, 'policy_score': bv})
    report = {'method': identity(cfg()), 'scope': 'original development cached-policy analysis only',
              'n': 100, 'routes': dict(Counter(r['branch'] for r in routes)),
              'paired': paired_accuracy(samples, a, b, repeats=10000, seed=2078),
              'prepared': sum(p['failure_stage'] != 'preparation' for p in chosen),
              'new_model_calls': 0, 'cached_plan_and_qa_records_replayed': 100,
              'confirmation_read': False, 'test_read': False, 'answer_based_routing': False,
              'automatic_adoption': False, 'independent_confirmation': False,
              'cost_limit': 'reused historical branch costs; not newly measured online latency',
              'input_manifest_hash': digest(hashes)}
    for name, value in [('report.json', report), ('input-manifest.json', hashes),
                        ('replay-bindings.json', records), ('paired-scores.json', paired)]:
        save(output/name, value)
    write_jsonl(output/'cached-policy-predictions.jsonl', chosen)
    print(json.dumps(report, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, default=Path('.'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args();main(args.workspace.resolve(), args.output.resolve())

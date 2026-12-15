"""Paired validation diagnostics. Only regenerate answers on the chosen structural trigger."""
import argparse
import json
import os
from functools import partial
from pathlib import Path

from scripts.run_literature_development import DATASETS, FIXTURE, cfg, study_inputs, summarize
from scripts.run_selected_representation import model_config_for, verify_qa_adapter
from scripts.verify_representation_study import Recorded, metric_equal, stable_equal, trace_equal
from tableqa.data import digest, read_jsonl
from tableqa.failure_readout import recover
from tableqa.group_readout import answer_counted, counted_scope
from tableqa.models import ReplayModel, make_model


def load_cases(root, dataset):
    samples, plans, _ = study_inputs(root / 'inputs', dataset)
    wiki = dataset == 'wikitq'
    path = root / ('wiki-retry-20261211/result' if wiki else 'gpu-' + dataset)
    if wiki:
        plans = [r['baseline'] for r in read_jsonl(path / 'teacher-plans.jsonl')]
    base = [r['baseline'] for r in read_jsonl(path / 'predictions.jsonl')]
    cases = list(zip(samples, plans, base, strict=True))
    for sample, plan, pred in cases:
        if (sample['id'] != pred['id'] or plan['id'] != sample['id'] or pred['dataset'] != dataset
                or plan['dataset'] != dataset or pred['common_preparation_hash'] != digest(plan)
                or (plan['status'] == 'failed') != (pred['failure_stage'] == 'preparation')):
            raise ValueError('Parent trace mismatch')
    return cases


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    parser.add_argument('dataset', choices=DATASETS)
    parser.add_argument('output', type=Path)
    parser.add_argument('--gpu', action='store_true')
    parser.add_argument('--counted', action='store_true')
    parser.add_argument('--ordered', action='store_true')
    args = parser.parse_args()
    ds = args.dataset
    cases = load_cases(args.root, ds)
    if args.counted and ds not in ('wikitq', 'tabfact'):
        parser.error('Counted-scope pilot only supports WikiTQ and TabFact')
    predict = answer_counted if args.counted else recover
    if args.ordered:
        if ds != 'fetaqa' or args.counted:
            parser.error('Ordered recovery requires FeTaQA')
        predict = partial(recover, ordered=True)
    triggered = [(s, p) for s, p, _ in cases
                 if (counted_scope(s, p) is not None if args.counted else p['status'] == 'failed')]
    reused = {}
    if args.ordered:
        previous = read_jsonl(args.root/'fetaqa/responses.jsonl')
        changed = []
        for (s,p), item in zip(triggered,previous,strict=True):
            old = item['result']
            probe = predict(s,p,ReplayModel([{'answer':'probe'}]),cfg())
            if old['id'] != s['id'] or old['failed_plan'] != digest(p) or probe['status'] != 'ok':
                raise ValueError('Mismatched recovery source')
            if old['initial_messages'] == probe['initial_messages']:
                reused[s['id']] = old
            else:
                changed.append((s,p))
        triggered = changed
    policy = json.loads(Path('configs/retained_method_20261123.json').read_text(encoding='utf8'))
    if not args.gpu:
        for s, p in triggered:
            row = predict(s, p, ReplayModel([{'answer': FIXTURE[ds]}]), cfg())
            if row['status'] != 'ok':
                raise ValueError(row['failure'])
        print(ds, len(cases), len(triggered), digest(cases))
        return
    if not __debug__ or not os.environ.get('CUDA_VISIBLE_DEVICES','').startswith('GPU-') or ',' in os.environ['CUDA_VISIBLE_DEVICES']:
        raise RuntimeError('Require checks and one GPU UUID')
    sample = cases[0][0]
    identity = verify_qa_adapter(sample, policy)
    spec = model_config_for(sample, 'answer', policy)
    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained(spec['model'], local_files_only=True)
    args.output.mkdir(parents=True, exist_ok=True)
    path = args.output / 'responses.jsonl'
    saved = read_jsonl(path) if path.exists() else []
    if len(saved) > len(triggered):
        raise ValueError('Extra responses')
    source = 'group_readout.py' if args.counted else 'failure_readout.py'
    fingerprint = digest([cases, policy, identity, (Path('tableqa') / source).read_text(encoding='utf8')])
    if args.ordered:
        fingerprint = digest([fingerprint,Path('tableqa/ordered_evidence.py').read_text(encoding='utf8')])
    model = None
    recovered = {}
    for i, (s, p) in enumerate(triggered):
        if i >= len(saved):
            if model is None:
                model = make_model(spec)
            result = predict(s, p, model, cfg())
            with path.open('a', encoding='utf8') as out:
                print(json.dumps(dict(parent=fingerprint, result=result), ensure_ascii=False), file=out, flush=True)
                os.fsync(out.fileno())
        else:
            if saved[i]['parent'] != fingerprint:
                raise ValueError('Recovery input changed')
            result = saved[i]['result']
        replay = Recorded(result['generation_trace'], tokenizer)
        actual = predict(s, p, replay, cfg())
        replay.finished()
        stable_equal(actual, result, ('id','status','answer','failure','initial_messages','failed_plan',
                                      'counted_scope','method','common_preparation_hash'))
        trace_equal(actual['generation_trace'], result['generation_trace'])
        metric_equal(actual['metrics'], result['metrics'])
        recovered[s['id']] = result
        print(ds, i + 1, result['status'], result['failure'], flush=True)
    old_by_id = {x['result']['id']:x['result'] for x in previous} if args.ordered else {}
    pairs = [(old_by_id.get(s['id'],b), recovered.get(s['id'],reused.get(s['id'],b))) for s, _, b in cases]
    scores = summarize(pairs, [s for s, _, _ in cases], args.output, args.root / 'inputs' / ds / 'official')
    report = dict(dataset=ds, n=len(cases), cases_hash=digest(cases), adapter=identity,
                  trigger='ordered' if args.ordered else 'counted' if args.counted else 'failed',
                  attempted=len(triggered), ok=sum(r['status']=='ok' for r in recovered.values()),
                  scores=scores, qa_calls=sum(r['metrics']['qa']['model_calls'] for r in recovered.values()))
    with (args.output / 'report.json').open('x', encoding='utf8') as out:
        json.dump(report, out, indent=2)


if __name__ == '__main__':
    main()

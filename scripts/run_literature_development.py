"""Replay or evaluate paired literature candidates on a frozen development bundle."""

import argparse
from collections import Counter
import json
import os
from pathlib import Path

from scripts.run_accuracy_study import cfg, score
from scripts.run_selected_representation import answer_selected, model_config_for, prepare_selected, verify_qa_adapter
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.evaluation import diagnostic_score, paired_bootstrap
from tableqa.evidence_scope import ComparisonScope
from tableqa.hitab_evaluation import OfficialHiTabScorer
from tableqa.models import ReplayModel, make_model
from tableqa.paper_candidates import answer_candidate, column_hints, plan_wikitq
from tableqa.reporting import compare_freeform, freeform_metrics


DATASETS = ('tabfact', 'wikitq', 'fetaqa', 'hitab')
FIXTURE = {'tabfact': 0, 'fetaqa': 'Fixture.', 'hitab': [], 'wikitq': []}
PLAN_FIXTURE = {'operations': [{'op': 'Generate_key_rows_abstract'}]}


def study_inputs(root, dataset):
    manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    samples = read_jsonl(root / dataset / 'samples.jsonl')
    preparations = read_jsonl(root / dataset / 'preparations.jsonl')
    declarations = json.loads((root / dataset / 'scopes.json').read_text(encoding='utf-8'))
    if digest([samples, preparations, declarations]) != manifest[dataset]:
        raise ValueError('Frozen development bundle changed')
    ids = [row['id'] for row in samples]
    if (not ids or len(set(ids)) != len(ids) or ids != [p['id'] for p in preparations]
            or any(s['dataset'] != dataset or s['split'] != 'validation' for s in samples)
            or any(p['dataset'] != dataset for p in preparations) or declarations.keys() - set(ids)
            or (dataset != 'tabfact' and declarations)):
        raise ValueError('Invalid paired development bundle')
    return samples, preparations, declarations


def answer_pair(sample, base_prep, candidate_prep, declaration, model, policy):
    scope_args = {}
    if declaration:
        scope_args = {'scope': ComparisonScope(tuple(declaration['row_ids']), tuple(declaration['columns'])),
                      'measure': declaration['measure'], 'extreme': declaration['extreme']}
    if model is None:
        base_model = ReplayModel([{'answer': FIXTURE[sample['dataset']]}])
        candidate_model = ReplayModel([{'answer': FIXTURE[sample['dataset']]}])
    else:
        base_model = candidate_model = model
    return (answer_selected(sample, base_prep, base_model, cfg(), policy),
            answer_candidate(sample, candidate_prep, candidate_model, cfg(), **scope_args))


def summarize(pairs, samples, output, official):
    base, candidate = zip(*pairs)
    dataset = samples[0]['dataset']
    if dataset == 'fetaqa':
        return {'baseline': freeform_metrics(base, samples), 'candidate': freeform_metrics(candidate, samples),
                'paired': compare_freeform(base, candidate, samples), 'human_factual_review': 'pending'}
    if dataset == 'wikitq':
        write_jsonl(output / 'samples.jsonl', samples)
        for arm, predictions in (('baseline', base), ('candidate', candidate)):
            write_jsonl(output / arm / 'predictions.jsonl', predictions)
        _, _, a = score(output, 'baseline', samples, official)
        _, _, b = score(output, 'candidate', samples, official)
    else:
        if dataset == 'hitab':
            scorer = OfficialHiTabScorer(official)

            def case_score(p, s):
                return scorer.score(p['answer'], s['reference'], status=p['status'])
        else:
            case_score = diagnostic_score
        a = [case_score(p, s) for p, s in zip(base, samples)]
        b = [case_score(p, s) for p, s in zip(candidate, samples)]
    return {'baseline_correct': sum(a), 'candidate_correct': sum(b),
            'recoveries': sum(y > x for x, y in zip(a, b)), 'regressions': sum(y < x for x, y in zip(a, b)),
            'paired': paired_bootstrap(a, b)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--dataset', choices=DATASETS, required=True)
    parser.add_argument('--wiki-phase', choices=('plan', 'answer'))
    parser.add_argument('--limit', type=int)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--gpu', action='store_true')
    mode.add_argument('--tokenizer-only', action='store_true')
    args = parser.parse_args()
    dataset = args.dataset
    samples, preparations, declarations = study_inputs(args.inputs, dataset)
    policy = json.loads(Path('configs/retained_method_20261123.json').read_text(encoding='utf-8'))
    if args.wiki_phase and (dataset != 'wikitq' or not args.gpu):
        parser.error('--wiki-phase requires --dataset wikitq --gpu')
    if dataset == 'wikitq' and args.gpu and not args.wiki_phase:
        parser.error('Run WikiTQ with separate --wiki-phase plan and answer processes')
    if args.limit is not None:
        if not args.wiki_phase or not 1 <= args.limit <= len(samples):
            parser.error('--limit must select a nonempty prefix of the frozen WikiTQ cohort')
        samples = samples[:args.limit]
        preparations = preparations[:args.limit]
    model_cfg = model_config_for(samples[0], 'answer', policy)
    adapter_identity = None
    model = tokenizer = None
    planned = []
    if args.output.exists() and not args.wiki_phase:
        raise ValueError('Preserve previous results. Choose a new output directory.')
    args.output.mkdir(parents=True, exist_ok=bool(args.wiki_phase))
    pairs = []
    if args.gpu:
        import torch
        device = os.environ.get('CUDA_VISIBLE_DEVICES', '')
        if torch.cuda.device_count() != 1 or not device or ',' in device:
            raise ValueError('Expose exactly one CUDA device')
        adapter_identity = verify_qa_adapter(samples[0], policy)
        if args.wiki_phase:
            binding = {'inputs': json.loads((args.inputs / 'manifest.json').read_text(encoding='utf-8'))['wikitq'],
                       'policy': digest(policy)}
            binding_path = args.output / 'run-binding.json'
            if not binding_path.exists() and args.wiki_phase == 'plan':
                binding_path.write_text(json.dumps(binding), encoding='utf-8')
            if json.loads(binding_path.read_text(encoding='utf-8')) != binding:
                raise ValueError('WikiTQ checkpoint inputs or model policy changed')
            plans_path = args.output / 'teacher-plans.jsonl'
            saved_plans = read_jsonl(plans_path) if plans_path.exists() else []
            expected = [s['id'] for s in samples]
            if [r['id'] for r in saved_plans] != expected[:len(saved_plans)]:
                raise ValueError('WikiTQ plans do not match the requested frozen prefix')
            if args.wiki_phase == 'plan':
                if len(saved_plans) < len(samples):
                    teacher = make_model(model_config_for(samples[0], 'prepare', policy))
                    with plans_path.open('a', encoding='utf-8') as traces:
                        for index, sample in enumerate(samples[len(saved_plans):], len(saved_plans) + 1):
                            row = {'id': sample['id'], 'baseline': prepare_selected(sample, teacher, cfg(), policy),
                                   'candidate': plan_wikitq(sample, teacher, cfg())}
                            print(json.dumps(row, ensure_ascii=False), file=traces, flush=True)
                            os.fsync(traces.fileno())
                            print(f'wikitq plans {index}/{len(samples)}', flush=True)
                return
            if len(saved_plans) != len(samples):
                raise ValueError('Complete the requested teacher plans before loading the answer model')
            planned = [(r['baseline'], r['candidate']) for r in saved_plans]
            predictions_path = args.output / 'predictions.jsonl'
            if predictions_path.exists():
                pairs = [(r['baseline'], r['candidate']) for r in read_jsonl(predictions_path)]
                for arm in (0, 1):
                    if [(pair[arm]['dataset'], pair[arm]['id']) for pair in pairs] != [
                        ('wikitq', sample_id) for sample_id in expected[:len(pairs)]
                    ]:
                        raise ValueError('WikiTQ answers do not match the requested frozen prefix')
        if len(pairs) < len(samples):
            model = make_model(model_cfg)
    if args.tokenizer_only:
        from transformers import AutoTokenizer
        tokenizer = AutoTokenizer.from_pretrained(model_cfg['model'], local_files_only=True)
        if dataset == 'wikitq':
            model_cfg = model_config_for(samples[0], 'prepare', policy)
            tokenizer = AutoTokenizer.from_pretrained(model_cfg['model'], local_files_only=True)
    rows = []
    saved_count = len(pairs)
    for index, (sample, prep) in enumerate(zip(samples, preparations)):
        base_prep, candidate_prep = planned[index] if planned else (prep, prep)
        if index < saved_count:
            base, candidate = pairs[index]
        else:
            base, candidate = answer_pair(sample, base_prep, candidate_prep, declarations.get(sample['id']), model, policy)
            pairs.append((base, candidate))
        lengths = []
        pair_messages = [r['initial_messages'] for r in (base, candidate)]
        if dataset == 'wikitq' and not args.gpu:
            base_plan = prepare_selected(sample, ReplayModel([PLAN_FIXTURE]), cfg(), policy)
            candidate_plan = plan_wikitq(sample, ReplayModel([PLAN_FIXTURE]), cfg())
            pair_messages = [r['generation_trace'][0]['messages'] for r in (base_plan, candidate_plan)]
        for messages in pair_messages:
            if tokenizer:
                lengths.append(len(tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True))
                               if messages else None)
            else:
                lengths.append(sum(len(m['content']) for m in messages) if messages else None)
        rows.append({'id': sample['id'], 'baseline_status': base['status'], 'candidate_status': candidate['status'],
                     'baseline_failure': base['failure'], 'candidate_failure': candidate['failure'],
                     'same_prompt': pair_messages[0] == pair_messages[1], 'lengths': lengths,
                     'wiki_hints': column_hints(sample) if dataset == 'wikitq' else None})
        if args.gpu and index >= saved_count:
            with (args.output / 'predictions.jsonl').open('a', encoding='utf-8') as results:
                print(json.dumps({'baseline': base, 'candidate': candidate}, ensure_ascii=False), file=results)
            print(f'{dataset} {index + 1}/{len(samples)}', flush=True)
    write_jsonl(args.output / 'cases.jsonl', rows)
    report = {'dataset': dataset, 'n': len(samples), 'scores_valid': args.gpu, 'adapter_identity': adapter_identity,
              'samples_hash': digest(samples), 'preparations_hash': digest(preparations),
              'declarations_hash': digest(declarations), 'same_prompt': sum(row['same_prompt'] for row in rows),
              'status_pairs': dict(Counter(r['baseline_status'] + '/' + r['candidate_status'] for r in rows)),
              'length_unit': 'token' if tokenizer else 'character',
              'length_stage': 'planner' if dataset == 'wikitq' and not args.gpu else 'qa',
              'max_lengths': [max((r['lengths'][i] or 0) for r in rows) for i in (0, 1)]}
    if tokenizer:
        report['over_budget'] = [sum((r['lengths'][i] or 0) > model_cfg['max_input_tokens'] for r in rows) for i in (0, 1)]
    if dataset == 'wikitq':
        report['with_binding_hints'] = sum(bool(r['wiki_hints']) for r in rows)
    if args.gpu:
        report['scores'] = summarize(pairs, samples, args.output, args.inputs / dataset / 'official')
    (args.output / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()

"""仅13道原HiTab双重超限题的小视图验证；其它87题只复用已重放缓存。"""
import argparse
from pathlib import Path
import subprocess

from tableqa.data import digest
from tableqa.schema_preview import prepare
from tableqa.hitab_pipeline import answer
from tableqa.hitab_evaluation import OfficialHiTabScorer
from tableqa.clustered import paired_accuracy
from tableqa.models import make_model
from scripts.run_accuracy_study import cfg
from scripts.run_fixed_context_qa import load, save, sha, require
from scripts.run_component_train_pilot import TokenAuditedModel
from scripts.verify_representation_study import Recorded, stable_equal, trace_equal, metric_equal


def inputs(root):
    p, cases = load(root/'proposal.json'), load(root/'cases.json')
    body = dict(p);expected = body.pop('proposal_hash')
    require(digest(body) == expected and digest(cases) == p['cases_hash'], 'Frozen pilot scope differs')
    require(len(cases) == 13 and p['max_new_calls'] == 39, 'Fixed13 scope required')
    manifest = load(root/'source/source-manifest.json')
    require(digest(manifest) == p['source_manifest_hash'], 'Source manifest differs')
    current = Path(__file__).resolve().parents[1]
    for name, expected in manifest.items():
        require(sha(current/name) == expected, 'Executed source differs: '+name)
    require(digest(load(root/'scoring-inputs.json')) == p['scoring_hash'], 'Scoring inputs differ')
    return p, cases


def run(root):
    p, cases = inputs(root);approval = load(root/'authorization.json')
    require(approval.get('approved') is True and approval.get('proposal_hash') == p['proposal_hash'], 'Approval scope differs')
    require(not (root/'results').exists(), 'Do not restart existing pilot')
    require(not subprocess.check_output(['nvidia-smi', '--query-compute-apps=pid', '--format=csv,noheader'], text=True).strip(),
            'GPU occupied')
    for role in ('teacher', 'qa'):
        for name, expected in p['model_files'][role].items():
            require(sha(Path(p['models'][role]['model'])/name) == expected, 'Model identity differs')
    adapter = {n: sha(Path(p['models']['qa']['adapter'])/n) for n in ('adapter_config.json', 'adapter_model.safetensors')}
    require(digest(adapter) == p['qa_adapter_identity'], 'QA adapter differs')
    teacher = TokenAuditedModel(make_model(p['models']['teacher']))
    qa = TokenAuditedModel(make_model(p['models']['qa']))
    (root/'results').mkdir()
    for i, case in enumerate(cases):
        plan = prepare(case['sample'], teacher, cfg(), case['maximum_rows'])
        require(plan['generation_trace'][0]['messages'] == case['expected_messages'], 'First prompt differs')
        prediction = answer(case['sample'], plan, qa, cfg())
        calls = len(plan['generation_trace'])+len(prediction['generation_trace'])
        require(calls <= 3, 'Shared repair call budget exceeded')
        save(root/'results'/f'{i:02d}.json', {'preparation': plan, 'prediction': prediction, 'case_hash': digest(case)})
        save(root/'queue-status.json', {'phase': 'preview_planning_and_qa', 'completed': i+1, 'n': 13})
    save(root/'queue-status.json', {'phase': 'generation_complete_pending_replay'})


def verify(root, official):
    from transformers import AutoTokenizer
    from tableqa.models import first_object_end
    p, cases = inputs(root)
    tokenizers = {role: AutoTokenizer.from_pretrained(config['model'], local_files_only=True)
                  for role, config in p['models'].items()}
    for role in ('teacher', 'qa'):
        for name in ('tokenizer.json', 'tokenizer_config.json', 'vocab.json', 'merges.txt'):
            require(sha(Path(p['models'][role]['model'])/name) == p['model_files'][role][name], 'Replay tokenizer differs')
    require({v.name for v in (root/'results').glob('*.json')} == {f'{i:02d}.json' for i in range(13)}, 'Exact13 coverage required')
    calls, replacements = 0, {}
    for i, case in enumerate(cases):
        row = load(root/'results'/f'{i:02d}.json');require(row['case_hash'] == digest(case), 'Result source differs')
        old_p, old_q = row['preparation'], row['prediction']
        require(old_q['common_preparation_hash'] == digest(old_p), 'QA bound to another preparation')
        for role, value in [('teacher', old_p), ('qa', old_q)]:
            tok = tokenizers[role]
            for entry in value['generation_trace']:
                response = entry['response']
                if response is None:
                    continue
                ids = tok.apply_chat_template(entry['messages'], tokenize=True, add_generation_prompt=True)
                output = response['output_token_ids'];raw = tok.decode(output, skip_special_tokens=True);end = first_object_end(raw)
                require(ids == response['input_token_ids'] and len(ids) <= 3584, 'Actual input IDs differ')
                require(0 < len(output) <= 512 and response['output_tokens'] == len(output), 'Output IDs differ')
                require(raw == response['raw_text'] and response['text'] == (raw[:end] if end is not None else raw), 'Decode differs')
        teacher = Recorded(old_p['generation_trace'], tokenizers['teacher'])
        new_p = prepare(case['sample'], teacher, cfg(), case['maximum_rows']);teacher.finished()
        stable_equal(new_p, old_p, ['status', 'operations', 'trace', 'evidence', 'failure', 'method_hash'])
        trace_equal(new_p['generation_trace'], old_p['generation_trace']);metric_equal(new_p['metrics'], old_p['metrics'])
        qa = Recorded(old_q['generation_trace'], tokenizers['qa'])
        new_q = answer(case['sample'], new_p, qa, cfg());qa.finished()
        # 重放中的墙钟成本会变，因此新_p完整hash不同；只比较消息/状态/调用。
        stable_equal(new_q, old_q, ['status', 'answer', 'failure', 'initial_messages', 'failure_stage'])
        trace_equal(new_q['generation_trace'], old_q['generation_trace']);metric_equal(new_q['metrics'], old_q['metrics'])
        n = len(old_p['generation_trace'])+len(old_q['generation_trace']);require(n <= 3, 'Shared budget differs')
        calls += n;replacements[case['sample']['id']] = old_q
    require(calls <= 39, 'Total pilot budget differs')
    scoring = load(root/'scoring-inputs.json');scorer = OfficialHiTabScorer(official)
    samples, baseline, cached = scoring['samples'], scoring['baseline'], scoring['cached_policy']
    require(len(samples) == len(baseline) == len(cached) == 100, 'Exact original development coverage required')
    policy = [replacements.get(s['id'], q) for s, q in zip(samples, cached)]
    a = [scorer.score(q['answer'], s['reference'], status=q['status']) for s, q in zip(samples, baseline)]
    b = [scorer.score(q['answer'], s['reference'], status=q['status']) for s, q in zip(samples, policy)]
    require(sum(a)/100 == .47, 'Original baseline differs')
    report = {'new_cases_replayed': 13, 'new_generation_attempts': calls,
              'new_teacher_attempts': sum(len(load(root/'results'/f'{i:02d}.json')['preparation']['generation_trace']) for i in range(13)),
              'new_qa_attempts': sum(len(q['generation_trace']) for q in replacements.values()),
              'paired': paired_accuracy(samples, a, b, seed=2078),
              'scope': 'original development policy reconstruction;13 newly generated+87 verified cached paths',
              'independent_confirmation': False, 'confirmation_used': False, 'test_used': False,
              'answer_based_routing': False, 'default_changed': False, 'proposal_hash': p['proposal_hash']}
    save(root/'report.json', report);print(report, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('run', 'verify'))
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--official', type=Path)
    args = parser.parse_args()
    if args.stage == 'run':run(args.root.resolve())
    else:
        require(args.official is not None, 'Pinned official scorer path required')
        verify(args.root.resolve(), args.official.resolve())

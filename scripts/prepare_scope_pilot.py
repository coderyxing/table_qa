"""冻结同200道训练题的比较范围候选；真实预算和合成闭环不代表提分。"""
import argparse
from copy import deepcopy
from pathlib import Path
import shutil

from tableqa.comparison_scope import prepare, answer, identity
from tableqa.data import digest
from tableqa.models import ReplayModel
from scripts.run_accuracy_study import cfg
from scripts.run_fixed_context_qa import load, save, sha, require


def main(workspace, output):
    from transformers import AutoTokenizer
    require(not output.exists(), 'Preserve earlier scope pilot')
    original = workspace/'runs/r2-training-pilot-ready-20261123'
    proposal, samples = load(original/'proposal.json'), load(original/'samples.json')
    require(digest(samples) == proposal['samples_hash'] and len(samples) == 200, 'Original sources differ')
    cache = workspace/'runs/hitab-extension-20261117/teacher-tokenizer'
    for name in ('tokenizer.json', 'tokenizer_config.json', 'vocab.json', 'merges.txt'):
        require(sha(cache/name) == proposal['model_files']['teacher'][name], 'Tokenizer differs')
    tokenizer = AutoTokenizer.from_pretrained(cache, local_files_only=True)
    settings = cfg()
    counts = {ds: [] for ds in proposal['groups']}
    for sample in samples:
        require(sample['split'] == 'train', 'Do not evaluate dev/confirmation/test')
        plan = prepare(sample, ReplayModel([{'operations': [{'op': 'Generate_key_rows_abstract'}]}]), settings)
        messages = plan['generation_trace'][0]['messages']
        counts[sample['dataset']].append(len(tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True)))
        prediction = answer(sample, plan, ReplayModel([{'answer': ['synthetic']} if sample['task']=='short' else {'answer': 0}]), settings)
        require(plan['status'] == 'prepared' and prediction['status'] == 'ok', 'CPU fixture closed loop failed')
    require(all(max(values) <= 3584 for values in counts.values()), 'New first inputs exceed the frozen input budget')
    result = deepcopy(proposal)
    result.pop('proposal_hash')
    result['method'] = 'comparison-scope-train-pilot-v1'
    result['candidate_identity'] = identity(settings)
    result['baseline_proposal_hash'] = proposal['proposal_hash']
    result['scope'] = 'same200 officialtrain; fixed synthetic comparison teaching; original R2 QA; one repair; no weight training/expansion/dev/confirmation/test'
    for ds, values in counts.items():
        result['groups'][ds].update(first_input_max=max(values), first_input_over3584=0, input_tokens=values)
    output.mkdir(parents=True)
    source = output/'source'
    manifest = {}
    for folder in ('tableqa', 'scripts'):
        for path in sorted((workspace/folder).rglob('*.py')):
            relative = path.relative_to(workspace).as_posix()
            target = source/relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
            manifest[relative] = sha(target)
    save(source/'source-manifest.json', manifest)
    result['source_manifest_hash'] = digest(manifest)
    result['proposal_hash'] = digest(result)
    save(output/'proposal.json', result)
    save(output/'samples.json', samples)
    save(output/'cpu-smoke.json', {'synthetic_only': True, 'records': 200, 'new_model_calls': 0,
         'first_input_max': {ds:max(values) for ds,values in counts.items()}, 'accuracy_improvement_proven': False,
         'default_changed': False, 'source_samples_exactly_equal_baseline': True})
    print(result['proposal_hash'], {ds:max(values) for ds,values in counts.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, default=Path('.'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    main(args.workspace.resolve(), args.output.resolve())

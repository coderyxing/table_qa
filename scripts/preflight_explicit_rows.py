"""仅在既有200道train试采源上测新选行协议预算及旧v2输入兼容性。"""
import argparse
from dataclasses import replace
from pathlib import Path

from tableqa.accuracy_repair import prepare as base_prepare
from tableqa.explicit_rows import prepare, identity
from tableqa.operation_language import FOUR_TYPES_ROW_IDS
from tableqa.models import ReplayModel
from tableqa.data import digest
from scripts.run_accuracy_study import cfg
from scripts.run_fixed_context_qa import load, save, sha, require


def main(workspace, output):
    from transformers import AutoTokenizer
    require(not output.exists(), 'Preserve previous row-ID preflight')
    source = workspace/'runs/r2-training-pilot-ready-20261123'
    proposal, samples = load(source/'proposal.json'), load(source/'samples.json')
    require(len(samples) == 200 and digest(samples) == proposal['samples_hash'], 'Frozen train sources differ')
    cache = workspace/'runs/hitab-extension-20261117/teacher-tokenizer'
    for name, entry in load(cache/'verification.json')['files'].items():
        require(sha(cache/name) == entry['sha256'], 'Real teacher tokenizer differs')
    tokenizer = AutoTokenizer.from_pretrained(str(cache), local_files_only=True, trust_remote_code=False)
    count = lambda messages: len(tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True))
    settings = replace(cfg(), operation_protocol=FOUR_TYPES_ROW_IDS)
    fixture = {'operations': [{'op': 'Generate_key_rows_abstract'}]}
    rows = []
    for i, sample in enumerate(samples):
        require(sample['split'] == 'train', 'Train-only preflight')
        old = base_prepare(sample, ReplayModel([fixture]), cfg(), 'R2')
        new = prepare(sample, ReplayModel([fixture]), settings)
        a = count(old['generation_trace'][0]['messages']);b = count(new['generation_trace'][0]['messages'])
        expected = proposal['groups'][sample['dataset']]['input_tokens'][i%100]
        require(a == expected, 'Existing v2 input budget changed after codec extension')
        rows.append({'dataset': sample['dataset'], 'id': sample['id'], 'old_tokens': a,
                     'new_tokens': b, 'new_over_budget': b > 3584})
    groups = {ds: {'n': 100, 'old_max': max(r['old_tokens'] for r in rows if r['dataset']==ds),
                   'new_max': max(r['new_tokens'] for r in rows if r['dataset']==ds),
                   'new_over3584': sum(r['new_over_budget'] for r in rows if r['dataset']==ds)}
              for ds in ('wikitq', 'tabfact')}
    output.mkdir(parents=True)
    save(output/'rows.json', rows)
    save(output/'report.json', {'method': identity(settings), 'groups': groups, 'old200_lengths_exact': True,
         'new_real_model_calls': 0, 'accuracy_improvement_proven': False, 'default_changed': False,
         'source_samples_hash': digest(samples), 'source_files': {
             f: sha(workspace/f) for f in ['tableqa/explicit_rows.py', 'tableqa/operation_language.py',
                                          'tableqa/core.py', 'tableqa/row_abstracts.py', 'tableqa/inference.py']}})
    print(groups)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, default=Path('.'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args();main(args.workspace.resolve(), args.output.resolve())

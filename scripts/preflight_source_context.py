"""仅CPU核查原200训练题固定R2计划加原表上下文的预算，不运行新QA。"""
import argparse
from pathlib import Path

from tableqa.data import digest
from tableqa.evidence_context import messages, identity
from tableqa.representation import restored_rows
from scripts.run_accuracy_study import cfg
from scripts.run_fixed_context_qa import load, save, sha, require


def main(workspace, output):
    from transformers import AutoTokenizer
    require(not output.exists(), 'Preserve earlier source-context preflight')
    root = workspace/'runs/r2-training-pilot-execution-20261123/final-verified'
    samples, proposal = load(root/'samples.json'), load(root/'proposal.json')
    require(digest(samples) == proposal['samples_hash'], 'Frozen training sources differ')
    require(all(s['split']=='train' for s in samples), 'Training-only preflight')
    cache = workspace/'runs/hitab-extension-20261117/qa-tokenizer'
    for name in ('tokenizer.json', 'tokenizer_config.json', 'vocab.json', 'merges.txt'):
        require(sha(cache/name) == proposal['model_files']['qa'][name], 'Tokenizer differs')
    tok = AutoTokenizer.from_pretrained(cache, local_files_only=True)
    counts = [];max_calls = 0
    for i, sample in enumerate(samples):
        record = load(root/f'results/{i:03d}.json')
        require(record['sample_hash'] == digest(sample), 'Source identity differs')
        preparation = record['preparation']
        row = {'dataset': sample['dataset'], 'id': sample['id'], 'prepared': preparation['status']=='prepared'}
        if row['prepared']:
            visible = messages(sample, restored_rows(sample, preparation), 'template')
            tokens = len(tok.apply_chat_template(visible, tokenize=True, add_generation_prompt=True))
            remaining = 1-preparation['metrics']['repairs']
            require(remaining in (0,1), 'Shared repair budget differs')
            max_calls += 1+remaining
            row.update(input_tokens=tokens, input_over3584=tokens>3584,
                       original_row_count=len(sample['table']['rows']),
                       preparation_hash=digest(preparation), messages_hash=digest(visible))
        counts.append(row)
    report = {'scope':'CPU training-side budget only; no GPU candidate frozen or launched',
              'n':len(samples),'source_samples_hash':digest(samples),'candidate':identity(cfg()),
              'default_changed':False,'accuracy_improvement_proven':False,'new_model_calls':0,
              'possible_qa_records':sum(v['prepared'] for v in counts),'maximum_qa_attempts_if_authorized':max_calls,
              'upstream_failures_preserved':sum(not v['prepared'] for v in counts),
              'groups':{ds:{'n':100,'qa':sum(v['prepared'] for v in counts if v['dataset']==ds),
                           'input_max':max(v.get('input_tokens',0) for v in counts if v['dataset']==ds),
                           'over3584':sum(v.get('input_over3584',False) for v in counts if v['dataset']==ds)}
                        for ds in ('wikitq','tabfact')},
              'candidate_source_sha256':sha(workspace/'tableqa/evidence_context.py')}
    output.mkdir(parents=True)
    save(output/'report.json', report)
    save(output/'rows.json', counts)
    print(report['groups'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, default=Path('.'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    main(args.workspace.resolve(), args.output.resolve())

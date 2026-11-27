"""导出 HiTab 公共提示并用服务器真实 tokenizer 计数；不调用模型、不判分。

export 在项目环境执行；count 只依赖标准库和 transformers，可独立传到服务器。
原表 QA 长度只是输入上界诊断，不能当成执行后 QA 一定装得下的证明。
"""
import argparse
import hashlib
import json
from pathlib import Path


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def export(root, output):
    from tableqa.core import TableState
    from tableqa.data import digest, read_jsonl, write_jsonl
    from tableqa.hitab_pipeline import plan_messages, qa_messages, identity
    from tableqa.inference import context, public, system_prompt
    from tableqa.operation_language import FOUR_TYPES
    from tableqa.row_abstracts import source_rows
    from scripts.run_accuracy_study import cfg
    config = cfg()
    frozen = json.loads((root/'question-freeze.json').read_text())
    rows = []
    for phase in ['development', 'confirmation']:
        samples = read_jsonl(root/phase/'samples.jsonl')
        if digest(samples) != frozen['samples_hashes'][phase]:
            raise ValueError('Frozen questions changed')
        for sample in samples:
            state = TableState.from_table(sample['table'])
            messages = [
                {'role': 'system', 'content': system_prompt(config.mode, config.typed_quantities,
                    config.semantic_extract, config.tool_demonstrations, FOUR_TYPES)},
                {'role': 'user', 'content': context(public(sample), state, [], config.mode,
                    config.compact, config.evidence, config.max_block,
                    readable_evidence=config.readable_evidence, operation_protocol=FOUR_TYPES)}]
            rows.append({'phase': phase, 'id': sample['id'],
                'plan_messages': plan_messages(sample, messages),
                'full_table_qa_messages': qa_messages(sample, source_rows(public(sample), state, [])),
                'method_hash': digest(identity(config))})
    write_jsonl(output, rows)
    print(json.dumps({'prompts': len(rows), 'sha256': sha(output), 'model_calls': 0}))


def count(prompts, output, teacher, qa):
    from transformers import AutoTokenizer
    tokenizers = {key: AutoTokenizer.from_pretrained(path, local_files_only=True)
                  for key, path in [('teacher', teacher), ('qa', qa)]}
    rows = []
    groups = {}
    for line in prompts.read_text(encoding='utf-8').splitlines():
        item = json.loads(line)
        row = {key: item[key] for key in ['phase', 'id', 'method_hash']}
        for role, field in [('teacher', 'plan_messages'), ('qa', 'full_table_qa_messages')]:
            n = len(tokenizers[role].apply_chat_template(item[field], tokenize=True,
                                                       add_generation_prompt=True))
            row[role+'_input_tokens'] = n
            group = groups.setdefault(item['phase']+'/'+role,
                {'n': 0, 'max_input_tokens': 0, 'over_3584': 0})
            group['n'] += 1
            group['max_input_tokens'] = max(group['max_input_tokens'], n)
            group['over_3584'] += n > 3584
        rows.append(row)
    report = {'model_calls': 0, 'accuracy_measured': False,
        'scope': 'initial plan and full-table QA only; no question replacement',
        'prompts_sha256': sha(prompts), 'script_sha256': sha(__file__),
        'tokenizer_paths': {'teacher': teacher, 'qa': qa},
        'groups': groups, 'rows': rows}
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(groups))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['export', 'count'])
    parser.add_argument('--root', type=Path)
    parser.add_argument('--prompts', type=Path, required=True)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--teacher')
    parser.add_argument('--qa')
    args = parser.parse_args()
    destination = args.prompts if args.stage == 'export' else args.output
    if destination is None or destination.exists():
        raise ValueError('Specify a new output path; preserve previous audit')
    if args.stage == 'export':
        export(args.root, args.prompts)
    else:
        count(args.prompts, args.output, args.teacher, args.qa)


if __name__ == '__main__':
    main()

"""复用本地固定3B tokenizer，在CPU核对旧QA计数及3个候选提示预算。

强制local_files_only，不构造生成模型。先核对官方快照四文件的大小、
Git blob和SHA，再逐题复现历史首次QA输入token；任何差异都中止。
原CPU夹具报告保持原样，新预算证据单独保存，不追写旧结论或分数。
"""
import argparse
import hashlib
from importlib.metadata import version
import json
from pathlib import Path

from tableqa.data import digest


REVISION = 'aa8e72537993ba99e69dfaafa59ed015b17504d1'
FILES = ('tokenizer.json', 'tokenizer_config.json', 'vocab.json', 'merges.txt')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_tokenizer(root):
    """只读缓存的官方元数据，不发起下载或以新文件替换历史快照。"""
    metadata = json.loads((root / 'official-metadata.json').read_text(encoding='utf-8'))
    verified = json.loads((root / 'verification.json').read_text(encoding='utf-8'))
    require(metadata['sha'] == verified['revision'] == REVISION, 'Different tokenizer revision')
    entries = {r['rfilename']: r for r in metadata['siblings']}
    result = {}
    for name in FILES:
        raw = (root / name).read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        require(len(raw) == entries[name]['size'] == verified['files'][name]['bytes'] and
                blob == entries[name]['blobId'] == verified['files'][name]['git_blob'] and
                sha == verified['files'][name]['sha256'], 'Tokenizer identity changed: ' + name)
        result[name] = {'sha256': sha, 'git_blob': blob, 'bytes': len(raw)}
    return result


def measure(tokenizer, predictions, candidates):
    """实际历史输入校准优先于测新提示；不因超限替换或删除候选。"""
    indexed, baseline_counts = {}, {}
    for p in predictions:
        require(p['id'] not in indexed, 'Duplicate historical question')
        indexed[p['id']] = p
        messages = p.get('initial_messages')
        if not messages:
            continue
        trace = [t for t in p['generation_trace'] if t.get('phase') == 'qa']
        require(bool(trace) and trace[0].get('response') is not None, 'Missing first QA response')
        require(trace[0]['messages'] == messages, 'Recorded first QA prompt differs from initial prompt')
        n = len(tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True))
        require(n == trace[0]['response']['input_tokens'], 'Historical tokenizer count mismatch: ' + p['id'])
        baseline_counts[p['id']] = n
    result, ids = [], set()
    for c in candidates:
        require(c['id'] not in ids, 'Duplicate candidate question')
        ids.add(c['id'])
        require(c.get('diagnostic_only') is True and c.get('training_approved') is False,
                'Only unapproved diagnostic fixtures allowed')
        require(c['id'] in baseline_counts, 'Candidate lacks calibrated historical QA')
        n = len(tokenizer.apply_chat_template(c['messages'], tokenize=True, add_generation_prompt=True))
        result.append({'id': c['id'], 'old_input_tokens': baseline_counts[c['id']],
                       'candidate_input_tokens': n, 'additional_input_tokens': n - baseline_counts[c['id']],
                       'over_input_budget': n > 3584, 'total_with_512_generation': n + 512,
                       'candidate_messages_hash': digest(c['messages'])})
    require(bool(result), 'No candidate fixtures')
    return {'calibrated_old_qa': len(baseline_counts), 'candidates': result,
            'input_limit': 3584, 'generation_reserve': 512, 'total_limit': 4096,
            'candidate_over_budget': sum(r['over_input_budget'] for r in result)}


def main(args):
    workspace = args.workspace.resolve()
    candidate = workspace / 'runs/column-context-candidate-20261119'
    source = workspace / 'runs/teacher-contract-v3b-20261116/final-verified/fetaqa'
    tokroot = workspace / 'runs/hitab-extension-20261117/qa-tokenizer'
    files = verify_tokenizer(tokroot)
    def read(path):
        return json.loads(path.read_text(encoding='utf-8'))
    def rows(path):
        return [json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x.strip()]
    report = read(candidate / 'report.json')
    predictions = rows(source / 'baseline/predictions.jsonl')
    samples = rows(source / 'samples.jsonl')
    protocol = read(source / 'protocol.json')
    require(len(samples) == len(predictions) == 100 and
            [s['id'] for s in samples] == [p['id'] for p in predictions] and
            all(s['split'] == 'validation' and s['dataset'] == 'fetaqa' for s in samples),
            'Original development identity changed')
    require(protocol['samples_hash'] == digest(samples) and
            protocol['baseline_predictions_hash'] == digest(predictions), 'Historical bindings changed')
    for name, sha in {**report['code_hashes'], **report['input_files']}.items():
        require(hashlib.sha256((workspace / name).read_bytes()).hexdigest() == sha, 'CPU candidate code or input changed')
    candidates = rows(candidate / 'candidate-prompts.jsonl')
    expected = {r['id']: r['new_messages_hash'] for r in report['diagnostic_examples']}
    require(len(candidates) == len(expected) == 3 and
            {r['id']: digest(r['messages']) for r in candidates} == expected, 'Candidate fixture identity changed')
    # 延迟导入，基础审计及单元测试不要求安装或导入任何模型库。
    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained(tokroot, local_files_only=True)
    result = measure(tokenizer, predictions, candidates)
    require(result['calibrated_old_qa'] == 91, 'Incomplete original QA calibration')
    input_paths = [source / 'samples.jsonl', source / 'protocol.json', source / 'baseline/predictions.jsonl',
                   candidate / 'report.json', candidate / 'candidate-prompts.jsonl',
                   tokroot / 'official-metadata.json', tokroot / 'verification.json']
    result.update({'passed_identity_and_calibration': True, 'real_tokenizer_budget_verified': True,
                   'budget_scope': 'three explicit diagnostic fixtures only, not all inputs or repairs',
                   'automatic_header_detector': False, 'accuracy_gain_verified': False,
                   'new_model_calls': 0, 'gpu_started': False, 'new_training': False,
                   'confirmation_dataset_read': False, 'test_dataset_read': False,
                   'revision': REVISION, 'tokenizer_files': files,
                   'input_files': {str(p.relative_to(workspace)).replace('\\', '/'): hashlib.sha256(p.read_bytes()).hexdigest()
                                   for p in input_paths},
                   'runtime_packages': {n: version(n) for n in ['transformers', 'tokenizers', 'jinja2']},
                   'candidate_report_hash': digest(report), 'candidate_method_hash': report['candidate_method_hash'],
                   'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()})
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / 'report.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, default=Path('.'))
    parser.add_argument('--output', type=Path, default=Path('runs/column-context-tokenizer-20261119'))
    main(parser.parse_args())

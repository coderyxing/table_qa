"""已通过预检的双视图单卡试训；训练完成不代表评测通过。"""
import argparse
import hashlib
import json
from pathlib import Path
import time
from tableqa.data import read_jsonl, digest
from tableqa.training import train
from scripts.run_accuracy_study import source_hash


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    args = parser.parse_args(); root = args.root
    protocol = json.loads((root/'training-protocol.json').read_text())
    for name, expected in protocol['files'].items():
        if sha(root/name) != expected:
            raise ValueError('Frozen training input changed: ' + name)
    if source_hash() != protocol['source_hash']:
        raise ValueError('Frozen training library changed')
    config = json.loads((root/'train-config.candidate.json').read_text())
    report = json.loads((root/'tokenizer-preflight.json').read_text())
    records = read_jsonl(root/'records.jsonl')
    if not report['passed'] or digest(records) != report['records_hash']:
        raise ValueError('Preflight does not bind these records')
    if config['max_epochs'] != 1 or len(records) != 8192:
        raise ValueError('Frozen exposure budget differs')
    if (root/'model').exists():
        raise ValueError('Inspect existing model output; never silently restart')

    def status(state, **fields):
        # 状态原子写入；异常仍保留模型目录和原日志，禁止自动从头重跑。
        target = root/'training-status.json'; temporary = target.with_suffix('.tmp')
        temporary.write_text(json.dumps({'state': state, 'time': time.time(), **fields}))
        temporary.replace(target)
    status('training')
    try:
        result = train(config, records, root/'model')
        (root/'training-summary.json').write_text(json.dumps(result, indent=2))
        status('training_complete_not_evaluated')
    except Exception as exc:
        status('failed', error=type(exc).__name__ + ': ' + str(exc))
        raise


if __name__ == '__main__':
    main()

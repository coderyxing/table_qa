#!/usr/bin/env bash
# GPU14独立队列：先开发选择，再一次确认；后续只启动获准数据集的百题试采。
# 源码、模型预算和原始输出全部冻结；每题写入后可安全续跑。
set -euo pipefail
ROOT=${1:?usage: run_accuracy_queue.sh RUN_ROOT}
SOURCE="$ROOT/source"
PY=/memory/tableqa/runs/chapter3-representation-extensions-20261112/.venv/bin/python
WTQ=/memory/tableqa/runs/chapter3-representation-dev-20261112
EXT=/memory/tableqa/runs/chapter3-representation-extensions-20261112
export PYTHONPATH="$SOURCE"
export MKL_THREADING_LAYER=GNU
export TOKENIZERS_PARALLELISM=false
cd "$SOURCE"
exec 9>"$ROOT/queue.lock"
flock -n 9 || exit 3
status() {
    "$PY" -c 'import json,sys,time;from pathlib import Path;p=Path(sys.argv[1]);t=p.with_suffix(".tmp");t.write_text(json.dumps({"state":sys.argv[2],"time":time.time()}));t.replace(p)' "$ROOT/queue-status.json" "$1"
}
trap 'status failed' ERR
status preflight
"$PY" -m unittest discover -s tests -v >"$ROOT/server-tests.log" 2>&1
"$PY" scripts/run_accuracy_study.py initialize --root "$ROOT" --wikitq "$WTQ" --extensions "$EXT"
"$PY" scripts/run_accuracy_study.py freeze-confirmation --root "$ROOT" --wikitq "$WTQ" --extensions "$EXT" --wtq-raw "$ROOT/wikitq-complete"
for ds in wikitq tabfact fetaqa; do
    "$PY" scripts/run_accuracy_study.py report --root "$ROOT/development/$ds" --variants baseline --official "$WTQ/raw"
done
status development_A_and_direct
for ds in wikitq tabfact fetaqa; do
    "$PY" scripts/run_accuracy_study.py qa --root "$ROOT/development/$ds" --variants A direct
done
status development_B_and_C
for ds in wikitq tabfact fetaqa; do
    "$PY" scripts/run_accuracy_study.py plan --root "$ROOT/development/$ds" --variants AB ABC
    "$PY" scripts/run_accuracy_study.py qa --root "$ROOT/development/$ds" --variants AB ABC
done
status development_verification
for ds in wikitq tabfact fetaqa; do
    "$PY" scripts/run_accuracy_study.py report --root "$ROOT/development/$ds" --official "$WTQ/raw"
    "$PY" scripts/run_accuracy_study.py verify --root "$ROOT/development/$ds" --official "$WTQ/raw"
done
"$PY" scripts/run_accuracy_study.py preregister --root "$ROOT"
status confirmation
for ds in wikitq tabfact fetaqa; do
    candidate=$("$PY" -c 'import json,sys;print(json.load(open(sys.argv[1]))["candidate"])' "$ROOT/confirmation/$ds/selection.json")
    "$PY" scripts/run_accuracy_study.py plan --root "$ROOT/confirmation/$ds" --variants baseline "$candidate"
    "$PY" scripts/run_accuracy_study.py qa --root "$ROOT/confirmation/$ds" --variants baseline "$candidate"
    "$PY" scripts/run_accuracy_study.py report --root "$ROOT/confirmation/$ds" --variants baseline "$candidate" --official "$WTQ/raw"
    "$PY" scripts/run_accuracy_study.py verify --root "$ROOT/confirmation/$ds" --variants baseline "$candidate" --official "$WTQ/raw"
    "$PY" scripts/run_accuracy_study.py adopt --root "$ROOT/confirmation/$ds"
    if [ "$ds" = fetaqa ]; then
        "$PY" scripts/run_accuracy_study.py blind --root "$ROOT/confirmation/$ds" --variants baseline "$candidate"
    fi
done
status gated_training_pilots
for ds in wikitq tabfact fetaqa; do
    allowed=$("$PY" -c 'import json,sys;print(int(json.load(open(sys.argv[1]))["eligible_for_training_pilot"]))' "$ROOT/confirmation/$ds/adoption.json")
    if [ "$allowed" != 1 ]; then continue; fi
    "$PY" scripts/run_accuracy_training.py freeze --root "$ROOT/training/$ds" --confirmation "$ROOT/confirmation/$ds" --development "$ROOT/development/$ds" --candidates "$ROOT/train-candidates/$ds.jsonl"
    candidate=$("$PY" -c 'import json,sys;print(json.load(open(sys.argv[1]))["candidate"])' "$ROOT/confirmation/$ds/selection.json")
    "$PY" scripts/run_accuracy_study.py plan --root "$ROOT/training/$ds" --variants "$candidate"
    "$PY" scripts/run_accuracy_study.py qa --root "$ROOT/training/$ds" --variants "$candidate"
    "$PY" scripts/run_accuracy_study.py report --root "$ROOT/training/$ds" --variants "$candidate" --official "$WTQ/raw"
    "$PY" scripts/run_accuracy_study.py verify --root "$ROOT/training/$ds" --variants "$candidate" --official "$WTQ/raw"
    "$PY" scripts/run_accuracy_training.py review --root "$ROOT/training/$ds"
    "$PY" scripts/run_accuracy_training.py records --root "$ROOT/training/$ds" --verified
done
# 审核模板不自动填通过。质量门槛和真人签认完成后，才执行扩大采集与训练。
status inference_complete_training_gated

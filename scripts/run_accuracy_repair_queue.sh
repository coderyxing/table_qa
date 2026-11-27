#!/usr/bin/env bash
# 保真修复独立队列：旧开发集选择，新100表确认；不启动未经批准的教师链训练。
set -euo pipefail
ROOT=${1:?usage: run_accuracy_repair_queue.sh RUN_ROOT}
SOURCE="$ROOT/source"
PY=/memory/tableqa/runs/chapter3-representation-extensions-20261112/.venv/bin/python
PRIOR=/memory/tableqa/runs/chapter3-accuracy-20261112
EXT=/memory/tableqa/runs/chapter3-representation-extensions-20261112
OFFICIAL=/memory/tableqa/runs/chapter3-representation-dev-20261112/raw
export PYTHONPATH="$SOURCE" MKL_THREADING_LAYER=GNU TOKENIZERS_PARALLELISM=false
cd "$SOURCE"
exec 9>"$ROOT/queue.lock"
flock -n 9 || exit 3
status() {
    "$PY" -c 'import json,sys,time;from pathlib import Path;p=Path(sys.argv[1]);t=p.with_suffix(".tmp");t.write_text(json.dumps({"state":sys.argv[2],"time":time.time()}));t.replace(p)' "$ROOT/queue-status.json" "$1"
}
trap 'status failed' ERR
status cpu_preflight
CUDA_VISIBLE_DEVICES='' "$PY" -m unittest discover -s tests -v >"$ROOT/server-tests.log" 2>&1
"$PY" scripts/run_accuracy_repair.py freeze --root "$ROOT" --prior "$PRIOR" --extensions "$EXT"
status development_repair
for ds in wikitq tabfact fetaqa; do
    "$PY" scripts/run_accuracy_repair.py plan --root "$ROOT/development/$ds" --presets R1 R2
    "$PY" scripts/run_accuracy_repair.py qa --root "$ROOT/development/$ds" --presets R1 R2
    "$PY" scripts/run_accuracy_repair.py report --root "$ROOT/development/$ds" --presets R1 R2 --official "$OFFICIAL"
    "$PY" scripts/run_accuracy_repair.py verify --root "$ROOT/development/$ds" --presets R1 R2 --official "$OFFICIAL"
done
"$PY" scripts/run_accuracy_repair.py select --root "$ROOT"
status fresh_confirmation
for ds in wikitq tabfact fetaqa; do
    candidate=$("$PY" -c 'import json,sys;print(json.load(open(sys.argv[1]))["candidate"])' "$ROOT/fresh-confirmation/$ds/selection.json")
    "$PY" scripts/run_accuracy_repair.py plan --root "$ROOT/fresh-confirmation/$ds" --presets R0 "$candidate"
    "$PY" scripts/run_accuracy_repair.py qa --root "$ROOT/fresh-confirmation/$ds" --presets R0 "$candidate"
    "$PY" scripts/run_accuracy_repair.py report --root "$ROOT/fresh-confirmation/$ds" --presets R0 "$candidate" --official "$OFFICIAL"
    "$PY" scripts/run_accuracy_repair.py verify --root "$ROOT/fresh-confirmation/$ds" --presets R0 "$candidate" --official "$OFFICIAL"
done
status repair_screen_and_confirmation_complete

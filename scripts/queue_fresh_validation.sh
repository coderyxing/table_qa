#!/usr/bin/env bash
# Run from the frozen fresh-v1 directory. The parent lock covers every stage.
set -Eeuo pipefail
exec 9>>../queue.lock
flock -n 9 || exit 75
py=/memory/tableqa/runs/chapter3-representation-extensions-20261112/.venv/bin/python
echo "9bd6b982e578ad4a0dfc13e810cdd7399684cfd3eced606a9d837854167c144b  ../fresh-v1.zip" | sha256sum -c -
"$py" -B - <<'PY'
from pathlib import Path
import zipfile
with zipfile.ZipFile("../fresh-v1.zip") as z:
    for name in z.namelist():
        if Path(name).read_bytes() != z.read(name):
            raise ValueError(name)
PY
gpu=$(nvidia-smi -i 0 --query-gpu=uuid --format=csv,noheader)
[[ "$gpu" == GPU-* && "$gpu" != *$'\n'* ]] || exit 2
export CUDA_VISIBLE_DEVICES="$gpu" PYTHONPATH="$PWD" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
check_idle() {
    local busy
    busy=$(nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader) || exit 3
    if grep -Fxq "$gpu" <<< "$busy"; then echo busy; exit 75; fi
}
check_idle
read -r -a fields < /proc/$$/stat
attempt="attempt-$$-${fields[21]}"
mkdir "$attempt"
echo "$$ ${fields[21]} $gpu" > "$attempt/launch.txt"
stage=initial
trap 'echo "$? $stage" > "$attempt/terminal.txt"' EXIT
for ds in wikitq tabfact hitab fetaqa; do
    for phase in plan answer; do
        stage="$ds-$phase"
        check_idle
        echo "$stage" > "$attempt/current.txt"
        "$py" -u -B -m scripts.run_fresh_validation . "$phase" "$ds" > "$attempt/$stage.log" 2>&1
    done
done
stage=complete

#!/usr/bin/env bash
# Run from the frozen axis-dev-v1 directory. The parent lock covers every stage.
set -Eeuo pipefail
exec 9>>../queue.lock
flock -n 9 || exit 75
py=/memory/tableqa/runs/chapter3-representation-extensions-20261112/.venv/bin/python
# Match all four server reports to the locally replayed batch before GPU use.
(
    cd ../fresh-v1
    grep -Fxq '0 complete' attempt-*/terminal.txt
    sha256sum -c ../fresh-verified.sha256
    for dataset in wikitq tabfact hitab fetaqa; do
        grep -Eq "^[0-9a-f]{64}  verified-${dataset}\.json$" ../fresh-verified.sha256
    done
)
echo "2918e0b03db6cc1a4f73df726016c543ceed7f9c45604183b939e3099e10f43b  ../axis-dev-v1.zip" | sha256sum -c -
"$py" -B - <<'PY'
from pathlib import Path
import zipfile
with zipfile.ZipFile("../axis-dev-v1.zip") as z:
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
for stage in plan answer score; do
    echo "$stage" > "$attempt/current.txt"
    if [[ "$stage" == score ]]; then
        export CUDA_VISIBLE_DEVICES=""
    else
        check_idle
    fi
    "$py" -u -B -m scripts.run_hitab_axis_pilot . "$stage" > "$attempt/$stage.log" 2>&1
done
stage=complete

#!/usr/bin/env bash
# Run in the literature-development-20261210 directory. Invoke explicitly per pilot.
set -Eeuo pipefail
py=/memory/tableqa/runs/chapter3-representation-extensions-20261112/.venv/bin/python
case "$1" in
    empty)
        folder=empty-path-cc38a04d3850
        sha=cc38a04d385005eece867a07af67c7d11b25bd1edcf1ff407362268025b5b385
        program=scripts.run_hitab_empty_paths
        ;;
    parallel)
        folder=parallel-26c750275137
        sha=26c7502751376bbe18aec38f689259793d800c4591c8857363fb2a110a0f8bc3
        program=scripts.run_fetaqa_parallel
        ;;
    support)
        folder=axis-support-033da35dc0d2
        sha=033da35dc0d22f61c8db44c23beb64ae74e5b7c107c8159554eb0a2419f48ec0
        program=scripts.run_hitab_axis_support
        ;;
    branches)
        folder=tabfact-branches-9ca2fba9c435
        sha=9ca2fba9c435945757e3662b9f8c42bec003a2e14b4357ed5a6be11f57f86700
        program=scripts.run_tabfact_branches
        ;;
    *) exit 2 ;;
esac
[[ $# -eq 2 && ( "$2" == check || "$2" == run ) ]] || exit 2
export CUDA_VISIBLE_DEVICES="" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
echo "$sha  $folder.zip" | sha256sum -c -
"$py" -I -B - "$folder" <<'PY'
from pathlib import Path
import sys
import zipfile
root = Path(sys.argv[1])
with zipfile.ZipFile(root.with_suffix(".zip")) as bundle:
    files = set(bundle.namelist())
    for entry in files:
        if (root / entry).read_bytes() != bundle.read(entry):
            raise ValueError(entry)
    for subdir in ("scripts", "tableqa"):
        if any(p.relative_to(root).as_posix() not in files for p in (root / subdir).rglob("*.py")):
            raise ValueError("Unexpected source")
PY
if [[ "$2" == check ]]; then exit 0; fi
exec 9>>queue.lock
flock -n 9 || exit 75
(
    cd fresh-v1
    grep -Fxq '0 complete' attempt-*/terminal.txt
    sha256sum -c ../fresh-verified.sha256
    for ds in wikitq tabfact hitab fetaqa; do
        grep -Eq "^[0-9a-f]{64}  verified-$ds\.json$" ../fresh-verified.sha256
    done
)
grep -Fxq '0 complete' axis-dev-v1/attempt-*/terminal.txt
if [[ "$1" == branches ]]; then
    for prior in empty-path-cc38a04d3850 parallel-26c750275137 axis-support-033da35dc0d2; do
        grep -Fxq '0 complete' "$prior"/qa-attempt-*/terminal.txt
    done
fi
cd "$folder"
if grep -Fxq '0 complete' qa-attempt-*/terminal.txt 2>/dev/null; then
    echo "Already completed"
    exit 0
fi
gpu=$(nvidia-smi -i 0 --query-gpu=uuid --format=csv,noheader)
[[ "$gpu" == GPU-* && "$gpu" != *$'\n'* && "$gpu" != *,* ]] || exit 2
busy=$(nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader)
if grep -Fxq "$gpu" <<< "$busy"; then echo busy; exit 75; fi
read -r -a fields < /proc/$$/stat
attempt="qa-attempt-$$-${fields[21]}"
mkdir "$attempt"
echo "$$ ${fields[21]} $gpu" > "$attempt/launch.txt"
stage=initial
trap 'echo "$? $stage" > "$attempt/terminal.txt"' EXIT
export PYTHONPATH="$PWD"
for stage in answer score; do
    echo "$stage" > "$attempt/current.txt"
    if [[ "$stage" == answer ]]; then
        export CUDA_VISIBLE_DEVICES="$gpu"
    else
        export CUDA_VISIBLE_DEVICES=""
    fi
    "$py" -u -B -m "$program" . "$stage" > "$attempt/$stage.json" 2> "$attempt/$stage.log"
done
stage=complete

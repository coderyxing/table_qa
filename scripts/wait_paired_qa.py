"""绑定原训练PID和启动时钟，退出且验收通过后才接续独立评测。"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def ticks(pid):
    try:
        return Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()[19]
    except FileNotFoundError:
        return None


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--pid', type=int, required=True)
    p.add_argument('--start-ticks', required=True)
    args = p.parse_args(); root = args.root
    def status(state, **extra):
        dest = root/'evaluation/waiter-status.json'; temp = dest.with_suffix('.tmp')
        temp.write_text(json.dumps({'state': state, 'time': time.time(), **extra}))
        temp.replace(dest)
    status('waiting_for_original_training', pid=args.pid, start_ticks=args.start_ticks)
    try:
        while ticks(args.pid) == args.start_ticks:
            time.sleep(15)
        # PID被复用时不再等待新进程，但原训练必须真实成功完成。
        if json.loads((root/'training-status.json').read_text())['state'] != 'training_complete_not_evaluated':
            raise ValueError('Original training exited without completion; no automatic restart')
        status('waiting_for_gpu0')
        while subprocess.check_output(['nvidia-smi','--id=0','--query-compute-apps=pid',
                                      '--format=csv,noheader'], text=True).strip():
            time.sleep(15)
        status('verifying_training_and_evaluating')
        env = dict(os.environ, CUDA_VISIBLE_DEVICES='0')
        subprocess.run([sys.executable,'-B',str(root/'entry/evaluate_paired_qa.py'),'run',
            '--root',str(root),'--repair','/memory/tableqa/runs/accuracy-repair-goal-20261113',
            '--baseline','/memory/tableqa/runs/teacher-contract-v4-20261116/fetaqa'],
            env=env,check=True)
        status('evaluation_verified')
    except Exception as exc:
        status('failed', error=type(exc).__name__+': '+str(exc))
        raise


if __name__ == '__main__':
    main()

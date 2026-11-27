"""绑定原HiTab训练进程的评测接续器；不会启动或重启训练。

只在指定PID/启动时钟的原队列退出并通过实际训练审计后，串行运行
已冻结的32、64检查点开发评测。失败保存现场，不自动生成新变体。
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def live(pid,start):
    try:
        stat=(Path('/proc')/str(pid)/'stat').read_text()
    except FileNotFoundError:
        return False
    return int(stat.rsplit(')',1)[1].split()[19])==start


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True)
    p.add_argument('--training-pid',type=int,required=True);p.add_argument('--training-start',type=int,required=True)
    args=p.parse_args();root=args.root.resolve();entry=root/'evaluate_hitab_qa.py'
    source=root/'source-training-v1';inputs=json.loads((root/'evaluation/inputs.json').read_text())
    expected=inputs['entry_sha256'];path=root/'evaluation/queue-status.json'
    if path.exists():
        raise ValueError('Inspect existing evaluation waiter; never launch a duplicate')
    own_pid=os.getpid()
    own_start=int((Path('/proc')/str(own_pid)/'stat').read_text().rsplit(')',1)[1].split()[19])
    def status(phase):
        value={'phase':phase,'queue_pid':own_pid,'queue_start_ticks':own_start,
            'original_training_pid':args.training_pid,'original_training_start':args.training_start,
            'waiter_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'timestamp':time.time()}
        tmp=path.with_suffix('.json.tmp');tmp.write_text(json.dumps(value,indent=2));tmp.replace(path)
        print(json.dumps(value),flush=True)
    try:
        status('waiting_for_original_training')
        while live(args.training_pid,args.training_start):
            state=json.loads((root/'training-status.json').read_text())
            if state['phase']=='failed':
                raise ValueError('Original training failed; preserve checkpoint and logs')
            time.sleep(10)
        state=json.loads((root/'training-status.json').read_text())
        if (state['queue_pid']!=args.training_pid or state['queue_start_ticks']!=args.training_start
            or state['phase']!='training_verified'):
            raise ValueError('Original queue exited without a matching verified terminal state')
        audit=json.loads((root/'training-audit.json').read_text())
        if audit.get('passed') is not True:
            raise ValueError('Actual training audit is not passed')
        status('waiting_for_available_gpu')
        while subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip():
            time.sleep(10)
        environment=dict(os.environ,CUDA_VISIBLE_DEVICES='0',PYTHONPATH=str(source))
        for phase,extra in [('checkpoint32',['infer','--checkpoint','32']),
                            ('checkpoint64',['infer','--checkpoint','64']),('verify',['verify'])]:
            if hashlib.sha256(entry.read_bytes()).hexdigest()!=expected:
                raise ValueError('Frozen evaluation entry changed')
            status(phase)
            with (root/'evaluation'/(phase+'.log')).open('w') as log:
                subprocess.run([sys.executable,str(entry),*extra,'--root',str(root)],cwd=source,
                               env=environment,stdout=log,stderr=subprocess.STDOUT,check=True)
        status('development_verified')
    except Exception:
        status('failed')
        raise


if __name__=='__main__':main()

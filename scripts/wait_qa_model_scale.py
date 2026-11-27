"""等待固定下载进程；完整校验和CPU冻结成功后才启动一次7B试训。"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def ticks(pid):
    try:
        return Path(f'/proc/{pid}/stat').read_text().rsplit(')',1)[1].split()[19]
    except FileNotFoundError:
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['root','anchor','model','download','evaluation','repair']:
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--pid',type=int,required=True)
    parser.add_argument('--start-ticks',required=True)
    args = parser.parse_args()
    root = args.root
    protocol = json.loads((root/'queue-protocol.json').read_text())

    def status(state, **extra):
        path = root/'queue-status.json'; tmp = path.with_suffix('.tmp')
        tmp.write_text(json.dumps({'state':state,'time':time.time(),**extra}))
        tmp.replace(path)

    def verify_entries():
        for name, expected in protocol['files'].items():
            if hashlib.sha256((root/name).read_bytes()).hexdigest() != expected:
                raise ValueError('Frozen queue input changed: '+name)
        if protocol['download_pid'] != args.pid or protocol['download_start_ticks'] != args.start_ticks:
            raise ValueError('Download process binding differs')

    try:
        verify_entries()
        status('waiting_for_verified_model',pid=args.pid,start_ticks=args.start_ticks)
        while True:
            state = json.loads((args.download/'download-status.json').read_text())['state']
            if state == 'model_verified_not_trained':
                break
            if state == 'failed' or ticks(args.pid) != args.start_ticks:
                raise ValueError('Original download failed or exited; no automatic restart')
            time.sleep(15)
        verify_entries()
        command = [sys.executable,'-B',str(root/'entry/run_qa_model_scale.py')]
        for name in ['root','anchor','model','download','evaluation','repair']:
            command.extend(['--'+name,str(getattr(args,name))])
        status('cpu_preflight_and_freeze')
        subprocess.run(command[:3]+['freeze']+command[3:],check=True)
        status('waiting_for_gpu0')
        while subprocess.check_output(['nvidia-smi','--id=0','--query-compute-apps=pid',
                                      '--format=csv,noheader'],text=True).strip():
            time.sleep(15)
        verify_entries()
        status('training_then_fixed_development_evaluation')
        subprocess.run(command[:3]+['run']+command[3:],check=True,
                       env=dict(os.environ,CUDA_VISIBLE_DEVICES='0'))
        status('development_verified')
    except Exception as exc:
        status('failed',error=repr(exc))
        raise


if __name__ == '__main__':
    main()

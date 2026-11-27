"""等待指定7B开发队列成功验收并释放GPU，再运行已冻结的独立确认。"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from scripts import run_accuracy_study as library


def ticks(pid):
    try:
        return Path(f'/proc/{pid}/stat').read_text().rsplit(')',1)[1].split()[19]
    except FileNotFoundError:
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['root','questions','runs','official','predecessor']:
        parser.add_argument('--'+name,type=Path,required=True)
    args = parser.parse_args(); root = args.root
    protocol = json.loads((root/'queue-protocol.json').read_text())
    pid, start = protocol['predecessor_pid'], protocol['predecessor_start_ticks']

    def verify():
        if str(args.predecessor) != protocol['predecessor']:
            raise ValueError('Predecessor directory changed')
        for name, expected in protocol['files'].items():
            if hashlib.sha256((root/name).read_bytes()).hexdigest() != expected:
                raise ValueError('Frozen confirmation input changed: '+name)

    def status(state, **extra):
        path = root/'queue-status.json'; tmp = path.with_suffix('.tmp')
        tmp.write_text(json.dumps({'state':state,'time':time.time(),**extra}))
        tmp.replace(path)

    try:
        verify()
        status('waiting_for_verified_7b_development',pid=pid,start_ticks=start)
        while True:
            state = json.loads((args.predecessor/'queue-status.json').read_text())['state']
            if state == 'development_verified':
                if not json.loads((args.predecessor/'report.json').read_text())['passed']:
                    raise ValueError('Predecessor verification report failed')
                break
            if state == 'failed' or ticks(pid) != start:
                raise ValueError('Original predecessor failed/exited; no restart')
            time.sleep(15)
        status('waiting_for_both_gpus')
        while subprocess.check_output(['nvidia-smi','--query-compute-apps=pid',
                                      '--format=csv,noheader'],text=True).strip():
            time.sleep(15)
        verify()
        command = [sys.executable,'-B',str(root/'entry/run_independent_confirmation.py')]
        for name in ['root','questions','runs','official']:
            command.extend(['--'+name,str(getattr(args,name))])
        for phase in ['plan','qa','verify']:
            status('confirmation_'+phase)
            env = dict(os.environ)
            env.pop('CUDA_VISIBLE_DEVICES',None)
            if phase == 'qa':
                env['CUDA_VISIBLE_DEVICES'] = '0'
            # 旧官方判分函数通过相对路径启动scripts/evaluate_wtq_official.py。
            # 子进程须显式进入所绑定的冻结库，不能依赖SSH登录目录。
            subprocess.run(command[:3]+[phase]+command[3:],env=env,check=True,
                           cwd=Path(library.__file__).resolve().parents[1])
            verify()
        status('independent_confirmation_verified')
    except Exception as exc:
        status('failed',error=repr(exc))
        raise


if __name__ == '__main__':
    main()

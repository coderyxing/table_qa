"""等待固定推理进程结束后接续官方答案B0；不依赖SSH连接持续在线。

以PID和/proc启动时钟联合识别进程，防止PID重用误判。只有前序终态成功且
GPU确实空闲才开始单卡训练；每个等待间隔30秒，不创建App定时自动化。
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def start_ticks(pid):
    """Linux进程名可能含空格或括号，先越过最后一个右括号再取starttime。"""
    try:return Path(f'/proc/{pid}/stat').read_text().rsplit(')',1)[1].split()[19]
    except FileNotFoundError:return None


def save(path,data):
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(data,indent=2));tmp.replace(path)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repair',type=Path,required=True);p.add_argument('--root',type=Path,required=True)
    p.add_argument('--entry',type=Path,required=True);p.add_argument('--official',type=Path,required=True)
    args=p.parse_args();pid=int((args.repair/'queue.pid').read_text());ticks=start_ticks(pid)
    initial=json.loads((args.repair/'queue-status.json').read_text())
    if initial['state']=='repair_screen_and_confirmation_complete':ticks=None
    elif ticks is not None:
        command=Path(f'/proc/{pid}/cmdline').read_bytes().replace(b'\0',b' ').decode()
        if str(args.repair/'source/scripts/run_accuracy_repair_queue.sh') not in command:
            raise RuntimeError('PID belongs to another process; inspect predecessor manually')
    save(args.root/'waiter-binding.json',{'pid':pid,'start_ticks':ticks,'entry':str(args.entry)})
    while ticks is not None and start_ticks(pid)==ticks:
        save(args.root/'workflow-status.json',{'state':'waiting_for_repair_inference','pid':pid,'time':time.time()})
        time.sleep(30)
    state=json.loads((args.repair/'queue-status.json').read_text())
    if state['state']!='repair_screen_and_confirmation_complete':
        save(args.root/'workflow-status.json',{'state':'predecessor_failed','predecessor':state});return
    busy=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
    while busy:
        save(args.root/'workflow-status.json',{'state':'waiting_for_gpu','pids':busy,'time':time.time()})
        time.sleep(30)
        busy=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
    env=dict(os.environ,CUDA_VISIBLE_DEVICES='0',MKL_THREADING_LAYER='GNU',
             PYTHONPATH=str(args.repair/'source'),TOKENIZERS_PARALLELISM='false')
    save(args.root/'workflow-status.json',{'state':'training_and_evaluating_official_qa','time':time.time()})
    with (args.root/'training-queue.log').open('w') as log:
        code=subprocess.call([sys.executable,str(args.entry),'run','--root',str(args.root),
              '--official',str(args.official)],env=env,cwd=args.repair/'source',stdout=log,stderr=subprocess.STDOUT)
    save(args.root/'workflow-status.json',{'state':'official_qa_complete' if code==0 else 'official_qa_failed',
         'exit_code':code,'time':time.time()})


if __name__=='__main__':main()

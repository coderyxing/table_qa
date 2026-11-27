"""核查图中2D-TPE公开BLEU脚本与本项目指标的差异，禁止作为正式提分。

公开eval_fetaqa.py将字符串直接传给NLTK（字符序列），且main传入的预测／
参考方向与标准相反。本脚本只复现这两个数学口径用于兼容诊断；不跳过失败，
也不把兼容分数当成SacreBLEU。不能据此断言论文实际使用了当前公开版本。
"""
import argparse
import json
from pathlib import Path

from tableqa.data import read_jsonl,digest
from tableqa.reporting import freeform_metrics,freeform_texts


def compatibility_bleu(predictions,references):
    """严格复现公开计算的字符串序列与反向参数；返回0–100诊断值。"""
    from nltk.translate.bleu_score import sentence_bleu,SmoothingFunction
    smooth=SmoothingFunction().method1
    values=[sentence_bleu(references=[p],hypothesis=r,smoothing_function=smooth,
                          weights=(.25,.25,.25,.25)) for p,r in zip(predictions,references)]
    return sum(values)/len(values)*100


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    if args.output.exists():raise ValueError('Use a new metric-audit file')
    result={'diagnostic_only':True,'main_metric_unchanged':'SacreBLEU corpus, standard ref/hyp direction',
      'upstream_file':'https://github.com/JinaLeejnl/2D-TPE/blob/main/eval_scripts/eval_fetaqa.py',
      'upstream_git_blob_sha':'e343e25b97a6e02ddeec33a62d4064ba56bc954a',
      'not_a_paper_reproduction':True,'groups':{}}
    for phase in ['development','confirmation','training']:
        root=args.root/phase/'fetaqa'
        if not root.exists():continue
        samples=read_jsonl(root/'samples.jsonl')
        for variant in ['baseline','A','AB','ABC','direct']:
            path=root/variant/'predictions.jsonl'
            if not path.exists():continue
            preds=read_jsonl(path);aligned=freeform_texts(preds,samples)
            # 上游strip是字符集合而非后缀删除。本实验答案没有EOS标记；仍独立记录变动数。
            hypotheses=aligned['hypotheses'];clean=[s.strip('</s>') for s in hypotheses]
            result['groups'][phase+'/'+variant]={
                'n':len(samples),'standard':freeform_metrics(preds,samples),
                'legacy_char_reversed_sentence_bleu':compatibility_bleu(clean,aligned['references']),
                'legacy_strip_changed_answers':sum(a!=b for a,b in zip(hypotheses,clean)),
                'predictions_hash':digest(preds),'failures_in_denominator':True}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':main()

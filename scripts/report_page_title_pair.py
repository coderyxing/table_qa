"""标题候选复用已修复的真实验收契约；两组完成重放后才报告配对结果。"""
import argparse
import json
from pathlib import Path
from scripts.report_relative_row_pair import report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(report(args.root.resolve(),candidate_arm='title'),ensure_ascii=False))

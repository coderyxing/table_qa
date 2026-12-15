"""新首次投影契约的完整终态统计，不能将旧节点终态冒充本方法成功。"""
import argparse
import json
from pathlib import Path
from scripts.report_hitab_nodes import report

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    result = report(parser.parse_args().root, protected_metadata=True)
    print(json.dumps({'accuracy': result['accuracy'], 'paired': result['paired'],
                      'actual_attempts': result['actual_attempts']}, ensure_ascii=False))

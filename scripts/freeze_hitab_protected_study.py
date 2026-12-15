"""冻结已独立实核的首次投影保护方法，不允许借用旧节点方法凭证。"""
import argparse
from pathlib import Path
from scripts.freeze_hitab_node_study import freeze

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preflight', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    freeze(args.preflight, args.output, protected_metadata=True)

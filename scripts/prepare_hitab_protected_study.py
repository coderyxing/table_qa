"""保护首次投影元数据的新train100 CPU预检；排除既有节点研究表。"""
import argparse
from pathlib import Path
from scripts.prepare_hitab_node_study import preflight

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    preflight(parser.parse_args().output, protected_metadata=True)

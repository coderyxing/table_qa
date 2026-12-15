"""新元数据契约真实批量入口与两实际tokenizer独立CPU复核。"""
import argparse
from pathlib import Path
from scripts.verify_hitab_node_preflight import verify

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    verify(parser.parse_args().root, protected_metadata=True)

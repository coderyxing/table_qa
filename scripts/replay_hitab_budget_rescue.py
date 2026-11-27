"""以旧HiTab真实轨迹对应的冻结依赖重放新策略，不覆盖任何历史源码。

旧/新core错误文字已不同；必须使用历史依赖，不能改异常文本去伪装重放。
本入口只从当前树加载新增路由和审计文件，其他模块均从验签旧快照导入。
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import runpy
import sys


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, default=Path('.'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args();workspace = args.workspace.resolve();output = args.output.resolve()
    source = workspace/'runs/hitab-teacher-context-v3-20261118/final-verified/source'
    manifest = json.loads((source/'source-manifest.json').read_text(encoding='utf-8'))
    for relative, expected in manifest.items():
        if hashlib.sha256((source/relative).read_bytes()).hexdigest() != expected:
            raise ValueError('Historical source differs: '+relative)
    sys.path.insert(0, str(source))
    spec = importlib.util.spec_from_file_location('tableqa.budget_rescue', workspace/'tableqa/budget_rescue.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module;spec.loader.exec_module(module)
    sys.argv = ['audit_hitab_budget_rescue', '--workspace', str(workspace), '--output', str(output)]
    runpy.run_path(str(workspace/'scripts/audit_hitab_budget_rescue.py'), run_name='__main__')
    report = {'historical_source_files_verified': len(manifest), 'new_sources': {
        name: hashlib.sha256((workspace/name).read_bytes()).hexdigest() for name in
        ('tableqa/budget_rescue.py', 'scripts/audit_hitab_budget_rescue.py', 'scripts/replay_hitab_budget_rescue.py')},
        'new_model_calls': 0}
    (output/'replay-source-verification.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')

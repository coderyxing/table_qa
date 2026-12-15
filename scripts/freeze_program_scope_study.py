"""固定本版新train100的程序范围研究，绑定登记文档及共享修复CPU证明。"""
import argparse
from pathlib import Path
import shutil

from scripts.run_component_train_pilot import load,save,require,sha
from scripts.run_role_train_study import freeze,bootstrap
from tableqa.data import digest

SEED='role-program-scopes-fresh-tabfact-train-20261202'


def prepare(workspace,root,*,cpu=None):
    sources=workspace/'runs/p0-program-scope-training-sources-20261202'
    cpu=cpu or workspace/'runs/p0-program-scope-training-preflight-v2-20261202'
    registration=workspace/'docs/p0-program-scope-train-protocol-20261202.md'
    require(not root.exists(),'Preserve any existing program-scope study')
    require(load(sources/'report.json')['selection']['seed']==SEED,'Wrong new source selection')
    require(registration.is_file(),'Output-before registration required')
    freeze(workspace,root,sources=sources,cpu=cpu,protocol='derived_scopes')
    shutil.copyfile(registration,root/'registration.md')
    protocol=load(root/'protocol.json');protocol.pop('protocol_hash')
    protocol['inputs']['registration.md']=sha(root/'registration.md')
    protocol.update(study='program-scope-fresh-train100-feasibility-v1',same_source_baseline=False,
                    weak_trace_upper_bound_gate=.7,semantic_review_required=True)
    save(root/'protocol.json',{**protocol,'protocol_hash':digest(protocol)})
    # 验证实际冻结源码，不能用工作区bootstrap验证另一份source根目录。
    return protocol


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--cpu',type=Path)
    args=parser.parse_args();prepare(Path(__file__).resolve().parents[1],args.root.resolve(),cpu=args.cpu)

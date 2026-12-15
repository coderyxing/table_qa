"""当前选定研究入口：公共计划后直接用表格／程序模板回答，不调用模型摘要。

prepare与answer分进程运行，分别使用原对照中的32B和3B，避免混淆模型容量。
默认使用各数据集已保留的3B适配器；旧active_method.json仍可显式复现历史未微调对照。
"""
import argparse
from dataclasses import asdict
import json
from copy import deepcopy
import hashlib
from pathlib import Path

from tableqa.data import digest,read_jsonl,write_jsonl
from tableqa.experiments import settings
from tableqa.models import make_model
from tableqa.operation_language import FOUR_TYPES
from tableqa.representation import answer_arm
from tableqa.row_abstracts import CallLedger,predict_row_qa

RETAINED = 'retained-task-adapters-v1'


def retained(policy):
    """仅识别明确版本，不把拼错的方法名默认为新的采用配置。"""
    method=policy.get('method','selected-representation-v1')
    if method not in {'selected-representation-v1',RETAINED}:
        raise ValueError('Unknown selected pipeline method')
    return method==RETAINED


def model_config_for(sample,phase,policy):
    """QA权重只按数据集选择，绝不按答案/题目内容选择模型。"""
    selected_arm(sample,policy)
    if phase=='prepare':return deepcopy(policy['teacher_model'])
    if phase!='answer':raise ValueError('Unknown phase')
    if retained(policy):
        if sample['dataset'] not in policy.get('qa_models',{}):
            raise ValueError('Missing retained QA model for '+sample['dataset'])
        value=policy['qa_models'][sample['dataset']]
        if not value.get('adapter'):raise ValueError('Retained QA requires its dataset adapter')
        return deepcopy(value)
    return deepcopy(policy['qa_model'])


def verify_qa_adapter(sample,policy):
    """两文件联合hash与历史已验收权重匹配，防止同路径被新训练覆盖。"""
    if not retained(policy):return None
    model=model_config_for(sample,'answer',policy);root=Path(model['adapter'])
    expected=policy.get('qa_adapter_hashes',{}).get(sample['dataset'])
    if not isinstance(expected,str):raise ValueError('Missing retained adapter identity')
    actual={}
    for name in ('adapter_config.json','adapter_model.safetensors'):
        value=hashlib.sha256()
        with (root/name).open('rb') as stream:
            for chunk in iter(lambda:stream.read(8*1024*1024),b''):value.update(chunk)
        actual[name]=value.hexdigest()
    identity=digest(actual)
    if identity!=expected:raise ValueError('Retained QA adapter changed: '+sample['dataset'])
    return identity


def prepare_selected(sample,model,cfg,policy):
    """新默认走已采用的R2/HiTab管线，旧策略继续走原表示对照。"""
    selected_arm(sample,policy)
    if retained(policy):
        if sample['dataset']=='hitab':
            from tableqa.hitab_pipeline import prepare
            return prepare(sample,model,cfg)
        from tableqa.accuracy_repair import prepare
        return prepare(sample,model,cfg,'R2')
    return predict_row_qa(sample,model,cfg,preparation_only=True)


def selected_arm(sample,policy):
    """只允许确定性的两种读出；未知数据集显式报错，禁止静默启用模型摘要。"""
    if policy.get('model_summary_enabled') is not False:
        raise ValueError('Selected workflow requires model summaries disabled')
    arm=policy['representations'][sample['dataset']]
    if arm not in {'table','template'}:raise ValueError('Only table/template may be selected')
    if retained(policy):
        expected={'wikitq':'template','tabfact':'template','fetaqa':'table','hitab':'table'}
        if policy.get('operation_protocol')!=FOUR_TYPES or arm!=expected[sample['dataset']]:
            raise ValueError('Retained pipeline protocol/representation differs')
    return arm


def answer_selected(sample,preparation,model,cfg,policy):
    """复用实测控制组的原消息和计时逻辑；不生成、不校验模型行级描述。"""
    arm=selected_arm(sample,policy)
    if retained(policy):
        if sample['dataset']=='hitab':
            from tableqa.hitab_pipeline import answer
            result=answer(sample,preparation,model,cfg)
        else:
            from tableqa.accuracy_repair import answer
            result=answer(sample,preparation,model,cfg,'R2')
        result.update(study=RETAINED,model_summary_enabled=False,active_policy_hash=digest(policy))
        return result
    empty=CallLedger(None).metrics
    empty['total_seconds']=0.
    unused={'status':'disabled','descriptions':[],'failure':None,'metrics':empty,'generation_trace':[]}
    result=answer_arm(sample,preparation,unused,arm,model,cfg)
    result.update(study='selected-representation-v1',model_summary_enabled=False,
                  active_policy_hash=digest(policy))
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=['prepare','answer'])
    parser.add_argument('--samples',required=True)
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--prepared',type=Path)
    parser.add_argument('--policy',type=Path,default=Path(__file__).resolve().parents[1]/'configs/retained_method_20261123.json')
    parser.add_argument('--literature-candidate', action='store_true')
    parser.add_argument('--comparison-scopes', type=Path,
                        help='JSON object keyed by TabFact sample ID, with row_ids, columns, measure and extreme')
    args=parser.parse_args()
    if args.output.exists():raise ValueError('Preserve previous output; choose a new path')
    policy=json.loads(args.policy.read_text(encoding='utf-8'))
    declarations = {}
    if args.literature_candidate:
        if not retained(policy):
            raise ValueError('The literature candidate requires the retained pipeline')
        from tableqa.evidence_scope import ComparisonScope
        from tableqa.paper_candidates import answer_candidate, plan_wikitq
        if args.comparison_scopes is not None:
            declarations = json.loads(args.comparison_scopes.read_text(encoding='utf-8'))
    elif args.comparison_scopes is not None:
        raise ValueError('Comparison scopes require --literature-candidate')
    samples=read_jsonl(args.samples)
    if not samples:raise ValueError('Nonempty samples required')
    if len({(s['dataset'],s['id']) for s in samples})!=len(samples):raise ValueError('Duplicate samples')
    for sample in samples:selected_arm(sample,policy)
    adapter_checks={}
    if retained(policy):
        for sample in samples:
            if sample['dataset'] not in adapter_checks:
                adapter_checks[sample['dataset']]=verify_qa_adapter(sample,policy)
    cfg=settings('A4',operation_protocol=FOUR_TYPES,compact=True,max_repairs=1)
    lookup={}
    if args.phase=='answer':
        if args.prepared is None:raise ValueError('answer requires --prepared')
        records=read_jsonl(args.prepared)
        lookup={(r['dataset'],r['id']):r for r in records}
        if len(lookup)!=len(records) or set(lookup)!={(s['dataset'],s['id']) for s in samples}:
            raise ValueError('Exact preparation coverage required, including failures')
        for s in samples:
            p=lookup[(s['dataset'],s['id'])]
            if (p['sample_hash']!=digest(s) or p['policy_hash']!=digest(policy)
                    or p.get('settings_hash')!=digest(asdict(cfg))):
                raise ValueError('Source or policy changed')
            expected = bool(args.literature_candidate and s['dataset'] == 'wikitq')
            if p.get('literature_plan', False) != expected:
                raise ValueError('WikiTQ preparation mode does not match the requested candidate')
    model=None;loaded_identity=None;used_models={};outputs=[]
    for sample in samples:
        model_cfg=model_config_for(sample,args.phase,policy)
        identity=digest(model_cfg)
        if identity!=loaded_identity:
            # 阶段分进程；回答阶段按数据集切换适配器，不把同一LoRA混用于四集。
            if model is not None:
                del model
                import gc
                gc.collect()
            model=make_model(model_cfg);loaded_identity=identity
        used_models[sample['dataset']]=model_cfg
        if args.phase=='prepare':
            use_hints = args.literature_candidate and sample['dataset'] == 'wikitq'
            p = plan_wikitq(sample, model, cfg) if use_hints else prepare_selected(sample,model,cfg,policy)
            row={'dataset':sample['dataset'],'id':sample['id'],'sample_hash':digest(sample),
                 'policy_hash':digest(policy),'settings_hash':digest(asdict(cfg)),'preparation':p}
            if use_hints:
                row['literature_plan'] = True
        else:
            prep = lookup[(sample['dataset'],sample['id'])]['preparation']
            if args.literature_candidate:
                declaration = declarations.get(sample['id']) if sample['dataset'] == 'tabfact' else None
                if declaration is None:
                    row = answer_candidate(sample, prep, model, cfg)
                else:
                    scope = ComparisonScope(tuple(declaration['row_ids']), tuple(declaration['columns']))
                    row = answer_candidate(sample, prep, model, cfg, scope=scope,
                                           measure=declaration['measure'], extreme=declaration['extreme'])
            else:
                row=answer_selected(sample,prep,model,cfg,policy)
        outputs.append(row);write_jsonl(args.output,outputs)
        print(json.dumps({'completed':len(outputs),'planned':len(samples),'dataset':sample['dataset'],'id':sample['id']}),flush=True)
    meta={'policy':policy,'phase':args.phase,'settings':asdict(cfg),'samples_hash':digest(samples),
          'model_config':model_cfg if len({digest(v) for v in used_models.values()})==1 else None,
          'model_configs_by_dataset':used_models,'qa_adapter_checks':adapter_checks,
          'training_approved':False,'n':len(outputs)}
    if args.literature_candidate:
        meta.update(candidate='literature-evidence-v1', comparison_scopes_hash=digest(declarations))
    args.output.with_suffix(args.output.suffix+'.meta.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':main()

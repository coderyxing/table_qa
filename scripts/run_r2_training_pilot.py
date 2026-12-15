"""R2及显式行ID候选的train百题验收采集，不训练权重或自动扩大。"""
import argparse
import gc
from pathlib import Path
import subprocess
from collections import Counter
from dataclasses import replace

from tableqa.accuracy_repair import prepare, answer
from tableqa.data import digest, write_jsonl
from tableqa.models import make_model
from scripts.run_accuracy_study import cfg
from scripts.run_fixed_context_qa import load, save, sha, require
from scripts.run_component_train_pilot import TokenAuditedModel
from scripts.verify_representation_study import Recorded, stable_equal, trace_equal, metric_equal


def inputs(root):
    p, samples = load(root/'proposal.json'), load(root/'samples.json')
    body = dict(p);expected = body.pop('proposal_hash')
    require(digest(body) == expected and digest(samples) == p['samples_hash'], 'Frozen train pilot differs')
    is_hitab=p['method'] in {'hitab-schema-three-arm-train-pilot-v1','hitab-schema-independent-validation-v1','hitab-left-node-train-study-v1','hitab-protected-projection-train-study-v1'}
    evaluation_only=p['method']=='hitab-schema-independent-validation-v1'
    require((set(p['groups'])=={'hitab'} if is_hitab else set(p['groups']) <= {'wikitq', 'tabfact'} and p['groups']),
            'Only explicitly registered isolated train datasets supported')
    require(Counter(s['dataset'] for s in samples) == {ds:100 for ds in p['groups']}
            and all(s['split'] == ('validation' if evaluation_only else 'train') for s in samples),
            'Exactly100 sources from the explicitly registered split required')
    call_cap = attempt_limit(p)
    if is_hitab:
        from tableqa.hitab_schema_first import source_hash
        prepare_one,answer_one,settings=pipeline(p,root)
        from tableqa.hitab_pipeline import identity as base_identity
        from tableqa.hitab_schema_first import identity as schema_identity
        if p['method'] in {'hitab-left-node-train-study-v1','hitab-protected-projection-train-study-v1'}:
            if p['method']=='hitab-protected-projection-train-study-v1':
                from tableqa.hitab_protected_pipeline import identity as node_identity
            else:
                from tableqa.hitab_node_pipeline import identity as node_identity
            expected=schema_identity(settings) if p['variant']=='selected' else node_identity(settings,p['variant'])
        else:expected=base_identity(settings) if p['variant']=='original' else schema_identity(settings,p['variant'])
        require(p['strategy_spec']==expected,'HiTab strategy identity changed')
        for sample in samples:source_hash(sample)
    if p['method']=='tabfact-reflexion-fewshot-train-pilot-v1':
        _,_,strategy_cfg=pipeline(p,root)
        require(set(p['groups'])=={'tabfact'},'Initial reflexion study is TabFact-only')
        call_cap=strategy_cfg.max_repairs+2
    require(p['max_new_calls'] == call_cap*len(samples), 'Shared call budget differs')
    require(set(p['models']['qa']) == set(p['groups'])
            and len({v['model'] for v in p['models']['qa'].values()}) == 1, 'Isolated QA model configs differ')
    source = Path(__file__).resolve().parents[1];manifest = load(root/'source/source-manifest.json')
    require(digest(manifest) == p['source_manifest_hash'], 'Source manifest differs')
    for name, expected in manifest.items():
        require(sha(source/name) == expected, 'Executed source differs: '+name)
    if p['method']=='wikitq-page-title-train-pilot-v1':
        from tableqa.wikitq_context import load_title
        metadata,registry,_=page_title_context(p,root)
        for sample in samples:load_title(sample,metadata,registry)
    return p, samples


def page_title_context(proposal, root):
    """标题缓存局限于本组冻结目录，注册表每次使用前检查，不依赖可变共享缓存。"""
    require(root is not None and set(proposal['groups'])=={'wikitq'}, 'Explicit Wiki title root required')
    root=Path(root).resolve();config=proposal['page_title_context']
    require(set(config)=={'metadata_root','registry','registry_sha256'},'Unknown page-title context settings')
    paths=[]
    for key in ('metadata_root','registry'):
        rel=Path(config[key]);path=(root/rel).resolve()
        require(not rel.is_absolute() and path.is_relative_to(root),'Title context escapes frozen arm root')
        paths.append(path)
    require(sha(paths[1])==config['registry_sha256'],'Official title registry changed')
    return paths[0],load(paths[1]),paths[1]


def pipeline(proposal, root=None):
    """每个冻结目录只选一种协议，不在采集过程中改提示或根据答案换路。"""
    if proposal['method']=='hitab-protected-projection-train-study-v1':
        require(set(proposal['groups'])=={'hitab'},'Protected projection study must be isolated')
        variant=proposal['variant']
        if variant=='selected':
            from tableqa.hitab_schema_first import prepare as hp,answer as ha
            return hp,ha,cfg()
        require(variant in {'catalog_only','nodes'},'Unknown protected projection arm')
        from tableqa.hitab_protected_pipeline import prepare as hp,answer as ha
        return (lambda s,m,c:hp(s,m,c,variant),lambda s,p,m,c:ha(s,p,m,c,variant),cfg())
    if proposal['method']=='hitab-left-node-train-study-v1':
        require(set(proposal['groups'])=={'hitab'},'HiTab node study must be isolated')
        variant=proposal['variant']
        if variant=='selected':
            from tableqa.hitab_schema_first import prepare as hp,answer as ha
            return hp,ha,cfg()
        require(variant in {'catalog_only','nodes'},'Unknown node-study arm')
        from tableqa.hitab_node_pipeline import prepare as hp,answer as ha
        return (lambda s,m,c:hp(s,m,c,variant),lambda s,p,m,c:ha(s,p,m,c,variant),cfg())
    if proposal['method'] in {'hitab-schema-three-arm-train-pilot-v1','hitab-schema-independent-validation-v1'}:
        variant=proposal['variant']
        require(set(proposal['groups'])=={'hitab'},'HiTab study must be isolated')
        if proposal['method']=='hitab-schema-independent-validation-v1':
            require(variant in {'original','selected'},'Only preselected candidate and baseline may use validation')
        if variant=='original':
            from tableqa.hitab_pipeline import prepare as hp,answer as ha
            return hp,ha,cfg()
        require(variant in {'all_columns','selected'},'Unknown HiTab arm')
        from tableqa.hitab_schema_first import prepare as hp,answer as ha
        return (lambda s,m,c:hp(s,m,c,variant),lambda s,p,m,c:ha(s,p,m,c,variant),cfg())
    if proposal['method'] == 'r2-real-train-pilot-v1':
        return (lambda s,m,c: prepare(s,m,c,'R2'), lambda s,p,m,c: answer(s,p,m,c,'R2'), cfg())
    if proposal['method'] == 'explicit-rows-train-pilot-v1':
        from tableqa.explicit_rows import prepare as row_prepare, answer as row_answer
        from tableqa.operation_language import FOUR_TYPES_ROW_IDS
        return row_prepare, row_answer, replace(cfg(), operation_protocol=FOUR_TYPES_ROW_IDS)
    if proposal['method'] == 'comparison-scope-train-pilot-v1':
        from tableqa.comparison_scope import prepare as scope_prepare, answer as scope_answer
        return scope_prepare, scope_answer, cfg()
    if proposal['method'] == 'relative-rows-train-pilot-v1':
        from tableqa.relative_rows import prepare as relative_prepare, answer as relative_answer
        from tableqa.operation_language import FOUR_TYPES_RELATIVE
        return relative_prepare, relative_answer, replace(cfg(), operation_protocol=FOUR_TYPES_RELATIVE)
    if proposal['method'] == 'numeric-view-train-pilot-v1':
        from tableqa.numeric_view_pipeline import prepare as numeric_prepare, answer as numeric_answer
        from tableqa.operation_language import FOUR_TYPES_NUMERIC
        return numeric_prepare, numeric_answer, replace(cfg(), operation_protocol=FOUR_TYPES_NUMERIC)
    if proposal['method']=='tabfact-reflexion-fewshot-train-pilot-v1':
        from tableqa.tabfact_reflexion import prepare as strategy_prepare, answer as strategy_answer, configuration
        variant=proposal['variant'];settings=configuration(cfg(),variant)
        return (lambda s,m,c:strategy_prepare(s,m,c,variant),
                lambda s,p,m,c:strategy_answer(s,p,m,c,variant),settings)
    if proposal['method']=='wikitq-page-title-train-pilot-v1':
        from tableqa.wikitq_context import prepare as title_prepare, answer as title_answer, metadata_path
        metadata,registry,registry_path=page_title_context(proposal,root)
        def raw(sample):
            require(sha(registry_path)==proposal['page_title_context']['registry_sha256'],'Title registry changed during execution')
            path=(metadata/metadata_path(sample['table_id'])).resolve()
            require(path.is_relative_to(metadata),'Title metadata escapes cache')
            return path.read_bytes()
        return (lambda s,m,c:title_prepare(s,m,c,raw(s),registry),
                lambda s,p,m,c:title_answer(s,p,m,c,raw(s),registry),cfg())
    raise ValueError('Unknown frozen train-pilot method')


def attempt_limit(proposal):
    """新增两轮规划的名额显式登记，旧方法预算绝不被顺带放宽。"""
    if proposal['method'] in {'hitab-left-node-train-study-v1','hitab-protected-projection-train-study-v1'}:
        require(proposal['variant'] in {'selected','catalog_only','nodes'},'Unknown node-study arm')
        return 4
    if proposal['method'] in {'hitab-schema-three-arm-train-pilot-v1','hitab-schema-independent-validation-v1'}:
        require(proposal['variant'] in {'original','all_columns','selected'},'Unknown HiTab arm')
        return 3 if proposal['variant']=='original' else 4
    if proposal['method']=='tabfact-reflexion-fewshot-train-pilot-v1':
        return pipeline(proposal)[2].max_repairs+2
    return 3


def run(root):
    p, samples = inputs(root);approval = load(root/'authorization.json')
    prepare_one, answer_one, settings = pipeline(p,root)
    require(approval.get('approved') is True and approval.get('proposal_hash') == p['proposal_hash'], 'Authorization differs')
    require(not (root/'results').exists(), 'Do not restart an existing pilot')
    require(not subprocess.check_output(['nvidia-smi', '--query-compute-apps=pid', '--format=csv,noheader'], text=True).strip(), 'GPU occupied')
    for role in ('teacher', 'qa'):
        base = p['models']['teacher']['model'] if role == 'teacher' else next(iter(p['models']['qa'].values()))['model']
        for name, expected in p['model_files'][role].items():
            require(sha(Path(base)/name) == expected, 'Model identity differs: '+name)
    for ds, config in p['models']['qa'].items():
        h = {n: sha(Path(config['adapter'])/n) for n in ('adapter_config.json', 'adapter_model.safetensors')}
        require(digest(h) == p['adapter_identities'][ds], 'QA adapter differs: '+ds)
    teacher = TokenAuditedModel(make_model(p['models']['teacher']))
    (root/'results').mkdir()
    for ds in p['groups']:
        qa = TokenAuditedModel(make_model(p['models']['qa'][ds]))
        for i, sample in enumerate(samples):
            if sample['dataset'] != ds:
                continue
            plan = prepare_one(sample, teacher, settings)
            pred = answer_one(sample, plan, qa, settings)
            require(len(plan['generation_trace'])+len(pred['generation_trace']) <= attempt_limit(p), 'Shared repair budget exceeded')
            save(root/'results'/f'{i:03d}.json', {'sample_hash': digest(sample), 'preparation': plan, 'prediction': pred})
            save(root/'queue-status.json', {'phase': 'collecting_train_pilot', 'dataset': ds, 'completed': i+1, 'n': len(samples)})
        del qa;gc.collect()
        import torch
        torch.cuda.empty_cache()
    save(root/'queue-status.json', {'phase': 'collection_complete_pending_replay'})


def verify(root, official):
    from transformers import AutoTokenizer
    from tableqa.models import first_object_end
    p, samples = inputs(root)
    prepare_one, answer_one, settings = pipeline(p,root)
    teacher_tok = AutoTokenizer.from_pretrained(p['models']['teacher']['model'], local_files_only=True)
    qa_tok = AutoTokenizer.from_pretrained(next(iter(p['models']['qa'].values()))['model'], local_files_only=True)
    for role, tok in [('teacher', teacher_tok), ('qa', qa_tok)]:
        base = p['models']['teacher']['model'] if role == 'teacher' else next(iter(p['models']['qa'].values()))['model']
        for name in ('tokenizer.json', 'tokenizer_config.json', 'vocab.json', 'merges.txt'):
            require(sha(Path(base)/name) == p['model_files'][role][name], 'Tokenizer differs')
    require({f.name for f in (root/'results').glob('*.json')} == {f'{i:03d}.json' for i in range(len(samples))}, 'Exact pilot coverage required')
    rows = []
    total_attempts = 0
    for i, sample in enumerate(samples):
        row = load(root/'results'/f'{i:03d}.json');require(row['sample_hash'] == digest(sample), 'Source differs')
        old_p, old_q = row['preparation'], row['prediction']
        attempts = len(old_p['generation_trace'])+len(old_q['generation_trace'])
        require(attempts <= attempt_limit(p), 'Shared repair budget differs')
        total_attempts += attempts
        require(old_q['common_preparation_hash'] == digest(old_p), 'QA refers to another plan')
        for value, tok in [(old_p, teacher_tok), (old_q, qa_tok)]:
            for entry in value['generation_trace']:
                response = entry['response']
                if response is None:
                    continue
                ids = tok.apply_chat_template(entry['messages'], tokenize=True, add_generation_prompt=True)
                output = response['output_token_ids'];raw = tok.decode(output, skip_special_tokens=True);end = first_object_end(raw)
                require(ids == response['input_token_ids'] and len(ids) <= 3584, 'Input IDs differ')
                require(0 < len(output) <= 512 and response['output_tokens'] == len(output), 'Output IDs differ')
                require(raw == response['raw_text'] and response['text'] == (raw[:end] if end is not None else raw), 'Decode differs')
        teacher = Recorded(old_p['generation_trace'], teacher_tok)
        new_p = prepare_one(sample, teacher, settings);teacher.finished()
        stable_equal(new_p, old_p, ['status', 'operations', 'trace', 'evidence', 'failure', 'condition_audit'])
        trace_equal(new_p['generation_trace'], old_p['generation_trace']);metric_equal(new_p['metrics'], old_p['metrics'])
        if p['method']=='wikitq-page-title-train-pilot-v1':
            stable_equal(new_p,old_p,['public_context_identity','public_context_protocol','page_title_provenance','method_hash'])
        if p['method']=='numeric-view-train-pilot-v1':
            stable_equal(new_p,old_p,['public_source_hash','method_hash','operation_protocol','operation_chain'])
        if p['method']=='tabfact-reflexion-fewshot-train-pilot-v1':
            stable_equal(new_p,old_p,['public_source_hash','method_hash','operation_chain'])
            # 时间不能逐字重放，其余路由、警告、失败与事务决策必须一致。
            require({k:v for k,v in new_p['strategy_reflection'].items() if k!='metrics'} ==
                    {k:v for k,v in old_p['strategy_reflection'].items() if k!='metrics'},'Reflection decision differs')
        if p['method'] in {'hitab-schema-three-arm-train-pilot-v1','hitab-schema-independent-validation-v1','hitab-left-node-train-study-v1','hitab-protected-projection-train-study-v1'}:
            stable_equal(new_p,old_p,['public_source_hash','method_hash','variant','operation_chain'])
            if p['method']=='hitab-left-node-train-study-v1':
                stable_equal(new_p,old_p,['state_signature','operation_protocol'])
            if p['method']=='hitab-protected-projection-train-study-v1' and p['variant']!='selected':
                stable_equal(new_p,old_p,['state_signature','operation_protocol','requested_operation_chain',
                    'projection_binding','first_stage_operation_count','inference_settings'])
        qa = Recorded(old_q['generation_trace'], qa_tok)
        new_q = answer_one(sample, new_p, qa, settings);qa.finished()
        stable_equal(new_q, old_q, ['status', 'answer', 'failure', 'failure_stage', 'initial_messages', 'method_hash'])
        trace_equal(new_q['generation_trace'], old_q['generation_trace']);metric_equal(new_q['metrics'], old_q['metrics'])
        if p['method']=='wikitq-page-title-train-pilot-v1':
            stable_equal(new_q,old_q,['public_context_identity','public_context_protocol'])
        if p['method']=='numeric-view-train-pilot-v1':
            stable_equal(new_q,old_q,['public_source_hash','operation_protocol'])
        if p['method']=='tabfact-reflexion-fewshot-train-pilot-v1':
            stable_equal(new_q,old_q,['public_source_hash','variant'])
        if p['method'] in {'hitab-schema-three-arm-train-pilot-v1','hitab-schema-independent-validation-v1','hitab-left-node-train-study-v1','hitab-protected-projection-train-study-v1'}:
            stable_equal(new_q,old_q,['public_source_hash','variant'])
        if p['method']=='hitab-protected-projection-train-study-v1':
            stable_equal(new_q,old_q,['method','operation_protocol'])
        rows.append(old_q)
    output = root/'weak-screen';require(not output.exists(), 'Preserve prior weak screen')
    output.mkdir()
    from tableqa.evaluation import diagnostic_score
    from tableqa.accuracy_training import pilot_gate, review_identity
    groups = {}
    for ds in p['groups']:
        work = output/ds;work.mkdir()
        chosen = [(s, q, i) for i, (s, q) in enumerate(zip(samples, rows)) if s['dataset'] == ds]
        write_jsonl(work/'samples.jsonl', [s for s, q, i in chosen])
        write_jsonl(work/'predictions.jsonl', [q for s, q, i in chosen])
        if ds == 'wikitq':
            import sys
            command = [sys.executable, '-X', 'utf8', '-B', '-m', 'scripts.evaluate_wtq_official',
                str(work/'samples.jsonl'), str(work/'predictions.jsonl'), str(work/'official'),
                '--evaluator', str(official/'evaluator.py'), '--tagged', str(official/'tagged/data')]
            result = subprocess.run(command, cwd=Path(__file__).resolve().parents[1], text=True, encoding='utf-8', capture_output=True)
            (work/'official.log').write_text(result.stdout+result.stderr, encoding='utf-8')
            require(result.returncode == 0, 'Official train screen failed')
            scored = load(work/'official/scores.json')['scores']
            require([v['id'] for v in scored] == [s['id'] for s, q, i in chosen], 'Official score order differs')
            values = [v['score'] for v in scored]
        elif ds=='hitab':
            from tableqa.hitab_evaluation import OfficialHiTabScorer
            scorer=OfficialHiTabScorer(official);scorer.verify_sources()
            values=[scorer.score(q['answer'],s['reference'],status=q['status']) for s,q,i in chosen]
            scorer.verify_sources();save(work/'official-scorer.json',scorer.protocol())
        else:
            values = [diagnostic_score(q, s) for s, q, i in chosen]
        if p['method']=='hitab-schema-independent-validation-v1':
            # 独立评测不产生训练审核清单、弱筛入库或扩采门槛记录。
            write_jsonl(work/'official-scores.jsonl',[{'id':s['id'],'score':value} for (s,q,i),value in zip(chosen,values)])
            groups[ds]={'attempted':100,'prepared':sum(load(root/'results'/f'{i:03d}.json')['preparation']['status']=='prepared' for s,q,i in chosen),
                'weak_answer_matches':sum(values),'evaluation_only':True,'training_approved':False}
            continue
        pending = 0;reviews = []
        for (sample, pred, i), value in zip(chosen, values):
            prep = load(root/'results'/f'{i:03d}.json')['preparation']
            eligible = prep['status'] == 'prepared' and pred['status'] == 'ok' and value == 1
            pending += eligible
            reviews.append({**review_identity(sample, prep, pred), 'official_weak_score': value,
                'eligible_for_semantic_review': eligible, 'decision': None, 'conditions_checked': False,
                'reviewer_type': None, 'human_review': False, 'training_approved': False})
        write_jsonl(work/'semantic-review-template.jsonl', reviews)
        groups[ds] = {'attempted': 100, 'prepared': sum(load(root/'results'/f'{i:03d}.json')['preparation']['status']=='prepared' for s, q, i in chosen),
                      'weak_answer_matches': sum(values), 'semantic_review_pending': pending,
                      'gate': pilot_gate(100, 0, True, pending_review=pending)}
    require(total_attempts <= p['max_new_calls'], 'Total collection budget differs')
    save(root/'verification.json', {'records_replayed': len(samples), 'recorded_attempts': total_attempts,
                                    'groups': groups, 'weight_training_started': False,
                                    'automatic_expansion': False, 'proposal_hash': p['proposal_hash']})
    print(groups, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('run', 'verify'));parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--official', type=Path)
    args = parser.parse_args()
    if args.stage == 'run':run(args.root.resolve())
    else:
        require(args.official is not None, 'Pinned official WikiTQ root required')
        verify(args.root.resolve(), args.official.resolve())

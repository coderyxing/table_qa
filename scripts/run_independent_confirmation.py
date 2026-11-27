"""WikiTQ／TabFact独立确认：预先冻结基线和开发候选，仅运行一次配对评价。

FeTaQA仍等待7B开发对照，不提前查看其新确认题成绩。使用旧8a执行库，
独立绑定R3教师入口和按表统计实现，不引入工作树的新算子或修改训练权重。
"""
import argparse
import gc
import hashlib
import importlib.util
from pathlib import Path
import sys
import time

from tableqa.accuracy_repair import prepare as r2_prepare, answer, transform_plan
from tableqa.core import TableState
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.inference import public, context, system_prompt
from tableqa.models import make_model
from tableqa.operation_language import FOUR_TYPES
from scripts.run_accuracy_study import cfg, source_hash, score
from scripts.run_representation_study import load, save, filename
from scripts.verify_representation_study import Recorded, stable_equal, trace_equal, metric_equal


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def dependency(name, file):
    """依赖来自本次独立entry目录，禁止覆盖历史冻结库以满足导入。"""
    path = Path(__file__).with_name(file)
    spec = importlib.util.spec_from_file_location(name,path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def code_hashes():
    return {n:sha(Path(__file__).with_name(n)) for n in
            ['run_independent_confirmation.py','teacher_r3.py','clustered.py']}


def adapter_identity(path):
    root = Path(path)
    return digest({name:sha(root/name) for name in ['adapter_config.json','adapter_model.safetensors']})


def initial_messages(sample, teacher):
    r3 = dependency('_confirmation_r3','teacher_r3.py')
    if teacher == 'R3':
        return r3.initial_messages(sample,cfg())
    require(teacher == 'R2','Unregistered teacher')
    x = public(sample); settings = cfg(); state = TableState.from_table(x['table'])
    messages = [{'role':'system','content':system_prompt(settings.mode,settings.typed_quantities,
        settings.semantic_extract,settings.tool_demonstrations,FOUR_TYPES)},
        {'role':'user','content':context(x,state,[],settings.mode,settings.compact,settings.evidence,
        settings.max_block,readable_evidence=settings.readable_evidence,operation_protocol=FOUR_TYPES)}]
    return transform_plan(x,messages,'R2')


def freeze(args):
    from transformers import AutoTokenizer
    audit = load(args.questions/'isolation-audit.json')
    require(audit['passed'] and load(args.questions/'independent-isolation.json')['passed'], 'Unverified question isolation')
    frozen = []
    for ds in ['wikitq','tabfact']:
        root = args.root/ds
        require(not (root/'protocol.json').exists(),'Never overwrite a confirmation freeze')
        samples = read_jsonl(args.questions/ds/'samples.jsonl')
        require(len(samples)==100 and digest(samples)==audit['datasets'][ds]['samples_hash'], 'Question freeze changed')
        original = load(args.runs/'teacher-contract-v3b-20261116'/ds/'protocol.json')
        require(source_hash()==original['source_hash'],'Historical execution library changed')
        require(sha(Path(__file__).with_name('teacher_r3.py'))==original['entry_sha256'], 'R3 implementation differs from selected development method')
        teacher_model = original['teacher_model']
        if ds == 'wikitq':
            # 教师单因素：同一512来源epoch1 QA，R2对R3。
            arms = {name:{'teacher':teacher,'qa_model':original['qa_model'],
                          'adapter_identity':original['qa_adapter_hash']}
                    for name,teacher in [('base','R2'),('selected','R3')]}
            interpretation = 'teacher prompt factor; same QA weights and exposure'
        else:
            # 比较两种训练量下完整开发网格的最优配置，不偷选较弱512基线。
            arms = {}
            for name,n in [('base',512),('selected',4096)]:
                grid = load(args.runs/f'pipeline-grid-{n}-20261115/report.json')
                require(grid['passed'],'Unverified development grid')
                candidates = grid['datasets'][ds]['candidates']
                chosen = min(candidates,key=lambda c:(-c['metrics']['accuracy'],c['epoch'],c['teacher']!='R2'))
                require(chosen['teacher']=='R2','Unexpected development teacher; inspect selection')
                model = dict(load(args.runs/f'pipeline-grid-{n}-20261115'/ds/'protocol.json')['qa_model'],adapter=chosen['adapter'])
                arms[name] = {'teacher':'R2','qa_model':model,'adapter_identity':chosen['adapter_hash'],
                              'training_sources':n,'epoch':chosen['epoch'],'development_choice':chosen}
            interpretation = 'whole selected configuration comparison; epoch and exposure also differ; not pure training-size causality'
        for arm in arms.values():
            require(adapter_identity(arm['qa_model']['adapter']) == arm['adapter_identity'],'Selected QA weights changed')
        tokenizer = AutoTokenizer.from_pretrained(teacher_model['model'],local_files_only=True)
        budgets = {teacher:[{'id':s['id'],'tokens':len(tokenizer.apply_chat_template(
            initial_messages(s,teacher),tokenize=True,add_generation_prompt=True))} for s in samples]
            for teacher in sorted({arm['teacher'] for arm in arms.values()})}
        # 超预算只记录，不能依长度筛题或更换题目来提高确认分数。
        p = {'method':'independent-confirmation-v1','dataset':ds,'n':100,
             'samples_hash':digest(samples),'source_hash':source_hash(),'code_hashes':code_hashes(),
             'question_isolation_hash':digest(audit),'teacher_model':teacher_model,'arms':arms,
             'interpretation':interpretation,'initial_teacher_budget':budgets,
             'bootstrap_unit':'original-table-fingerprint','formal_test':False,
             'selection_scope':'original development only; freeze before any confirmation inference',
             'post_confirmation_tuning_allowed':False,'model_summaries':False}
        frozen.append((root,p,samples))
    for root,p,samples in frozen:
        save(root/'protocol.json',p); write_jsonl(root/'samples.jsonl',samples)
        print(p['dataset'],'frozen',[(k,v['teacher'],v.get('epoch')) for k,v in p['arms'].items()],flush=True)


def inputs(root):
    p = load(root/'protocol.json'); samples = read_jsonl(root/'samples.jsonl')
    require(p['source_hash']==source_hash() and p['code_hashes']==code_hashes(),'Confirmation code changed')
    require(p['samples_hash']==digest(samples),'Confirmation questions changed')
    for arm in p['arms'].values():
        require(adapter_identity(arm['qa_model']['adapter'])==arm['adapter_identity'],'QA weights changed')
    return p,samples


def binding(protocol, sample, kind):
    return digest([protocol,sample,kind])


def prepare(sample, model, teacher):
    return (r2_prepare(sample,model,cfg(),'R2') if teacher=='R2' else
            dependency('_confirmation_r3','teacher_r3.py').prepare(sample,model,cfg()))


def qa(sample, prep, model, teacher):
    return (answer(sample,prep,model,cfg(),'R2') if teacher=='R2' else
            dependency('_confirmation_r3','teacher_r3.py').qa_answer(sample,prep,model,cfg()))


def infer(args, stage):
    model = None; current = None
    for ds in ['wikitq','tabfact']:
        root = args.root/ds; p,samples = inputs(root)
        groups = ({teacher:{'teacher':teacher,'qa_model':None} for teacher in
                   sorted({arm['teacher'] for arm in p['arms'].values()})}
                  if stage=='plan' else p['arms'])
        for name,arm in groups.items():
            model_cfg = p['teacher_model'] if stage=='plan' else arm['qa_model']
            for i,s in enumerate(samples):
                path = root/name/stage/filename(i,s); identity = binding(p,s,[stage,name])
                if path.exists():
                    require(load(path)['binding']==identity,'Resume identity differs')
                    continue
                if current != digest(model_cfg):
                    if model is not None:
                        del model; gc.collect()
                        import torch
                        torch.cuda.empty_cache()
                    model = make_model(model_cfg); current = digest(model_cfg)
                    save(root/f'warmup-{stage}-{time.time_ns()}.json',model.generate([
                        {'role':'system','content':'Return JSON.'},{'role':'user','content':'Return {"ready":true}.'}]))
                if stage=='plan':
                    value = prepare(s,model,arm['teacher'])
                else:
                    item = load(root/arm['teacher']/'plan'/filename(i,s))
                    require(item['binding']==binding(p,s,['plan',arm['teacher']]),'Plan identity changed')
                    value = qa(s,item['preparation'],model,arm['teacher'])
                save(path,{'binding':identity,'preparation' if stage=='plan' else 'prediction':value})
                save(args.root/'progress.json',{'dataset':ds,'stage':stage,'group':name,'index':i+1,'n':100})
                print(ds,stage,name,i+1,flush=True)
            if stage=='qa':
                write_jsonl(root/name/'predictions.jsonl',[
                    load(root/name/'qa'/filename(i,s))['prediction'] for i,s in enumerate(samples)])


def verify(args):
    from transformers import AutoTokenizer
    require(__debug__,'Exact replay requires Python without -O')
    stats = dependency('tableqa.clustered','clustered.py')
    reports = {}
    for ds in ['wikitq','tabfact']:
        root = args.root/ds; p,samples = inputs(root)
        tt = AutoTokenizer.from_pretrained(p['teacher_model']['model'],local_files_only=True)
        for teacher in sorted({arm['teacher'] for arm in p['arms'].values()}):
            for i,s in enumerate(samples):
                item = load(root/teacher/'plan'/filename(i,s))
                require(item['binding']==binding(p,s,['plan',teacher]),'Plan binding differs')
                prep = item['preparation']
                recorded = Recorded(prep['generation_trace'],tt,prep['failure'])
                rebuilt = prepare(s,recorded,teacher); recorded.finished()
                stable_equal(rebuilt,prep,['status','failure','operations','operation_chain','trace','evidence','condition_audit'])
                trace_equal(rebuilt['generation_trace'],prep['generation_trace']); metric_equal(rebuilt['metrics'],prep['metrics'])
        scored = {}
        for name,arm in p['arms'].items():
            qt = AutoTokenizer.from_pretrained(arm['qa_model']['model'],local_files_only=True)
            predictions = read_jsonl(root/name/'predictions.jsonl')
            require([(s['dataset'],s['id']) for s in samples]==[(r['dataset'],r['id']) for r in predictions], 'Incomplete prediction coverage')
            for i,(s,pred) in enumerate(zip(samples,predictions)):
                prep = load(root/arm['teacher']/'plan'/filename(i,s))['preparation']
                item = load(root/name/'qa'/filename(i,s))
                require(item['binding']==binding(p,s,['qa',name]) and item['prediction']==pred,'QA binding differs')
                recorded = Recorded(pred['generation_trace'],qt,pred['failure'])
                rebuilt = qa(s,prep,recorded,arm['teacher']); recorded.finished()
                stable_equal(rebuilt,pred,['status','failure','answer','initial_messages','common_preparation_hash','method_hash'])
                trace_equal(rebuilt['generation_trace'],pred['generation_trace']); metric_equal(rebuilt['metrics'],pred['metrics'])
            scored[name] = score(root,name,samples,args.official)
        a,am,av = scored['base']; b,bm,bv = scored['selected']
        report = {'passed':True,'base':am,'selected':bm,'paired':stats.paired_accuracy(samples,av,bv),
                  'formal_test':False,'scope':'independent confirmation; no post-result tuning',
                  'interpretation':p['interpretation'],'protocol_hash':digest(p),'qa_replayed':200,
                  'human_factuality':None}
        inputs(root); save(root/'report.json',report); reports[ds] = report
    save(args.root/'report.json',{'passed':True,'datasets':reports,'formal_test':False})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=['freeze','plan','qa','verify'])
    for name in ['root','questions','runs','official']:
        parser.add_argument('--'+name,type=Path,required=True)
    args = parser.parse_args()
    if args.phase=='freeze': freeze(args)
    elif args.phase in ['plan','qa']: infer(args,args.phase)
    else: verify(args)


if __name__ == '__main__': main()

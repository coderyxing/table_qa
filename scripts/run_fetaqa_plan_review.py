"""固定R2首候选的一次预算教师复查：冻结、复查、同权重QA、CPU重放。"""
import argparse
from dataclasses import asdict
import hashlib
import importlib.util
from pathlib import Path
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.accuracy_repair import answer
from tableqa.models import make_model
from tableqa.reporting import freeform_metrics, compare_freeform
from scripts.run_accuracy_study import cfg, source_hash
from scripts.run_representation_study import load, save, filename
from scripts.verify_representation_study import Recorded, stable_equal, trace_equal, metric_equal


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def module(root):
    spec = importlib.util.spec_from_file_location('tableqa.plan_review', root/'entry/plan_review.py')
    result = importlib.util.module_from_spec(spec); spec.loader.exec_module(result)
    return result


def adapter_hash(config):
    root = Path(config['adapter'])
    return digest({n: sha(root/n) for n in ['adapter_config.json','adapter_model.safetensors']})


def freeze(args):
    require(not (args.root/'protocol.json').exists(), 'Never overwrite a frozen experiment')
    preflight = load(args.root/'preflight.json')
    require(preflight['passed'], 'Missing tokenizer preflight')
    original = load(args.baseline/'protocol.json')
    parent = args.prior/'evaluation'
    samples = read_jsonl(parent/'samples.jsonl'); preps = read_jsonl(parent/'preparations.jsonl')
    baseline = read_jsonl(parent/'baseline.jsonl')
    require(digest(samples) == preflight['samples_hash'] and
            digest(preps) == preflight['preparations_hash'] and
            digest(baseline) == preflight['baseline_predictions_hash'], 'Changed preflight inputs')
    require(sha(args.root/'entry/plan_review.py') == preflight['module_sha256'], 'Review module changed')
    require(source_hash() == preflight['source_hash'], 'Library changed')
    require(adapter_hash(original['qa_model']) == original['qa_adapter_hash'], 'QA weights changed')
    for n, rows in [('samples.jsonl',samples),('preparations.jsonl',preps),('baseline.jsonl',baseline)]:
        write_jsonl(args.root/n,rows)
    save(args.root/'protocol.json', {'preflight':preflight,'source_hash':source_hash(),
        'entry_sha256':sha(Path(__file__)),'module_sha256':preflight['module_sha256'],
        'teacher_model':original['teacher_model'],'qa_model':original['qa_model'],
        'qa_adapter_hash':original['qa_adapter_hash'],'settings':asdict(cfg()),
        'scope':'original development only; first-stage costs reused; no test or human factuality claim'})


def inputs(root):
    p = load(root/'protocol.json'); f = p['preflight']
    require(source_hash() == p['source_hash'] and sha(Path(__file__)) == p['entry_sha256'], 'Code changed')
    require(sha(root/'entry/plan_review.py') == p['module_sha256'], 'Module changed')
    require(adapter_hash(p['qa_model']) == p['qa_adapter_hash'], 'QA weights changed')
    rows = [read_jsonl(root/n) for n in ['samples.jsonl','preparations.jsonl','baseline.jsonl']]
    for values, key in zip(rows,['samples_hash','preparations_hash','baseline_predictions_hash']):
        require(digest(values) == f[key], 'Frozen input changed: '+key)
    return p, *rows


def qa(sample, preparation, model, protocol):
    result = answer(sample,preparation,model,cfg(),'R2')
    result['qa_method_hash'] = result['method_hash']
    result.update(method='single-budget-teacher-review-v1', method_hash=digest(protocol))
    return result


def infer(args, phase):
    p, samples, originals, _ = inputs(args.root); review = module(args.root); model = None
    for i, (s, original) in enumerate(zip(samples,originals)):
        path = args.root/phase/filename(i,s); binding = digest([p,s,original,phase])
        if path.exists():
            require(load(path)['binding'] == binding, 'Resume identity changed')
            continue
        needed = phase == 'qa' or review.eligible(original,cfg())
        if model is None and needed:
            model = make_model(p['qa_model' if phase == 'qa' else 'teacher_model'])
            save(args.root/(phase+'-warmup.json'),model.generate([{'role':'system','content':'Return JSON.'},
                {'role':'user','content':'Return {"ready":true}.'}]))
        if phase == 'review':
            value = review.review_preparation(s,original,model,cfg())
        else:
            prep = load(args.root/'review'/filename(i,s))
            require(prep['binding'] == digest([p,s,original,'review']), 'Review binding changed')
            value = qa(s,prep['value'],model,p)
        save(path,{'binding':binding,'value':value})
        save(args.root/'progress.json',{'phase':phase,'index':i+1,'n':len(samples)})
        print(phase,i+1,flush=True)
    if phase == 'qa':
        write_jsonl(args.root/'predictions.jsonl',[load(args.root/phase/filename(i,s))['value']
                                                for i,s in enumerate(samples)])


def verify(args):
    from transformers import AutoTokenizer
    p, samples, originals, baseline = inputs(args.root); review = module(args.root)
    tt = AutoTokenizer.from_pretrained(p['teacher_model']['model'],local_files_only=True)
    qt = AutoTokenizer.from_pretrained(p['qa_model']['model'],local_files_only=True)
    predictions = read_jsonl(args.root/'predictions.jsonl')
    require(len(predictions) == len(samples) == 100, 'Incomplete predictions')
    attempts = 0
    for i, (s, original, pred, base) in enumerate(zip(samples,originals,predictions,baseline)):
        item = load(args.root/'review'/filename(i,s)); actual = item['value']
        require(item['binding'] == digest([p,s,original,'review']), 'Review identity differs')
        if review.eligible(original,cfg()):
            replay = Recorded(actual['generation_trace'],tt,actual['failure'])
            rebuilt = review.review_preparation(s,original,replay,cfg()); replay.finished(); attempts += 1
        else:
            rebuilt = review.review_preparation(s,original,None,cfg())
        stable_equal(rebuilt,actual,['status','failure','operations','operation_chain','trace','evidence',
            'review_method','review_status','first_preparation_hash','condition_audit'])
        trace_equal(rebuilt['generation_trace'],actual['generation_trace'])
        metric_equal(rebuilt['metrics'],actual['metrics'])
        require(actual['metrics']['repairs'] <= 1, 'Repair budget exceeded')
        case = load(args.root/'qa'/filename(i,s))
        require(case['binding'] == digest([p,s,original,'qa']) and case['value'] == pred, 'QA identity differs')
        for expected, prep, revised in [(base,original,False),(pred,actual,True)]:
            replay = Recorded(expected['generation_trace'],qt,expected['failure'])
            rebuilt = qa(s,prep,replay,p) if revised else answer(s,prep,replay,cfg(),'R2')
            replay.finished()
            stable_equal(rebuilt,expected,['status','failure','answer','initial_messages','common_preparation_hash','method_hash'])
            trace_equal(rebuilt['generation_trace'],expected['generation_trace'])
            metric_equal(rebuilt['metrics'],expected['metrics'])
    save(args.root/'report.json',{'passed':True,'n':100,'review_attempts':attempts,
        'baseline':freeform_metrics(baseline,samples),'candidate':freeform_metrics(predictions,samples),
        'paired':compare_freeform(baseline,predictions,samples,1000,2077),
        'qa_predictions_replayed':200,'all_new_preparations_replayed':True,
        'first_stage_cost_reused':True,'formal_test':False,'human_factuality':None})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase',choices=['freeze','review','qa','verify'])
    for n in ['root','prior','baseline']:
        p.add_argument('--'+n,type=Path,required=True)
    args = p.parse_args()
    if args.phase == 'freeze': freeze(args)
    elif args.phase == 'verify': verify(args)
    else: infer(args,args.phase)


if __name__ == '__main__': main()

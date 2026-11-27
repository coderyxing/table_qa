"""独立7B QA容量对照：复用4096原表记录和固定R2准备，保留3B基线。

只改回答底座规模，训练曝光、提示和最终epoch均预先固定。冻结／训练／验收
分阶段执行；下载或训练失败保留现场，不隐式重启，不读取新确认集或test。
"""
import argparse
import gc
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import time

from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.training import prepare_training_data, train
from scripts.run_accuracy_study import source_hash, cfg, score
from scripts.run_representation_study import load, save, filename


def sha(path):
    """流式摘要避免将多GB底座读入内存。"""
    value = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(8*1024*1024), b''):
            value.update(block)
    return value.hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def helper():
    """独立复制旧已验收助手，避免修改正在复现的8a冻结库。"""
    path = Path(__file__).with_name('evaluate_accuracy_qa_pipeline.py')
    spec = importlib.util.spec_from_file_location('_scale_pipeline', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def freeze(args):
    from transformers import AutoTokenizer
    root = args.root
    require(not (root/'protocol.json').exists(), 'Preserve existing freeze')
    anchor = args.anchor
    records = read_jsonl(anchor/'records.jsonl')
    sources = read_jsonl(anchor/'source-samples.jsonl')
    anchor_protocol = load(anchor/'protocol.json')
    require(digest(records) == anchor_protocol['records_hash'], 'Baseline records changed')
    require(digest(sources) == anchor_protocol['source_samples_hash'], 'Baseline sources changed')
    require(len(records) == len(sources) == 4096, 'Wrong baseline pool')
    require(all(s['dataset'] == 'fetaqa' and s['split'] == 'train' for s in sources), 'Official FeTaQA train only')
    require(len({s['id'] for s in sources}) == 4096, 'Duplicate sources')
    config = load(anchor/'train-config.json')
    baseline_config = dict(config)
    require(digest(config) == anchor_protocol['training_config_hash'], 'Baseline training config changed')
    config['model'] = str(args.model)
    # 保留原记录中的方法hash：数据和提示没有改变，模型身份由本次协议独立绑定。
    tok = AutoTokenizer.from_pretrained(str(args.model), local_files_only=True)
    encoded, budget = prepare_training_data(config, records, tok)
    original_tok = AutoTokenizer.from_pretrained(baseline_config['model'], local_files_only=True)
    original_encoded, original_budget = prepare_training_data(baseline_config, records, original_tok)
    require(config['max_epochs'] == 2 and len(encoded) == 4096, 'Changed exposure budget')
    # 相同tokenizer词表仍需实测；若分词不同，不把token公平性默认为成立。
    require(encoded == original_encoded and budget == original_budget, 'Tokenizer or exposure differs from 3B')
    max_input = max(sum(t == -100 for t in r['labels']) for r in encoded)
    max_target = max(sum(t != -100 for t in r['labels']) for r in encoded)
    require(max_input <= 3584 and max_target <= 512, 'Token budget exceeded')
    model_report = load(args.download/'complete-verification.json')
    require(model_report['passed'] and model_report['complete'], 'Full model verification required')
    require(model_report['official_revision'] == 'a09a35458c702b33eeacc393d103063234e8bc28', 'Wrong official model revision')
    require(str(args.model) == load(args.download/'download-protocol.json')['target'], 'Wrong model directory')
    evaluation_inputs = load(args.evaluation/'inputs.json')
    for name, value in evaluation_inputs['files'].items():
        require(sha(args.evaluation/name) == value, 'Verified baseline input changed: '+name)
    samples = read_jsonl(args.evaluation/'samples.jsonl')
    preps = read_jsonl(args.evaluation/'preparations.jsonl')
    baseline = read_jsonl(args.evaluation/'baseline.jsonl')
    require(len(samples) == len(preps) == len(baseline) == 100, 'Incomplete development baseline')
    for s, p, b in zip(samples, preps, baseline):
        require((s['dataset'],s['id']) == (b['dataset'],b['id']), 'Baseline order differs')
        require(b['common_preparation_hash'] == digest(p), 'Baseline preparation differs')
    root.mkdir(parents=True, exist_ok=True)
    write_jsonl(root/'records.jsonl', records)
    write_jsonl(root/'source-samples.jsonl', sources)
    write_jsonl(root/'samples.jsonl', samples)
    write_jsonl(root/'preparations.jsonl', preps)
    write_jsonl(root/'baseline.jsonl', baseline)
    save(root/'train-config.json', config)
    save(root/'tokenizer-preflight.json', {'passed':True, 'identical_to_3b':True,
        'max_input':max_input,'max_target':max_target,'budget':budget,'optimizer_steps':512})
    files = ['records.jsonl','source-samples.jsonl','samples.jsonl','preparations.jsonl',
             'baseline.jsonl','train-config.json','tokenizer-preflight.json']
    save(root/'protocol.json', {'method':'official-qa-model-scale-7b-v1',
        'source_hash':source_hash(), 'entry_sha256':sha(__file__),
        'helper_sha256':sha(Path(__file__).with_name('evaluate_accuracy_qa_pipeline.py')),
        'files':{n:sha(root/n) for n in files},'model_verification':model_report,
        'baseline_config':baseline_config,'baseline_qa_model':load(args.evaluation/'inputs.json')['baseline_protocol']['qa_model'],
        'checkpoint_rule':'fixed final epoch2 checkpoint-512; no checkpoint selection',
        'teacher':'fixed R2 preparations; no 32B generation','confirmation_used':False,
        'formal_test':False,'human_factuality':None})
    print('freeze_verified', flush=True)


def check(root):
    p = load(root/'protocol.json')
    require(source_hash() == p['source_hash'] and sha(__file__) == p['entry_sha256'], 'Frozen code changed')
    require(sha(Path(__file__).with_name('evaluate_accuracy_qa_pipeline.py')) == p['helper_sha256'], 'Helper changed')
    for name, value in p['files'].items():
        require(sha(root/name) == value, 'Frozen input changed: '+name)
    model = Path(load(root/'train-config.json')['model'])
    # 每阶段检查实际权重字节，不能仅信下载状态。
    for name, row in p['model_verification']['files'].items():
        require(sha(model/name) == row['sha256'], 'Base model changed: '+name)
    return p


def run(args):
    import torch
    from transformers import AutoTokenizer
    from safetensors.torch import load_file
    from tableqa.models import make_model
    from tableqa.accuracy_repair import answer
    from scripts.verify_representation_study import Recorded, stable_equal, trace_equal, metric_equal
    from tableqa.reporting import compare_freeform
    root = args.root
    p = check(root)
    require(not (root/'model').exists(), 'Inspect existing model; never automatically restart training')
    save(root/'status.json', {'state':'training','time':time.time()})
    result = train(load(root/'train-config.json'), read_jsonl(root/'records.jsonl'), root/'model')
    save(root/'training-summary.json', result)
    checkpoint = root/'model/checkpoint-512'
    state = load(checkpoint/'trainer_state.json')
    require(state['global_step'] == 512 and state['epoch'] == 2, 'Step/epoch mismatch')
    exposure = load(root/'model/training_exposure.json')
    budget = load(root/'tokenizer-preflight.json')['budget']
    require(exposure['per_source'] == budget['source_exposure'], 'Actual exposure differs')
    require(exposure['summary']['gradient_normalization'] == 'explicit-microbatch-mean-v1', 'Unexpected gradient normalization')
    for key in ['sampling_sequence_sha256','target_tokens_by_kind','records_after_alignment']:
        require(exposure['summary'][key] == budget[key], 'Actual training budget differs')
    require(load(root/'model/training_config.json') == load(root/'train-config.json'), 'Actual config differs')
    for row in load(root/'model/training_history.json'):
        require(all(math.isfinite(row[k]) for k in ['loss','grad_norm','train_loss'] if k in row), 'Nonfinite loss')
    weights = load_file(str(checkpoint/'adapter_model.safetensors'), device='cpu')
    require(bool(weights) and all(torch.isfinite(v).all().item() for v in weights.values()), 'Nonfinite weights')
    identity = sha(checkpoint/'adapter_model.safetensors')
    save(root/'training-verification.json', {'passed':True,'steps':512,'epoch':2,
        'weights_sha256':identity,'tensors':len(weights),'elements':sum(v.numel() for v in weights.values())})
    del weights
    gc.collect(); torch.cuda.empty_cache()
    check(root)
    model_cfg = dict(p['baseline_qa_model'], model=load(root/'train-config.json')['model'], adapter=str(checkpoint))
    protocol = {'freeze_hash':digest(p),'qa_model':model_cfg,'weights_sha256':identity}
    save(root/'evaluation-protocol.json', protocol)
    samples, preps = read_jsonl(root/'samples.jsonl'), read_jsonl(root/'preparations.jsonl')
    write_jsonl(root/'evaluation/samples.jsonl', samples)
    write_jsonl(root/'evaluation/base/predictions.jsonl', read_jsonl(root/'baseline.jsonl'))
    save(root/'status.json', {'state':'evaluating','time':time.time()})
    model = make_model(model_cfg)
    save(root/'warmup.json', model.generate([{'role':'system','content':'Return JSON.'},
                                           {'role':'user','content':'Return {"ready":true}.'}]))
    helper().evaluate_group(root/'evaluation','development','selected',samples,preps,model,protocol)
    del model
    gc.collect(); torch.cuda.empty_cache()
    # 两种规模用各自真实tokenizer重放，不能假定所有推理提示分词相同。
    scored = {}
    for name, model_path, path in [('base',p['baseline_config']['model'],root/'baseline.jsonl'),
                                  ('selected',model_cfg['model'],root/'evaluation/development/selected/predictions.jsonl')]:
        tok = AutoTokenizer.from_pretrained(model_path, local_files_only=True)
        predictions = read_jsonl(path)
        require(len(predictions) == 100, 'Incomplete predictions')
        for s, prep, pred in zip(samples, preps, predictions):
            require((s['dataset'],s['id']) == (pred['dataset'],pred['id']), 'Reordered prediction')
            recorded = Recorded(pred['generation_trace'],tok,pred['failure'])
            rebuilt = answer(s,prep,recorded,cfg(),'R2'); recorded.finished()
            stable_equal(rebuilt,pred,['status','failure','answer','initial_messages','common_preparation_hash','method_hash'])
            trace_equal(rebuilt['generation_trace'],pred['generation_trace']); metric_equal(rebuilt['metrics'],pred['metrics'])
        folder = root/'scored'
        write_jsonl(folder/name/'predictions.jsonl', predictions)
        scored[name] = score(folder,name,samples,args.repair)
    check(root)
    require(sha(checkpoint/'adapter_model.safetensors') == identity, 'Adapter changed during evaluation')
    a,am,_ = scored['base']; b,bm,_ = scored['selected']
    save(root/'report.json', {'passed':True,'base':am,'selected':bm,
        'paired':compare_freeform(a,b,samples,1000,2059),'predictions_replayed':200,
        'same_teacher_preparations':True,'same_qa_prompt':True,'formal_test':False,
        'human_factuality':None,'teacher_cost_reused':True,'new_end_to_end_latency_measured':False})
    save(root/'status.json', {'state':'development_verified','time':time.time()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=['freeze','run'])
    for name in ['root','anchor','model','download','evaluation','repair']:
        parser.add_argument('--'+name,type=Path,required=True)
    args = parser.parse_args()
    try:
        freeze(args) if args.phase == 'freeze' else run(args)
    except Exception as exc:
        save(args.root/'status.json', {'state':'failed','error':repr(exc),'time':time.time()})
        raise


if __name__ == '__main__':
    main()

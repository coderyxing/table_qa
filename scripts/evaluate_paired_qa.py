"""双视图试训后的独立验收与固定R2计划QA对照，不选择检查点。"""
import argparse
import gc
import hashlib
import importlib.util
import json
import math
from pathlib import Path
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.models import make_model
from scripts.run_accuracy_study import source_hash
from scripts.run_representation_study import load, save, filename
# 后续评测助手不属于旧训练库，独立复制并绑定字节，避免改写冻结库。
HELPER = Path(__file__).with_name('evaluate_accuracy_qa_pipeline.py')
_spec = importlib.util.spec_from_file_location('_paired_pipeline_helper', HELPER)
_helper = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_helper)
preparations, case_binding = _helper.preparations, _helper.case_binding
evaluate_group, report_and_verify = _helper.evaluate_group, _helper.report_and_verify
require = _helper.require


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frozen_inputs(root):
    """冻结输入摘要与入口身份都必须一致，不能只凭完成状态启动推理。"""
    p = load(root/'evaluation/inputs.json')
    require(p['source_hash'] == source_hash(), 'Training library changed')
    require(p['entry_sha256'] == sha(Path(__file__)), 'Evaluation entry changed')
    require(p['helper_sha256'] == sha(HELPER), 'Evaluation helper changed')
    for name, value in p['files'].items():
        require(sha(root/'evaluation'/name) == value, 'Frozen evaluation input changed: '+name)
    return p


def freeze(args):
    root = args.root/'evaluation'
    require(not root.exists(), 'Do not overwrite frozen evaluation')
    samples, preps = preparations(args.repair, 'development', 'fetaqa', 'R2')
    baseline = read_jsonl(args.baseline/'baseline/predictions.jsonl')
    require(digest(samples) == digest(read_jsonl(args.baseline/'samples.jsonl')), 'Sample mismatch')
    require(len(samples) == len(baseline) == len(preps) == 100, 'Incomplete evaluation')
    for s, p, b in zip(samples, preps, baseline):
        require((s['dataset'], s['id']) == (b['dataset'], b['id']), 'Prediction order mismatch')
        require(b['common_preparation_hash'] == digest(p), 'Baseline used another preparation')
    root.mkdir()
    write_jsonl(root/'samples.jsonl', samples); write_jsonl(root/'preparations.jsonl', preps)
    write_jsonl(root/'baseline.jsonl', baseline)
    save(root/'inputs.json', {'source_hash': source_hash(), 'entry_sha256': sha(Path(__file__)),
        'helper_sha256': sha(HELPER),
        'files': {n: sha(root/n) for n in ['samples.jsonl','preparations.jsonl','baseline.jsonl']},
        'baseline_protocol': load(args.baseline/'protocol.json'),
        'selection': 'fixed checkpoint-512; original development only; no test or checkpoint selection',
        'reused_teacher_cost': True})


def verify_training(root):
    """核对真实步数、曝光、损失与全部LoRA张量，失败保留且不自动重训。"""
    protocol = load(root/'training-protocol.json')
    require(protocol['source_hash'] == source_hash(), 'Training source changed')
    for name, value in protocol['files'].items():
        require(sha(root/name) == value, 'Frozen training file changed: '+name)
    require(load(root/'training-status.json')['state'] == 'training_complete_not_evaluated',
            'Original training has not completed')
    checkpoint = root/'model/checkpoint-512'
    state = load(checkpoint/'trainer_state.json')
    require(state['global_step'] == 512 and state['epoch'] == 1, 'Actual step/epoch mismatch')
    preflight = load(root/'tokenizer-preflight.json')['budget']
    exposure = load(root/'model/training_exposure.json')
    require(exposure['per_source'] == preflight['source_exposure'], 'Actual exposure differs')
    for key in ['sampling_sequence_sha256','target_tokens_by_kind','records_after_alignment',
                'retained_source_ids_sha256','source_samples_after_alignment']:
        require(exposure['summary'][key] == preflight[key], 'Training audit differs: '+key)
    require(load(root/'model/training_config.json') == load(root/'train-config.candidate.json'),
            'Actual training configuration differs')
    require(exposure['summary']['gradient_normalization'] == 'explicit-microbatch-mean-v1',
            'Unexpected loss normalization')
    for row in load(root/'model/training_history.json'):
        for key in ['loss','grad_norm','train_loss']:
            require(key not in row or math.isfinite(row[key]), 'Nonfinite training log')
    import torch
    from safetensors.torch import load_file
    weights = load_file(str(checkpoint/'adapter_model.safetensors'), device='cpu')
    require(bool(weights) and all(torch.isfinite(v).all().item() for v in weights.values()),
            'Invalid trained weights')
    result = {'passed': True, 'steps': 512, 'epochs': 1, 'sources': len(exposure['per_source']),
              'tensors': len(weights), 'elements': sum(v.numel() for v in weights.values()),
              'weights_sha256': sha(checkpoint/'adapter_model.safetensors')}
    del weights; gc.collect()
    save(root/'evaluation/training-verification.json', result)
    return checkpoint, result


def run(args):
    from transformers import AutoTokenizer
    root = args.root/'evaluation'; inputs = frozen_inputs(args.root)
    checkpoint, training = verify_training(args.root)
    model_cfg = dict(inputs['baseline_protocol']['qa_model'], adapter=str(checkpoint))
    protocol = {'inputs': inputs, 'training': training, 'qa_model': model_cfg}
    if (root/'protocol.json').exists():
        require(load(root/'protocol.json') == protocol, 'Evaluation identity changed')
    else:
        save(root/'protocol.json', protocol)
    samples = read_jsonl(root/'samples.jsonl'); preps = read_jsonl(root/'preparations.jsonl')
    baseline = read_jsonl(root/'baseline.jsonl')
    # 旧预测只重放，不把历史教师阶段计时冒充新测端到端成本。
    for i, (s, p, pred) in enumerate(zip(samples, preps, baseline)):
        save(root/'development/base/cases'/filename(i,s), {'prediction': pred,
             'binding': case_binding(protocol,'development',s,p,'base')})
    write_jsonl(root/'development/base/predictions.jsonl', baseline)
    model = make_model(model_cfg)
    save(root/'warmup.json', model.generate([{'role':'system','content':'Return JSON.'},
                                           {'role':'user','content':'Return {"ready":true}.'}]))
    evaluate_group(root,'development','selected',samples,preps,model,protocol)
    del model; gc.collect()
    require(sha(checkpoint/'adapter_model.safetensors') == training['weights_sha256'],
            'Weights changed during evaluation')
    frozen_inputs(args.root)
    tokenizer = AutoTokenizer.from_pretrained(model_cfg['model'],local_files_only=True)
    report_and_verify(root,'development',samples,preps,tokenizer,protocol,args.repair)
    save(root/'status.json', {'state':'verified','formal_test':False})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase', choices=['freeze','run'])
    for key in ['root','repair','baseline']:
        p.add_argument('--'+key, type=Path, required=True)
    args = p.parse_args()
    freeze(args) if args.phase == 'freeze' else run(args)


if __name__ == '__main__':
    main()

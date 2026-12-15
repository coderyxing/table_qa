"""WikiTQ/TabFact同来源7B对照；固定一轮训练，独立重算保留3B。

本入口只消费冻结的官方训练记录与既有教师准备，不生成教师计划。训练、
模型回答和实际token重放分阶段保存；已有训练目录一律拒绝自动重启。
"""
import argparse
import gc
import math
from pathlib import Path
import time

from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.training import prepare_training_data, train
from scripts.run_representation_study import load, save
from scripts.run_qa_model_scale import sha, require


def adapter_identity(path):
    """沿用项目已有组合摘要：配置与权重共同绑定适配器身份。"""
    root = Path(path)
    return digest({name:sha(root/name) for name in ['adapter_config.json','adapter_model.safetensors']})


def checked(root):
    """每阶段验证部署清单，避免工作区后续修改污染本轮运行。"""
    manifest = load(root/'payload-manifest.json')
    for name, expected in manifest.items():
        path = (root/name).resolve()
        require(path.is_relative_to(root.resolve()), 'Unsafe payload path')
        require(sha(path) == expected, 'Frozen payload changed: '+name)
    return load(root/'scope.json')


def preflight(root):
    """真实服务器两底座分词与掩码逐条相等才允许训练；不加载权重。"""
    from transformers import AutoTokenizer
    scope = checked(root)
    retained = load(root/'retained.json')
    original = load(root/'local-tokenizer-preflight.json')
    reports = {}
    for ds, arm in scope['arms'].items():
        folder = root/ds
        records = read_jsonl(folder/'records.jsonl')
        sources = read_jsonl(folder/'source-samples.jsonl')
        config = load(folder/'candidate-train-config.json')
        require(digest(records) == arm['records_hash'] and digest(sources) == arm['sources_hash'], 'Training sources changed')
        require(len(records) == len(sources) == arm['sources'], 'Source count differs')
        require(all(s['dataset'] == ds and s['split'] == 'train' for s in sources), 'Nontrain source')
        baseline = retained['qa_models'][ds]
        require(adapter_identity(baseline['adapter']) == retained['qa_adapter_hashes'][ds], 'Baseline adapter changed')
        state = load(Path(baseline['adapter'])/'trainer_state.json')
        require(state['epoch'] == 1 and state['global_step'] == arm['expected_steps'], 'Baseline exposure differs')
        encodings = []
        for model in [baseline['model'], config['model']]:
            tokenizer = AutoTokenizer.from_pretrained(model, local_files_only=True)
            encoded, budget = prepare_training_data(dict(config, model=model), records, tokenizer)
            encodings.append(encoded)
            require(budget == original['datasets'][ds]['budget'], 'Server encoding budget differs')
        require(encodings[0] == encodings[1], 'Actual server training tokens/masks differ')
        reports[ds] = {'sources':len(sources), 'encoding_and_masks_equal':True,
                       'encoding_hash':digest(encodings[0]), 'expected_steps':arm['expected_steps']}
    checked(root)
    save(root/'server-tokenizer-preflight.json', {'passed':True, 'datasets':reports,
         'model_loaded':False, 'training_started':False, 'time':time.time()})


def training(root, ds):
    """固定最终epoch1；保留失败现场，不自动恢复或按开发分数选检查点。"""
    import torch
    from safetensors.torch import load_file
    scope = checked(root)
    require(load(root/'server-tokenizer-preflight.json')['passed'], 'Preflight missing')
    folder = root/ds
    require(not (folder/'model').exists(), 'Training directory exists; inspect original process')
    save(folder/'status.json', {'state':'training','time':time.time()})
    result = train(load(folder/'candidate-train-config.json'), read_jsonl(folder/'records.jsonl'), folder/'model')
    save(folder/'training-summary.json', result)
    steps = scope['arms'][ds]['expected_steps']
    checkpoint = folder/f'model/checkpoint-{steps}'
    state = load(checkpoint/'trainer_state.json')
    require(state['global_step'] == steps and state['epoch'] == 1, 'Actual exposure differs')
    exposure = load(folder/'model/training_exposure.json')
    budget = load(root/'local-tokenizer-preflight.json')['datasets'][ds]['budget']
    require(exposure['per_source'] == budget['source_exposure'], 'Source exposure differs')
    for key in ['sampling_sequence_sha256','target_tokens_by_kind','records_after_alignment']:
        require(exposure['summary'][key] == budget[key], 'Training budget differs: '+key)
    require(exposure['summary']['gradient_normalization'] == 'explicit-microbatch-mean-v1', 'Gradient normalization differs')
    require(load(folder/'model/training_config.json') == load(folder/'candidate-train-config.json'), 'Actual config differs')
    for row in load(folder/'model/training_history.json'):
        require(all(math.isfinite(row[k]) for k in ['loss','grad_norm','train_loss'] if k in row), 'Nonfinite loss')
    weights = load_file(str(checkpoint/'adapter_model.safetensors'), device='cpu')
    require(bool(weights) and all(torch.isfinite(v).all().item() for v in weights.values()), 'Nonfinite weights')
    checked(root)
    save(folder/'training-verification.json', {'passed':True,'steps':steps,'epoch':1,
         'weights_sha256':sha(checkpoint/'adapter_model.safetensors'), 'tensors':len(weights)})
    save(folder/'status.json', {'state':'training_verified','time':time.time()})


def evaluate(root, ds, official):
    """两规模逐题执行相同QA及剩余修复预算，实际token重放后官方计分。"""
    import torch
    from transformers import AutoTokenizer
    from tableqa.models import make_model
    from tableqa.accuracy_repair import answer
    from tableqa.clustered import paired_accuracy
    from scripts.run_accuracy_study import cfg, score
    from scripts.evaluate_accuracy_qa_pipeline import evaluate_group
    from scripts.verify_representation_study import Recorded, stable_equal, trace_equal, metric_equal
    scope = checked(root)
    folder = root/ds
    verified = load(folder/'training-verification.json')
    require(verified['passed'], 'Training unverified')
    checkpoint = folder/f"model/checkpoint-{scope['arms'][ds]['expected_steps']}"
    require(sha(checkpoint/'adapter_model.safetensors') == verified['weights_sha256'], 'Candidate adapter changed')
    retained = load(root/'retained.json')
    baseline = retained['qa_models'][ds]
    require(adapter_identity(baseline['adapter']) == retained['qa_adapter_hashes'][ds], 'Baseline adapter changed')
    models = {'base':baseline, 'selected':dict(baseline,
              model=load(folder/'candidate-train-config.json')['model'], adapter=str(checkpoint))}
    samples = read_jsonl(folder/'evaluation-samples.jsonl')
    preps = read_jsonl(folder/'fixed-preparations.jsonl')
    require(len(samples) == len(preps) == 100, 'Evaluation incomplete')
    protocol = {'payload_hash':digest(load(root/'payload-manifest.json')), 'models':models,
                'candidate_weights':verified['weights_sha256'], 'same_fixed_preparations':True,
                'formal_test':False, 'warmup_calls':0}
    save(folder/'evaluation-protocol.json', protocol)
    evaluation = folder/'evaluation'
    write_jsonl(evaluation/'development/samples.jsonl', samples)
    scored = {}
    for name, config in models.items():
        model = make_model(config)
        evaluate_group(evaluation,'development',name,samples,preps,model,protocol)
        del model
        gc.collect(); torch.cuda.empty_cache()
        tokenizer = AutoTokenizer.from_pretrained(config['model'], local_files_only=True)
        predictions = read_jsonl(evaluation/'development'/name/'predictions.jsonl')
        require([(p['dataset'],p['id']) for p in predictions] == [(s['dataset'],s['id']) for s in samples], 'Prediction coverage differs')
        for sample, prep, pred in zip(samples,preps,predictions):
            recorded = Recorded(pred['generation_trace'],tokenizer,pred['failure'])
            rebuilt = answer(sample,prep,recorded,cfg(),'R2'); recorded.finished()
            stable_equal(rebuilt,pred,['status','failure','answer','initial_messages','common_preparation_hash','method_hash'])
            trace_equal(rebuilt['generation_trace'],pred['generation_trace'])
            metric_equal(rebuilt['metrics'],pred['metrics'])
        scored[name] = score(evaluation/'development',name,samples,official)
    checked(root)
    save(folder/'report.json', {'passed':True,'base':scored['base'][1], 'selected':scored['selected'][1],
         'paired':paired_accuracy(samples,scored['base'][2],scored['selected'][2]),
         'predictions_replayed':200,'same_teacher_preparations':True,'formal_test':False,
         'training_seed':42,'independent_confirmation':False,'default_changed':False})
    save(folder/'status.json', {'state':'development_verified','time':time.time()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=['preflight','train','evaluate'])
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--dataset',choices=['wikitq','tabfact'])
    parser.add_argument('--official',type=Path)
    args = parser.parse_args()
    if args.phase == 'preflight':
        preflight(args.root)
    else:
        require(args.dataset is not None, 'Dataset required')
        if args.phase == 'train': training(args.root,args.dataset)
        else: evaluate(args.root,args.dataset,args.official)


if __name__ == '__main__':
    main()

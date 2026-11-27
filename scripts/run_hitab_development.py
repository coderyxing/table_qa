"""HiTab 独立零样本开发对照：32B计划＋3B回答，对照3B读取完整原表。

只运行已冻结的开发题；不加载其他数据集LoRA，不读取确认集或test。
冻结源码、官方模型字节与样本后，按题保存，结束后以真实tokenizer独立重放。
本轮用于建立HiTab基线和诊断，不等于学生蒸馏或训练验收。
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import time

from tableqa.accuracy import direct_preparation
from tableqa.clustered import paired_accuracy
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.hitab_evaluation import OfficialHiTabScorer
from tableqa.hitab_pipeline import prepare, answer, identity
from tableqa.models import make_model
from scripts.run_accuracy_study import cfg, source_hash
from scripts.run_representation_study import save, load, filename
from scripts.verify_representation_study import Recorded, stable_equal, trace_equal, metric_equal


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(8*1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def model_identity(folder, metadata):
    """逐文件核对固定官方快照，权重SHA与小文件Git blob均实际读取验证。"""
    records = {}
    for entry in metadata['siblings']:
        name = entry['rfilename']
        if not (name.endswith(('.safetensors', '.json', '.jinja')) or name == 'merges.txt'):
            continue
        path = (folder/name).resolve()
        if not path.is_relative_to(folder.resolve()):
            raise ValueError('Unsafe official model filename')
        if path.stat().st_size != entry['size']:
            raise ValueError('Model size differs: '+name)
        actual = sha(path)
        if entry.get('lfs'):
            if actual != entry['lfs']['sha256']:
                raise ValueError('Model weight SHA differs: '+name)
        else:
            content = path.read_bytes()
            blob = hashlib.sha1(b'blob '+str(len(content)).encode()+b'\0'+content).hexdigest()
            if blob != entry['blobId']:
                raise ValueError('Model Git blob differs: '+name)
        records[name] = {'sha256': actual, 'size': path.stat().st_size,
                         'mtime_ns': path.stat().st_mtime_ns}
    if not any(name.endswith('.safetensors') for name in records):
        raise ValueError('No verified model weights')
    return {'revision': metadata['sha'], 'files': records}


def freeze(args):
    if (args.root/'protocol.json').exists():
        raise ValueError('Preserve existing HiTab freeze')
    samples = read_jsonl(args.root/'samples.jsonl')
    question_freeze = load(args.root/'question-freeze.json')
    if digest(samples) != question_freeze['samples_hashes']['development']:
        raise ValueError('Development samples do not match fixed selection')
    if len(samples) != 100 or any(s['dataset']!='hitab' or s['split']!='validation' for s in samples):
        raise ValueError('Only the original 100 development questions are allowed')
    models = {}; identities = {}
    for role in ['teacher', 'qa']:
        folder = getattr(args, role).resolve()
        meta = load(args.root/(role+'-official-metadata.json'))
        expected = '5ede1c97' if role=='teacher' else 'aa8e7253'
        if not meta['sha'].startswith(expected):
            raise ValueError('Unexpected frozen model revision')
        identities[role] = model_identity(folder, meta)
        models[role] = {'backend':'local', 'model':str(folder), 'adapter':None,
            'device_map':'balanced' if role=='teacher' else 'auto', 'seed':42,
            'max_input_tokens':3584, 'max_new_tokens':512}
    scorer = OfficialHiTabScorer(args.root/'raw')
    save(args.root/'protocol.json', {'phase':'development', 'source_hash':source_hash(),
        'samples_hash':digest(samples), 'n':100, 'models':models, 'model_identity':identities,
        'method':identity(cfg()), 'scorer':scorer.protocol(), 'arms':['chain','direct'],
        'qa_adapters':'none; independent HiTab zero-shot baseline', 'confirmation_used':False,
        'teacher_training':False, 'student_training':False})


def inputs(root):
    protocol = load(root/'protocol.json'); samples = read_jsonl(root/'samples.jsonl')
    if protocol['source_hash'] != source_hash() or protocol['samples_hash'] != digest(samples):
        raise ValueError('Frozen source or samples changed')
    for role in ['teacher', 'qa']:
        for name, record in protocol['model_identity'][role]['files'].items():
            stat = (Path(protocol['models'][role]['model'])/name).stat()
            if stat.st_size != record['size'] or stat.st_mtime_ns != record['mtime_ns']:
                raise ValueError('Frozen model file changed')
    return protocol, samples


def binding(protocol, sample, stage):
    return digest([protocol, sample, stage])


def infer(root, stage):
    protocol, samples = inputs(root)
    pending = []
    for i, sample in enumerate(samples):
        path = root/stage/filename(i, sample)
        if path.exists():
            if load(path)['binding'] != binding(protocol, sample, stage):
                raise ValueError('Resume binding differs')
        else:
            pending.append((i, sample, path))
    if not pending:
        return
    model = make_model(protocol['models']['teacher' if stage=='plan' else 'qa'])
    warmup = model.generate([{'role':'system','content':'Return a JSON object.'},
                             {'role':'user','content':'Return {"ready":true}.'}])
    save(root/('warmup-'+stage+'-'+str(time.time_ns())+'.json'), warmup)
    for i, sample, path in pending:
        if stage=='plan':
            value = prepare(sample, model, cfg())
        else:
            previous = load(root/'plan'/filename(i, sample))
            if previous['binding'] != binding(protocol, sample, 'plan'):
                raise ValueError('Plan binding changed')
            preparation = previous['value'] if stage=='chain' else direct_preparation(sample)
            value = answer(sample, preparation, model, cfg())
        save(path, {'binding':binding(protocol, sample, stage), 'value':value})
        save(root/'progress.json', {'stage':stage, 'completed':i+1, 'n':len(samples)})
        print(json.dumps({'stage':stage,'completed':i+1}), flush=True)


def verify(root):
    """全部100计划、200QA逐字重建；覆盖失败，官方评分不静默剔除。"""
    from transformers import AutoTokenizer
    protocol, samples = inputs(root)
    tokens = {role:AutoTokenizer.from_pretrained(config['model'], local_files_only=True)
              for role, config in protocol['models'].items()}
    predictions = {'chain':[], 'direct':[]}
    for i, sample in enumerate(samples):
        plan = load(root/'plan'/filename(i,sample))
        if plan['binding'] != binding(protocol,sample,'plan'):
            raise ValueError('Plan binding differs')
        old = plan['value']
        recorded = Recorded(old['generation_trace'], tokens['teacher'])
        new = prepare(sample, recorded, cfg()); recorded.finished()
        stable_equal(new, old, ['status','operations','operation_chain','failure','evidence','errors','method_hash'])
        trace_equal(new['generation_trace'], old['generation_trace']); metric_equal(new['metrics'],old['metrics'])
        for arm in predictions:
            item = load(root/arm/filename(i,sample))
            if item['binding'] != binding(protocol,sample,arm):
                raise ValueError('QA binding differs')
            pred = item['value']
            recorded = Recorded(pred['generation_trace'], tokens['qa'])
            new = answer(sample, old if arm=='chain' else direct_preparation(sample), recorded, cfg())
            recorded.finished()
            stable_equal(new,pred,['answer','status','failure','initial_messages','method_hash'])
            trace_equal(new['generation_trace'],pred['generation_trace']); metric_equal(new['metrics'],pred['metrics'])
            predictions[arm].append(pred)
    scorer = OfficialHiTabScorer(root/'raw'); scorer.verify_sources()
    scores = {arm:[scorer.score(p['answer'],s['reference'],status=p['status'])
                   for s,p in zip(samples,rows)] for arm,rows in predictions.items()}
    report = {'phase':'development', 'verified_plans':100,'verified_qa':200,
        'training_complete':False,'confirmation_or_test_run':False,'n':100,'arms':{},
        'comparison_chain_minus_direct':paired_accuracy(samples,scores['direct'],scores['chain'],seed=2080)}
    for arm, rows in predictions.items():
        report['arms'][arm] = {'accuracy':sum(scores[arm])/len(rows),
            'failures':dict(Counter((p.get('failure') or {}).get('type','ok') for p in rows)),
            'model_calls':sum(p['metrics']['model_calls'] for p in rows), 'scores':scores[arm]}
        write_jsonl(root/arm/'predictions.jsonl',rows)
    scorer.verify_sources(); save(root/'report.json',report)
    save(root/'verification.json', {'passed':True,'report_hash':digest(report),
         'source_hash':source_hash(),'scope':'100 plans and 200 QA incl. every failure'})
    print(json.dumps(report['arms']),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['freeze','plan','chain','direct','verify'])
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--teacher',type=Path);parser.add_argument('--qa',type=Path)
    args=parser.parse_args()
    if args.stage=='freeze':freeze(args)
    elif args.stage=='verify':verify(args.root)
    else:infer(args.root,args.stage)


if __name__=='__main__':main()

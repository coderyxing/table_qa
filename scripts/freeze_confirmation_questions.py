"""从未见开发表按题哈希冻结每集100题；不调用模型，不查看分数。"""
import argparse
import hashlib
import importlib.util
from pathlib import Path
from tableqa.data import adapt, read_jsonl, write_jsonl, digest, table_fingerprint
from scripts.run_representation_study import load, save


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ['root','prior','repair','extensions']:
        p.add_argument('--'+name,type=Path,required=True)
    args = p.parse_args()
    spec = importlib.util.spec_from_file_location('tableqa.confirmation',args.root/'entry/confirmation.py')
    selector = importlib.util.module_from_spec(spec); spec.loader.exec_module(selector)
    prior = []; sources = []
    for phase, root in [('development',args.repair),('fresh-confirmation',args.repair),
                        ('confirmation',args.prior)]:
        for ds in ['wikitq','tabfact','fetaqa']:
            path = root/phase/ds/'samples.jsonl'; prior.extend(read_jsonl(path)); sources.append(path)
    raw = args.prior/'wikitq-complete'
    train_path = raw/'data/random-split-1-train.tsv'; dev_path = raw/'data/random-split-1-dev.tsv'
    wiki_train = adapt('wikitq',train_path,'train',raw)
    index = {'table_ids':{s['table_id'] for s in wiki_train},
             'fingerprints':{table_fingerprint(s['table']) for s in wiki_train}}
    sources += [train_path,dev_path]
    for ds in ['tabfact','fetaqa']:
        path = args.extensions/(ds+'-train-index.json'); other = load(path)
        index['table_ids'].update(other['table_ids']); index['fingerprints'].update(other['fingerprints'])
        sources.append(path)
    index = {k:sorted(v) for k,v in index.items()}
    audits = {}; frozen = {}
    for ds in ['wikitq','tabfact','fetaqa']:
        if ds == 'wikitq':
            candidates = adapt(ds,dev_path,'validation',raw)
        else:
            path = args.extensions/(ds+'-candidates.jsonl')
            candidates = read_jsonl(path); sources.append(path)
        if any(s['dataset'] != ds for s in candidates):
            raise ValueError('Wrong dataset in official candidate pool')
        samples, audit = selector.select_questions(candidates,prior,index,n=100,seed=2078)
        frozen[ds] = samples; audits[ds] = audit
    # 三组都足量后才落盘，任何不足均拒绝，不能用部分冻结冒充完成。
    for ds,samples in frozen.items():
        if (args.root/ds/'samples.jsonl').exists():
            raise ValueError('Never overwrite an existing confirmation set')
        write_jsonl(args.root/ds/'samples.jsonl',samples)
    save(args.root/'isolation-audit.json',{'passed':True,'datasets':audits,
        'prior_samples':len(prior),'prior_hash':digest(prior),'train_index_hash':digest(index),
        'sources':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
        'selector_sha256':hashlib.sha256((args.root/'entry/confirmation.py').read_bytes()).hexdigest(),
        'model_calls':0,'scores_read':False,'formal_test':False,
        'uncertainty_requirement':'paired table bootstrap, not independent-question bootstrap'})
    print(audits,flush=True)


if __name__ == '__main__': main()

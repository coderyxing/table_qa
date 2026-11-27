"""按原表配对重采样；同一表的多个问题始终一起进入一个bootstrap样本。

抽样单位是表，主指标仍按题计算。每次抽中一张表就保留其全部问题，
所以重采样后的题数可以变化；不能先算表均分再替代原定的按题准确率。
"""
import math
import random
from .analysis import index_records
from .data import table_fingerprint
from .evaluation import quantile


def table_groups(samples):
    """表内容指纹合并不同ID的同表别名，并拒绝同ID指向不同表的输入。"""
    if not samples:
        raise ValueError('Nonempty samples required')
    index_records(samples, 'clustered sample')
    identities, groups = {}, {}
    for i, sample in enumerate(samples):
        table_id = (sample['dataset'], sample['table_id'])
        fingerprint = table_fingerprint(sample['table'])
        if table_id in identities and identities[table_id] != fingerprint:
            raise ValueError('One table ID has inconsistent contents')
        identities[table_id] = fingerprint
        groups.setdefault((sample['dataset'], fingerprint), []).append(i)
    return [groups[key] for key in sorted(groups)]


def cluster_draws(samples, repeats=1000, seed=2078):
    """抽K张表且有放回；重复抽中时整张表的问题重复出现，不做去重。"""
    if type(repeats) is not int or repeats < 1:
        raise ValueError('Positive bootstrap repeats required')
    groups = table_groups(samples)
    rng = random.Random(seed)
    for _ in range(repeats):
        yield [i for _ in groups for i in groups[rng.randrange(len(groups))]]


def paired_accuracy(samples, a, b, repeats=10000, seed=2078):
    """a/b须为同一samples顺序的逐题官方分数；失败也应带零分进入。"""
    if len(samples) != len(a) or len(a) != len(b):
        raise ValueError('Exact paired score coverage required')
    if any(not isinstance(x, (int,float)) or not math.isfinite(x) or not 0 <= x <= 1
           for x in [*a,*b]):
        raise ValueError('Finite accuracy scores in 0..1 required')
    differences = [sum(b[i]-a[i] for i in draw)/len(draw)
                   for draw in cluster_draws(samples, repeats, seed)]
    am, bm = sum(a)/len(a), sum(b)/len(b)
    return {'n_questions':len(samples),'n_tables':len(table_groups(samples)),
            'a':am,'b':bm,'difference_b_minus_a':bm-am,
            'ci95':[quantile(differences,.025),quantile(differences,.975)],
            'repeats':repeats,'seed':seed,'bootstrap_unit':'original-table-fingerprint',
            'point_estimate_unit':'question','resampled_question_count':'variable',
            'uncertainty_scope':'paired tables; not training seeds or human factuality'}


def paired_freeform(samples, predictions_a, predictions_b, repeats=1000, seed=2078):
    """每次重算语料BLEU；ROUGE按题宏平均，失败文本沿用现有固定口径。"""
    from .reporting import freeform_texts, freeform_metrics
    import sacrebleu
    from rouge_score import rouge_scorer
    if not samples or any(s['dataset'] != 'fetaqa' for s in samples):
        raise ValueError('FeTaQA-only nonempty comparison required')
    a, b = freeform_texts(predictions_a,samples), freeform_texts(predictions_b,samples)
    if a['keys'] != b['keys']:
        raise ValueError('Paired prediction identities differ')
    # freeform_texts会按身份排序；表分组必须使用完全相同的样本顺序。
    indexed = index_records(samples, 'clustered freeform sample')
    aligned_samples = [indexed[key] for key in a['keys']]
    refs, ha, hb = a['references'], a['hypotheses'], b['hypotheses']
    rouge = rouge_scorer.RougeScorer(['rouge1','rouge2','rougeL'],use_stemmer=True)
    ra = [rouge.score(r,h) for r,h in zip(refs,ha)]
    rb = [rouge.score(r,h) for r,h in zip(refs,hb)]
    bleu = sacrebleu.metrics.BLEU()
    keys = ['sacrebleu','rouge1_f1','rouge2_f1','rougeL_f1']
    differences = {key:[] for key in keys}
    for draw in cluster_draws(aligned_samples,repeats,seed):
        rr = [refs[i] for i in draw]
        differences['sacrebleu'].append(
            bleu.corpus_score([hb[i] for i in draw],[rr]).score -
            bleu.corpus_score([ha[i] for i in draw],[rr]).score)
        for key in ['rouge1','rouge2','rougeL']:
            differences[key+'_f1'].append(sum(rb[i][key].fmeasure-ra[i][key].fmeasure for i in draw)/len(draw))
    full_a = freeform_metrics(predictions_a,samples)
    full_b = freeform_metrics(predictions_b,samples)
    return {'n_questions':len(samples),'n_tables':len(table_groups(aligned_samples)),
            'repeats':repeats,'seed':seed,'bootstrap_unit':'original-table-fingerprint',
            'resampled_question_count':'variable',
            'uncertainty_scope':'paired tables; not training seeds or human factuality',
            'metrics':{key:{'a':full_a[key],'b':full_b[key],
                'difference_b_minus_a':full_b[key]-full_a[key],
                'ci95':[quantile(differences[key],.025),quantile(differences[key],.975)]}
                for key in keys}}

"""CPU准备嵌套官方答案训练池，不加载模型、不训练、不读取评测答案选题。

现有512来源按原顺序作为前缀，从完整官方train补齐；新来源按固定哈希
选择，TabFact仅利用训练标签平衡。所有开发／保留表的ID与指纹全局排除。
数据准备不代表已经决定扩量，后续训练必须另存配置与独立产物。
"""
import argparse
from collections import Counter
import csv
from functools import lru_cache
import hashlib
import json
from pathlib import Path

from tableqa.accuracy_repair import official_qa_record
from tableqa.accuracy_training import preflight_record
from tableqa.data import digest,example,read_jsonl,table_fingerprint,wtq_unescape,write_jsonl,fetaqa_metadata
from tableqa.row_abstracts import validate_answer
from scripts.run_accuracy_study import cfg,source_hash
from scripts.run_representation_study import load,save


def require(condition,message):
    """不能在python -O下忽略来源或隔离校验。"""
    if not condition:raise ValueError(message)


def candidate_order(ids,dataset,anchors,seed=2058):
    """锚点逐字保留；后续排序只依赖题ID，不依赖答案或模型成绩。"""
    require(len(anchors)==len(set(anchors)),'Duplicate anchor IDs')
    available=set(ids)
    require(set(anchors)<=available,'Anchor absent from official train')
    remaining=sorted(available-set(anchors),key=lambda uid:digest([seed,dataset,uid]))
    return anchors+remaining


def isolated(sample,ids,fingerprints):
    """采用全数据集统一禁用表集合，挡住不同ID的同内容原表。"""
    return sample['table_id'] not in ids and table_fingerprint(sample['table']) not in fingerprints


class OfficialTrain:
    """只索引训练划分；按需规范化题目，避免为九万道题复制表格。

    转换与data.adapt保持同一字段和转义口径。锚点还必须与之前冻结的
    完整规范样本摘要一致，避免另一份数据版本被误当作同一个训练池。
    """
    def __init__(self,dataset,root):
        self.dataset=dataset;self.root=root.resolve();self.table_files={}
        if dataset=='wikitq':
            path=root/'data/random-split-1-train.tsv'
            with path.open(encoding='utf-8',newline='') as f:
                rows=list(csv.DictReader(f,delimiter='\t'))
            self.index={r['id']:r for r in rows}
            require(len(self.index)==len(rows),'Duplicate WTQ official IDs')
        elif dataset=='tabfact':
            path=root/'tokenized_data/train_examples.json'
            self.tables=load(path);self.index={}
            for tid,(questions,labels,caption) in self.tables.items():
                require(len(questions)==len(labels),'Official TabFact label mismatch')
                self.index.update({f'{tid}:{i}':(tid,i) for i in range(len(questions))})
        elif dataset=='fetaqa':
            path=root/'data/fetaQA-v1_train.jsonl'
            rows=read_jsonl(path);self.index={str(r['feta_id']):r for r in rows}
            require(len(self.index)==len(rows),'Duplicate FeTaQA official IDs')
        else:raise ValueError('Unsupported official dataset')
        self.source_file=path;self.source_sha256=hashlib.sha256(path.read_bytes()).hexdigest()

    @lru_cache(maxsize=64)
    def cells(self,relative,delimiter):
        """表文件限定在提供的官方根目录内；保存实际读入字节的摘要。"""
        p=(self.root/relative).resolve()
        require(p.is_relative_to(self.root),'Official table escaped root')
        self.table_files[str(p.relative_to(self.root))]=hashlib.sha256(p.read_bytes()).hexdigest()
        with p.open(encoding='utf-8',newline='') as f:
            return list(csv.reader(f,delimiter=delimiter,**({'escapechar':'\\'} if delimiter==',' else {})))

    def sample(self,uid):
        """恢复规范原题与官方标签；不修改表值，也不调用模型生成答案。"""
        ds=self.dataset;r=self.index[uid]
        if ds=='wikitq':
            cells=self.cells(r['context'],',')
            return example(ds,'train',uid,r['context'],cells[0],cells[1:],
                wtq_unescape(r['utterance']),[wtq_unescape(v) for v in r['targetValue'].split('|')])
        if ds=='tabfact':
            tid,i=r;questions,labels,caption=self.tables[tid]
            cells=self.cells('data/all_csv/'+tid,'#')
            return example(ds,'train',uid,tid,cells[0],cells[1:],questions[i],int(labels[i]),title=caption)
        cells=r['table_array']
        return example(ds,'train',uid,digest(cells),cells[0],cells[1:],r['question'],r['answer'],
            highlighted_cells=r.get('highlighted_cell_ids',[]),**fetaqa_metadata(r))


def prepare(args):
    """准备来源及逐条真实tokenizer预检；输出目录存在时拒绝覆盖。"""
    from transformers import AutoTokenizer
    require(args.n>=512 and args.n%2==0,'Use even pool size >=512')
    require(not args.output.exists(),'Preserve existing candidate pool')
    evaluation=[]
    for phase,root in [('development',args.repair),('fresh-confirmation',args.repair),('confirmation',args.prior)]:
        for ds in ['wikitq','tabfact','fetaqa']:
            evaluation.extend(read_jsonl(root/phase/ds/'samples.jsonl'))
    excluded_ids={s['table_id'] for s in evaluation}
    excluded_fp={table_fingerprint(s['table']) for s in evaluation}
    tokenizer=AutoTokenizer.from_pretrained(args.model,local_files_only=True)
    for ds,raw in [('wikitq',args.wikitq),('tabfact',args.tabfact),('fetaqa',args.fetaqa)]:
        official=OfficialTrain(ds,raw)
        anchors=read_jsonl(args.anchor/ds/'source-samples.jsonl')
        require(len(anchors)==512 and all(s['dataset']==ds and s['split']=='train' for s in anchors),'Expected frozen 512 train anchors')
        anchor_rows=read_jsonl(args.anchor/ds/'records.jsonl')
        anchor_by_id={s['id']:s for s in anchors}
        order=candidate_order(official.index,ds,[s['id'] for s in anchors])
        samples=[];records=[];audit=[];labels=Counter();input_lengths=[];target_lengths=[]
        for uid in order:
            s=official.sample(uid);reason=None
            if uid in anchor_by_id:require(digest(s)==digest(anchor_by_id[uid]),'Official anchor bytes differ: '+uid)
            if not isolated(s,excluded_ids,excluded_fp):reason='evaluation_table_overlap'
            elif ds=='tabfact' and labels[str(s['reference'])]>=args.n//2:reason='label_quota_filled'
            else:
                try:
                    validate_answer({'answer':s['reference']},s['task'])
                    row=official_qa_record(s,cfg());encoded=preflight_record(row,tokenizer)
                except ValueError as exc:reason='invalid_or_over_budget: '+str(exc)
            audit.append({'dataset':ds,'id':uid,'excluded':reason})
            if uid in anchor_by_id:require(reason is None,'Frozen anchor no longer eligible: '+uid)
            if reason:continue
            samples.append(s);records.append(row);labels[str(s['reference'])]+=1
            prompt=sum(t==-100 for t in encoded['labels'])
            input_lengths.append(prompt);target_lengths.append(len(encoded['labels'])-prompt)
            if len(samples)==args.n:break
        require(len(samples)==args.n,f'{ds}: insufficient isolated in-budget official sources')
        require(samples[:512]==anchors and records[:512]==anchor_rows,'Nested source/record prefix changed')
        if ds=='tabfact':require(labels==Counter({'0':args.n//2,'1':args.n//2}),'TabFact not balanced')
        root=args.output/ds
        write_jsonl(root/'source-samples.jsonl',samples);write_jsonl(root/'records.jsonl',records)
        write_jsonl(root/'selection-audit.jsonl',audit)
        save(root/'protocol.json',{'method':'official-qa-nested-pool-v1','dataset':ds,'n':args.n,
            'prepared_only':True,'training_launched':False,'seed':2058,'anchor_n':512,
            'sources_hash':digest(samples),'records_hash':digest(records),'anchor_hash':digest(anchors),
            'source_file_sha256':official.source_sha256,'table_file_sha256':official.table_files,
            'source_hash':source_hash(),'entry_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'evaluation_hash':digest(evaluation),'evaluation_count':len(evaluation),
            'excluded_table_id_overlap':0,'excluded_table_fingerprint_overlap':0,
            'max_input_tokens':max(input_lengths),'max_target_tokens':max(target_lengths),
            'supervised_tokens_per_epoch':sum(target_lengths),'distinct_tables':len({s['table_id'] for s in samples}),
            'teacher_chain_supervision':False,'human_factuality':None})
        print(json.dumps({'prepared':ds,'n':args.n,'anchor_n':512,'max_input':max(input_lengths),
            'supervised_tokens_per_epoch':sum(target_lengths),'training_launched':False}),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['anchor','repair','prior','wikitq','tabfact','fetaqa','output']:
        p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--model',required=True);p.add_argument('--n',type=int,default=4096)
    prepare(p.parse_args())


if __name__=='__main__':main()

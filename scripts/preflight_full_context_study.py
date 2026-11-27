"""在原8a库上CPU核验FeTaQA教师＋QA章节标题干预，不调用生成模型。

独立加载新模块，不改8a库。只重建原开发100题，官方来源逐字核对；
与旧提示相比只允许新增section_title。旧准备上的QA预算不代表新计划预算。
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

from tableqa.accuracy_repair import prepare as baseline_prepare, qa_messages
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.models import ReplayModel
from tableqa.representation import restored_rows
from scripts.run_accuracy_study import cfg, source_hash
from scripts.run_representation_study import load, save


def require(ok,message):
    if not ok:raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    value=importlib.util.module_from_spec(spec);sys.modules[name]=value;spec.loader.exec_module(value)
    return value


def main():
    from transformers import AutoTokenizer
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['baseline','raw','modules','teacher-tokenizer','qa-tokenizer','output']:
        p.add_argument('--'+name,type=Path,required=True)
    args=p.parse_args();require(not args.output.exists(),'Preserve full-context preflight')
    prior=load(args.baseline/'protocol.json')
    require(source_hash()==prior['source_hash']=='8a19a66b018c6eb73f890f4fdd86415f1aa1c67039d769b816e465122c7adc52',
            'Execute this entry against the original verified 8a library')
    for name,value in prior['files'].items():require(sha(args.baseline/name)==value,'Baseline file changed')
    require(sha(args.modules/'context_study.py')==prior['module_sha256'],'QA-only helper changed')
    content=args.raw.read_bytes();blob=hashlib.sha1(b'blob '+str(len(content)).encode()+b'\0'+content).hexdigest()
    require(blob=='4408edee95173a1270e0367a9c6e67388c734084','Wrong official dev Git blob')
    official={str(r['feta_id']):r for r in read_jsonl(args.raw)}
    require(len(official)==1001,'Official dev coverage differs')
    samples=read_jsonl(args.baseline/'samples.jsonl');preps=read_jsonl(args.baseline/'preparations.jsonl')
    sections=load(args.baseline/'sections.json');baseline=read_jsonl(args.baseline/'baseline.jsonl')
    require(len(samples)==len(preps)==len(baseline)==100,'Incomplete fixed development')
    load_module('tableqa.context_study',args.modules/'context_study.py')
    study=load_module('tableqa.full_context_study',args.modules/'full_context_study.py')
    tokens={}
    for role in ['teacher','qa']:
        folder=getattr(args,role+'_tokenizer');verification=load(folder/'verification.json')
        for name,value in verification['files'].items():require(sha(folder/name)==value['sha256'],'Tokenizer changed')
        tokens[role]=AutoTokenizer.from_pretrained(folder,local_files_only=True)
    rows=[];exports=[]
    for sample,prep,base in zip(samples,preps,baseline):
        original=official[sample['id']];section=original.get('table_section_title')
        require(sample['question']==original['question'] and sample['reference']==original['answer']
                and sample['title']==original['table_page_title'],'Official sample identity differs')
        require(sample['table']=={'headers':original['table_array'][0],'rows':original['table_array'][1:]},
                'Official public matrix differs')
        require(sections[sample['id']]==section,'Section provenance differs')
        fixture={'operations':[{'op':'Generate_key_rows_abstract'}]}
        old=baseline_prepare(sample,ReplayModel([fixture]),cfg(),'R2')['generation_trace'][0]['messages']
        require(old==prep['generation_trace'][0]['messages'],'Old first plan prompt differs')
        new=study.prepare(sample,ReplayModel([fixture]),cfg(),section)['generation_trace'][0]['messages']
        require(new[0]==old[0],'Teacher system prompt changed')
        a=json.loads(old[1]['content']);b=json.loads(new[1]['content'])
        if section:require(b.pop('section_title')==section,'Missing teacher public section')
        require(a==b,'Teacher intervention changed more than section metadata')
        length=lambda messages,role:len(tokens[role].apply_chat_template(messages,tokenize=True,add_generation_prompt=True))
        row={'id':sample['id'],'section_nonempty':bool(section),'old_teacher_tokens':length(old,'teacher'),
             'new_teacher_tokens':length(new,'teacher'),'fixed_old_preparation_status':prep['status']}
        if prep['status']=='prepared':
            retained=restored_rows(sample,prep);old_qa=qa_messages(sample,retained,'table')
            require(old_qa==base['initial_messages'],'Old QA prompt differs')
            new_qa=sys.modules['tableqa.context_study'].messages(sample,retained,'table',section)
            a=json.loads(old_qa[1]['content']);b=json.loads(new_qa[1]['content'])
            if section:require(b.pop('section_title')==section,'Missing QA public section')
            require(a==b and old_qa[0]==new_qa[0],'QA intervention changed other fields')
            row.update(old_qa_tokens=length(old_qa,'qa'),new_qa_tokens=length(new_qa,'qa'))
        rows.append(row);exports.append({'id':sample['id'],'messages':new})
    args.output.mkdir(parents=True);write_jsonl(args.output/'teacher-prompts.jsonl',exports)
    result={'stage':'CPU public metadata preflight only; no inference or training','n':100,
        'base_source_hash':source_hash(),'samples_hash':digest(samples),'method':study.identity(cfg()),
        'official_dev_git_blob':blob,'module_hashes':{name:sha(args.modules/(name+'.py')) for name in ['context_study','full_context_study']},
        'teacher_over_3584':sum(r['new_teacher_tokens']>3584 for r in rows),
        'teacher_max':max(r['new_teacher_tokens'] for r in rows),
        'qa_scope':'old fixed preparations only; not assurance for new plans',
        'fixed_qa_over_3584':sum(r.get('new_qa_tokens',0)>3584 for r in rows),
        'section_nonempty':sum(r['section_nonempty'] for r in rows),'rows':rows,
        'prompts_sha256':sha(args.output/'teacher-prompts.jsonl'),
        'independent_entry_sha256':sha(__file__),'confirmation_or_test_model_calls':0,
        'sample_scope':'original fixed development100; official dev container parsed for identity lookup only',
        'other_dev_answers_used_for_selection_or_inference':False}
    save(args.output/'preflight.json',result)
    print({k:v for k,v in result.items() if k not in ['rows','method','module_hashes']})


if __name__=='__main__':main()

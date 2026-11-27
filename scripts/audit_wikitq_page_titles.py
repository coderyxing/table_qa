"""官方训练池标题覆盖及真实首轮预算审计；不生成计划/答案或修改默认。"""
import argparse
import json
from pathlib import Path

from tableqa.accuracy_repair import transform_plan
from tableqa.core import TableState
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.inference import public, context, system_prompt
from tableqa.models import ReplayModel
from tableqa.wikitq_context import load_title, metadata_path, prepare
from scripts.run_accuracy_study import cfg
from scripts.run_fixed_context_qa import sha, require


def first_messages(sample, settings):
    """与真实R2首次调用逐字对照，禁止把答案或整个元数据对象拼入提示。"""
    x=public(sample);state=TableState.from_table(x['table'])
    messages=[{'role':'system','content':system_prompt(settings.mode,settings.typed_quantities,
        settings.semantic_extract,settings.tool_demonstrations,settings.operation_protocol)},
        {'role':'user','content':context(x,state,[],settings.mode,settings.compact,settings.evidence,
            settings.max_block,readable_evidence=settings.readable_evidence,
            operation_protocol=settings.operation_protocol)}]
    return transform_plan(x,messages,'R2')


def audit(pool_path, protocol_path, metadata_root, registry_path, tokenizer_path, models_path, output):
    from transformers import AutoTokenizer
    require(not output.exists(),'Preserve prior title audit')
    pool=read_jsonl(pool_path)
    p=json.loads(protocol_path.read_text(encoding='utf-8'))
    registry=json.loads(registry_path.read_text(encoding='utf-8'))
    models=json.loads(models_path.read_text(encoding='utf-8'))
    require(len(pool)==4096 and digest(pool)==p['sources_hash'],'Verified source pool differs')
    require(all(s['dataset']=='wikitq' and s['split']=='train' for s in pool),'Non-train sources')
    require(registry['canonical_train_pool_hash']==digest(pool),'Metadata pool identity differs')
    paths={metadata_path(s['table_id']) for s in pool}
    require(set(registry['files'])==paths,'Metadata registry must cover exactly this train pool')
    token_files={n:sha(tokenizer_path/n) for n in ('tokenizer.json','tokenizer_config.json','vocab.json','merges.txt')}
    require(all(models['model_files']['teacher'][n]==h for n,h in token_files.items()),'Teacher tokenizer differs')
    tokenizer=AutoTokenizer.from_pretrained(tokenizer_path,local_files_only=True)
    settings=cfg();rows=[];actual_entry_checks=0
    for i,sample in enumerate(pool):
        enriched=load_title(sample,metadata_root,registry)
        require(enriched['table']==sample['table'] and enriched['question']==sample['question']
                and enriched['reference']==sample['reference'],'Enrichment changed source data')
        old=first_messages(sample,settings);new=first_messages(enriched,settings)
        if i<5:
            raw=(metadata_root/metadata_path(sample['table_id'])).read_bytes()
            # 显式测试替身，仅核对消息提取路径，不当作新教师结果或可采集轨迹。
            fixture=prepare(sample,ReplayModel([{'operations':[{'op':'Generate_key_rows_abstract'}]}]),
                            settings,raw,registry)
            require(fixture['generation_trace'][0]['messages']==new,'Real preparation prompt differs')
            actual_entry_checks+=1
        a=tokenizer.apply_chat_template(old,tokenize=True,add_generation_prompt=True)
        b=tokenizer.apply_chat_template(new,tokenize=True,add_generation_prompt=True)
        rows.append({'id':sample['id'],'table_id':sample['table_id'],
            'old_title':sample.get('title',''),'new_title':enriched['title'],
            'metadata_identity':enriched['page_title_provenance'],
            'old_input_tokens':len(a),'new_input_tokens':len(b),
            'old_messages_hash':digest(old),'new_messages_hash':digest(new),
            'old_input_ids_hash':digest(a),'new_input_ids_hash':digest(b)})
    result={'scope':'official train pool CPU context/length audit; not accuracy or GPU runtime freeze',
        'sources':len(rows),'tables':len(paths),'verified_metadata_blobs':len(paths),
        'original_empty_title_sources':sum(not r['old_title'] for r in rows),
        'enriched_nonempty_title_sources':sum(bool(r['new_title']) for r in rows),
        'old_max_input':max(r['old_input_tokens'] for r in rows),
        'new_max_input':max(r['new_input_tokens'] for r in rows),
        'old_over3584':sum(r['old_input_tokens']>3584 for r in rows),
        'new_over3584':sum(r['new_input_tokens']>3584 for r in rows),
        'newly_over3584':sum(r['old_input_tokens']<=3584<r['new_input_tokens'] for r in rows),
        'real_entry_fixture_message_checks':actual_entry_checks,'samples_selected_for_inference':0,
        'model_generations':0,'model_summaries':False,'weight_training':False,'default_changed':False,
        'running_pair_source_or_inputs_changed':False,
        'input_budget':3584,'output_budget':512,'rows_hash':digest(rows),
        'inputs_sha256':{'pool':sha(pool_path),'pool_protocol':sha(protocol_path),
                         'registry':sha(registry_path),'model_protocol':sha(models_path)},
        'teacher_tokenizer_files':token_files,
        'source_authenticity':'inherits prior complete official train canonical verification via exact pool hash',
        'future_policy':'freeze new independent training-source comparison; retain overbudget and failed sources; no automatic adoption'}
    output.mkdir(parents=True)
    write_jsonl(output/'cases.jsonl',rows)
    (output/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('pool','protocol','metadata-root','registry','tokenizer','models','output'):
        p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();audit(a.pool,a.protocol,a.metadata_root,a.registry,a.tokenizer,a.models,a.output)

"""只读官方缓存核验32B/3B候选消息token一致性，不联网/加载权重。"""
import hashlib
import json
from pathlib import Path
from transformers import AutoTokenizer

from tableqa.component_messages import plan_messages, method_spec


def main():
    root=Path(__file__).resolve().parents[1]
    budget=json.loads((root/'runs/component-messages-cpu-20261119/budget.json').read_text(encoding='utf-8'))
    if budget['method']!=method_spec():raise ValueError('Message protocol changed')
    identities={}
    paths={role:root/f'runs/hitab-extension-20261117/{name}-tokenizer'
           for role,name in [('teacher','teacher'),('qa','qa')]}
    expected={'teacher':'5ede1c97bbab6ce5cda5812749b4c0bdf79b18dd','qa':'aa8e72537993ba99e69dfaafa59ed015b17504d1'}
    for role,path in paths.items():
        verified=json.loads((path/'verification.json').read_text(encoding='utf-8'))
        if verified['revision']!=expected[role]:raise ValueError('Tokenizer revision mismatch')
        identities[role]={'revision':expected[role],'files':{}}
        for name in ['tokenizer.json','tokenizer_config.json','vocab.json','merges.txt']:
            raw=(path/name).read_bytes();sha=hashlib.sha256(raw).hexdigest()
            blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
            entry=verified['files'][name]
            if sha!=entry['sha256'] or blob!=entry['git_blob'] or len(raw)!=entry['bytes']:
                raise ValueError('Official tokenizer byte verification failed')
            identities[role]['files'][name]=sha
    if identities['teacher']['files']!=identities['qa']['files']:raise ValueError('Encoding files differ')
    tokenizers={role:AutoTokenizer.from_pretrained(str(path),local_files_only=True,trust_remote_code=False) for role,path in paths.items()}
    source=root/'runs/accuracy-qa-scale-4096-20261115/final-verified/fetaqa/source-samples.jsonl'
    if hashlib.sha256(source.read_bytes()).hexdigest()!=budget['source_sha256']:raise ValueError('Source changed')
    samples=[json.loads(l) for l in source.read_text(encoding='utf-8').splitlines()]
    lengths={r['id']:r['input_tokens'] for r in budget['plan_lengths']}
    for sample in samples:
        messages=plan_messages(sample)
        tokens={role:t.apply_chat_template(messages,tokenize=True,add_generation_prompt=True) for role,t in tokenizers.items()}
        if tokens['teacher']!=tokens['qa'] or len(tokens['teacher'])!=lengths[sample['id']]:
            raise ValueError('Actual token IDs differ')
    fixture=json.loads((root/'runs/component-chain-cpu-20261119/verification.json').read_text(encoding='utf-8'))
    target=json.dumps({'operations':fixture['operations']},ensure_ascii=False,separators=(',',':'))
    output_tokens=len(tokenizers['teacher'].encode(target,add_special_tokens=False))
    result={'identities':identities,'all_4096_training_message_token_ids_identical':True,
            'maximum_input':budget['maximum_plan_input'],'input_budget':3584,
            'researcher_fixture_plan_json_tokens':output_tokens,'generation_budget':512,
            'real_model_output_length_verified':False,'repair_input_budget_verified':False,
            'new_model_calls':0,'new_training_records':0,'weights_loaded':False}
    out=root/'runs/component-runtime-cpu-20261119';out.mkdir(parents=True,exist_ok=True)
    (out/'tokenizer-verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='identities'},ensure_ascii=False))


if __name__=='__main__':main()

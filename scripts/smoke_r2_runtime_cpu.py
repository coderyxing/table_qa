"""同20道公开train题的恢复接口CPU合成回放；不是模型答案或训练监督。"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from transformers import AutoTokenizer

from tableqa.component_runtime import predict_component_candidate
from tableqa.models import ReplayModel


def main():
    root=Path(__file__).resolve().parents[1];out=root/'runs/r2-runtime-budget-20261119'
    if (out/'cpu-smoke.json').exists():raise ValueError('Preserve existing CPU smoke')
    sources=json.loads((root/'runs/row-structure-pair-ready-v3-20261119/public-samples.json').read_text(encoding='utf-8'))
    tokenizers={phase:AutoTokenizer.from_pretrained(str(root/f'runs/hitab-extension-20261117/{role}-tokenizer'),
                local_files_only=True,trust_remote_code=False) for phase,role in [('plan','teacher'),('qa','qa')]}
    class Synthetic(ReplayModel):
        def __init__(self,responses,tokenizer):super().__init__(responses);self.tokenizer=tokenizer
        def generate(self,messages):
            response=super().generate(messages);text=response['text']
            ids=self.tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True)
            output=self.tokenizer.encode(text,add_special_tokens=False)
            return {**response,'raw_text':text,'input_token_ids':ids,'output_token_ids':output,
                    'input_tokens':len(ids),'output_tokens':len(output),'backend':'CPU-synthetic-not-real-LLM'}
    class Recorded(ReplayModel):
        def __init__(self,entries):self.entries=entries;self.used=0
        def generate(self,messages):
            entry=self.entries[self.used];self.used+=1
            if messages!=entry['messages']:raise AssertionError('CPU message replay differs')
            return deepcopy(entry['response'])
    records=[]
    for row in sources:
        sample=row['public_sample']
        record=predict_component_candidate(sample,
            Synthetic([{'operations':[{'op':'Generate_key_rows_abstract'}]}],tokenizers['plan']),
            Synthetic([{'answer':'CPU replay fixture only; not a factual model answer.'}],tokenizers['qa']),
            tokenizers=tokenizers,plan_variant='r2_compatible')
        if record['status']!='ok':raise AssertionError(record['failure'])
        entries=record['generation_trace'];teacher=Recorded([e for e in entries if e['phase']=='plan']);qa=Recorded([e for e in entries if e['phase']=='qa'])
        replay=predict_component_candidate(sample,teacher,qa,tokenizers=tokenizers,plan_variant='r2_compatible')
        for field in ['answer','status','failure','operations','execution_trace','budget_checks','method']:
            if record[field]!=replay[field]:raise AssertionError('CPU replay differs: '+field)
        for entry in entries:
            response=entry['response'];tokenizer=tokenizers[entry['phase']]
            if tokenizer.decode(response['output_token_ids'],skip_special_tokens=True)!=response['text']:
                raise AssertionError('Synthetic output token decode differs')
        records.append(record)
    result={'scope':'CPU synthetic fixture and independent message/trace replay only','questions':len(records),
            'synthetic_backend_calls':sum(r['metrics']['model_calls'] for r in records),
            'new_real_model_calls':0,'new_training_records':0,'accuracy_improvement_proven':False,'records':records,
            'code_hashes':{p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in
                          ['scripts/smoke_r2_runtime_cpu.py','tableqa/r2_messages.py','tableqa/component_runtime.py']}}
    out.mkdir(exist_ok=True);(out/'cpu-smoke.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k not in ['records','code_hashes']}))


if __name__=='__main__':main()

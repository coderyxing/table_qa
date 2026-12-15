"""第四章逐题采集和独立重放；失败保留、无答案筛路或自动训练批准。"""
from copy import deepcopy
from dataclasses import asdict
import json

from .data import digest,table_fingerprint
from .longtable import predict_longtable,Protocol
from .models import ContextLimitError

METHOD='chapter4-common-episode-collection-v1'


def binding(sample,protocol):
    if sample['dataset']!='databench' or sample['split']!='train':
        raise ValueError('Collection binding requires DataBench train')
    return {'method':METHOD,'dataset':sample['dataset'],'id':sample['id'],
        'public_source':digest({k:sample[k] for k in ('question','table','table_id')}),
        'protocol':asdict(protocol)}


def _execute(sample,model,tokenizer,protocol):
    try:return predict_longtable(sample,model,tokenizer,protocol),None
    except Exception as exc:
        # 执行器未捕获异常也有一条源记录，不会从共同来源分母消失。
        return None,{'type':type(exc).__name__,'message':str(exc)}


def collect(sample,model,tokenizer,protocol):
    if sample['dataset']!='databench' or sample['split']!='train':
        raise ValueError('Teacher collection requires DataBench training sources')
    events=[]
    class Recorder:
        def generate(self,messages):
            event={'messages':deepcopy(messages)};events.append(event)
            try:response=model.generate(messages)
            except (ValueError,KeyError,TypeError,RuntimeError,OSError,StopIteration) as exc:
                if isinstance(exc,ContextLimitError):
                    event['error']={'type':'ContextLimitError','args':[exc.tokens,exc.limit]}
                else:
                    kind=next(k for k in (KeyError,TypeError,StopIteration,OSError,RuntimeError,ValueError) if isinstance(exc,k))
                    event['error']={'type':kind.__name__,'args':list(exc.args)}
                raise
            event['response']=deepcopy(response);return response
    prediction,error=_execute(sample,Recorder(),tokenizer,protocol)
    return {'binding':binding(sample,protocol),'prediction':prediction,'unhandled_exception':error,
        'backend_events':events,'training_approved':False,'semantic_review':'not_performed'}


def replay(sample,record,tokenizer,protocol):
    if record['binding']!=binding(sample,protocol) or record['training_approved']:
        raise ValueError('Collection identity/protocol changed or unreviewed approval')
    events=record['backend_events']
    class Recorded:
        used=0;diverged=False
        def generate(self,messages):
            if self.used>=len(events):
                self.diverged=True;raise ValueError('Unexpected collection replay request')
            event=events[self.used];self.used+=1
            if event['messages']!=messages:
                self.diverged=True;raise ValueError('Collection request differs')
            if 'error' in event:
                error=event['error'];kind=error['type']
                classes={c.__name__:c for c in (ContextLimitError,ValueError,KeyError,TypeError,RuntimeError,OSError,StopIteration)}
                if kind not in classes:raise ValueError('Unknown replay backend failure')
                raise classes[kind](*error['args'])
            return deepcopy(event['response'])
    backend=Recorded();prediction,error=_execute(sample,backend,tokenizer,protocol)
    if backend.diverged or backend.used!=len(events) or error!=record['unhandled_exception']:
        raise ValueError('Collection exception/event coverage differs')
    old=record['prediction']
    if (old is None)!=(prediction is None):raise ValueError('Collection status differs')
    if prediction is not None:
        def stable(value):
            value=deepcopy(value)
            value['metrics']={k:v for k,v in value['metrics'].items() if not k.endswith('_seconds')}
            return value
        if stable(prediction)!=stable(old):raise ValueError('Collection execution or budget differs')
    return {'events_replayed':backend.used,'training_approved':False,'semantic_review':'not_performed'}


def verify_tokens(record,teacher_tokenizer,student_tokenizer):
    """真实返回的IDs与冻结tokenizer核对；未返回响应的成本不能补零。"""
    returned=failed=0;student_max=teacher_max=0
    for event in record['backend_events']:
        messages=event['messages']
        teacher=list(teacher_tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True))
        student=list(student_tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True))
        teacher_max=max(teacher_max,len(teacher));student_max=max(student_max,len(student))
        if 'error' in event:
            failed+=1
            if event['error']['type']=='ContextLimitError' and event['error']['args']!=[len(teacher),3584]:
                raise ValueError('Actual teacher context failure differs')
            continue
        response=event['response'];output=response.get('output_token_ids')
        if (response.get('input_token_ids')!=teacher or not isinstance(output,list) or
                response.get('input_tokens')!=len(teacher) or response.get('output_tokens')!=len(output) or
                teacher_tokenizer.decode(output,skip_special_tokens=True)!=response.get('raw_text')):
            raise ValueError('Actual collected token IDs/counts/decode differ')
        if len(student)>3584 or len(teacher)>3584 or len(output)>512:
            raise ValueError('Returned response exceeds frozen collection budget')
        returned+=1
    return {'returned_responses_verified':returned,'backend_failures_without_output':failed,
        'max_teacher_input':teacher_max,'max_student_input':student_max,
        'all_attempt_costs_known':failed==0,'training_approved':False}


def collect_batch(samples,registration,materialize,model,teacher_tokenizer,student_tokenizer,output):
    """完整共同来源清单才可运行；materialize须来自预检认证的原表加载器。

    该入口不验证远端权重文件或批准训练，部署器必须先完成冻结预检。
    异常终止保留已有记录，禁止从部分输出猜测完整实验已完成。
    """
    variants={('L2','none'):3,('L3','none'):3,('L4','none'):5,
        ('L4','no_probe'):5,('L4','generic_feedback'):5}
    expected={(i,g,a) for i in range(100) for g,a in variants}
    episodes=registration['episodes'];seen=set()
    if (len(samples)!=100 or len({s['id'] for s in samples})!=100 or
            any(s['dataset']!='databench' or s['split']!='train' for s in samples) or
            registration['samples_hash']!=digest(samples) or len(episodes)!=500):
        raise ValueError('Exact isolated common train100/500 registration required')
    for item in episodes:
        key=(item['source_index'],item['group'],item['ablation'])
        if key not in expected or key in seen:raise ValueError('Missing/duplicate/unexpected collection task')
        seen.add(key);index,g,a=key;sample=samples[index]
        if (item['id']!=sample['id'] or item['table_id']!=sample['table_id'] or
                item['max_calls']!=variants[g,a] or item['repair_cap']!=int(g=='L4')):
            raise ValueError('Collection source or budget differs')
    if seen!=expected or registration['max_generation_attempts']!=2100:
        raise ValueError('Complete task budget required')
    if output.exists():raise FileExistsError('Never overwrite or restart a collection directory')
    output.mkdir(parents=True);(output/'registration.json').write_text(json.dumps(registration,ensure_ascii=False)+'\n',encoding='utf-8')
    completed=attempts=0;groups={}
    ordered=sorted(episodes,key=lambda x:(samples[x['source_index']]['table_id'],x['source_index'],x['group'],x['ablation']))
    for item in ordered:
        index=item['source_index'];source=samples[index];sample=materialize(source)
        if (any(sample.get(k)!=source.get(k) for k in source if k!='table') or
                table_fingerprint(sample['table'])!=source['table_fingerprint']):
            raise ValueError('Materialized original source differs')
        protocol=Protocol(item['group'],item['ablation'])
        record=collect(sample,model,student_tokenizer,protocol)
        token_proof=verify_tokens(record,teacher_tokenizer,student_tokenizer)
        replay_proof=replay(sample,record,student_tokenizer,protocol)
        calls=len(record['backend_events']);attempts+=calls
        if calls>item['max_calls'] or attempts>2100:raise ValueError('Collection call budget exceeded')
        key=item['group']+'_'+item['ablation'];groups[key]=groups.get(key,0)+1
        path=output/(f'{index:03d}-'+key+'.json')
        path.write_text(json.dumps({'source_index':index,'episode':item,'record':record,
            'fixture_only':registration.get('fixture_only',False),
            'token_proof':token_proof,'replay_proof':replay_proof},ensure_ascii=False)+'\n',encoding='utf-8')
        completed+=1
        (output/'progress.json').write_text(json.dumps({'completed':completed,'total':500,'attempts':attempts})+'\n')
    result={'completed':completed,'groups':groups,'attempts':attempts,'training_approved':False,
        'fixture_only':registration.get('fixture_only',False),
        'semantic_review':'not_performed','official_accuracy':None}
    (output/'report.json').write_text(json.dumps(result,indent=2)+'\n');return result

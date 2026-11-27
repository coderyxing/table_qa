"""合成QA读出课程：教模型读执行结果，不采集或批准任何教师操作链。

只生成虚构实体和程序可核验的答案；不读取开发题、参考答案或旧预测。
构造用的操作仅用于CPU验证，不进入QA输入或监督目标，也不是模型轨迹。
这属于待验收的答案监督候选，不能替代真实训练链的70%质量门槛。
"""
import json
import random

from .accuracy_repair import qa_messages, QA_BASE, QA_TASK
from .core import TableState, run_plan
from .data import example, digest
from .row_abstracts import source_rows
from .operation_language import FOUR_TYPES

FAMILIES=('row_count','group_sum','filtered_scalar','cross_column_count','difference','verbatim_entity')
VERSION='synthetic-execution-readout-v2-balanced'


def case(index, seed=2223):
    """返回公开样本、构造证据的计算和独立于执行器的Python目标值。"""
    rng=random.Random(f'{seed}:{index}');family=FAMILIES[index%len(FAMILIES)]
    n=rng.randrange(0,11);prefix=f'Synth{index}'
    headers=['Entity','Category','Measure']
    rows=[[f'{prefix}_{i}',f'{prefix}_G{i%3}',rng.randrange(0,14)] for i in range(n)]
    operations=[]
    if family=='row_count':
        question='How many entries are in the supplied evidence?';target=str(len(rows))
    elif family=='group_sum':
        question='How many original entries do all the shown groups represent in total?';target=str(len(rows))
        operations=[{'op':'group_aggregate','by':['c1'],'aggregations':[{'fn':'count','as':'total'}]}]
    elif family=='filtered_scalar':
        threshold=rng.randrange(1,12)
        question=f'How many entries have Measure at least {threshold}?'
        target=str(sum(r[2]>=threshold for r in rows))
        operations=[{'op':'filter','column':'c2','cmp':'ge','value':threshold,'type':'number'},
                    {'op':'group_aggregate','by':[],'aggregations':[{'fn':'count','as':'total'}]}]
    elif family=='cross_column_count':
        values=[rng.randrange(0,5) for _ in range(rng.randrange(2,9))];wanted=rng.randrange(0,5)
        headers=['Entity']+[f'Measure{i}' for i in range(len(values))];rows=[[prefix]+values]
        question=f'How many Measure columns of {prefix} have value {wanted}?'
        target=str(sum(v==wanted for v in values))
    elif family=='difference':
        left,right=rng.randrange(0,100),rng.randrange(0,100)
        headers=['Entity','Measure'];rows=[[prefix+'_A',left],[prefix+'_B',right]]
        question='What is the absolute difference between the two Measure values?';target=str(abs(left-right))
    else:
        values=rng.sample(range(10,100),3);selected=rng.randrange(3)
        headers=['Entity','Measure'];rows=[[f'{i+1}. {prefix}_{i}',v] for i,v in enumerate(values)]
        question=f'Which Entity has Measure {values[selected]}?';target=rows[selected][0]
        operations=[{'op':'filter','column':'c1','cmp':'eq','value':values[selected],'type':'number'}]
    operations=operations+[{'op':'abstract'}]
    sample=example('wikitq','train',f'synthetic-readout:{seed}:{index}',f'synthetic:{seed}:{index}',
                   headers,rows,question,[target])
    sample['title']='Synthetic table; all entities are fictional'
    return sample,operations,[target],family


def build(count=256,seed=2223):
    """按实际QA消息去重；空表等重复输入不冒充新的合成来源。"""
    if type(count) is not int or not 1<=count<=512:
        raise ValueError('Prototype supports1..512 records; more data needs genuinely diverse templates')
    method=digest({'version':VERSION,'qa_rules':[QA_BASE,QA_TASK],'arm':'template','operation_protocol':FOUR_TYPES})
    records=[];audit=[];seen=set();index=0
    quotas={family:count//len(FAMILIES)+int(i<count%len(FAMILIES)) for i,family in enumerate(FAMILIES)}
    accepted={family:0 for family in FAMILIES}
    while len(records)<count:
        if index>=50000:raise ValueError('Insufficient distinct synthetic inputs for this quota')
        sample,operations,target,family=case(index,seed);index+=1
        if accepted[family]>=quotas[family]:continue
        state,_=run_plan(TableState.from_table(sample['table']),operations)
        visible=qa_messages(sample,source_rows(sample,state,operations),'template')
        key=digest(visible)
        if key in seen:continue
        seen.add(key)
        accepted[family]+=1
        records.append({'dataset':'wikitq','id':sample['id'],'split':'train','kind':'answer','stage':'qa',
            'group':'S0','messages':visible,'target':json.dumps({'answer':target},ensure_ascii=False),
            'operation_protocol':FOUR_TYPES,'research_method':'accuracy-no-summary-v1',
            'training_method_hash':method,'source_sample_hash':digest(sample),
            'supervision_source':'synthetic_execution_readout','teacher_chain_supervision':False,
            'model_summaries':False,'training_approved':False,'synthetic':True})
        audit.append({'id':sample['id'],'family':family,'source':sample,'construction_operations':operations,
                      'oracle_answer':target,'visible_messages_hash':key,'model_generated':False,
                      'human_review':False,'scope':'CPU construction evidence, not a teacher trace'})
    return records,audit

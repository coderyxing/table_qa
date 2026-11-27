"""无模型摘要路线的独立训练记录；参考答案只作为离线标签，不进入提示。

先通过题目来源、执行重放与语义审核，再构建同来源 S0/S1/S2。
旧 v2 的模型摘要后处理记录不能复用；方法身份在训练器入口再次校验。
"""
from copy import deepcopy
import json

from .accuracy import ARMS, METHOD, method_spec, plan_messages, task_messages
from .core import TableState, run_plan
from .data import digest
from .inference import context, public, system_prompt
from .operation_language import FOUR_TYPES, encode_operations
from .optimization import optimize_operations, verify_subsequence_rewrite
from .representation import evidence_messages, restored_rows
from .row_abstracts import source_rows, validate_answer


class TrainingSourceError(ValueError):
    """区分机械失败、答案不匹配与审核待办，防止都被记成缺失审核。"""
    def __init__(self,code,message):
        super().__init__(message)
        self.code=code


def review_identity(sample, preparation, prediction):
    """审核必须绑定具体候选、来源和预测，不能沿用同题旧版本的通过标记。"""
    return {'dataset':sample['dataset'],'id':sample['id'],'sample_hash':digest(sample),
            'preparation_hash':digest(preparation),'prediction_hash':digest(prediction)}


def validate_training_source(sample, preparation, prediction, review, official_score=None):
    """短答判分仅弱筛；FeTaQA要求两位独立真人签认，AI审核不能冒充真人。"""
    if sample['split']!='train':raise ValueError('Only train sources may enter accuracy supervision')
    if ((prediction.get('dataset'),prediction.get('id'))!=(sample['dataset'],sample['id'])
            or prediction.get('common_preparation_hash')!=digest(preparation)):
        raise ValueError('Prediction is not bound to this source preparation')
    # 先检查可执行性与弱答案匹配，失败样本无需标注者再填“拒绝”。
    if prediction.get('status')!='ok' or preparation.get('status')!='prepared':
        raise TrainingSourceError('pipeline_failed','Failed source cannot supervise a chain')
    restored_rows(sample,preparation)
    validate_answer({'answer':prediction['answer']},sample['task'])
    if sample['dataset']!='fetaqa' and official_score!=1:
        raise TrainingSourceError('answer_mismatch','Official answer match required in addition to semantic review')
    expected=review_identity(sample,preparation,prediction)
    if review is None:
        raise TrainingSourceError('review_missing','Missing semantic review')
    if any(review.get(k)!=v for k,v in expected.items()):
        raise TrainingSourceError('review_stale','Stale semantic review')
    if review.get('decision') is None:
        raise TrainingSourceError('review_incomplete','Semantic review is not completed')
    if review.get('decision')!='accepted':
        raise TrainingSourceError('review_rejected','Semantic conditions are not approved')
    if review.get('conditions_checked') is not True:
        raise TrainingSourceError('review_incomplete','Semantic conditions have not been checked')
    if sample['dataset']=='fetaqa':
        reviewers=review.get('reviewers',[])
        if (len(reviewers)!=2 or len({r.get('id') for r in reviewers})!=2 or
                any(r.get('type')!='human' or r.get('independent') is not True or
                    not r.get('id') or r.get('decision')!='accepted' for r in reviewers)):
            raise TrainingSourceError('human_review_missing','FeTaQA chain supervision needs two independent human approvals')
    return True


def preflight_record(record, tokenizer):
    """训练时也分别遵守线上输入／生成预算，不能只检查总长度。"""
    from .training import encode_record
    encoded=encode_record(record,tokenizer,4096)
    prompt=sum(t==-100 for t in encoded['labels'])
    target=len(encoded['labels'])-prompt
    if prompt>3584 or target>512:
        raise ValueError(f'Training/inference budget mismatch: input={prompt}, target={target}')
    return encoded


def record_identity(sample, variant, group, cfg):
    """每个独立适配器绑定提示、表示、完整／压缩目标及底座协议。"""
    return digest({'spec':method_spec(variant,cfg),'dataset':sample['dataset'],
                   'representation':ARMS[sample['dataset']],'supervision':group})


def make_records(sample, preparation, prediction, review, cfg, variant, group, official_score=None):
    """使用与实际推理一致的完整计划消息；压缩仅删除经重放证明冗余的操作。"""
    if group not in {'S0','S1','S2'}:raise ValueError('Unknown supervision group')
    if variant not in {'A','AB','ABC'}:raise ValueError('Freeze an improved method before distillation')
    if prediction.get('method_hash')!=digest(method_spec(variant,cfg)):
        raise ValueError('Prediction and requested training prompt configuration differ')
    validate_training_source(sample,preparation,prediction,review,official_score)
    method_hash=record_identity(sample,variant,group,cfg)
    def record(stage,messages,target):
        return {'id':sample['id'],'dataset':sample['dataset'],'split':'train',
                'kind':'block' if stage=='plan' else 'answer','stage':stage,
                'messages':messages,'target':json.dumps(target,ensure_ascii=False,allow_nan=False),
                'research_method':METHOD,'training_method_hash':method_hash,
                'operation_protocol':FOUR_TYPES,'source_review_hash':digest(review),
                'source_sample_hash':digest(sample),'training_approved':True}
    x=public(sample);initial=TableState.from_table(x['table']);arm=ARMS[sample['dataset']]
    if group=='S0':
        # 同来源答案监督只见原表；不获取教师选行。与链模型分开报告输入差异。
        rows=source_rows(x,initial,[])
        return [record('qa',task_messages(x,rows,arm),{'answer':sample['reference']})]
    ops=deepcopy(preparation['operations'])
    if group=='S2':
        compressed,_=optimize_operations(initial,ops)
        verify_subsequence_rewrite(initial,ops,compressed)
        before,_=run_plan(initial,ops)
        after,_=run_plan(initial,compressed)
        # 状态签名不包含显示表头；聚合命名和行ID也必须与QA证据逐字一致。
        if source_rows(x,before,ops)==source_rows(x,after,compressed):ops=compressed
    state,_=run_plan(initial,ops)
    messages=[{'role':'system','content':system_prompt(cfg.mode,cfg.typed_quantities,
                        cfg.semantic_extract,cfg.tool_demonstrations,FOUR_TYPES)},
              {'role':'user','content':context(x,initial,[],cfg.mode,cfg.compact,cfg.evidence,
                        cfg.max_block,readable_evidence=cfg.readable_evidence,operation_protocol=FOUR_TYPES)}]
    if variant in {'AB','ABC'}:messages=plan_messages(x,messages)
    rows=source_rows(x,state,ops)
    records=[record('plan',messages,{'operations':encode_operations(ops,FOUR_TYPES)}),
             record('qa',task_messages(x,rows,arm),{'answer':prediction['answer']})]
    return records


def pilot_gate(attempts, qualified, independent_verified, *, pending_review=0):
    """固定尝试数为分母；不足百题、缺少审核或低于70%均不得扩大。"""
    if (attempts!=100 or not 0<=qualified<=attempts or
            not 0<=pending_review<=attempts-qualified):
        raise ValueError('Pilot gate needs exactly 100 distinct attempted training sources')
    lower=qualified/attempts;upper=(qualified+pending_review)/attempts
    allowed=lower>=.70 and independent_verified is True
    state=('passed' if allowed else 'below_possible_quality_threshold' if upper<.70 else
           'awaiting_review' if pending_review else 'independent_verification_required')
    return {'attempted_distinct_sources':attempts,'qualified_distinct_sources':qualified,
            'pending_review_sources':pending_review,
            'qualified_rate':None if pending_review else lower,
            'qualified_rate_lower_bound':lower,'qualified_rate_upper_bound':upper,
            'gate_state':state,'independent_verified':bool(independent_verified),
            'expansion_allowed':allowed,'threshold':.70}

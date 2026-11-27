"""修复离线审计的题面干扰后，对原冻结文本重新审计，不重新生成QA。

原始审计、判分和门槛保留。此版本是事后评估器修订；170条程序模板作为
来源忠实性的域内对照，17条受控材料校准。AI告警不等于真人事实错误。
"""
import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import zipfile

from tableqa.data import digest, read_jsonl
from tableqa.models import make_model
from tableqa.representation import audit_description, template_rows
from scripts.verify_representation_study import Recorded, metric_equal, stable_equal, trace_equal


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(path)


def calibration():
    """合成校准及已识别错误类型的固定回归，不作为独立判别准确率。"""
    row={'row_id':'r0','fields':[{'column':'c0','header':'City','value':'Alpha'},
                                {'column':'c1','header':'Count (units)','value':2}]}
    good=['City = Alpha; Count (units) = 2','The City is Alpha; Count (units) is 2.',
          'Count (units) = 2; City = Alpha','City: Alpha. Count (units): 2.']
    bad=['City = Beta; Count (units) = 2','City = Alpha; Count (units) = 999',
         'City = Alpha','City = Alpha; Count (units) = 2; this is the unique highest row.']
    result=[{'row':row,'text':text,'expected':i<4} for i,text in enumerate(good+bad)]
    for header,value in [('Sheriff','Josiah Hobart'),('School','School A'),('Product','Product A')]:
        current={'row_id':'g0','fields':[{'column':'c0','header':header,'value':value},
                                       {'column':'total','header':'total = count(rows)','value':1}]}
        result.append({'row':current,'text':template_rows([current])[0]['text'],'expected':True})
    count={'row_id':'g0','fields':[{'column':'total','header':'total = count(rows)','value':1}]}
    result.append({'row':count,'text':'The total count of rows is 1.','expected':True})
    person={'row_id':'r0','fields':[{'column':'c0','header':'Player','value':'Adrian Lewis'}]}
    result.append({'row':person,'text':'Player is Adrian Lewis and Year is 2011.','expected':False})
    blank={'row_id':'r0','fields':[{'column':'c0','header':'Year','value':''}]}
    result += [{'row':blank,'text':'Year = <EMPTY>','expected':True},
               {'row':blank,'text':'Year = null','expected':False}]
    unit={'row_id':'r0','fields':[{'column':'c0','header':'Distance','value':5}]}
    result.append({'row':unit,'text':'Distance is 5 metres.','expected':False})
    metres={'row_id':'r0','fields':[{'column':'c0','header':'Distance (m)','value':5}]}
    result.append({'row':metres,'text':'Distance (m) is 5.','expected':True})
    assert len(result)==17
    return result


def jobs(root):
    """从已验收的原始执行状态取字段，不给新审计模型题面、答案或旧标签。"""
    result={}
    for path in sorted((root/'teacher').glob('*.json')):
        common=load(path);uid=common['preparation']['id']
        rows={r['row_id']:r for r in common['rows']}
        for arm,texts in [('template',template_rows(common['rows'])),('model',common['summary']['descriptions'])]:
            for item in texts:
                row=rows[item['row_id']]
                key=digest([uid,row,item['text']])
                result.setdefault(key,{'id':uid,'row':row,'text':item['text'],'arms':[]})['arms'].append(arm)
    assert len(result)==223
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();root=args.root.resolve();out=args.output.resolve()
    assert load(root/'cpu-verification/report.json')['passed']
    assert not (out/'report.json').exists(), 'Preserve previous completed reaudit'
    out.mkdir(parents=True,exist_ok=True)
    source=Path(__file__).resolve().parents[1]
    manifest=load(source/'source-manifest.json')
    for name,sha in manifest.items():
        assert hashlib.sha256((source/name).read_bytes()).hexdigest()==sha,name
    config=load(root/'teacher-config.json')
    tasks=jobs(root);cal=calibration()
    protocol={'review_protocol':'row-fidelity-v2-no-question','post_hoc_evaluator_revision':True,
        'original_report_sha256':hashlib.sha256((root/'report.json').read_bytes()).hexdigest(),
        'original_archive_sha256':load(root/'archive-metadata.json')['sha256'],
        'source_manifest_sha256':digest(manifest),'job_hash':digest(tasks),'jobs':223,'calibration_items':17,
        'config':config,'no_new_QA_or_summary_generation':True,'question_reference_and_old_label_excluded':True,
        'calibration_is_regression_not_heldout_evaluator_accuracy':True,'human_review':False}
    if (out/'protocol.json').exists():assert load(out/'protocol.json')==protocol
    else:save(out/'protocol.json',protocol)
    model=make_model(config)
    warm=model.generate([{'role':'system','content':'Return exactly {"answer":["warmup"]}.'},
                         {'role':'user','content':'Synthetic warmup.'}])
    save(out/'warmup.json',warm)
    for index,item in enumerate(cal):
        path=out/'calibration'/f'{index:02d}.json'
        if not path.exists():
            save(path,{'expected':item['expected'],'result':audit_description({},item['row'],item['text'],model)})
    for index,(key,item) in enumerate(sorted(tasks.items())):
        path=out/'review'/(key+'.json')
        if not path.exists():
            save(path,{'id':item['id'],'arms':item['arms'],
                       'result':audit_description({},item['row'],item['text'],model)})
        save(out/'progress.json',{'completed':index+1,'planned':len(tasks)})
        print(json.dumps({'i':index+1,'planned':len(tasks)}),flush=True)
    # 使用真实tokenizer和绑定回复重新执行全部新审计，验证实际输入没有题面。
    from transformers import AutoTokenizer
    tok=AutoTokenizer.from_pretrained(config['model'],local_files_only=True)
    reviewed=[]
    for key,item in sorted(tasks.items()):
        saved=load(out/'review'/(key+'.json'));actual=saved['result']
        replay=Recorded(actual['generation_trace'],tok,actual['failure'])
        rebuilt=audit_description({},item['row'],item['text'],replay);replay.finished()
        stable_equal(rebuilt,actual,['source_hash','text_hash','review_protocol','judgment','failure'])
        trace_equal(rebuilt['generation_trace'],actual['generation_trace']);metric_equal(rebuilt['metrics'],actual['metrics'])
        assert actual['review_protocol']=='row-fidelity-v2-no-question'
        for event in actual['generation_trace']:
            payload=json.loads(event['messages'][1]['content'])
            assert set(payload)<= {'row_id','fields','description','repair_feedback'}
        reviewed.append(saved)
    calibrations=[]
    for index,item in enumerate(cal):
        saved=load(out/'calibration'/f'{index:02d}.json');actual=saved['result']
        assert saved['expected']==item['expected']
        replay=Recorded(actual['generation_trace'],tok,actual['failure'])
        rebuilt=audit_description({},item['row'],item['text'],replay);replay.finished()
        stable_equal(rebuilt,actual,['source_hash','text_hash','judgment','failure'])
        trace_equal(rebuilt['generation_trace'],actual['generation_trace']);metric_equal(rebuilt['metrics'],actual['metrics'])
        calibrations.append(saved)
    result={'post_hoc':True,'n_questions':100,'review_jobs':len(reviewed),'arms':{},
        'calibration':{'n':17,'correct':sum(c['result']['judgment'] is not None and c['result']['judgment']['supported']==c['expected'] for c in calibrations)},
        'all_240_items_CPU_replayed':True,'question_excluded_from_every_review':True,'human_review':False,
        'original_predictions_and_scores_unchanged':hashlib.sha256((root/'report.json').read_bytes()).hexdigest()==protocol['original_report_sha256']}
    for arm in ('template','model'):
        records=[s for s in reviewed if arm in s['arms']]
        valid=[s for s in records if s['result']['judgment'] is not None]
        flagged=[s for s in valid if not s['result']['judgment']['supported']]
        result['arms'][arm]={'total':len(records),'reviewed':len(valid),'unknown':len(records)-len(valid),
            'flagged':len(flagged),'flag_rate':len(flagged)/len(valid) if valid else None,
            'flagged_items':[{'id':s['id'],'row_id':s['result']['row_id'],'issues':s['result']['judgment']['issues']} for s in flagged]}
    result['template_literal_copy_control_passed']=result['arms']['template']['flagged']==0 and result['arms']['template']['unknown']==0
    result['AI_metric_use_qualified']=result['template_literal_copy_control_passed'] and result['calibration']=={'n':17,'correct':17} and result['arms']['model']['unknown']==0
    parts=[s['result']['metrics'] for s in reviewed+calibrations]
    result['offline_cost']={}
    for key in ('model_calls','input_tokens','output_tokens','model_seconds','total_seconds'):
        values=[p[key] for p in parts];known=[v for v in values if v is not None]
        result['offline_cost'][key]={'sum_known':sum(known),'complete':len(known)==len(values)}
    save(out/'report.json',result)
    # 归档同时保留当前审计源码；原始100题研究包单独保存，不重写。
    archive=out/'final-fidelity-v2-verified.zip';assert not archive.exists()
    files=[p for p in out.rglob('*') if p.is_file() and p.suffix not in ['.tmp','.pyc'] and p!=archive]
    inputs={p.relative_to(out).as_posix():p for p in files}
    inputs.update({'source/'+p.relative_to(source).as_posix():p for p in source.rglob('*') if p.is_file() and '__pycache__' not in p.parts})
    hashes={name:hashlib.sha256(path.read_bytes()).hexdigest() for name,path in inputs.items()}
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for name,path in inputs.items():z.write(path,name)
        z.writestr('archive-manifest.json',json.dumps(hashes,indent=2))
    meta={'file':archive.name,'files_verified':len(hashes),'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'bytes':archive.stat().st_size}
    save(out/'archive-metadata.json',meta)
    print(json.dumps({'completed':True,'report':result,'archive':meta}),flush=True)


if __name__=='__main__':main()

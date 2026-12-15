"""L4阶段覆盖审计要求精确事件绑定，修复不能只靠stage名字识别。"""
import json
import unittest
from copy import deepcopy
from scripts.audit_chapter4_training_coverage import audit


class CoverageTests(unittest.TestCase):
    def fixture(self):
        events=[{'phase':'plan','messages':[{'role':'user','content':json.dumps({'feedback':{'code':'INVALID_PLAN'}})}],
                 'response':{'text':'{"query":{}}'},'accepted':True}]
        trajectories=[{'dataset':'databench','id':'train:1','group':'L4','ablation':'none',
                       'trace':events,'metrics':{'repairs':1,'probes':0}}]
        records=[{'dataset':'databench','id':'train:1','stage':'plan','kind':'block','split':'train',
                  'messages':deepcopy(events[0]['messages']),'target':events[0]['response']['text']}]
        return trajectories,records

    def test_feedback_is_in_plan_record_and_tampering_rejected(self):
        trajectories,records=self.fixture()
        result,_=audit(trajectories,records)
        self.assertEqual(result['accepted_feedback_records'],1)
        self.assertEqual(result['repair_sources'],1)
        self.assertFalse(result['automatic_training_approval'])
        # 历史解析器已接受的代码围栏保留原响应，匹配编译后的JSON目标。
        trajectories[0]['trace'][0]['response']['text']='```json\n{"query":{}}\n```'
        self.assertEqual(audit(trajectories,records)[0]['supervision_records'],1)
        for kind in ('source','target','duplicate'):
            changed=deepcopy(records)
            if kind=='source':changed[0]['id']='train:2'
            elif kind=='target':changed[0]['target']='{"query":{"changed":true}}'
            else:changed.append(deepcopy(changed[0]))
            with self.subTest(kind=kind),self.assertRaises(ValueError):audit(trajectories,changed)

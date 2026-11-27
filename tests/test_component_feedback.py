"""短反馈不膨胀原表、不泄露异常长文本，保留定位与固定预算结构。"""
import json
import unittest
from tableqa.component_feedback import repair_messages,feedback,CODES
from tableqa.component_messages import plan_messages
from tableqa.core import ExecutionError
from tests.test_component_messages import sample


class ComponentFeedbackTests(unittest.TestCase):
    def test_repair_preserves_original_payload_and_uses_compact_json(self):
        initial=plan_messages(sample());exc=ExecutionError('unavailable column '+('SECRET'*1000));exc.operation_index=2
        repaired=repair_messages(initial,exc)
        payload=json.loads(repaired[1]['content']);annotation=payload.pop('repair_feedback')
        self.assertEqual(payload,json.loads(initial[1]['content']))
        self.assertEqual(annotation,{'code':'COLUMN_REFERENCE','step':2})
        self.assertNotIn('SECRET',repaired[1]['content'])
        self.assertNotIn('": ',repaired[1]['content'])
        self.assertEqual(initial[0],repaired[0])

    def test_invalid_step_metadata_never_adds_unbounded_content(self):
        for step in [True,-1,8,'SENSITIVE',None]:
            exc=ExecutionError('unsupported tuple');exc.operation_index=step
            self.assertEqual(feedback(exc),{'code':'TUPLE_SHAPE'})
        self.assertTrue(all(isinstance(c,str) for c in CODES))


if __name__=='__main__':unittest.main()

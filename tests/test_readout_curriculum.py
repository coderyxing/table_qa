"""验证合成读出课程的算术、实体复制和监督隔离，不测模型效果。"""
import json
import unittest
from collections import Counter
from tableqa.readout_curriculum import build,case,FAMILIES


class ReadoutCurriculumTests(unittest.TestCase):
    def test_finite_template_pool_cannot_silently_expand_forever(self):
        with self.assertRaises(ValueError):build(1000)

    def test_seed_is_deterministic_and_public_inputs_are_distinct(self):
        records,audit=build(120)
        self.assertEqual((records,audit),build(120))
        self.assertEqual(len({a['visible_messages_hash'] for a in audit}),120)
        self.assertEqual({a['family'] for a in audit},set(FAMILIES))
        self.assertEqual(set(Counter(a['family'] for a in audit).values()),{20})

    def test_arithmetic_targets_are_independently_checked_against_original_cells(self):
        for i in range(120):
            sample,ops,target,family=case(i);rows=sample['table']['rows'];q=sample['question']
            if family in ('row_count','group_sum'):expected=len(rows)
            elif family=='filtered_scalar':expected=len([r for r in rows if r[2]>=int(q.rstrip('?').split()[-1])])
            elif family=='difference':expected=max(r[1] for r in rows)-min(r[1] for r in rows)
            elif family=='cross_column_count':expected=rows[0][1:].count(int(q.rstrip('?').split()[-1]))
            else:expected=next(r[0] for r in rows if r[1]==int(q.rstrip('?').split()[-1]))
            self.assertEqual(target,[str(expected)])

    def test_no_operation_or_reference_supervision_is_inserted_in_qa_prompt(self):
        records,_=build(60)
        for r in records:
            payload=json.loads(r['messages'][1]['content'])
            self.assertNotIn('reference',payload);self.assertNotIn('operations',payload)
            self.assertEqual(set(json.loads(r['target'])),{'answer'})
            self.assertFalse(r['teacher_chain_supervision']);self.assertFalse(r['training_approved'])
            self.assertTrue(r['synthetic'])


if __name__=='__main__':unittest.main()

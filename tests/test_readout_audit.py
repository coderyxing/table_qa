"""核验可见证据审计独立性和实际监督token对照的正确性。"""
from copy import deepcopy
import json
import unittest
from tableqa.readout_curriculum import build
from tableqa.readout_audit import audit,exact_replay_indices


class ReadoutAuditTests(unittest.TestCase):
    def test_missing_filter_domain_is_not_silently_certified(self):
        records,construction=build(256)
        rejected=0
        for record,row in zip(records,construction):
            if row['family']=='filtered_scalar':
                with self.assertRaises(ValueError):audit(record,row['family'])
                rejected+=1
            else:audit(record,row['family'])
        self.assertEqual(rejected,43)

    def test_complete_visible_source_column_supports_the_filtered_scalar(self):
        records,construction=build(6);record=deepcopy(records[2]);source=construction[2]['source']
        payload=json.loads(record['messages'][1]['content'])
        payload['source_measure_values']={'column':'Measure','scope':'complete_source_column',
                                          'values':[r[2] for r in source['table']['rows']]}
        record['messages'][1]['content']=json.dumps(payload)
        audit(record,'filtered_scalar')
        payload['source_measure_values']['values']=[]
        record['messages'][1]['content']=json.dumps(payload)
        with self.assertRaises(ValueError):audit(record,'filtered_scalar')

    def test_wrong_target_or_removed_visible_operand_is_rejected(self):
        records,construction=build(6)
        for record,row in zip(records,construction):
            wrong=deepcopy(record);wrong['target']='{"answer":["WRONG"]}'
            with self.assertRaises(ValueError):audit(wrong,row['family'])
        difference=deepcopy(records[4]);payload=json.loads(difference['messages'][1]['content'])
        payload['evidence']['rows']=payload['evidence']['rows'][:1]
        difference['messages'][1]['content']=json.dumps(payload)
        with self.assertRaises(ValueError):audit(difference,'difference')

    def test_exact_control_matches_count_and_tokens_without_repeating_indices(self):
        lengths=[7,9,8,7,11,8]
        selected=exact_replay_indices(lengths,3,24)
        self.assertEqual(len(set(selected)),3)
        self.assertEqual(sum(lengths[i] for i in selected),24)
        with self.assertRaises(ValueError):exact_replay_indices(lengths,3,2)


if __name__=='__main__':unittest.main()

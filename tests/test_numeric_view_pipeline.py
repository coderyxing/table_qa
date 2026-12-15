"""真实规划/执行/QA接口的CPU替身验收，不将手写输出称为模型成绩。"""
from copy import deepcopy
from dataclasses import replace
import json
import unittest

from scripts.run_accuracy_study import cfg
from scripts.run_r2_training_pilot import pipeline
from tableqa.core import ExecutionError, TableState, run_plan, execute
from tableqa.data import example, digest
from tableqa.inference import public, system_prompt
from tableqa.models import ReplayModel
from tableqa.numeric_view_pipeline import prepare, answer, identity
from tableqa.operation_language import (FOUR_TYPES, FOUR_TYPES_ROW_IDS, FOUR_TYPES_RELATIVE,
    FOUR_TYPES_NUMERIC, NUMERIC_VIEW_SYSTEM, decode_operations, encode_operations)


class NumericViewPipelineTests(unittest.TestCase):
    def setUp(self):
        self.sample = example('wikitq','train','synthetic','table', ['Name','Area'],
            [['Small','9 km2'],['Big','80 km2'],['Also big','80 km2']],
            'Which entities have the largest area?', ['REFERENCE_SECRET'])
        self.cfg = replace(cfg(), operation_protocol=FOUR_TYPES_NUMERIC)
        self.ops = [
            {'op':'Select_key_rows','mode':'extreme','column':'c1','which':'max',
             'numeric_view':{'kind':'unit_suffix','unit':'km2'}},
            {'op':'Generate_key_rows_abstract'}]

    def test_real_entry_executes_and_qa_gets_original_values_for_all_ties(self):
        p = prepare(self.sample,ReplayModel([{'operations':self.ops}]),self.cfg)
        q = answer(self.sample,p,ReplayModel([{'answer':['Big','Also big']}]),self.cfg)
        self.assertEqual((p['status'],q['status']), ('prepared','ok'))
        self.assertEqual(q['metrics']['model_calls'],2)
        self.assertEqual(p['operation_chain'],self.ops)
        self.assertEqual(p['trace'][0]['after']['row_ids'],['r1','r2'])
        self.assertEqual(p['trace'][0]['numeric_view_audit']['extractions'][0]['numeric_value'],'9')
        self.assertNotIn('REFERENCE_SECRET',str(p['generation_trace'])+str(q['initial_messages']))
        self.assertIn('80 km2',str(q['initial_messages']))
        self.assertNotIn('__numeric_view',json.dumps([p,q]))
        self.assertFalse(q['teacher_chain_approved'])

    def test_one_repair_is_shared_and_failed_block_does_not_commit_projection(self):
        bad = [{'op':'Delete_unrelated_column','keep_columns':['c1']},
               dict(self.ops[0],numeric_view={'kind':'unit_suffix','unit':'m2'}),self.ops[-1]]
        p = prepare(self.sample,ReplayModel([{'operations':bad},{'operations':self.ops}]),self.cfg)
        self.assertEqual(p['status'],'prepared')
        self.assertEqual(p['metrics']['repairs'],1)
        self.assertEqual(p['trace'][0]['before']['columns'],['c0','c1'])
        q = answer(self.sample,p,ReplayModel([{'answer':'wrong type'}]),self.cfg)
        self.assertEqual(q['status'],'failed')
        self.assertEqual(q['metrics']['model_calls'],3)
        self.assertEqual(len(q['generation_trace']),1)

    def test_feedback_required_inside_one_response_is_not_silently_ignored(self):
        ops = deepcopy(self.ops);ops[1]['requires_feedback']=True
        p = prepare(self.sample,ReplayModel([{'operations':ops},{'operations':ops}]),self.cfg)
        self.assertEqual(p['status'],'failed')
        self.assertEqual(p['operations'],[])
        self.assertIn('Feedback-dependent',p['failure']['message'])

    def test_source_and_method_binding_reject_before_qa_and_references_are_isolated(self):
        p = prepare(self.sample,ReplayModel([{'operations':self.ops}]),self.cfg)
        changed = deepcopy(self.sample);changed['question']='Another question'
        with self.assertRaises(ValueError):answer(changed,p,None,self.cfg)
        changed = deepcopy(self.sample);changed['table']['rows'][0][1]='81 km2'
        with self.assertRaises(ValueError):answer(changed,p,None,self.cfg)
        changed = deepcopy(self.sample);changed['reference']=['OTHER_REFERENCE']
        other = prepare(changed,ReplayModel([{'operations':self.ops}]),self.cfg)
        self.assertEqual(other['public_source_hash'],p['public_source_hash'])
        self.assertEqual(other['generation_trace'][0]['messages'],p['generation_trace'][0]['messages'])
        with self.assertRaises(ValueError):answer(self.sample,p,None,cfg())

    def test_protocol_roundtrip_replay_and_no_evidence_flag(self):
        atomic = decode_operations(self.ops,FOUR_TYPES_NUMERIC)
        self.assertEqual(encode_operations(atomic,FOUR_TYPES_NUMERIC),self.ops)
        result,trace = run_plan(TableState.from_table(self.sample['table']),atomic,evidence=False)
        self.assertEqual(result.row_ids,['r1','r2'])
        self.assertEqual(result.evidence,set())
        self.assertIn('numeric_view_audit',trace[0])
        direct = execute(TableState.from_table(self.sample['table']),atomic[0],False)
        self.assertEqual(direct.rows,result.rows)
        for old in (FOUR_TYPES,FOUR_TYPES_ROW_IDS,FOUR_TYPES_RELATIVE):
            with self.assertRaises(ExecutionError):decode_operations(self.ops,old)

    def test_bulk_dispatch_and_full_prompt_are_explicit_without_other_candidates(self):
        prep,qa,settings = pipeline({'method':'numeric-view-train-pilot-v1'})
        self.assertEqual(settings.operation_protocol,FOUR_TYPES_NUMERIC)
        p = prep(self.sample,ReplayModel([{'operations':self.ops}]),settings)
        q = qa(self.sample,p,ReplayModel([{'answer':['Big','Also big']}]),settings)
        self.assertEqual(q['status'],'ok')
        prompt = p['generation_trace'][0]['messages'][0]['content']
        self.assertIn('explicitly declared numeric_view',prompt)
        self.assertNotIn('mode":"relative',prompt)
        self.assertNotIn('Numeric operations reject units',prompt)
        self.assertEqual(system_prompt('A4',operation_protocol=FOUR_TYPES_NUMERIC),NUMERIC_VIEW_SYSTEM)
        with self.assertRaises(ValueError):identity(replace(self.cfg,max_repairs=2))

    def test_numeric_atomic_cannot_run_after_abstraction_boundary(self):
        state,_ = run_plan(TableState.from_table(self.sample['table']),[{'op':'abstract'}])
        atomic = decode_operations([self.ops[0]],FOUR_TYPES_NUMERIC)
        with self.assertRaises(ExecutionError):run_plan(state,atomic)


if __name__ == '__main__':
    unittest.main()

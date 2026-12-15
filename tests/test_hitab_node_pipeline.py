"""两阶段模型接口CPU闭环：范围保真、QA真实重放、共享预算和来源隔离。"""
from copy import deepcopy
import json
import unittest

from scripts.run_accuracy_study import cfg
from tableqa.hitab import encode_table,restore_table
from tableqa.hitab_node_pipeline import prepare,answer,node_catalog
from tableqa.hitab_schema_first import answer as old_answer
from tableqa.models import ReplayModel,ContextLimitError
from tests.test_hitab_left_nodes import sample as base_sample,node


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.sample=base_sample();self.sample.update(id='synthetic',task='short',question='Female 65 to 74?',title='Synthetic table')
        self.project={'op':'Delete_unrelated_column','keep_columns':['c0','c1','c2','c3']}
        self.nodes={'op':'Select_key_rows','mode':'left_nodes','node_cells':['r4:c0','r5:c0']}
        self.first={'operations':[self.project,self.nodes]};self.end={'operations':[{'op':'Generate_key_rows_abstract'}]}

    def test_real_first_selection_second_prompt_and_qa_match_selected_original_rows(self):
        raw=restore_table(self.sample['table'],self.sample['_hitab']);raw['texts'][2][1]='MALE_BODY_SECRET'
        self.sample['table'],self.sample['_hitab']=encode_table(raw)
        p=prepare(self.sample,ReplayModel([self.first,self.end]),cfg())
        self.assertEqual(p['status'],'prepared');self.assertEqual(len(p['operations']),3)
        self.assertNotIn('MALE_BODY_SECRET',str(p['generation_trace'][0]['messages']))
        self.assertNotIn('MALE_BODY_SECRET',str(p['generation_trace'][1]['messages']))
        second=json.loads(p['generation_trace'][1]['messages'][1]['content'])
        self.assertEqual(second['history'][1],self.nodes);self.assertEqual(second['state']['row_ids'],['r5'])
        self.assertEqual(second['remaining_operations_budget'],6)
        q=answer(self.sample,p,ReplayModel([{'answer':['synthetic']}]),cfg())
        self.assertEqual(q['status'],'ok');self.assertEqual(q['metrics']['model_calls'],3)
        evidence=json.loads(q['initial_messages'][1]['content'])['evidence']
        self.assertEqual([r['row_id'] for r in evidence['rows']],['r5'])
        self.assertIs(evidence['rows'][0]['values'][1],False)

    def test_catalog_occurrences_preserve_different_parents_of_same_source_cell(self):
        raw=restore_table(self.sample['table'],self.sample['_hitab'])
        raw['left_root']=node(-1,-1,[node(1,0,[node(2,0)]),node(4,0,[node(2,0)])])
        self.sample['table'],self.sample['_hitab']=encode_table(raw)
        nodes=node_catalog(self.sample)['left_nodes'];shared=[n for n in nodes if n[0]=='r2:c0']
        self.assertEqual(len(shared),2);self.assertNotEqual(shared[0][2],shared[1][2])
        self.assertEqual([nodes[n[2]][0] for n in shared],['r1:c0','r4:c0'])

    def test_shared_repair_not_reset_before_qa(self):
        bad={'operations':[self.project,dict(self.nodes,node_cells=['r99:c0'])]}
        p=prepare(self.sample,ReplayModel([bad,self.first,self.end]),cfg())
        self.assertEqual(p['status'],'prepared');self.assertEqual(p['metrics']['repairs'],1)
        self.assertEqual(len(p['operations']),3)
        q=answer(self.sample,p,ReplayModel([{'answer':'invalid short type'}]),cfg())
        self.assertEqual(q['status'],'failed');self.assertEqual(q['metrics']['model_calls'],4)
        self.assertEqual(len(q['generation_trace']),1)

    def test_failed_second_block_preserves_only_committed_first_stage(self):
        bad={'operations':[{'op':'Delete_unrelated_column','keep_columns':['c0','c1']},self.nodes,self.end['operations'][0]]}
        p=prepare(self.sample,ReplayModel([self.first,bad,bad]),cfg())
        self.assertEqual(p['status'],'failed');self.assertEqual(len(p['operations']),2)
        q=answer(self.sample,p,None,cfg())
        self.assertEqual(q['status'],'failed');self.assertEqual(q['failure_stage'],'preparation')
        self.assertEqual(q['generation_trace'],[])

    def test_caches_and_budget_forgery_rejected_before_any_qa_generation(self):
        p=prepare(self.sample,ReplayModel([self.first,self.end]),cfg())
        for field in ('state_signature','trace','repairs'):
            corrupt=deepcopy(p)
            if field=='state_signature':corrupt[field]='forged'
            elif field=='trace':corrupt[field][0]['after']['row_ids']=[]
            else:corrupt['metrics'][field]=-1
            q=answer(self.sample,corrupt,None,cfg())
            self.assertEqual(q['status'],'failed');self.assertEqual(q['generation_trace'],[])

    def test_private_reference_isolation_and_cross_source_method_rejection(self):
        p=prepare(self.sample,ReplayModel([self.first,self.end]),cfg())
        changed=deepcopy(self.sample);changed['reference']=['OTHER'];changed['_supervision']={'linked_cells':'OTHER_PRIVATE'}
        q=answer(changed,p,ReplayModel([{'answer':['synthetic']}]),cfg())
        self.assertEqual(q['status'],'ok');self.assertNotIn('OTHER_PRIVATE',str(q['initial_messages']))
        with self.assertRaises(ValueError):answer(self.sample,p,None,cfg(),'catalog_only')
        with self.assertRaises(ValueError):old_answer(self.sample,p,None,cfg())
        changed['question']='Different'
        with self.assertRaises(ValueError):answer(changed,p,None,cfg())

    def test_catalog_only_control_and_nodes_have_identical_qa_for_identical_evidence(self):
        messages=[]
        for variant in ('catalog_only','nodes'):
            p=prepare(self.sample,ReplayModel([{'operations':[self.project]},self.end]),cfg(),variant)
            self.assertEqual(p['status'],'prepared')
            q=answer(self.sample,p,ReplayModel([{'answer':['synthetic']}]),cfg(),variant)
            self.assertEqual(q['status'],'ok');messages.append(q['initial_messages'])
        self.assertEqual(messages[0],messages[1])

    def test_overflow_is_failure_with_no_fabricated_qa(self):
        class TooLong:
            def generate(self,messages):raise ContextLimitError(4000,3584)
        p=prepare(self.sample,TooLong(),cfg())
        self.assertEqual(p['status'],'failed');self.assertEqual(p['metrics']['input_context_overflow'],1)
        q=answer(self.sample,p,None,cfg());self.assertEqual(q['generation_trace'],[])

    def test_batch_runner_routes_all_three_arms_with_same_four_call_cap(self):
        from scripts.run_r2_training_pilot import pipeline,attempt_limit
        for variant in ('selected','catalog_only','nodes'):
            proposal={'method':'hitab-left-node-train-study-v1','variant':variant,'groups':{'hitab':{}}}
            prep,qa,settings=pipeline(proposal)
            p=prep(self.sample,ReplayModel([{'operations':[self.project]},self.end]),settings)
            q=qa(self.sample,p,ReplayModel([{'answer':['synthetic']}]),settings)
            self.assertEqual(q['status'],'ok');self.assertEqual(attempt_limit(proposal),4)
        with self.assertRaises(ValueError):pipeline({'method':'hitab-left-node-train-study-v1','variant':'nodes','groups':{'wikitq':{}}})

    def test_first_stage_documented_projection_example_is_accepted_by_actual_decoder(self):
        from tableqa.operation_language import decode_operations,FOUR_TYPES
        for variant in ('catalog_only','nodes'):
            p=prepare(self.sample,ReplayModel([{'operations':[self.project]},self.end]),cfg(),variant)
            system=p['generation_trace'][0]['messages'][0]['content']
            decoder=json.JSONDecoder();examples=[]
            for offset,char in enumerate(system):
                if char!='{':continue
                try:value,_=decoder.raw_decode(system[offset:])
                except json.JSONDecodeError:continue
                if isinstance(value,dict) and isinstance(value.get('operations'),list):examples.append(value)
            projection=next(v['operations'] for v in examples if v['operations'][0]['op']=='Delete_unrelated_column')
            atoms=decode_operations(projection,FOUR_TYPES)
            self.assertEqual(atoms[0]['op'],'project');self.assertEqual(atoms[0]['columns'],['c0','c1'])

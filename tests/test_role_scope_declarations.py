"""独立声明范围、真实三阶段及统计单位反例；只用合成题。"""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from tableqa import role_declarations as expanded
from tableqa import role_scope_declarations as scoped
from tableqa.condition_roles import run_role_preparation,verify_role_qa
from tableqa.core import TableState,run_plan
from tableqa.models import ReplayModel
from tableqa.operation_language import FOUR_TYPES,decode_operations
from tableqa.role_pipeline import predict,replay
from tests import test_role_pipeline


class RoleScopeTests(unittest.TestCase):
    def fixture(self):
        sample,old,plan,cfg=test_role_pipeline.RolePipelineTests().fixture()
        wire={k:deepcopy(v) for k,v in old.items() if k!='domains'}
        wire['conditions'][0]['input_from']='source'
        wire['conditions'][1]['input_from']='person'
        return sample,wire,plan,cfg

    def parse(self,sample,wire):return scoped.parse(sample,json.dumps(wire),scoped.request(sample)['binding'])

    def test_complete_pipeline_derives_domains_without_exposing_row_enumeration(self):
        sample,wire,plan,cfg=self.fixture()
        result=predict(sample,ReplayModel([wire,plan]),ReplayModel([{'answer':0}]),cfg,
                       declaration_protocol='derived_scopes')
        self.assertEqual(result['status'],'ok')
        self.assertEqual(result['answer'],0)
        self.assertEqual(result['declaration']['domains'][0]['output_rows'],['r0'])
        self.assertFalse(result['declaration']['scope_compilation']['assertion_truth_evaluated'])
        self.assertEqual(result['qa_verification']['program_scope_verified'],'round')
        payload=json.loads(result['generation_trace'][1]['messages'][1]['content'])
        self.assertNotIn('role_domains',payload)
        self.assertEqual(payload['role_scope_inputs'],{'person':'source','round':'person'})
        self.assertNotIn('SECRET_REFERENCE',json.dumps([e['messages'] for e in result['generation_trace']]))
        self.assertEqual(replay(sample,result,cfg,declaration_protocol='derived_scopes')['events_replayed'],3)
        with self.assertRaises(ValueError):replay(sample,result,cfg)
        hidden=deepcopy(sample);hidden['reference']='changed';hidden['highlighted_cells']=[]
        self.assertEqual(replay(hidden,result,cfg,declaration_protocol='derived_scopes')['events_replayed'],3)

    def test_false_assertion_is_not_evaluated_during_scope_compilation(self):
        sample,wire,_,_=self.fixture();seen=[]
        def execute(state,operations,**kwargs):
            seen.extend(op['op'] for op in operations)
            self.assertTrue(all(op['op']!='answer' for op in operations))
            return run_plan(state,operations,**kwargs)
        with patch.object(scoped,'run_plan',side_effect=execute):parsed=self.parse(sample,wire)
        self.assertEqual(seen,['filter'])
        self.assertTrue(parsed['hard_check_eligible'])

    def test_graph_unknown_scope_cycle_and_assertion_predecessor_rejected(self):
        sample,wire,_,_=self.fixture()
        for kind in ('unknown','not_after','cycle','after_assertion','extra_field'):
            changed=deepcopy(wire)
            if kind=='unknown':changed['conditions'][1]['input_from']='missing'
            elif kind=='not_after':changed['conditions'][1]['after']=[]
            elif kind=='cycle':changed['conditions'][0].update(input_from='round',after=['round'])
            elif kind=='after_assertion':changed['conditions'][0]['after']=['round']
            else:changed['domains']=[]
            with self.subTest(kind=kind),self.assertRaises(ValueError):self.parse(sample,changed)

    def test_empty_and_nonempty_absence_both_execute_without_forcing_true(self):
        _,_,_,cfg=self.fixture()
        selection={'op':'Select_key_rows','mode':'filter','column':'c0','cmp':'eq','value':'Peru'}
        wire={'conditions':[
            {'id':'country','quote':'Peru','role':'selection','after':[],'input_from':'source','operation':selection},
            {'id':'none','quote':'No workers','role':'assertion','after':['country'],'input_from':'country',
             'assertion':{'kind':'row_count','cmp':'eq','value':0}}],'unresolved':False,'issues':[]}
        for rows,label in [([],1),([['Chile']],1),([['Peru'],['Chile']],0)]:
            sample={'dataset':'synthetic','id':'absence','task':'verification','question':'No workers from Peru.',
                    'table':{'headers':['country'],'rows':rows}}
            result=predict(sample,ReplayModel([wire,{'operations':[selection,{'op':'Generate_key_rows_abstract'}]}]),
                ReplayModel([{'answer':label}]),cfg,declaration_protocol='derived_scopes')
            self.assertEqual(result['status'],'ok',result['failure'])
            self.assertEqual(result['answer'],label)

    def test_same_original_row_union_cannot_hide_count_of_aggregates(self):
        sample={'dataset':'synthetic','id':'units','task':'verification','question':'There are exactly 2 entries.',
                'table':{'headers':['x'],'rows':[[1],[2]]}}
        count={'op':'Groupby_or_sortby_column','mode':'groupby','by':[],
               'aggregations':[{'fn':'count','as':'n'}]}
        wire={'conditions':[
            {'id':'count','quote':'entries','role':'statistic','after':[],'input_from':'source','operation':count},
            {'id':'check','quote':'exactly 2','role':'assertion','after':['count'],'input_from':'count',
             'assertion':{'kind':'cell','column':'n','cmp':'eq','value':2,'type':'number'}}],
              'unresolved':False,'issues':[]}
        parsed=self.parse(sample,wire);state=TableState.from_table(sample['table']);signature=state.signature()
        bad={'op':'Groupby_or_sortby_column','mode':'groupby','by':[],
             'aggregations':[{'fn':'count','as':'c0'}]}
        operations=decode_operations([bad,count,{'op':'Generate_key_rows_abstract'}],FOUR_TYPES)
        # 旧行ID并集口径会通过此合成错误；这是能力边界见证，不是重改历史分数。
        legacy=deepcopy(parsed);legacy['binding']=expanded.request(sample)['binding']
        contract=expanded.to_contract(sample,legacy)
        prepared,working,_=run_role_preparation(state,operations,contract,domains=parsed['domains'],
                                               source_row_ids=frozenset(state.row_ids))
        checked,_=verify_role_qa(prepared,0,working,domains=parsed['domains'],source_row_ids=frozenset(state.row_ids))
        self.assertTrue(checked['accepted'])
        with self.assertRaisesRegex(ValueError,'Independent declared input scope differs'):
            scoped.prepare(sample,state,operations,parsed)
        self.assertEqual(state.signature(),signature)

    def test_irrelevant_projection_and_count_column_witness_preserve_actual_evidence(self):
        _,_,_,cfg=self.fixture()
        sample={'dataset':'synthetic','id':'count','task':'verification','question':'Dara has exactly 2 entries.',
                'table':{'headers':['name','entry','noise'],'rows':[['Dara',None,'x'],['Dara',0,'y'],['Mira',3,'z']]}}
        selection={'op':'Select_key_rows','mode':'filter','column':'c0','cmp':'eq','value':'Dara'}
        count={'op':'Groupby_or_sortby_column','mode':'groupby','by':[],
               'aggregations':[{'fn':'count','as':'n'}]}
        wire={'conditions':[
            {'id':'person','quote':'Dara','role':'selection','after':[],'input_from':'source','operation':selection},
            {'id':'count','quote':'entries','role':'statistic','after':['person'],'input_from':'person',
             'operation':count,'count_witness':'row_identity'},
            {'id':'check','quote':'exactly 2','role':'assertion','after':['count'],'input_from':'count',
             'assertion':{'kind':'cell','column':'n','cmp':'eq','value':2,'type':'number'}}],
              'unresolved':False,'issues':[]}
        actual={**count,'aggregations':[{'fn':'count','column':'c1','as':'n'}]}
        plan={'operations':[{'op':'Delete_unrelated_column','keep_columns':['c0','c1']},selection,actual,
                            {'op':'Generate_key_rows_abstract'}]}
        result=predict(sample,ReplayModel([wire,plan]),ReplayModel([{'answer':1}]),cfg,
                       declaration_protocol='derived_scopes')
        self.assertEqual(result['status'],'ok',result['failure'])
        baseline,_=run_plan(TableState.from_table(sample['table']),decode_operations(plan['operations'],FOUR_TYPES))
        self.assertEqual(result['prepared_signature'],baseline.signature())
        self.assertEqual(replay(sample,result,cfg,declaration_protocol='derived_scopes')['events_replayed'],3)

    def test_derived_witness_and_source_tampering_cannot_be_approved(self):
        sample,wire,_,_=self.fixture();parsed=self.parse(sample,wire)
        for field in ('hash','rows','wire','source'):
            altered=deepcopy(parsed);other=deepcopy(sample)
            if field=='hash':altered['scope_compilation']['conditions']['person']['input']['observation_hash']='forged'
            elif field=='rows':altered['domains'][0]['output_rows']=[]
            elif field=='wire':altered['scope_wire']['conditions'][0]['operation']['value']='Mira'
            else:other['table']['rows'][0][1]=3
            with self.subTest(field=field),self.assertRaises(ValueError):scoped.to_contract(other,altered)

    def test_global_extrema_keep_all_ties_and_forward_scope_references(self):
        _,_,_,cfg=self.fixture()
        sample={'dataset':'synthetic','id':'ties','task':'verification','question':'Among cheapest items, Delta appears.',
                'table':{'headers':['owner','price'],'rows':[['Delta',8],['Echo',8],['Zeta',12]]}}
        minimum={'op':'Select_key_rows','mode':'extreme','column':'c1','which':'min'}
        owner={'op':'Select_key_rows','mode':'filter','column':'c0','cmp':'eq','value':'Delta'}
        wire={'conditions':[
            {'id':'present','quote':'appears','role':'assertion','after':['owner'],'input_from':'owner',
             'assertion':{'kind':'row_count','cmp':'gt','value':0}},
            {'id':'owner','quote':'Delta','role':'selection','after':['minimum'],'input_from':'minimum','operation':owner},
            {'id':'minimum','quote':'cheapest','role':'selection','after':[],'input_from':'source','operation':minimum}],
              'unresolved':False,'issues':[]}
        plan={'operations':[minimum,owner,{'op':'Generate_key_rows_abstract'}]}
        result=predict(sample,ReplayModel([wire,plan]),ReplayModel([{'answer':1}]),cfg,
                       declaration_protocol='derived_scopes')
        self.assertEqual(result['status'],'ok',result['failure'])
        minimum_domain=next(d for d in result['declaration']['domains'] if d['condition_id']=='minimum')
        self.assertEqual(minimum_domain['output_rows'],['r0','r1'])
        self.assertEqual(replay(sample,result,cfg,declaration_protocol='derived_scopes')['events_replayed'],3)

    def test_position_witness_accepts_irrelevant_reordering_but_rejects_changed_selection(self):
        sample={'dataset':'synthetic','id':'first','task':'verification','question':'The first value is A.',
                'table':{'headers':['name','order'],'rows':[['A',0],['B',2],['C',1]]}}
        first={'op':'Select_key_rows','mode':'first','n':1}
        wire={'conditions':[
            {'id':'first','quote':'first','role':'selection','after':[],'input_from':'source','operation':first},
            {'id':'check','quote':'A','role':'assertion','after':['first'],'input_from':'first',
             'assertion':{'kind':'cell','column':'c0','cmp':'eq','value':'A'}}],'unresolved':False,'issues':[]}
        parsed=self.parse(sample,wire);state=TableState.from_table(sample['table'])
        for descending in (False,True):
            plan=[{'op':'Groupby_or_sortby_column','mode':'sortby','column':'c1','descending':descending,'type':'number'},
                  first,{'op':'Generate_key_rows_abstract'}]
            operations=decode_operations(plan,FOUR_TYPES)
            if descending:
                with self.assertRaises(ValueError):scoped.prepare(sample,state,operations,parsed)
            else:
                prepared,_,_=scoped.prepare(sample,state,operations,parsed)
                self.assertEqual(prepared.rows[0]['c0'],'A')

    def test_unresolved_scope_remains_failure_and_repair_budget_is_shared(self):
        sample,wire,plan,cfg=self.fixture()
        unresolved=deepcopy(wire);unresolved.update(unresolved=True,issues=['scope unknown'])
        unresolved['conditions'][1]['input_from']=None
        self.assertFalse(self.parse(sample,unresolved)['hard_check_eligible'])
        result=predict(sample,ReplayModel([unresolved,wire,plan]),ReplayModel([{'answer':1}]),cfg,
                       declaration_protocol='derived_scopes')
        self.assertEqual(result['failure_stage'],'qa')
        self.assertEqual(result['metrics']['repairs'],1)
        self.assertEqual(result['metrics']['model_calls'],4)
        self.assertIsNone(result['answer'])
        self.assertEqual(replay(sample,result,cfg,declaration_protocol='derived_scopes')['events_replayed'],4)

    def test_precise_role_field_feedback_repairs_without_relaxing_schema(self):
        sample,wire,plan,cfg=self.fixture();bad=deepcopy(wire)
        bad['conditions'][1]['operation']=bad['conditions'][1].pop('assertion')
        with self.assertRaisesRegex(ValueError,r"SCOPE_SCHEMA.*missing=\['assertion'\].*unknown=\['operation'\]"):
            self.parse(sample,bad)
        result=predict(sample,ReplayModel([bad,wire,plan]),ReplayModel([{'answer':0}]),cfg,
                       declaration_protocol='derived_scopes')
        self.assertEqual(result['status'],'ok',result['failure'])
        feedback=json.loads(result['generation_trace'][1]['messages'][1]['content'])['repair_feedback']
        self.assertIn("missing=['assertion']",feedback['detail'])
        self.assertIn("unknown=['operation']",feedback['detail'])
        self.assertEqual(result['metrics']['repairs'],1)
        self.assertEqual(replay(sample,result,cfg,declaration_protocol='derived_scopes')['events_replayed'],4)

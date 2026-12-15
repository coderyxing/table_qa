"""新声明请求的隔离、失败覆盖及真实前缀绑定。"""
import json
import unittest
from copy import deepcopy

from tableqa.condition_declarations import request, parse_declaration, declare
from tableqa.contracts import ContractError
from tableqa.data import digest
from tableqa.models import ReplayModel
from tableqa.condition_domains import run_domain_contracted_block
from tableqa.contracts import ObligationTracker
from tableqa.core import TableState
from scripts.prepare_condition_domain_review import prefix_review, first_candidate


class DeclarationTests(unittest.TestCase):
    def fixture(self):
        sample={'dataset':'synthetic','id':'1','question':'Only A',
                'table':{'headers':['Name'],'rows':[['A'],['B']]},
                'reference':'SECRET_REFERENCE','highlighted_cells':[[1,0]]}
        value={'conditions':[{'id':'name','quote':'A','operation':{
            'op':'Select_key_rows','mode':'filter','column':'c0','cmp':'eq','value':'A'},'after':[]}],
            'domains':[{'condition_id':'name','status':'resolved','input_rows':['r0','r1'],
                        'output_rows':['r0']}], 'unresolved':False,'issues':[]}
        return sample,value

    def test_real_entry_replay_and_public_isolation(self):
        sample,value=self.fixture()
        req=request(sample)
        sample['reference']='CHANGED';sample['highlighted_cells']=[]
        self.assertEqual(req,request(sample))
        self.assertNotIn('SECRET_REFERENCE',json.dumps(req))
        result=declare(sample,ReplayModel([value]))
        self.assertEqual(result['status'],'parsed')
        self.assertTrue(result['hard_check_eligible'])
        self.assertFalse(result['human_review_complete'])
        self.assertEqual(result['conditions'][0]['operation']['op'],'filter')
        # 解析后的声明直接进入真实双侧校验，不靠单独构造的影子schema。
        state=TableState.from_table(sample['table'])
        tracker=ObligationTracker.from_question(sample['question'],result['conditions'])
        final,checked,_=run_domain_contracted_block(state,[result['conditions'][0]['operation']],tracker,
            declarations=result['domains'],source_row_ids=frozenset(state.row_ids))
        self.assertEqual(final.row_ids,['r0'])
        self.assertEqual(checked.report()['pending_ids'],[])

    def test_binding_unresolved_empty_and_duplicate_keys(self):
        sample,value=self.fixture();binding=request(sample)['binding']
        changed=deepcopy(sample);changed['table']['rows'][0][0]='C'
        with self.assertRaises(ContractError):parse_declaration(changed,json.dumps(value),binding)
        value['domains'][0].update(status='unresolved',input_rows=None,output_rows=None)
        with self.assertRaises(ContractError):parse_declaration(sample,json.dumps(value),binding)
        value.update(unresolved=True,issues=['Cannot determine the domain'])
        self.assertFalse(parse_declaration(sample,json.dumps(value),binding)['hard_check_eligible'])
        with self.assertRaises(ContractError):parse_declaration(sample,'{"conditions":[],"conditions":[]}',binding)
        result=declare(sample,ReplayModel(['[]']))
        self.assertEqual(result['status'],'invalid')
        self.assertFalse(result['hard_check_eligible'])
        failed=declare(sample,ReplayModel([]))
        self.assertEqual(failed['status'],'generation_failed')
        self.assertNotIn('conditions',failed)

    def test_real_prefix_differs_from_isolated_original_table(self):
        sample,_=self.fixture()
        a={'op':'filter','column':'c0','cmp':'eq','value':'A'}
        b={'op':'sort','column':'c0'}
        operations=[a,b]
        prediction={'dataset':'synthetic','id':'1','attempts':[{'candidate_hash':digest(operations)}],
                    'responses':[{'text':json.dumps({'operations':operations})}]}
        declaration={'dataset':'synthetic','id':'1','conditions':[{'id':'order','quote':'Only',
                    'operation':b}], 'row_domains':{'order':['r0']}}
        result=prefix_review(sample,declaration,prediction)
        match=result['conditions'][0]['executed_matches'][0]
        self.assertEqual(match['input_rows'],['r0'])
        self.assertEqual(match['operation_index'],1)
        prediction['responses']=[]
        with self.assertRaises(ValueError):first_candidate(prediction)

    def test_exact_fence_accepted_without_repairing_or_loosening_json(self):
        sample,value=self.fixture();binding=request(sample)['binding'];text=json.dumps(value)
        plain=parse_declaration(sample,text,binding)
        self.assertEqual(plain,parse_declaration(sample,'```json\n'+text+'\n```',binding))
        for bad in ('```json\n'+text, 'Explanation\n'+text,
                    '```python\n'+text+'\n```', '```json\n'+text+'\n```\nExtra',
                    '```json\n{"conditions":[],"conditions":[]}\n```'):
            with self.subTest(text=bad[:30]),self.assertRaises(ValueError):parse_declaration(sample,bad,binding)

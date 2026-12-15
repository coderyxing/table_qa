"""精确节点CPU语义：子串性别反例、分支、原域、回滚与监督隔离。"""
from copy import deepcopy
import unittest

from tableqa.core import TableState,run_plan,ExecutionError
from tableqa.hitab import encode_table,restore_table
from tableqa.hitab_left_nodes import select_left_nodes
from tableqa.operation_language import decode_operations,FOUR_TYPES


def node(r,c,children=None):return {'row_index':r,'column_index':c,'children':children or []}


def sample():
    raw={'title':'Synthetic hierarchy','texts':[['group','mean'],['males',''],['65 to 74',0],['75+',None],
        ['females',''],['65 to 74',False],['75+','']],
        'top_root':node(-1,-1,[node(0,1)]),'left_root':node(-1,-1,[node(1,0,[node(2,0),node(3,0)]),
        node(4,0,[node(5,0),node(6,0)])]),'merged_regions':[]}
    table,metadata=encode_table(raw)
    return {'dataset':'hitab','table':table,'_hitab':metadata,'reference':['PRIVATE_GOLD'],'_supervision':{'secret':'PRIVATE'}}


class LeftNodeTests(unittest.TestCase):
    def test_exact_gender_coordinates_preserve_different_zero_null_false_values(self):
        s=sample();state=TableState.from_table(s['table'])
        male,a=select_left_nodes(s,state,['r1:c0','r2:c0'])
        female,b=select_left_nodes(s,state,['r4:c0','r5:c0'])
        self.assertEqual(male.row_ids,['r2']);self.assertEqual(female.row_ids,['r5'])
        self.assertIs(type(male.rows[0]['c1']),int);self.assertIs(female.rows[0]['c1'],False)
        self.assertEqual(male.lineage['r2']['c1'],{'r2:c1'})
        parent,_=select_left_nodes(s,state,['r4:c0'])
        self.assertEqual(parent.row_ids,['r4','r5','r6']);self.assertEqual(parent.rows[-1]['c1'],'')
        self.assertIn('r1:c0',a['read_cells']);self.assertNotIn('PRIVATE',str(a))

    def test_incompatible_branches_are_legal_empty_not_text_matches(self):
        s=sample();state=TableState.from_table(s['table'])
        result,_=select_left_nodes(s,state,['r1:c0','r5:c0'])
        self.assertEqual(result.rows,[]);self.assertEqual(len(state.rows),7)

    def test_different_paths_on_one_row_do_not_form_a_fictitious_combined_path(self):
        s=sample();raw=restore_table(s['table'],s['_hitab'])
        raw['left_root']=node(-1,-1,[node(1,0,[node(2,0)]),node(4,0,[node(2,1)])])
        s['table'],s['_hitab']=encode_table(raw)
        state=TableState.from_table(s['table'])
        a,_=select_left_nodes(s,state,['r1:c0']);b,_=select_left_nodes(s,state,['r4:c0'])
        self.assertIn('r2',a.row_ids);self.assertIn('r2',b.row_ids)
        both,_=select_left_nodes(s,state,['r1:c0','r4:c0'])
        self.assertEqual(both.row_ids,[])

    def test_no_deleted_rows_resurrected_and_missing_path_rejected(self):
        s=sample();state,_=select_left_nodes(s,TableState.from_table(s['table']),['r1:c0'])
        result,_=select_left_nodes(s,state,['r4:c0']);self.assertEqual(result.row_ids,[])
        projected,_=run_plan(state,[{'op':'project','columns':['c0','c1']}])
        with self.assertRaises(ExecutionError):select_left_nodes(s,projected,['r1:c0'])

    def test_invalid_nodes_tampering_and_handoff_do_not_mutate_state(self):
        s=sample();state=TableState.from_table(s['table']);before=deepcopy(state)
        for nodes in ([],['r0:c1'],['r99:c0'],['r1:c0','r1:c0'],['males']):
            with self.assertRaises(ExecutionError):select_left_nodes(s,state,nodes)
            self.assertEqual(state,before)
        state.rows[2]['c1']=False
        with self.assertRaises(ExecutionError):select_left_nodes(s,state,['r1:c0'])
        state=TableState.from_table(s['table']);state.abstracts_ready=True
        with self.assertRaises(ExecutionError):select_left_nodes(s,state,['r1:c0'])

    def test_source_annotations_do_not_affect_selection_and_disabled_evidence(self):
        s=sample();state=TableState.from_table(s['table']);a,aa=select_left_nodes(s,state,['r4:c0'],track_evidence=False)
        other=deepcopy(s);other['reference']=['changed'];other['_supervision']={'x':'other'}
        b,bb=select_left_nodes(other,state,['r4:c0'],track_evidence=False)
        self.assertEqual(a,b);self.assertEqual(aa,bb);self.assertEqual(a.evidence,set())

    def test_no_model_protocol_or_fifth_operation_enabled(self):
        with self.assertRaises(ValueError):decode_operations([{'op':'Select_key_rows','mode':'left_nodes','node_cells':['r1:c0']}],FOUR_TYPES)

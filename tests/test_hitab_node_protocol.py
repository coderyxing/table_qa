"""独立四类型参数协议与事务语义，不接模型或改变旧默认。"""
import unittest
from tableqa.core import TableState,ExecutionError
from tableqa.operation_language import decode_operations,FOUR_TYPES
from tableqa.hitab_node_protocol import decode_chain,encode_chain,run_chain
from tests.test_hitab_left_nodes import sample


class NodeProtocolTests(unittest.TestCase):
    def setUp(self):
        self.sample=sample();self.state=TableState.from_table(self.sample['table'])
        self.node={'op':'Select_key_rows','mode':'left_nodes','node_cells':['r4:c0','r5:c0']}
        self.end={'op':'Generate_key_rows_abstract'}

    def test_real_chain_and_replay_keep_four_public_names(self):
        chain=[{'op':'Delete_unrelated_column','keep_columns':['c0','c1','c2']},self.node,self.end]
        result,trace=run_chain(self.sample,self.state,chain)
        self.assertEqual(result.row_ids,['r5']);self.assertTrue(result.abstracts_ready)
        self.assertEqual(trace[1]['left_node_audit']['selected_row_ids'],['r5'])
        public=encode_chain(decode_chain(chain));self.assertEqual(public,chain)
        again,t=run_chain(self.sample,self.state,public)
        self.assertEqual(result.signature(),again.signature());self.assertEqual(trace,t)

    def test_old_protocol_rejects_mode_and_no_fifth_type(self):
        with self.assertRaises(ExecutionError):decode_operations([self.node],FOUR_TYPES)
        with self.assertRaises(ExecutionError):decode_chain([{'op':'Filter_left_nodes','node_cells':['r4:c0']}])
        with self.assertRaises(ExecutionError):decode_chain([self.node],protocol=FOUR_TYPES)

    def test_future_path_dependency_and_error_index_with_full_rollback(self):
        before=self.state.signature()
        with self.assertRaises(ExecutionError) as caught:
            run_chain(self.sample,self.state,[{'op':'Delete_unrelated_column','keep_columns':['c0','c1']},self.node])
        self.assertEqual(caught.exception.operation_index,0);self.assertEqual(before,self.state.signature())
        bad=dict(self.node,node_cells=['r99:c0'])
        with self.assertRaises(ExecutionError) as caught:
            run_chain(self.sample,self.state,[{'op':'Select_key_rows','mode':'first','n':1},bad])
        self.assertEqual(caught.exception.operation_index,1);self.assertEqual(before,self.state.signature())

    def test_handoff_must_terminate_and_malformed_parameters_rejected(self):
        with self.assertRaises(ExecutionError):run_chain(self.sample,self.state,[self.end,self.node])
        for bad in [dict(self.node,node_cells=[]),dict(self.node,answer='gold'),dict(self.node,node_cells=['r1:c0','r1:c0'])]:
            with self.assertRaises(ExecutionError):decode_chain([bad])

    def test_explicit_empty_is_kept_and_disabled_evidence_does_not_add_cells(self):
        empty=dict(self.node,node_cells=['r1:c0','r5:c0'])
        result,trace=run_chain(self.sample,self.state,[empty,self.end],evidence=False)
        self.assertEqual(result.rows,[]);self.assertEqual(result.evidence,set())
        self.assertEqual(trace[0]['left_node_audit']['read_cells'],[])

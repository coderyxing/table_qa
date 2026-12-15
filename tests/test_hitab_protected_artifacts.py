"""新方法必须使用自己的CPU凭证和终态，投影审计须与原请求一致。"""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from scripts.freeze_hitab_node_study import freeze
from scripts.report_hitab_nodes import projection_binding_counts, report
from tableqa.hitab_projection import compile_projection
from tests.test_hitab_left_nodes import sample


class ProtectedArtifactTests(unittest.TestCase):
    def test_binding_recomputed_and_forged_raw_column_addition_rejected(self):
        s=sample();op={'op':'Delete_unrelated_column','keep_columns':['c0','c1']}
        atomic,binding=compile_projection(s,op)
        p={'projection_binding':binding,'requested_operation_chain':[op],
           'operations':[atomic],'first_stage_operation_count':1}
        self.assertEqual(projection_binding_counts(s,p),(1,1))
        forged=deepcopy(p);forged['projection_binding']['original_raw_columns_added']=['c1']
        with self.assertRaises(ValueError):projection_binding_counts(s,forged)
        missing=deepcopy(p);missing['projection_binding']=None
        with self.assertRaises(ValueError):projection_binding_counts(s,missing)
        self.assertEqual(projection_binding_counts(s,{'operations':[],'projection_binding':None}),(0,0))

    def test_old_success_terminal_is_not_new_method_success(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'terminal.json').write_text(json.dumps(
                {'phase':'hitab_left_node_three_replayed','exit_code':0}))
            with self.assertRaisesRegex(ValueError,'All three'):
                report(root,protected_metadata=True)
            self.assertFalse((root/'paired-report.json').exists())

    def test_old_cpu_proof_rejected_before_any_partial_freeze(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);cpu=root/'cpu';cpu.mkdir();out=root/'output'
            for name,value in [('preflight.json',{}),('runtime-entry-verification.json',{})]:
                (cpu/name).write_text(json.dumps(value))
            (cpu/'samples.jsonl').write_text('')
            with self.assertRaisesRegex(ValueError,'Explicit protected metadata CPU proof'):
                freeze(cpu,out,protected_metadata=True)
            self.assertFalse(out.exists())

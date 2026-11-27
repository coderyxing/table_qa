"""区分直接可见原值、聚合来源与缺失／非法坐标，不泄漏标注到提示。"""
import unittest
from tests import test_hitab as fixtures
from tableqa.hitab import encode_table
from tableqa.hitab_pipeline import prepare, qa_messages
from tableqa.hitab_diagnostics import evidence_coverage
from tableqa.models import ReplayModel
from tableqa.representation import restored_rows
from scripts.run_accuracy_study import cfg


class HiTabDiagnosticsTests(unittest.TestCase):
    def sample(self):
        sample=fixtures.HiTabAdapterTests().sample();raw=fixtures.raw_table()
        raw['texts'][3][1]=4;raw['merged_regions']=raw['merged_regions'][:1]
        sample['table'],sample['_hitab']=encode_table(raw)
        sample['_supervision']['reference_cells_map']={'A':'(2, 1)','B':'(3, 1)'}
        return sample

    def test_aggregate_lineage_does_not_make_original_values_directly_visible(self):
        sample=self.sample();ops=[
            {'op':'Select_key_rows','mode':'filter','column':'c0','cmp':'in','value':['2020','2021'],'type':'text'},
            {'op':'Groupby_or_sortby_column','mode':'groupby','by':[],
             'aggregations':[{'fn':'sum','column':'c1','as':'total'}]},
            {'op':'Generate_key_rows_abstract'}]
        prep=prepare(sample,ReplayModel([{'operations':ops}]),cfg())
        messages=qa_messages(sample,restored_rows(sample,prep))
        result=evidence_coverage(sample,prep,messages)
        self.assertEqual(result['final_field_lineage'],['r2:c1','r3:c1'])
        self.assertEqual(result['directly_visible'],[])
        self.assertFalse(result['all_references_directly_visible'])

    def test_raw_visible_values_and_invalid_reference_are_explicit(self):
        sample=self.sample();prep=prepare(sample,ReplayModel([{'operations':[{'op':'Generate_key_rows_abstract'}]}]),cfg())
        messages=qa_messages(sample,restored_rows(sample,prep))
        self.assertTrue(evidence_coverage(sample,prep,messages)['all_references_directly_visible'])
        sample['_supervision']['reference_cells_map']['bad']='(999, 1)'
        result=evidence_coverage(sample,prep,messages)
        self.assertEqual(result['annotation_status'],'invalid_or_incomplete')
        self.assertIsNone(result['all_references_directly_visible'])
        self.assertEqual(len(result['invalid_annotations']),1)


if __name__=='__main__':unittest.main()

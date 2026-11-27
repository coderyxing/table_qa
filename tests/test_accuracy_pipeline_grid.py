"""最终管线选型按整集指标，不能以原表容量指标或种子最高分替代。"""
import unittest
from scripts.evaluate_accuracy_pipeline_grid import select_pipeline,checkpoint_proofs


class AccuracyPipelineGridTests(unittest.TestCase):
    def test_pipeline_metric_wins_over_earlier_epoch(self):
        rows=[{'metrics':{'accuracy':.55},'training_sources':512,'epoch':1,'teacher':'R1'},
              {'metrics':{'accuracy':.60},'training_sources':512,'epoch':2,'teacher':'R1'}]
        self.assertIs(select_pipeline(rows,'accuracy','R1'),rows[1])

    def test_ties_prefer_less_data_then_earlier_epoch_then_prior_teacher(self):
        rows=[{'metrics':{'accuracy':.6},'training_sources':n,'epoch':e,'teacher':t}
              for n in [4096,512] for e in [2,1] for t in ['R2','R1']]
        self.assertEqual(select_pipeline(rows,'accuracy','R1'),{'metrics':{'accuracy':.6},'training_sources':512,'epoch':1,'teacher':'R1'})

    def test_missing_and_nan_metrics_cannot_be_selected(self):
        with self.assertRaisesRegex(ValueError,'Empty'):select_pipeline([],'accuracy','R1')
        with self.assertRaisesRegex(ValueError,'Invalid'):select_pipeline([{'metrics':{'accuracy':float('nan')}}],'accuracy','R1')


if __name__=='__main__':unittest.main()

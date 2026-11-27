"""计划选择是整集选择，并列不新增方案，不是按题参考答案路由。"""
import unittest
import tempfile
from pathlib import Path
from scripts.evaluate_accuracy_plan_factors import factor_choice,verified_model_report
from scripts.run_representation_study import save


class AccuracyPlanFactorTests(unittest.TestCase):
    def test_ties_keep_previously_frozen_teacher(self):
        metrics={'R1':{'accuracy':.55},'R2':{'accuracy':.55}}
        self.assertEqual(factor_choice(metrics,'accuracy','R1'),'R1')
        self.assertEqual(factor_choice(metrics,'accuracy','R2'),'R2')

    def test_both_complete_factors_are_required(self):
        with self.assertRaisesRegex(ValueError,'both teacher'):factor_choice({'R2':{'accuracy':.9}},'accuracy','R2')

    def test_live_training_is_not_accepted_as_verified_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);save(root/'queue-status.json',{'state':'running_development_scale'})
            save(root/'report.json',{'passed':True})
            with self.assertRaisesRegex(ValueError,'not verified'):verified_model_report(root)

    def test_terminal_state_alone_does_not_replace_per_dataset_cpu_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);save(root/'queue-status.json',{'state':'development_scale_verified'})
            report={'passed':True,'fresh_evaluated':False,'test_evaluated':False,'datasets':{
                ds:{'raw_qa':{'passed':True},'fixed_teacher_qa':{'passed':ds!='fetaqa'}} for ds in ['wikitq','tabfact','fetaqa']}}
            save(root/'report.json',report)
            with self.assertRaisesRegex(ValueError,'CPU audit incomplete'):verified_model_report(root)


if __name__=='__main__':unittest.main()

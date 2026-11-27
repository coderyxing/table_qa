"""验收必须覆盖所有预测、拒绝非有限指标，并禁止保留集参与选权重。"""
import unittest

from scripts.verify_accuracy_qa_goal import choose_checkpoint,verify_selection,ordered_predictions


class OfficialQAGoalVerificationTests(unittest.TestCase):
    def test_checkpoint_choice_sorts_numeric_steps_and_breaks_ties_by_earlier_epoch(self):
        values={'checkpoint-100':{'accuracy':.7},'checkpoint-20':{'accuracy':.7}}
        self.assertEqual(choose_checkpoint(values,'accuracy'),'checkpoint-20')
        with self.assertRaises(ValueError):choose_checkpoint({'checkpoint-1':{'accuracy':float('nan')}},'accuracy')

    def test_fresh_metrics_cannot_select_checkpoint(self):
        metrics={'checkpoint-1':{'accuracy':.7},'checkpoint-2':{'accuracy':.6}}
        selection={'fresh_used_for_selection':True,'selection_set':'original development only',
                   'candidate_checkpoints':list(metrics),'adapter':'checkpoint-1','development_metrics':metrics['checkpoint-1']}
        with self.assertRaises(ValueError):verify_selection(selection,metrics,'accuracy')
        selection['fresh_used_for_selection']=False;selection['adapter']='checkpoint-2'
        with self.assertRaises(ValueError):verify_selection(selection,metrics,'accuracy')
        selection['adapter']='checkpoint-1'
        self.assertEqual(verify_selection(selection,metrics,'accuracy'),'checkpoint-1')

    def test_failed_or_duplicate_predictions_cannot_be_deleted(self):
        samples=[{'dataset':'fetaqa','id':'a'},{'dataset':'fetaqa','id':'b'}]
        preds=[dict(samples[0],status='ok'),dict(samples[1],status='failed')]
        ordered_predictions(samples,preds)
        with self.assertRaises(ValueError):ordered_predictions(samples,preds[:1])
        with self.assertRaises(ValueError):ordered_predictions(samples,[preds[0],preds[0]])


if __name__=='__main__':unittest.main()

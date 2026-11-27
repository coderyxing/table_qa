"""审核导出必须保留标题、按题对齐并保护已有人工标签。"""
from pathlib import Path
import tempfile
import unittest

from scripts.run_accuracy_study import blind_packet
from tableqa.data import example,read_jsonl,write_jsonl,digest


class AccuracyBlindReviewTests(unittest.TestCase):
    def material(self,root):
        samples=[example('fetaqa','validation',str(i),'t'+str(i),['Title'],[['Film']],
                 'Which films did Mira appear in?','GOLD_SECRET',title="Mira's filmography") for i in range(2)]
        write_jsonl(root/'samples.jsonl',samples)
        arms={}
        for name in ['baseline','R2']:
            arms[name]=[{'dataset':'fetaqa','id':s['id'],'answer':name+' answer','status':'ok',
                         'common_preparation_hash':'hash-'+name} for s in samples]
            write_jsonl(root/name/'predictions.jsonl',arms[name])
        return samples,arms

    def test_title_is_visible_but_gold_and_method_are_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);samples,arms=self.material(root);blind_packet(root,'R2')
            packet=read_jsonl(root/'blind-review-packet.jsonl');mapping=read_jsonl(root/'blind-review-private-mapping.jsonl')
            self.assertEqual(packet[0]['table_title'],"Mira's filmography")
            self.assertNotIn('GOLD_SECRET',str(packet))
            self.assertNotIn('private_arm_mapping',str(packet))
            for item,private,s in zip(packet,mapping,samples):
                self.assertEqual(private['sample_hash'],digest(s))
                for slot,name in private['private_arm_mapping'].items():
                    self.assertEqual(item['answers'][slot],arms[name][int(s['id'])]['answer'])
                    self.assertEqual(private['prediction_hashes'][slot],digest(arms[name][int(s['id'])]))

    def test_reordered_or_missing_predictions_cannot_silently_pair_wrong_questions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);_,arms=self.material(root)
            for invalid in [list(reversed(arms['R2'])),arms['R2'][:1]]:
                write_jsonl(root/'R2/predictions.jsonl',invalid)
                with self.assertRaisesRegex(ValueError,'coverage/order'):blind_packet(root,'R2')
                self.assertFalse((root/'blind-review-packet.jsonl').exists())

    def test_reexport_cannot_overwrite_completed_review_labels(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);self.material(root);blind_packet(root,'R2')
            path=root/'blind-review-packet.jsonl';rows=read_jsonl(path);rows[0]['human_labels']={'checked':True}
            write_jsonl(path,rows);before=path.read_bytes()
            with self.assertRaisesRegex(ValueError,'Preserve existing'):blind_packet(root,'R2')
            self.assertEqual(path.read_bytes(),before)


if __name__=='__main__':unittest.main()

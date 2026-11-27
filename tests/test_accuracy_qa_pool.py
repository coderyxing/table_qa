"""训练扩量候选的隔离和嵌套保护；不执行GPU训练。"""
import csv
import tempfile
from pathlib import Path
import unittest

from scripts.prepare_accuracy_qa_pool import OfficialTrain,candidate_order,isolated
from tableqa.data import adapt,example,table_fingerprint,write_jsonl
from scripts.run_representation_study import save


class AccuracyQAPoolTests(unittest.TestCase):
    def test_order_preserves_anchors_and_does_not_depend_on_input_order(self):
        a=candidate_order(['c','b','a','d'],'wikitq',['b','a'])
        self.assertEqual(a[:2],['b','a'])
        self.assertEqual(a,candidate_order(['d','a','b','c'],'wikitq',['b','a']))
        with self.assertRaisesRegex(ValueError,'Duplicate anchor'):candidate_order(['a'],'wikitq',['a','a'])
        with self.assertRaisesRegex(ValueError,'absent'):candidate_order(['a'],'wikitq',['b'])

    def test_fingerprint_blocks_changed_id_and_row_order(self):
        s=example('wikitq','train','q','old',['x'],[['A'],['B']],'Which?',['A'])
        fp=table_fingerprint(s['table']);s['table_id']='new';s['table']['rows'].reverse()
        self.assertFalse(isolated(s,set(),{fp}))
        self.assertFalse(isolated(s,{'new'},set()))
        self.assertTrue(isolated(s,set(),set()))

    def test_lazy_normalization_matches_all_three_official_adapters(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'data').mkdir()
            (root/'table.csv').write_text('Year,Name\n2001,A\n',encoding='utf-8')
            wt=root/'data/random-split-1-train.tsv'
            with wt.open('w',encoding='utf-8',newline='') as f:
                w=csv.writer(f,delimiter='\t');w.writerow(['id','utterance','context','targetValue'])
                w.writerow(['q','Name?','table.csv',r'A\pB|C'])
            lazy=OfficialTrain('wikitq',root)
            self.assertEqual(lazy.sample('q'),adapt('wikitq',wt,'train',root)[0])
            (root/'data/all_csv').mkdir();(root/'data/all_csv/t.csv').write_text('Name#Value\nA#1\n',encoding='utf-8')
            tf=root/'tokenized_data/train_examples.json';save(tf,{'t.csv':[['A has 1'],[1],'Title']})
            lazy=OfficialTrain('tabfact',root)
            self.assertEqual(lazy.sample('t.csv:0'),adapt('tabfact',tf,'train',root/'data/all_csv')[0])
            fe=root/'data/fetaQA-v1_train.jsonl'
            write_jsonl(fe,[{'feta_id':42,'table_array':[['x'],['A']],'question':'Describe','answer':'A','table_page_title':'Title'}])
            lazy=OfficialTrain('fetaqa',root)
            self.assertEqual(lazy.sample('42'),adapt('fetaqa',fe,'train')[0])


if __name__=='__main__':unittest.main()

"""确认题抽样不能把题数当作表数，也不能利用答案筛题。"""
from copy import deepcopy
import unittest
from tableqa.data import example, table_fingerprint
from tableqa.confirmation import select_questions


class ConfirmationQuestionsTests(unittest.TestCase):
    def rows(self):
        return [example('wikitq','validation',str(i),'t'+str(i//3),['N'],
            [[i//3]], 'Question '+str(i)+'?', ['SECRET']) for i in range(6)]

    def test_multiple_questions_per_table_and_answer_independence(self):
        rows = self.rows(); index = {'table_ids': [], 'fingerprints': []}
        selected, audit = select_questions(rows,[],index,n=6)
        self.assertEqual(audit['questions'],6)
        self.assertEqual(audit['selected_table_fingerprints'],2)
        changed = deepcopy(rows)
        for s in changed: s['reference'] = ['OTHER']
        again, _ = select_questions(list(reversed(changed)),[],index,n=6)
        self.assertEqual([s['id'] for s in selected],[s['id'] for s in again])

    def test_training_alias_and_prior_tables_excluded(self):
        rows = self.rows()
        index = {'table_ids': [], 'fingerprints': [table_fingerprint(rows[0]['table'])]}
        selected, audit = select_questions(rows,[],index,n=3)
        self.assertEqual({s['table_id'] for s in selected},{'t1'})
        with self.assertRaises(ValueError): select_questions(rows,rows[:1],index,n=4)
        changed = deepcopy(rows); changed[0]['split'] = 'test'
        with self.assertRaises(ValueError): select_questions(changed,[],index,n=1)

    def test_punctuation_duplicates_do_not_fill_the_quota(self):
        rows = self.rows()[:3]; rows[1]['question'] = rows[0]['question'].rstrip('?')
        with self.assertRaises(ValueError):
            select_questions(rows,[],{'table_ids':[],'fingerprints':[]},n=3)

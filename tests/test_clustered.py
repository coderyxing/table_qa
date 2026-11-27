"""验证真实的表簇重采样，特别是多题表不能被拆散或改成表宏平均。"""
import importlib.util
import unittest
from tableqa.clustered import cluster_draws, paired_accuracy, table_groups, paired_freeform


def sample(uid, table_id, value, dataset='wikitq'):
    return {'dataset':dataset,'id':uid,'table_id':table_id,
            'table':{'headers':['name'],'rows':[[value]]},'reference':'the correct long factual answer'}


class ClusteredTests(unittest.TestCase):
    def test_whole_table_draws_and_question_weighting(self):
        samples = [sample(str(i),'table-a','a') for i in range(3)] + [sample('3','table-b','b')]
        a, b = [0,0,0,1], [1,1,1,0]
        draws = list(cluster_draws(samples,200,42))
        self.assertTrue(any(len(draw)==6 for draw in draws))
        self.assertTrue(any(len(draw)==2 for draw in draws))
        for draw in draws:
            self.assertEqual(draw.count(0),draw.count(1))
            self.assertEqual(draw.count(1),draw.count(2))
        result = paired_accuracy(samples,a,b,200,42)
        self.assertEqual(result['n_tables'],2)
        self.assertEqual(result['difference_b_minus_a'],.5)
        self.assertEqual(result['ci95'],[-1,1])
        reversed_result = paired_accuracy(samples[::-1],a[::-1],b[::-1],200,42)
        self.assertEqual(result,reversed_result)

    def test_aliases_and_invalid_inputs(self):
        a = sample('one','table-a','same')
        b = sample('two','alias-a','same')
        self.assertEqual(table_groups([a,b]),[[0,1]])
        with self.assertRaisesRegex(ValueError,'Duplicate'):
            table_groups([a,a])
        with self.assertRaisesRegex(ValueError,'inconsistent'):
            table_groups([a,sample('two','table-a','different')])
        with self.assertRaisesRegex(ValueError,'coverage'):
            paired_accuracy([a],[0],[])
        with self.assertRaisesRegex(ValueError,'Finite'):
            paired_accuracy([a],[0],[float('nan')])
        with self.assertRaisesRegex(ValueError,'Positive'):
            list(cluster_draws([a],0))

    @unittest.skipUnless(importlib.util.find_spec('sacrebleu') and importlib.util.find_spec('rouge_score'),
                         'optional automatic-metric dependencies')
    def test_freeform_alignment_with_multiquestion_tables(self):
        samples = [sample('z','t1','a','fetaqa'),sample('a','t1','a','fetaqa'),sample('q','t2','b','fetaqa')]
        samples[0]['reference'] = 'the red city has ten large buildings'
        samples[1]['reference'] = 'the green city has twenty small houses'
        samples[2]['reference'] = 'the blue city has thirty modern offices'
        base = [{'dataset':'fetaqa','id':s['id'],'status':'ok',
                 'answer':s['reference'] if s['table_id']=='t2' else 'unknown'} for s in samples]
        candidate = [{'dataset':'fetaqa','id':s['id'],'status':'ok',
                      'answer':s['reference'] if s['table_id']=='t1' else 'unknown'} for s in samples]
        result = paired_freeform(samples,base,candidate,100,42)
        reordered = paired_freeform(samples[::-1],base[::-1],candidate[::-1],100,42)
        self.assertEqual(result,reordered)
        self.assertEqual(result['n_tables'],2)
        self.assertGreater(result['metrics']['sacrebleu']['difference_b_minus_a'],0)
        for actual, expected in zip(result['metrics']['sacrebleu']['ci95'],[-100,100]):
            self.assertAlmostEqual(actual,expected)

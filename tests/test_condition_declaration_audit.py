"""声明审计不能把输出范围见证当输入正确或自动修正。"""
import unittest
from scripts.audit_condition_declarations import audit_one, build


class DeclarationAuditTests(unittest.TestCase):
    def fixture(self):
        sample = {'dataset':'synthetic','id':'1','question':'Only A',
                  'table':{'headers':['name'],'rows':[['A'],['B']]},
                  'reference':'must not influence audit'}
        declaration = {'dataset':'synthetic','id':'1','unresolved':True,
            'conditions':[{'id':'name','quote':'A','question_span':[5,6],
                'operation':{'op':'filter','column':'c0','cmp':'eq','value':'A'}}],
            'row_domains':{'name':['r0']}}
        return sample, declaration

    def test_output_is_not_input_or_semantic_proof(self):
        sample, declaration = self.fixture()
        result = audit_one(sample, declaration)
        row = result['conditions'][0]
        self.assertTrue(row['output_only_witness'])
        self.assertFalse(row['input_match_on_original'])
        self.assertEqual(row['semantic_correctness'], 'not_proven')
        sample['reference'] = 'changed'
        self.assertEqual(result, audit_one(sample, declaration))

    def test_empty_output_retained_and_full_coverage_required(self):
        sample, declaration = self.fixture()
        declaration['conditions'][0]['operation']['value'] = 'missing'
        declaration['row_domains']['name'] = []
        row = audit_one(sample, declaration)['conditions'][0]
        self.assertTrue(row['output_only_witness'])
        self.assertEqual(row['output_rows_on_original'], [])
        with self.assertRaises(ValueError): build([sample], [])
        with self.assertRaises(ValueError): build([sample], [declaration, declaration])

"""无损编码不等于语义角色，任何行均不得自动删除。"""
from copy import deepcopy
import json
import unittest
from tableqa.row_structure import inspect_rows,encode_table,decode_table,plan_messages
from tableqa.component_messages import plan_messages as baseline


def sample(rows):
    return {'id':'synthetic','dataset':'fetaqa','task':'freeform','question':'Describe the values.',
            'table':{'headers':['A','B','C'],'rows':rows,'extra_public_metadata':'retained'}}


class RowStructureTests(unittest.TestCase):
    def test_exact_roundtrip_including_empty_null_zero_boolean_and_metadata(self):
        original=sample([['Section (2000–2001)']*3,['']*3,[None,0,False],['0']*3,[' A ','A','A']])
        before=deepcopy(original);encoded,compressed=encode_table(original)
        self.assertEqual(compressed,[0,1,3])
        self.assertEqual(decode_table(encoded),original['table'])
        self.assertEqual(original,before)
        messages,audit=plan_messages(original)
        payload=json.loads(messages[1]['content'])
        self.assertEqual(decode_table(payload['sample']['table']),original['table'])
        self.assertFalse(audit['automatic_row_selection'])

    def test_repeated_entity_and_colon_are_only_literal_clues_not_exclusion_rules(self):
        s=sample([['Alice']*3,['Team:','Team:','7–2'],['Total No. of Houses','12','-'],['Total','19','7']])
        result=inspect_rows(s)
        self.assertEqual(result['patterns'],{'repeat_text':[0],'total_label':[3],'colon_label':[1]})
        self.assertFalse(result['role_semantics_verified'])
        encoded,_=encode_table(s)
        self.assertEqual(len(decode_table(encoded)['rows']),4)

    def test_hidden_answers_do_not_change_patterns_or_messages(self):
        s=sample([['Total','19','7']]);other=deepcopy(s)
        other.update(reference='HIDDEN',highlighted_cells=[[0,0]],answer_formulas={'answer':'SECRET'})
        self.assertEqual(plan_messages(s),plan_messages(other))

    def test_no_patterns_preserves_baseline_input_exactly(self):
        s=sample([['Season A','8','3']])
        messages,audit=plan_messages(s)
        self.assertEqual(messages,baseline(s))
        self.assertEqual(audit['applicability'],'unchanged_no_literal_patterns')

    def test_corrupt_codec_and_ragged_table_rejected(self):
        encoded,_=encode_table(sample([['A']*3]))
        encoded['rows'][0]['extra']='tamper'
        with self.assertRaises(ValueError):decode_table(encoded)
        with self.assertRaises(ValueError):encode_table(sample([['short']]))


if __name__=='__main__':unittest.main()

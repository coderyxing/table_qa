"""训练表结构画像的计数含义与题目/参考隔离。"""
from copy import deepcopy
import unittest
from scripts.audit_hitab_left_nodes import profile
from tableqa.hitab import restore_table
from tests.test_hitab_left_nodes import sample


class ProfileTests(unittest.TestCase):
    def test_nested_same_column_repeated_labels_and_substring_risk(self):
        s=sample();raw=restore_table(s['table'],s['_hitab']);p=profile(raw)
        self.assertTrue(p['nested_left_paths']);self.assertTrue(p['same_raw_column_ancestor_descendant'])
        self.assertEqual(p['max_depth'],2);self.assertEqual(p['labels_with_distinct_parent_paths'],2)
        self.assertEqual(p['substring_collision_pairs'],1)
        self.assertIn(('males','females'),p['substring_examples'])
        changed=deepcopy(raw);changed.update(question='other',reference=['PRIVATE'],linked_cells={'PRIVATE':1})
        self.assertEqual(p,profile(changed))

    def test_flat_tree_is_not_called_nested_and_empty_tree_has_no_fixture(self):
        s=sample();raw=restore_table(s['table'],s['_hitab'])
        raw['left_root']['children']=[{'row_index':2,'column_index':0,'children':[]}]
        self.assertFalse(profile(raw)['nested_left_paths'])
        raw['left_root']['children']=[]
        p=profile(raw);self.assertEqual(p['max_depth'],0);self.assertIsNone(p['fixture_endpoint_row'])

"""HiTab适配不丢原格、不按错误计数删数据，并与既有四类执行器兼容。"""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from tableqa.hitab import encode_table,restore_table,fingerprints,public_structure,source_cells,HiTabSource
from tableqa.core import TableState,run_plan
from tableqa.data import write_jsonl
from tableqa.inference import public
from tableqa.operation_language import decode_operations,FOUR_TYPES


def node(r,c,children=None):
    return {'row_index':r,'column_index':c,'children':children or []}


def raw_table():
    return {'title':'Counts','texts':[['Year','Metric',''],['','A','B'],['2020',2,None],['2021','',0]],
        'top_root':node(-1,-1,[node(0,1,[node(1,1),node(1,2)])]),
        'left_root':node(-1,-1,[node(2,0),node(3,0)]),
        'merged_regions':[{'first_row':0,'last_row':0,'first_column':1,'last_column':2},
                          {'first_row':2,'last_row':3,'first_column':1,'last_column':1}],
        'top_header_rows_num':3,'left_header_columns_num':1,'public_note':'retained in audit'}


class HiTabAdapterTests(unittest.TestCase):
    def sample(self):
        raw=raw_table();table,metadata=encode_table(raw)
        return {'dataset':'hitab','task':'short','id':'q','question':'Which value?','title':raw['title'],
                'table':table,'_hitab':metadata,'reference':['ANSWER_SECRET'],
                '_supervision':{'sub_sentence':'TARGET_SECRET','linked_cells':{'[ANSWER]':1}}}

    def test_roundtrip_and_original_coordinates_include_first_data_row(self):
        raw=raw_table();table,metadata=encode_table(raw)
        self.assertEqual(restore_table(table,metadata),raw)
        self.assertEqual(len(table['rows']),4)
        self.assertEqual(table['rows'][2][:3],['2020',2,None])
        self.assertEqual(table['rows'][3][:3],['2021','',0])
        self.assertEqual(table['rows'][2][-1],'left_axis_row')
        self.assertIn('Year',table['headers'][0])
        self.assertIn('Metric',table['headers'][1]);self.assertIn('A',table['headers'][1])
        state=TableState.from_table(table)
        self.assertEqual(state.rows[2]['c1'],2)
        self.assertEqual(state.lineage['r2']['c1'],{'r2:c1'})
        changed=deepcopy(table);changed['rows'][2][-1]='top_header_row'
        with self.assertRaisesRegex(ValueError,'reconstruct'):restore_table(changed,metadata)

    def test_existing_operations_filter_structural_rows_and_compute_actual_values(self):
        raw=raw_table();raw['texts'][3][1]=4;raw['merged_regions']=raw['merged_regions'][:1]
        table,_=encode_table(raw)
        operations=[{'op':'Select_key_rows','mode':'filter','column':'c4','cmp':'eq','value':'left_axis_row'},
                    {'op':'Groupby_or_sortby_column','mode':'groupby','by':[],
                     'aggregations':[{'fn':'sum','column':'c1','as':'total'}]},
                    {'op':'Generate_key_rows_abstract'}]
        state,_=run_plan(TableState.from_table(table),decode_operations(operations,FOUR_TYPES))
        self.assertEqual(state.rows,[{'total':6}])
        self.assertEqual(state.lineage['g0']['total'],{'r2:c1','r3:c1'})

    def test_merge_anchor_and_synthetic_origins_do_not_reveal_supervision(self):
        sample=self.sample()
        view=public_structure(sample,[{'source_cells':['r3:c1']}])
        self.assertEqual(view['merged_regions'],[{'range':[2,3,1,1],'anchor_cell':'r2:c1','anchor_value':2}])
        self.assertFalse(view['merge_values_materialized'])
        self.assertEqual(sample['table']['rows'][3][1],'')
        self.assertEqual(source_cells(sample,'r2:c1'),['r2:c1'])
        self.assertEqual(source_cells(sample,'r2:c3'),['r2:c0'])
        self.assertEqual(source_cells(sample,'r2:c4'),['structure:axis-presence:r2'])
        visible=str(public(sample))+str(view)
        for secret in ['ANSWER_SECRET','TARGET_SECRET','[ANSWER]']:self.assertNotIn(secret,visible)

    def test_invalid_metadata_and_reordered_aliases(self):
        raw=raw_table();reordered=deepcopy(raw);reordered['texts'][2:]=reordered['texts'][2:][::-1]
        self.assertEqual(fingerprints(raw)['cell_bag'],fingerprints(reordered)['cell_bag'])
        broken=deepcopy(raw);broken['top_root']['children'][0]['row_index']=99
        with self.assertRaisesRegex(ValueError,'outside'):encode_table(broken)
        extended=deepcopy(raw);extended['merged_regions'][0]['last_column']=99
        table,meta=encode_table(extended)
        self.assertEqual(restore_table(table,meta),extended)
        view=public_structure({'table':table,'_hitab':meta})
        self.assertEqual(view['merged_regions'][0]['visible_intersection'],[0,0,1,2])
        broken=deepcopy(raw);broken['merged_regions'][0]['last_column']=-1
        with self.assertRaisesRegex(ValueError,'range order'):encode_table(broken)
        broken=deepcopy(raw);broken['texts'][0].pop()
        with self.assertRaisesRegex(ValueError,'Ragged'):encode_table(broken)

    def test_reader_opens_only_tables_referenced_by_requested_split(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'data').mkdir()
            write_jsonl(root/'data/train_samples.jsonl',[{'id':'q1','table_id':'train','question':'Value?',
                'answer':[2],'sub_sentence':'TARGET_SECRET','linked_cells':{'[ANSWER]':1}}])
            write_jsonl(root/'data/dev_samples.jsonl',[{'id':'q2','table_id':'dev','question':'Value?','answer':[2]}])
            with zipfile.ZipFile(root/'data/tables.zip','w') as z:
                for tid in ['train','dev','heldout']:z.writestr('tables/raw/'+tid+'.json',json.dumps(raw_table()))
            source=HiTabSource(root,'train');s=source.sample('q1')
            self.assertEqual(s['reference'],[2]);self.assertEqual(s['dataset'],'hitab')
            self.assertEqual(source.opened_members,{'tables/raw/train.json'})
            self.assertNotIn('TARGET_SECRET',str(public(s)))
            with self.assertRaisesRegex(ValueError,'not referenced'):source.raw_table('heldout')
            with self.assertRaisesRegex(ValueError,'train/dev only'):HiTabSource(root,'test')

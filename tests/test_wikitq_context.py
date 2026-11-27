"""官方标题候选：来源绑定、输入白名单、历史隔离；无模型提分断言。"""
import hashlib
import json
import unittest
from copy import deepcopy

from tableqa.data import example, table_fingerprint
from tableqa.inference import public
from tableqa.wikitq_context import (OFFICIAL_COMMIT, OFFICIAL_REPOSITORY,
    metadata_path, enrich_title)


class WikiTitleTests(unittest.TestCase):
    def fixture(self, **overrides):
        s=example('wikitq','train','fixture','csv/203-csv/866.csv',
                  ['Location','Name'],[['A','Other name']],'How many events in A?', ['GOLD_SECRET'])
        data={'title':'Example event','tableIndex':0,'url':'public-url',**overrides}
        raw=json.dumps(data,ensure_ascii=False).encode('utf-8')
        blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
        registry={'repository':OFFICIAL_REPOSITORY,'commit':OFFICIAL_COMMIT,
                  'files':{metadata_path(s['table_id']):blob}}
        return s,raw,registry

    def test_only_public_title_forwarded_and_all_source_data_preserved(self):
        s,raw,registry=self.fixture(reference='DO_NOT_FORWARD',highlight=['DO_NOT_FORWARD'])
        before=deepcopy(s);out=enrich_title(s,raw,registry)
        self.assertEqual(s,before)
        self.assertEqual(out['title'],'Example event')
        self.assertEqual(out['table'],s['table'])
        self.assertEqual(out['question'],s['question'])
        self.assertEqual(out['reference'],s['reference'])
        self.assertEqual(table_fingerprint(out['table']),table_fingerprint(s['table']))
        model_input=public(out)
        self.assertNotIn('GOLD_SECRET',str(model_input))
        self.assertNotIn('DO_NOT_FORWARD',str(model_input))
        self.assertNotIn('page_title_provenance',model_input)

    def test_registry_revision_content_and_missing_entry_are_strict(self):
        s,raw,registry=self.fixture()
        for key,value in [('commit','another-revision'),('repository','other/repo'),('files',{})]:
            altered={**registry,key:value}
            with self.assertRaises(ValueError):enrich_title(s,raw,altered)
        with self.assertRaises(ValueError):enrich_title(s,raw+b'\n',registry)

    def test_paths_reject_traversal_urls_and_unmapped_formats(self):
        self.assertEqual(metadata_path('csv/204-csv/12.csv'),'page/204-page/12.json')
        for name in ['../csv/203-csv/866.csv','csv/../203-csv/866.csv','http://a/b.csv',None,'csv/a/1.csv']:
            with self.subTest(name=name),self.assertRaises(ValueError):metadata_path(name)

    def test_missing_title_bad_table_index_and_conflicting_existing_title_fail(self):
        for fields in [{'title':''},{'title':None},{'title':[]},{'tableIndex':True},{'tableIndex':-1}]:
            s,raw,registry=self.fixture(**fields)
            with self.assertRaises(ValueError):enrich_title(s,raw,registry)
        s,raw,registry=self.fixture();s['title']='Different'
        with self.assertRaises(ValueError):enrich_title(s,raw,registry)

    def test_reference_changes_cannot_change_enrichment(self):
        s,raw,registry=self.fixture();a=enrich_title(s,raw,registry)
        s['reference']=['OTHER'];b=enrich_title(s,raw,registry)
        self.assertEqual(public(a),public(b))
        self.assertEqual(a['page_title_provenance'],b['page_title_provenance'])
        self.assertEqual(enrich_title(a,raw,registry),a)

    def test_actual_r2_plan_and_qa_both_receive_public_title_and_keep_old_source(self):
        from tableqa.wikitq_context import prepare, answer
        from scripts.run_accuracy_study import cfg
        from tableqa.models import ReplayModel
        s,raw,registry=self.fixture();before=deepcopy(s)
        p=prepare(s,ReplayModel([{'operations':[{'op':'Generate_key_rows_abstract'}]}]),cfg(),raw,registry)
        q=answer(s,p,ReplayModel([{'answer':['fixture']}]),cfg(),raw,registry)
        self.assertEqual(p['status'],'prepared')
        self.assertIn('Example event',str(p['generation_trace'][0]['messages']))
        self.assertIn('Example event',str(q['initial_messages']))
        self.assertNotIn('GOLD_SECRET',str(p['generation_trace'][0]['messages']))
        self.assertNotIn('GOLD_SECRET',str(q['initial_messages']))
        self.assertFalse(q['teacher_chain_approved'])
        self.assertEqual(s,before)
        changed=deepcopy(s);changed['question']='Different question'
        with self.assertRaises(ValueError):answer(changed,p,None,cfg(),raw,registry)
        p['method_hash']='old-R2'
        with self.assertRaises(ValueError):answer(s,p,None,cfg(),raw,registry)

    def test_title_candidate_cannot_silently_mix_relative_protocol(self):
        from dataclasses import replace
        from scripts.run_accuracy_study import cfg
        from tableqa.wikitq_context import method_spec
        from tableqa.operation_language import FOUR_TYPES_RELATIVE
        with self.assertRaises(ValueError):method_spec(replace(cfg(),operation_protocol=FOUR_TYPES_RELATIVE))

    def test_malformed_registry_is_an_explicit_error(self):
        s,raw,_=self.fixture()
        for registry in [None,[],{}, {'files':[]}]:
            with self.assertRaises(ValueError):enrich_title(s,raw,registry)


if __name__=='__main__':unittest.main()

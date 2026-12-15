"""研究冻结必须拒绝新旧协议身份混用，选题种子显式且可重算。"""
import unittest
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.run_role_train_study import declaration_protocol,terminal_phase,freeze
from tableqa.data import digest
from tableqa.role_scope_declarations import PIPELINE_METHOD,COMPILER,METHOD as DECLARATION_METHOD
from scripts.prepare_role_train_sources import select_ids, identity
from tableqa.role_pipeline import METHOD, COMPACT_METHOD


class RoleStudyProtocolTests(unittest.TestCase):
    def test_program_scope_freeze_requires_repair_proof_before_creating_root(self):
        with TemporaryDirectory() as directory:
            workspace=Path(directory);sources=workspace/'sources';cpu=workspace/'cpu'
            sources.mkdir();cpu.mkdir();samples=[{'id':str(i)} for i in range(100)]
            (sources/'samples.json').write_text(json.dumps(samples))
            (sources/'report.json').write_text(json.dumps({'samples_hash':digest(samples)}))
            (cpu/'report.json').write_text(json.dumps({'samples_hash':digest(samples),'method':PIPELINE_METHOD,
                'declaration_protocol':'derived_scopes','scope_compiler':COMPILER,'declaration_method':DECLARATION_METHOD}))
            root=workspace/'ready'
            with self.assertRaisesRegex(ValueError,'Actual shared-repair CPU proof required'):
                freeze(workspace,root,sources=sources,cpu=cpu,protocol='derived_scopes')
            self.assertFalse(root.exists())

    def test_program_scopes_require_explicit_compiler_and_distinct_terminal(self):
        protocol={'method':PIPELINE_METHOD,'declaration_protocol':'derived_scopes',
                  'scope_compiler':COMPILER,'declaration_method':DECLARATION_METHOD}
        self.assertEqual(declaration_protocol(protocol),'derived_scopes')
        self.assertEqual(terminal_phase(protocol),'program_scope_role_train100_replayed')
        for key in ('declaration_protocol','scope_compiler','declaration_method'):
            altered=dict(protocol);altered.pop(key)
            with self.subTest(key=key),self.assertRaises(ValueError):declaration_protocol(altered)

    def test_old_protocol_default_and_explicit_new_protocol_cannot_be_swapped(self):
        self.assertEqual(declaration_protocol({'method':METHOD}),'expanded')
        self.assertEqual(declaration_protocol({'method':COMPACT_METHOD,'declaration_protocol':'compact_ranges'}),
                         'compact_ranges')
        for value in ({'method':COMPACT_METHOD},
                      {'method':METHOD,'declaration_protocol':'compact_ranges'},
                      {'method':COMPACT_METHOD,'declaration_protocol':'unknown'}):
            with self.subTest(value=value),self.assertRaises(ValueError):declaration_protocol(value)

    def test_new_seed_remains_identity_only_and_previous_research_table_is_excluded(self):
        identities={t:identity(t,{'headers':['x'],'rows':[[i]]}) for i,t in enumerate(('used','a','b','c'))}
        blocked=[{'dataset':'tabfact','id':'used:0',**identities['used']}]
        counts={t:2 for t in identities}
        first,report=select_ids(counts,identities,blocked,count=4,seed='new-protocol')
        second,_=select_ids(dict(reversed(list(counts.items()))),identities,blocked,count=4,seed='new-protocol')
        self.assertEqual(first,second)
        self.assertTrue(all(not uid.startswith('used:') for uid in first))
        self.assertFalse(report['selection_uses_labels_question_length_or_scores'])

"""未完整重放或原件发生变化时，统计入口不得生成结果。"""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.report_compact_role_pair import run


class CompactRoleReportTests(unittest.TestCase):
    def test_partial_local_replay_cannot_be_reported_as_pair(self):
        with TemporaryDirectory() as directory:
            root=Path(directory)
            (root/'local-independent-replay.json').write_text(json.dumps({
                'records_independently_replayed':199,'official_sources_independently_rebuilt':100,
                'actual_token_decode_messages_execution_verified':True,'fixed_hash_selection_locally_reproduced':True}))
            with self.assertRaises(ValueError):run(root,root/'output')
            self.assertFalse((root/'output').exists())

    def test_original_sha_mismatch_blocks_reporting_before_library_load(self):
        with TemporaryDirectory() as directory:
            root=Path(directory)
            (root/'local-independent-replay.json').write_text(json.dumps({
                'records_independently_replayed':200,'official_sources_independently_rebuilt':100,
                'actual_token_decode_messages_execution_verified':True,'fixed_hash_selection_locally_reproduced':True}))
            original=root/'final-verified';original.mkdir()
            (original/'artifact').write_text('changed')
            (original/'archive-manifest.json').write_text(json.dumps({'files':{'artifact':'incorrect'}}))
            with self.assertRaises(ValueError):run(root,root/'output')
            self.assertFalse((root/'output').exists())

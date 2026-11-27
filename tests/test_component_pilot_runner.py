"""独立入口的授权前拒绝、冻结先验和实际张量审计透明性；无需torch。"""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from scripts.run_component_train_pilot import TokenAuditedModel,run,bootstrap


class Vector:
    def __init__(self,values):self.values=values
    def detach(self):return self
    def cpu(self):return self
    def tolist(self):return list(self.values)


class Matrix:
    def __init__(self,values):self.values=values;self.shape=(len(values),len(values[0]))
    def __getitem__(self,key):
        if isinstance(key,tuple):return Vector(self.values[key[0]][key[1]])
        return Vector(self.values[key])


class PilotRunnerTests(unittest.TestCase):
    def test_token_audit_preserves_generate_arguments_and_result(self):
        class Inner:
            def generate(self,**kwargs):
                self.arguments=kwargs;self.output=Matrix([[11,12,21,22]]);return self.output
        class Backend:
            tokenizer=object();max_new_tokens=512
            def __init__(self):self.model=Inner();self.prompt=Matrix([[11,12]])
            def generate(self,messages):
                self.result=self.model.generate(input_ids=self.prompt,do_sample=False)
                return {'text':'example','input_tokens':2,'output_tokens':2}
        backend=Backend();audited=TokenAuditedModel(backend);response=audited.generate([])
        self.assertIs(backend.result,backend.model.output)
        self.assertIs(backend.model.arguments['input_ids'],backend.prompt)
        self.assertFalse(backend.model.arguments['do_sample'])
        self.assertEqual(response['input_token_ids'],[11,12])
        self.assertEqual(response['output_token_ids'],[21,22])
        self.assertEqual(response['text'],'example')

    def test_missing_authorization_binding_stops_before_gpu_or_source_import(self):
        with patch('scripts.run_component_train_pilot.load',return_value={'approved':True}), \
             patch('scripts.run_component_train_pilot.bootstrap') as imported, \
             patch('scripts.run_component_train_pilot.subprocess.check_output') as gpu:
            with self.assertRaisesRegex(ValueError,'reviewed frozen source'):run(Path('.'))
            imported.assert_not_called();gpu.assert_not_called()

    def test_frozen_file_mismatch_is_rejected_before_any_package_import(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'source/tableqa').mkdir(parents=True)
            init=root/'source/tableqa/__init__.py'
            init.write_text('raise AssertionError("must not execute")',encoding='utf-8')
            manifest={'source/tableqa/__init__.py':'0'*64}
            (root/'input-manifest.json').write_text(json.dumps(manifest),encoding='utf-8')
            identity=hashlib.sha256(json.dumps(manifest,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
            (root/'freeze.json').write_text(json.dumps({'input_manifest_hash':identity}),encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'Frozen file mismatch'):bootstrap(root)


if __name__=='__main__':unittest.main()

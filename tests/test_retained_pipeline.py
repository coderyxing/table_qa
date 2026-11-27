"""推荐入口必须加载各自已保留LoRA；旧未微调策略仍能显式复现。"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tableqa.data import example, digest, write_jsonl, read_jsonl
from tableqa.models import ReplayModel
from scripts.run_accuracy_study import cfg
from scripts.run_selected_representation import (model_config_for, verify_qa_adapter,
    prepare_selected, answer_selected, main)


class RetainedPipelineTests(unittest.TestCase):
    def policy(self):
        return json.loads((Path(__file__).parents[1]/'configs/retained_method_20261123.json').read_text(encoding='utf-8'))

    def test_each_dataset_uses_its_own_adapter_and_never_a_global_raw_fallback(self):
        p=self.policy()
        paths=[]
        for ds in ('wikitq','tabfact','fetaqa','hitab'):
            model=model_config_for({'dataset':ds},'answer',p);paths.append(model['adapter'])
            self.assertIn('checkpoint-',model['adapter'])
        self.assertEqual(len(set(paths)),4)
        broken=deepcopy(p);del broken['qa_models']['wikitq']
        with self.assertRaises(ValueError):model_config_for({'dataset':'wikitq'},'answer',broken)

    def test_model_selection_does_not_read_question_or_reference(self):
        p=self.policy()
        a={'dataset':'wikitq','question':'one','reference':['secret-one']}
        b={'dataset':'wikitq','question':'two','reference':['secret-two']}
        self.assertEqual(model_config_for(a,'answer',p),model_config_for(b,'answer',p))

    def test_adapter_content_must_match_recorded_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p=self.policy()
            for name,data in [('adapter_config.json',b'{}'),('adapter_model.safetensors',b'fixture-not-a-real-model')]:
                (root/name).write_bytes(data)
            identity=digest({name:hashlib.sha256((root/name).read_bytes()).hexdigest()
                for name in ('adapter_config.json','adapter_model.safetensors')})
            p['qa_models']['wikitq']['adapter']=str(root);p['qa_adapter_hashes']['wikitq']=identity
            self.assertEqual(verify_qa_adapter({'dataset':'wikitq'},p),identity)
            (root/'adapter_model.safetensors').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'adapter changed'):
                verify_qa_adapter({'dataset':'wikitq'},p)

    def test_recommended_pipeline_uses_task_specific_r2_qa_without_summary(self):
        p=self.policy();s=example('wikitq','validation','s','t',['City'],[['A']],'Which city?',['SECRET_GOLD'])
        prepared=prepare_selected(s,ReplayModel([{'operations':[{'op':'Generate_key_rows_abstract'}]}]),cfg(),p)
        prediction=answer_selected(s,prepared,ReplayModel([{'answer':['A']}]),cfg(),p)
        self.assertEqual(prediction['status'],'ok')
        self.assertEqual(prediction['preset'],'R2')
        self.assertIn('flat JSON list',prediction['initial_messages'][0]['content'])
        self.assertNotIn('SECRET_GOLD',str(prediction['generation_trace']))
        self.assertFalse(prediction['model_summary_enabled'])

    def test_hitab_dispatch_preserves_hierarchical_structure(self):
        from tests import test_hitab as fixtures
        p=self.policy();s=fixtures.HiTabAdapterTests().sample()
        prepared=prepare_selected(s,ReplayModel([{'operations':[{'op':'Generate_key_rows_abstract'}]}]),cfg(),p)
        prediction=answer_selected(s,prepared,ReplayModel([{'answer':[0]}]),cfg(),p)
        self.assertIn('hierarchical_structure',prediction['initial_messages'][1]['content'])
        self.assertEqual(prediction['metrics']['model_calls'],2)
        self.assertEqual(prediction['metrics']['common_preparation']['phase_calls'],{'plan':1})
        self.assertEqual(prediction['metrics']['qa']['phase_calls'],{'qa':1})
        self.assertIsNone(prediction['metrics']['summary'])

    def test_mixed_dataset_cli_switches_qa_adapters_and_records_each_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p=self.policy()
            for ds in ('wikitq','tabfact'):
                adapter=root/ds;adapter.mkdir()
                for name in ('adapter_config.json','adapter_model.safetensors'):(adapter/name).write_bytes(ds.encode())
                p['qa_models'][ds]['adapter']=str(adapter)
                p['qa_adapter_hashes'][ds]=digest({name:hashlib.sha256((adapter/name).read_bytes()).hexdigest()
                    for name in ('adapter_config.json','adapter_model.safetensors')})
            samples=[example('wikitq','validation','w','tw',['City'],[['A']],'Which city?',['A']),
                     example('tabfact','validation','t','tt',['City'],[['B']],'B is present',1)]
            policy=root/'policy.json';policy.write_text(json.dumps(p),encoding='utf-8')
            source=root/'samples.jsonl';write_jsonl(source,samples)
            prepared=root/'prepared.jsonl';predictions=root/'predictions.jsonl'
            operations={'operations':[{'op':'Generate_key_rows_abstract'}]}
            with patch('sys.argv',['selected','prepare','--samples',str(source),'--output',str(prepared),'--policy',str(policy)]), \
                    patch('scripts.run_selected_representation.make_model',return_value=ReplayModel([operations,operations])):
                main()
            with patch('sys.argv',['selected','answer','--samples',str(source),'--output',str(predictions),'--prepared',str(prepared),'--policy',str(policy)]), \
                    patch('scripts.run_selected_representation.make_model',side_effect=[ReplayModel([{'answer':['A']}]),ReplayModel([{'answer':1}])]) as loaded:
                main()
            self.assertEqual([r['answer'] for r in read_jsonl(predictions)],[['A'],1])
            self.assertEqual([c.args[0]['adapter'] for c in loaded.call_args_list],[str(root/'wikitq'),str(root/'tabfact')])
            meta=json.loads(predictions.with_suffix('.jsonl.meta.json').read_text(encoding='utf-8'))
            self.assertEqual(set(meta['model_configs_by_dataset']),{'wikitq','tabfact'})
            self.assertIsNone(meta['model_config'])


if __name__=='__main__':unittest.main()

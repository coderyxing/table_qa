"""新配对入口必须保留热启动、真实曝光和共享修复预算的约束。"""
from copy import deepcopy
import unittest

from scripts.run_executed_qa_pair import exposure, qa_limit, validate_config, replay_prediction


class ExecutedQAPairRuntimeTests(unittest.TestCase):
    def fixture(self):
        rows = [{'dataset': 'wikitq', 'id': str(i), 'record_exposures': 1, 'target_tokens': 10}
                for i in range(553)]
        rows[0]['record_exposures'] += 23; rows[0]['target_tokens'] += 43
        return {'successful_microbatches': 576, 'optimizer_steps': 36, 'epoch': 1,
                'per_source': rows}, {'source_exposure': deepcopy(rows)}

    def test_exposure_requires_all_distinct_sources_and_repetitions(self):
        original, budget = self.fixture(); exposure(original, budget)
        for field in ('successful_microbatches', 'optimizer_steps', 'epoch'):
            changed = deepcopy(original); changed[field] = 0
            with self.assertRaises(ValueError): exposure(changed, budget)
        changed = deepcopy(original); changed['per_source'][1]['id'] = '0'
        with self.assertRaises(ValueError): exposure(changed, budget)
        changed = deepcopy(original); changed['per_source'][0]['target_tokens'] += 1
        with self.assertRaises(ValueError): exposure(changed, budget)

    def test_shared_budget_is_not_reset_after_teacher_repair_or_failure(self):
        self.assertEqual(qa_limit({'status': 'prepared', 'metrics': {'repairs': 0}}), 2)
        self.assertEqual(qa_limit({'status': 'prepared', 'metrics': {'repairs': 1}}), 1)
        self.assertEqual(qa_limit({'status': 'failed'}), 0)
        for value in (-1, 2, True):
            with self.assertRaises(ValueError): qa_limit({'status': 'prepared', 'metrics': {'repairs': value}})

    def test_initial_adapter_and_small_learning_rate_are_required(self):
        protocol = {'qa_model': {'model': 'base', 'adapter': 'retained'}}
        config = {'model': 'base', 'initial_adapter': 'retained', 'max_epochs': 1, 'seed': 42,
                  'micro_batch': 1, 'gradient_accumulation_steps': 16, 'sampling_policy': 'frozen',
                  'lora_rank': 32, 'lora_alpha': 64, 'learning_rate': 1e-5}
        validate_config(config, protocol)
        for field, value in [('initial_adapter', None), ('learning_rate', 1e-4),
                             ('resume_from_checkpoint', 'old-optimizer'), ('max_epochs', 2)]:
            changed = {**config, field: value}
            with self.assertRaises(ValueError): validate_config(changed, protocol)

    def test_new_results_cannot_downgrade_to_cached_counts_or_synthetic_acceptance(self):
        class Tokenizer:
            def apply_chat_template(self, *args, **kwargs): return [1]
        plan = {'status': 'prepared', 'metrics': {'repairs': 0}}
        prediction = {'generation_trace': [{'phase': 'qa', 'messages': [], 'response': {
            'input_tokens': 1, 'output_tokens': 1, 'raw_text': '{}', 'text': '{}'}}]}
        with self.assertRaisesRegex(ValueError, 'Actual token IDs missing'):
            replay_prediction({}, plan, prediction, Tokenizer())
        prediction['synthetic'] = True
        with self.assertRaisesRegex(ValueError, 'Synthetic'):
            replay_prediction({}, plan, prediction, Tokenizer())


if __name__ == '__main__': unittest.main()

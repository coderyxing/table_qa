"""v2 行级摘要和独立 QA 的执行、隔离、重放与训练闭环。

模型均为明确的预置/规则测试替身；真实执行器运行筛选聚合，
不把这些协议检查当作语言模型准确率或摘要语义正确的证明。
"""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from tableqa.chapter3 import teacher_prediction, compare_partition_targets
from tableqa.core import ExecutionError, TableState, run_plan
from tableqa.data import example, read_jsonl, write_jsonl
from tableqa.distillation import build_records
from tableqa.experiments import settings
from tableqa.inference import predict
from tableqa.models import ContextLimitError, ReplayModel
from tableqa.operation_language import ABSTRACT, FOUR_TYPES, FOUR_TYPES_V1, OPERATION_TYPES, encode_operations
from tableqa.optimization import state_cost_partition
from tableqa.quality import audit_trajectory
from tableqa.row_abstracts import source_rows, spelling, validate_abstracts, validate_answer


def sample():
    """多行和聚合来源清晰的小表，附有不应出现在推理提示中的参考答案。"""
    return example('wikitq', 'train', 'rowqa', 'table', ['City', 'Year', 'Sales (units)', 'Note'],
                   [['Hangzhou', 2023, 100, 'A'], ['Hangzhou', 2023, 200, 'B'],
                    ['Nanjing', 2023, 250, 'C'], ['Nanjing', 2022, 400, 'D']],
                   'Which city has the highest total sales in 2023?', ['Hangzhou'])


def operations():
    """先准备两条城市聚合记录，第四类不直接选出或填入最终答案。"""
    return [{'op': 'project', 'columns': ['c0', 'c1', 'c2']},
            {'op': 'filter', 'column': 'c1', 'cmp': 'eq', 'value': 2023, 'type': 'number'},
            {'op': 'group_aggregate', 'by': ['c0'], 'aggregations': [
                {'fn': 'sum', 'column': 'c2', 'as': 'total'}]}, {'op': 'abstract'}]


class FixtureModel:
    """按当前阶段返回预设计划、逐字段复制文本或固定答案，不具备学习能力。"""
    def __init__(self, plans=None, answer=None, mutate=None):
        self.plans = iter(plans if plans is not None else [operations()])
        self.answer = ['Hangzhou'] if answer is None else answer
        self.mutate = mutate
        self.calls = []

    def generate(self, messages):
        payload = json.loads(messages[-1]['content'])
        phase = payload.get('phase', 'plan')
        self.calls.append(deepcopy(messages))
        if phase == 'plan':
            value = {'operations': encode_operations(next(self.plans), FOUR_TYPES)}
        elif phase == 'row_abstracts':
            value = {'rows': [{'row_id': r['row_id'], 'text': '; '.join(
                f"{f['header']}={spelling(f['value'])}" for f in r['fields'])} for r in payload['rows']]}
        else:
            value = {'answer': self.answer}
        if self.mutate:
            value = self.mutate(phase, value, payload)
        text = json.dumps(value, ensure_ascii=False)
        return {'text': text, 'input_tokens': len(json.dumps(messages)) // 4,
                'output_tokens': len(text) // 4, 'backend': 'fixture', 'cache_hit': False}


class CharacterTokenizer:
    """只核对分块成本与实际监督消息使用同一文本，不模拟真实 tokenizer。"""
    def encode(self, text, **kwargs):
        return list(text)

    def apply_chat_template(self, messages, **kwargs):
        return list(json.dumps(messages, ensure_ascii=False))


class RowAbstractQATests(unittest.TestCase):
    # 准备结束与问答结束是不同状态，不能把旧 answer 改名当成摘要实现。
    def test_abstract_request_is_not_an_answer(self):
        state, _ = run_plan(TableState.from_table(sample()['table']), operations())
        self.assertTrue(state.abstracts_ready)
        self.assertFalse(state.answered)
        self.assertIsNone(state.answer)
        with self.assertRaises(ExecutionError):
            run_plan(state, [{'op': 'filter', 'column': 'total', 'cmp': 'gt', 'value': 0}])

    # 默认每次只给摘要模型一行，保留两条聚合记录及其独立来源。
    def test_default_pipeline_has_separate_row_descriptions_and_qa(self):
        model = FixtureModel()
        result = teacher_prediction(sample(), model, 'dynamic', {})
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['answer'], ['Hangzhou'])
        self.assertEqual(len(result['row_abstracts']), 2)
        self.assertEqual(result['metrics']['phase_calls'], {'plan': 1, 'row_abstracts': 2, 'qa': 1})
        self.assertFalse(result['trace'][-1]['after']['answered'])
        self.assertTrue(all(op['op'] in OPERATION_TYPES for op in result['operation_chain']))
        self.assertEqual(result['operation_chain'][-1], {'op': ABSTRACT})
        self.assertEqual(result['row_abstracts'][0]['source_cells'], ['r0:c0', 'r0:c2', 'r1:c0', 'r1:c2'])
        summaries = [json.loads(m[-1]['content']) for m in model.calls if json.loads(m[-1]['content']).get('phase') == 'row_abstracts']
        self.assertTrue(all(len(x['rows']) == 1 for x in summaries))

    # 各阶段白名单隔离：摘要看表头和行值，QA 只看文本证据，不读原表和参考答案。
    def test_reference_and_raw_table_do_not_reach_qa(self):
        s = {**sample(), 'reference': ['REFERENCE_SECRET']}
        model = FixtureModel()
        result = teacher_prediction(s, model, 'dynamic', {})
        self.assertNotIn('REFERENCE_SECRET', str(model.calls))
        payload = json.loads(model.calls[-1][-1]['content'])
        self.assertEqual(payload['phase'], 'qa')
        self.assertNotIn('table', payload)
        self.assertNotIn('reference', payload)
        self.assertTrue(all(set(r) == {'row_id', 'text'} for r in payload['row_abstracts']))
        self.assertEqual(result['row_abstracts'][0]['fields'][1]['header'], 'total = sum(Sales (units))')

    # 摘要不能少行、重复行、编造行，也不能夹带最终答案。
    def test_summary_row_coverage_and_schema_are_strict(self):
        state, _ = run_plan(TableState.from_table(sample()['table']), operations())
        rows = source_rows(sample(), state, operations())
        for invalid in [{'rows': []}, {'rows': [{'row_id': 'unknown', 'text': 'x'}]},
                        {'rows': [{'row_id': 'g0', 'text': 'x'}, {'row_id': 'g0', 'text': 'y'}]},
                        {'rows': [], 'answer': ['Hangzhou']}]:
            with self.subTest(invalid=invalid), self.assertRaises(ExecutionError):
                validate_abstracts(invalid, rows, 8192)

    # 数值表面覆盖按完整数值核对，不把 1 在 2021 中出现当作保留了数值1。
    def test_missing_value_and_invented_number_are_rejected(self):
        s = example('wikitq', 'train', 'n', 't', ['Year', 'Count'], [[2021, 1]], 'Which count?', [1])
        ops = [{'op': 'abstract'}]
        state, _ = run_plan(TableState.from_table(s['table']), ops)
        rows = source_rows(s, state, ops)
        for text in ['Year=2021; Count=2021', 'Year=2021; Count=1; extra=9999']:
            with self.subTest(text=text), self.assertRaises(ExecutionError):
                validate_abstracts({'rows': [{'row_id': 'r0', 'text': text}]}, rows, 8192)

    # 字段出现不等于自然语言关系被证明；保留这一自动检查的能力边界。
    def test_surface_coverage_is_not_a_semantic_truth_certificate(self):
        s = example('wikitq', 'train', 'n', 't', ['City'], [['Hangzhou']], 'Which city?', ['Hangzhou'])
        state, _ = run_plan(TableState.from_table(s['table']), [{'op': 'abstract'}])
        rows = source_rows(s, state, [{'op': 'abstract'}])
        text = 'City=Hangzhou; this does not prove any comparison.'
        checked = validate_abstracts({'rows': [{'row_id': 'r0', 'text': text}]}, rows, 8192)
        self.assertEqual(checked[0]['semantic_correctness'], 'not_proven')

    # 真实32B试跑复现：自然句末的句号不能使原样保留的数字被误拒。
    def test_sentence_final_numeric_value_is_not_a_decimal_suffix(self):
        s = example('wikitq','train','punct','t',['Count'],[[300]],'Which count?',[300])
        state, _ = run_plan(TableState.from_table(s['table']),[{'op':'abstract'}])
        rows = source_rows(s,state,[{'op':'abstract'}])
        for text in ['The Count is 300.', 'Count=300。', 'Count=300, as recorded.']:
            with self.subTest(text=text):
                checked = validate_abstracts({'rows':[{'row_id':'r0','text':text}]},rows,8192)
                self.assertEqual(checked[0]['field_surface_coverage'],1.0)
        with self.assertRaises(ExecutionError):
            validate_abstracts({'rows':[{'row_id':'r0','text':'Count=1300.'}]},rows,8192)

    # 空值、空字符串、零、布尔值保持不同；重复表头加列ID避免对应关系丢失。
    def test_null_zero_empty_boolean_and_duplicate_headers(self):
        s = example('wikitq', 'train', 'n', 't', ['Missing', 'Blank', 'Value', 'Value'],
                    [[None, '', 0, False]], 'Which values?', [])
        ops = [{'op': 'abstract'}]
        state, _ = run_plan(TableState.from_table(s['table']), ops)
        rows = source_rows(s, state, ops)
        self.assertEqual([f['header'] for f in rows[0]['fields']], ['Missing', 'Blank', 'Value [c2]', 'Value [c3]'])
        text = '; '.join(f"{f['header']}={spelling(f['value'])}" for f in rows[0]['fields'])
        self.assertIn('null', text); self.assertIn('<EMPTY>', text)
        checked = validate_abstracts({'rows': [{'row_id': 'r0', 'text': text}]}, rows, 8192)
        self.assertEqual(len(checked), 1)

    # 一次失败后修复同一批次，不静默丢弃第二行，也不提前进入QA。
    def test_bad_summary_repair_is_bounded_and_replayable(self):
        failed = False
        def mutate(phase, value, payload):
            nonlocal failed
            if phase == 'row_abstracts' and not failed:
                failed = True
                return {'rows': []}
            return value
        result = teacher_prediction(sample(), FixtureModel(mutate=mutate), 'dynamic', {}, summary_batch_size=2)
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['metrics']['repairs'], 1)
        self.assertEqual(result['metrics']['phase_calls']['row_abstracts'], 2)
        self.assertTrue(audit_trajectory(sample(), result)['decision'].startswith('accepted_'))
        records = build_records(sample(), result['operations'], 'B2', operation_protocol=FOUR_TYPES, prediction=result)
        summary_records = [r for r in records if r['stage'] == 'row_abstracts']
        self.assertEqual(len(summary_records), 1)
        self.assertIn('repair_feedback', json.loads(summary_records[0]['messages'][-1]['content']))

    # 错误摘要耗尽预算后失败，QA 不会读到部分或不合格证据。
    def test_failed_summary_never_reaches_qa(self):
        model = FixtureModel(mutate=lambda phase, value, _: {'rows': []} if phase == 'row_abstracts' else value)
        result = teacher_prediction(sample(), model, 'no_repair', {})
        self.assertEqual(result['status'], 'failed')
        self.assertNotIn('qa', result['metrics']['phase_calls'])
        self.assertEqual(result['row_abstracts'], [])

    # 明确摘要调用上限，不截断后续行；未真正调用模型的预算拒绝不增加调用计数。
    def test_summary_budget_failure_is_not_silent_truncation(self):
        model = FixtureModel()
        result = teacher_prediction(sample(), model, 'dynamic', {}, max_summary_calls=1)
        self.assertEqual(result['status'], 'failed')
        self.assertIn('SUMMARY_BUDGET', result['failure']['message'])
        self.assertEqual(result['metrics']['model_calls'], 2)
        self.assertEqual(len(model.calls), 2)

    # 摘要后端异常保留未知token与耗时；不误报该阶段零成本。
    def test_summary_backend_failure_and_context_limit_are_counted(self):
        for error in [RuntimeError('fixture failure'), ContextLimitError(10000, 4096)]:
            def mutate(phase, value, payload):
                if phase == 'row_abstracts':
                    raise error
                return value
            result = teacher_prediction(sample(), FixtureModel(mutate=mutate), 'dynamic', {})
            self.assertEqual(result['status'], 'failed')
            self.assertEqual(result['metrics']['model_calls'], 2)
            self.assertIsNone(result['metrics']['input_tokens'])
            self.assertGreater(result['metrics']['model_seconds'], 0)
            self.assertEqual(result['metrics']['input_context_overflow'], int(isinstance(error, ContextLimitError)))

    # QA 输出检查与摘要检查分开，摘要中不允许借额外字段直接携带答案。
    def test_qa_answer_types_and_shared_repair_budget(self):
        for task, answer in [('short', 'Hangzhou'), ('verification', True), ('freeform', '')]:
            with self.subTest(task=task), self.assertRaises(ExecutionError):
                validate_answer({'answer': answer}, task)
        self.assertEqual(validate_answer({'answer': []}, 'short'), [])
        self.assertEqual(validate_answer({'answer': 0}, 'verification'), 0)
        repaired = False
        def mutate(phase, value, payload):
            nonlocal repaired
            if phase == 'qa' and not repaired:
                repaired = True
                return {'answer': 'wrong type'}
            return value
        result = teacher_prediction(sample(), FixtureModel(mutate=mutate), 'dynamic', {})
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['metrics']['phase_calls'], {'plan': 1, 'row_abstracts': 2, 'qa': 2})

    # 裸列表即使答案内容正确也不放行；修复后仅编译合格的对象目标，并可精确重放。
    def test_bare_qa_list_requires_schema_repair(self):
        failed = False
        def mutate(phase, value, payload):
            nonlocal failed
            if phase == 'qa' and not failed:
                failed = True
                return ['Hangzhou']
            return value
        result = teacher_prediction(sample(), FixtureModel(mutate=mutate), 'dynamic', {})
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['metrics']['repairs'], 1)
        qa = [t for t in result['generation_trace'] if t['phase'] == 'qa']
        self.assertEqual([t['accepted'] for t in qa], [False, True])
        self.assertIn('Never return a bare list', qa[0]['messages'][0]['content'])
        self.assertTrue(audit_trajectory(sample(), result)['decision'].startswith('accepted_'))
        records = build_records(sample(), result['operations'], 'B2', operation_protocol=FOUR_TYPES, prediction=result)
        targets = [r for r in records if r['stage'] == 'qa']
        self.assertEqual(len(targets), 1)
        self.assertEqual(json.loads(targets[0]['target']), {'answer': ['Hangzhou']})
        self.assertIn('repair_feedback', json.loads(targets[0]['messages'][-1]['content']))

    # 空关键行是合法状态，QA 看到显式空结果，不能伪造一个r0摘要。
    def test_empty_rows_skip_description_generation(self):
        ops = [{'op': 'filter', 'column': 'c1', 'cmp': 'eq', 'value': 9999, 'type': 'number'}, {'op': 'abstract'}]
        result = teacher_prediction(sample(), FixtureModel([ops], answer=[]), 'dynamic', {})
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['row_abstracts'], [])
        self.assertEqual(result['metrics']['phase_calls'], {'plan': 1, 'qa': 1})

    # 三阶段成本相加得到真实总调用/token，不能只记录表格计划的成本。
    def test_phase_costs_include_all_returned_model_calls(self):
        result = teacher_prediction(sample(), FixtureModel(), 'dynamic', {})
        metrics = result['metrics']
        self.assertEqual(metrics['model_calls'], sum(metrics['phase_calls'].values()))
        self.assertEqual(metrics['input_tokens'], sum(r['input_tokens'] for r in result['responses']))
        self.assertEqual(metrics['output_tokens'], sum(r['output_tokens'] for r in result['responses']))
        self.assertAlmostEqual(metrics['model_seconds'], sum(metrics['phase_model_seconds'].values()))

    # 原表、摘要、QA提示或答案漂移均需被独立重放拒绝。
    def test_quality_audit_reconstructs_visible_messages_and_values(self):
        result = teacher_prediction(sample(), FixtureModel(), 'dynamic', {})
        self.assertEqual(audit_trajectory(sample(), result)['decision'], 'accepted_weak')
        changes = []
        bad = deepcopy(result); bad['answer'] = ['Nanjing']; changes.append(bad)
        bad = deepcopy(result); bad['row_abstracts'][0]['text'] += 'tampered'; changes.append(bad)
        bad = deepcopy(result); bad['generation_trace'][-1]['messages'][-1]['content'] += ' '; changes.append(bad)
        for bad in changes:
            self.assertEqual(audit_trajectory(sample(), bad)['decision'], 'rejected')
        changed = deepcopy(sample()); changed['table']['rows'][0][2] = 101
        self.assertEqual(audit_trajectory(changed, result)['decision'], 'rejected')

    # 所有学生监督方式均在自己的公开状态下生成计划目标，之后阶段逐字匹配线上消息。
    def test_training_and_online_replay_match_all_student_modes(self):
        source = teacher_prediction(sample(), FixtureModel(), 'dynamic', {})
        for mode in ['B2', 'B3', 'B4', 'B5']:
            size = 3 if mode in ('B4', 'B5') else 1
            records = build_records(sample(), source['operations'], mode, size,
                                     operation_protocol=FOUR_TYPES, prediction=source)
            class CheckingReplay(ReplayModel):
                def __init__(inner):
                    super().__init__([json.loads(r['target']) for r in records]); inner.index = 0

                def generate(inner, messages):
                    self.assertEqual(messages, records[inner.index]['messages'])
                    inner.index += 1
                    return super(CheckingReplay, inner).generate(messages)
            result = predict(sample(), CheckingReplay(), settings(mode, max_block=size, operation_protocol=FOUR_TYPES))
            self.assertEqual(result['answer'], source['answer'], mode)
            self.assertEqual([r['kind'] for r in records if r['stage'] == 'qa'], ['answer'])
            self.assertEqual([r['kind'] for r in records if r['stage'] == 'row_abstracts'], ['block', 'block'])

    # 仅有旧操作链不能伪造行摘要监督，必须提供完整三阶段预测轨迹。
    def test_supervision_requires_complete_v2_prediction(self):
        with self.assertRaisesRegex(ValueError, 'complete'):
            build_records(sample(), operations(), 'B2', operation_protocol=FOUR_TYPES)

    # 分块成本只优化准备阶段，摘要和QA监督在各分块对照中保持相同。
    def test_partition_supervision_preserves_shared_postprocessing(self):
        source = teacher_prediction(sample(), FixtureModel(), 'dynamic', {})
        groups, report = state_cost_partition(sample(), operations(), CharacterTokenizer(), 3, 100000,
                                              max_output_tokens=10000, operation_protocol=FOUR_TYPES)
        constrained = build_records(sample(), operations(), 'B5', 3, partition=groups,
                                    operation_protocol=FOUR_TYPES, prediction=source)
        fixed = build_records(sample(), operations(), 'B5', 3, operation_protocol=FOUR_TYPES, prediction=source)
        self.assertEqual(compare_partition_targets(fixed, constrained)['sources'], 1)
        plan_records = [r for r in constrained if r['stage'] == 'plan']
        self.assertEqual(len(plan_records), len(report['selected_edges']))
        for r, edge in zip(plan_records, report['selected_edges']):
            self.assertEqual(len(r['target']) + 1, edge['output_tokens'])
        changed = deepcopy(constrained); changed[-1]['target'] = '{"answer":["Nanjing"]}'
        with self.assertRaisesRegex(ValueError, 'QA'):
            compare_partition_targets(fixed, changed)

    # v1 终止读出继续可显式回放；v2 不接受把答案或行摘要塞进计划参数。
    def test_v1_compatibility_and_v2_no_literal_answer_shortcut(self):
        p = teacher_prediction(sample(), ReplayModel([{'operations': [{'op': ABSTRACT, 'columns': ['c0']}]}]),
                               'dynamic', {}, operation_protocol=FOUR_TYPES_V1)
        self.assertEqual(p['metrics']['model_calls'], 1)
        for request in [{'op': ABSTRACT, 'value': 'Hangzhou'}, {'op': ABSTRACT, 'columns': ['c0']}]:
            p = teacher_prediction(sample(), ReplayModel([{'operations': [request]}]), 'no_repair', {})
            self.assertEqual(p['status'], 'failed')

    # 声明、教师采集、监督编译与普通学生预测的默认CLI均采用新的三阶段语义。
    def test_default_cli_predict_and_build_records(self):
        from tableqa.cli import main
        source = teacher_prediction(sample(), FixtureModel(), 'dynamic', {})
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_jsonl(root/'samples.jsonl', [sample()]); write_jsonl(root/'predictions.jsonl', [source])
            out = root/'records.jsonl'
            main(['build-records', str(root/'samples.jsonl'), str(root/'predictions.jsonl'), str(out), '--mode', 'B2'])
            records = read_jsonl(out)
            self.assertEqual({r['stage'] for r in records}, {'plan', 'row_abstracts', 'qa'})
            config = {'mode': 'A4', 'model_config': {'backend': 'replay', 'responses': [r['text'] for r in source['responses']]}}
            (root/'config.json').write_text(json.dumps(config), encoding='utf-8')
            main(['predict', str(root/'samples.jsonl'), str(root/'config.json'), str(root/'student.jsonl')])
            self.assertEqual(read_jsonl(root/'student.jsonl')[0]['answer'], source['answer'])
            from tableqa.thesis import main as thesis_main
            (root/'config3.json').write_text(json.dumps(config['model_config']), encoding='utf-8')
            thesis_main(['predict3','dynamic',str(root/'samples.jsonl'),str(root/'config3.json'),str(root/'teacher.jsonl')])
            self.assertEqual(read_jsonl(root/'teacher.jsonl')[0]['operation_protocol'], FOUR_TYPES)

    # 未满足的题意条件会在摘要前阻断，避免用文字摘要绕过原条件/行域检查。
    def test_conditions_and_input_domains_still_gate_abstraction(self):
        from tableqa.chapter3 import bind_condition_quotes
        selected = operations()[1]
        q = sample()['question']
        conditions = bind_condition_quotes(q,[{'id':'year','quote':'2023','operation':encode_operations([selected],FOUR_TYPES)[0]}],FOUR_TYPES)
        declarations = {'conditions':conditions,'row_domains':{'year':['r0','r1','r2','r3']}}
        bad = teacher_prediction(sample(), FixtureModel([[{'op':'abstract'}]]), 'no_repair', declarations)
        self.assertEqual(bad['status'], 'failed')
        self.assertNotIn('row_abstracts', bad['metrics']['phase_calls'])
        good = teacher_prediction(sample(),FixtureModel(),'row_domains',declarations)
        self.assertEqual(good['status'],'ok')
        self.assertFalse(good['attempts'][0]['semantic_rejected'])

    # 自由文本批准绑定完整预测，修改摘要后不能继续沿用原批准。
    def test_freeform_review_covers_row_abstracts_and_qa(self):
        from tableqa.review import make_packet, review_template, merge_reviews
        s = {**sample(), 'dataset': 'fetaqa', 'task': 'freeform', 'reference': 'Fixture text'}
        source = teacher_prediction(s, FixtureModel(answer='Hangzhou has the higher total.'), 'dynamic', {})
        self.assertEqual(audit_trajectory(s, source)['decision'], 'review_required')
        packet = make_packet([s], [source])
        a, b = review_template(packet), review_template(packet)
        for name, rows in [('fixture_person_A', a), ('fixture_person_B', b)]:
            for row in rows:
                row.update(reviewer=name, decision='approve')
                row['checks'] = {key: key != 'source_annotation_conflict' for key in row['checks']}
        _, approved = merge_reviews(packet, a, b)
        records = build_records(approved[0], operations(), 'B2', operation_protocol=FOUR_TYPES, prediction=source)
        self.assertEqual(records[-1]['stage'], 'qa')
        tampered = deepcopy(source); tampered['row_abstracts'][0]['text'] += 'different'
        with self.assertRaises(ValueError):
            build_records(approved[0], operations(), 'B2', operation_protocol=FOUR_TYPES, prediction=tampered)


if __name__ == '__main__':
    unittest.main()

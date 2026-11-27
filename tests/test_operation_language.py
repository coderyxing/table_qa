"""第三章四类接口的真实执行、监督闭环与历史协议回归检查。

模型用 ReplayModel 控制输出；表计算、回滚、声明校验和分块均调用真实实现。
这些检查验证工程协议，不代表真实模型已掌握四类操作。
"""
import json
from pathlib import Path
import tempfile
import unittest

from tableqa.chapter3 import bind_condition_quotes, teacher_prediction
from tableqa.core import ExecutionError, TableState, run_plan
from tableqa.data import example, read_jsonl, write_jsonl
from tableqa.distillation import build_records
from tableqa.experiments import settings
from tableqa.inference import predict
from tableqa.models import ReplayModel
from tableqa.operation_language import (
    ABSTRACT, ATOMIC, DELETE, FOUR_TYPES_V1 as FOUR_TYPES, GROUP, OPERATION_TYPES, SELECT,
    decode_operations, encode_operations, lower_operation,
)
from tableqa.optimization import state_cost_partition


def legacy_teacher_prediction(*args, **kwargs):
    """本文件保留 v1 终止读出协议回归；v2 行摘要与 QA 另有独立测试。"""
    kwargs.setdefault("operation_protocol", FOUR_TYPES)
    return teacher_prediction(*args, **kwargs)


def sample():
    """带年份、并列最高值和无关列的小表，允许验证删列和动态选行顺序。"""
    return example('wikitq', 'train', 'four', 'table', ['Year', 'City', 'Score', 'Noise'],
                   [[2022, 'A', 9, 'x'], [2023, 'B', 7, 'x'], [2023, 'C', 8, 'x'],
                    [2023, 'D', 8, 'x']], 'Which cities in 2023 score above 7?', ['C', 'D'])


def atoms():
    """六步、三次选行且不遵守固定四步顺序，最后保留并列行。"""
    return [
        {'op': 'filter', 'column': 'c0', 'cmp': 'eq', 'value': 2023, 'type': 'number'},
        {'op': 'project', 'columns': ['c0', 'c1', 'c2']},
        {'op': 'sort', 'column': 'c2', 'type': 'number', 'descending': True},
        {'op': 'filter', 'column': 'c2', 'cmp': 'gt', 'value': 7, 'type': 'number'},
        {'op': 'select', 'mode': 'extreme', 'column': 'c2', 'which': 'max'},
        {'op': 'answer', 'columns': ['c1']},
    ]


class CharacterTokenizer:
    """确定性成本替身，只用于核对分块与记录计算同一段提示和目标。"""
    def encode(self, text, **kwargs):
        return list(range(len(text)))

    def apply_chat_template(self, messages, **kwargs):
        return self.encode(json.dumps(messages, ensure_ascii=False))


class FourTypeTests(unittest.TestCase):
    # 转换前后的所有参数、反馈边界及执行签名必须保持一致。
    def test_round_trip_preserves_parameters_and_feedback(self):
        source = atoms()
        source[3]['requires_feedback'] = True
        external = encode_operations(source, FOUR_TYPES)
        restored = decode_operations(external, FOUR_TYPES)
        self.assertEqual(restored, source)
        self.assertEqual({op['op'] for op in external}, set(OPERATION_TYPES))
        state = TableState.from_table(sample()['table'])
        self.assertEqual(run_plan(state, source)[0].signature(), run_plan(state, restored)[0].signature())

    # 类型数量不约束链长或操作顺序，未用类型可以省略，同类可多次出现。
    def test_dynamic_chain_repeats_types_and_executes(self):
        chain = encode_operations(atoms(), FOUR_TYPES)
        result = legacy_teacher_prediction(sample(), ReplayModel([{'operations': chain}]), 'dynamic', {})
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['answer'], ['C', 'D'])
        self.assertEqual(result['operation_chain'], chain)
        self.assertEqual(result['operations'], atoms())
        self.assertEqual(result['metrics']['operation_count'], 6)
        self.assertEqual(chain[0]['op'], SELECT)
        self.assertEqual(sum(op['op'] == SELECT for op in chain), 3)

    # 仅需读出时允许直接终止，不为凑齐四类插入删列、排序或筛选。
    def test_unneeded_types_can_be_omitted(self):
        result = legacy_teacher_prediction(sample(), ReplayModel([{'operations': [
            {'op': ABSTRACT, 'columns': ['c1']}]}]), 'dynamic', {})
        self.assertEqual(result['answer'], ['A', 'B', 'C', 'D'])
        self.assertEqual(len(result['operation_chain']), 1)

    # 分组和排序属于同一公开类型，仍由真实聚合算子生成结果。
    def test_groupby_count_is_executed(self):
        chain = [{'op': GROUP, 'mode': 'groupby', 'by': ['c0'],
                  'aggregations': [{'fn': 'count', 'as': 'n'}]},
                 {'op': SELECT, 'mode': 'extreme', 'column': 'n', 'which': 'max'},
                 {'op': ABSTRACT, 'columns': ['c0']}]
        result = legacy_teacher_prediction(sample(), ReplayModel([{'operations': chain}]), 'dynamic', {})
        self.assertEqual(result['answer'], [2023])

    # 四类入口拒绝旧原子名、第五类型及“旧名+新名”混合，不能静默降级。
    def test_legacy_names_and_fifth_type_are_rejected(self):
        for bad in [atoms(), [{'op': 'Execute_code', 'code': 'print(1)'}],
                    [{'op': SELECT, 'mode': 'first', 'n': 1}, atoms()[-1]]]:
            with self.subTest(bad=bad):
                with self.assertRaises(ExecutionError):
                    decode_operations(bad, FOUR_TYPES)

    # 不接受多余字段或缺失参数，防止拼写错误被忽略后产生假成功。
    def test_invalid_parameters_fail_before_execution(self):
        invalid = [
            {'op': DELETE, 'columns': ['c1']},
            {'op': GROUP, 'mode': 'sortby', 'column': 'c2', 'sql': 'DROP TABLE original'},
            {'op': SELECT, 'mode': 'filter', 'column': 'c0', 'cmp': 'eq'},
            {'op': SELECT, 'mode': 'first'},
            {'op': ABSTRACT},
            {'op': ABSTRACT, 'assert': {}, 'value': 'yes'},
            {'op': SELECT, 'mode': 'first', 'n': 1, 'requires_feedback': 'true'},
            {'op': GROUP, 'mode': 'groupby', 'aggregations': ['count']},
            {'op': GROUP, 'mode': 'groupby', 'aggregations': [{'fn': 'first', 'as': 'x'}]},
            {'op': ABSTRACT, 'assert': []},
            {'op': DELETE, 'keep_columns': 'c1'},
            {'op': SELECT, 'mode': 'first', 'n': True},
        ]
        for operation in invalid:
            with self.subTest(operation=operation), self.assertRaises(ExecutionError):
                lower_operation(operation)

    # 旧派生列不属于四类接口，不通过改名或压缩自动混入新版监督。
    def test_derive_cannot_be_relabelled_or_compressed_away(self):
        source = [{'op': 'derive', 'as': 'delta', 'expression': {
            'op': 'sub', 'args': [{'col': 'c2'}, 1]}}, {'op': 'answer', 'columns': ['delta']}]
        with self.assertRaises(ExecutionError):
            build_records(sample(), source, operation_protocol=FOUR_TYPES)

    # 先校验后提交，失败块中此前成功的筛选也不会泄露给修复提示。
    def test_failed_block_rolls_back_and_repairs_same_state(self):
        bad = [{'op': SELECT, 'mode': 'filter', 'column': 'c0', 'cmp': 'eq',
                'value': 2023, 'type': 'number'},
               {'op': GROUP, 'mode': 'sortby', 'column': 'c1', 'type': 'number'},
               {'op': ABSTRACT, 'columns': ['c1']}]
        good = [{'op': ABSTRACT, 'columns': ['c1']}]
        result = legacy_teacher_prediction(sample(), ReplayModel([{'operations': bad}, {'operations': good}]),
                                    'dynamic', {})
        self.assertEqual(result['answer'], ['A', 'B', 'C', 'D'])
        self.assertEqual(result['operation_chain'], good)
        self.assertFalse(result['errors'][0]['block_start'])
        self.assertEqual(result['metrics']['repairs'], 1)

    # 验证任务的真假由断言计算；短答也禁止模型直接填入答案常量。
    def test_assertion_executes_and_literal_labels_fail(self):
        s = {**sample(), 'task': 'verification'}
        result = legacy_teacher_prediction(s, ReplayModel([{'operations': [
            {'op': ABSTRACT, 'assert': {'kind': 'row_count', 'cmp': 'gt', 'value': 0}}]}]),
                                    'dynamic', {})
        self.assertEqual(result['answer'], 1)
        for task in ['short', 'verification']:
            p = legacy_teacher_prediction({**s, 'task': task}, ReplayModel([{'operations': [
                {'op': ABSTRACT, 'value': 1}]}]), 'no_repair', {})
            self.assertEqual(p['status'], 'failed')

    # 四类声明归一到相同执行算子，候选哈希和既有条件/输入行域检查仍生效。
    def test_condition_declarations_bind_the_same_actual_operation(self):
        condition = {'id': 'year', 'quote': '2023', 'operation': encode_operations(atoms()[:1], FOUR_TYPES)[0]}
        bound = bind_condition_quotes(sample()['question'], [condition], FOUR_TYPES)
        declarations = {'conditions': bound, 'row_domains': {'year': ['r0', 'r1', 'r2', 'r3']}}
        candidate = {'operations': encode_operations(atoms(), FOUR_TYPES)}
        p = legacy_teacher_prediction(sample(), ReplayModel([candidate]), 'row_domains', declarations)
        self.assertEqual(p['status'], 'ok')
        self.assertEqual(p['trace'][0]['condition_obligations']['satisfied_here'], ['year'])
        declarations['row_domains']['year'] = ['r1', 'r2', 'r3']
        p = legacy_teacher_prediction(sample(), ReplayModel([candidate]), 'no_repair', declarations)
        self.assertEqual(p['status'], 'failed')
        self.assertTrue(p['attempts'][0]['semantic_rejected'])

    # 每种监督方式的模型可见历史和目标都采用四类名称，并与推理消息逐字相同。
    def test_supervision_and_online_messages_match_in_all_student_modes(self):
        s = {**sample(), 'reference': ['REFERENCE_SENTINEL']}
        for mode in ['B2', 'B3', 'B4', 'B5']:
            size = 3 if mode in {'B4', 'B5'} else 1
            records = build_records(s, atoms(), mode, size, operation_protocol=FOUR_TYPES)
            class CheckedReplay(ReplayModel):
                def __init__(self):
                    super().__init__([json.loads(r['target']) for r in records])
                    self.index = 0

                def generate(inner, messages):
                    self.assertEqual(messages, records[inner.index]['messages'])
                    inner.index += 1
                    return super(CheckedReplay, inner).generate(messages)
            result = predict(s, CheckedReplay(), settings(mode, max_block=size, operation_protocol=FOUR_TYPES))
            self.assertEqual(result['answer'], ['C', 'D'], mode)
            self.assertNotIn('REFERENCE_SENTINEL', str(records))
            self.assertTrue(all(r['operation_protocol'] == FOUR_TYPES for r in records))
            self.assertTrue(all(op['op'] in OPERATION_TYPES for r in records for op in json.loads(r['target'])['operations']))

    # 分块的提示与目标成本按新名称计算，不能沿用旧短名称的 token 代理。
    def test_partition_cost_uses_public_names_and_matches_records(self):
        tokenizer = CharacterTokenizer()
        groups, report = state_cost_partition(sample(), atoms(), tokenizer, 3, 100000,
                                              max_output_tokens=10000, operation_protocol=FOUR_TYPES)
        records = build_records(sample(), atoms(), 'B5', 3, partition=groups, operation_protocol=FOUR_TYPES)
        self.assertEqual(len(records), len(report['selected_edges']))
        for record, edge in zip(records, report['selected_edges']):
            self.assertEqual(edge['output_tokens'], len(tokenizer.encode(record['target'])) + 1)
            self.assertEqual(edge['input_tokens'], len(tokenizer.apply_chat_template(record['messages'])))

    # 只有历史版本显式选择原子协议，旧目标才允许被解释执行。
    def test_explicit_legacy_protocol_still_replays(self):
        result = legacy_teacher_prediction(sample(), ReplayModel([{'operations': atoms()}]), 'dynamic', {},
                                    operation_protocol=ATOMIC)
        self.assertEqual(result['answer'], ['C', 'D'])
        self.assertEqual(result['operation_protocol'], ATOMIC)

    # 正式默认 CLI 会生成四类目标，记录原候选身份而不把迁移描述为新采集。
    def test_cli_compilation_explicit_v1(self):
        from tableqa.cli import main
        result = legacy_teacher_prediction(sample(), ReplayModel([{'operations': atoms()}]), 'dynamic', {},
                                    operation_protocol=ATOMIC)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_jsonl(root / 'samples.jsonl', [sample()])
            write_jsonl(root / 'predictions.jsonl', [result])
            main(['build-records', str(root/'samples.jsonl'), str(root/'predictions.jsonl'), str(root/'records.jsonl'), '--mode', 'B2', '--operation-protocol', FOUR_TYPES])
            records = read_jsonl(root / 'records.jsonl')
            self.assertEqual(len(records), 6)
            self.assertTrue(all(r['source_operation_protocol'] == ATOMIC and r['operation_protocol'] == FOUR_TYPES for r in records))
            self.assertEqual(json.loads(records[0]['target'])['operations'][0]['op'], SELECT)

    # 第四章继续只接受查询计划，不引入第三章四类名称。
    def test_chapter4_query_protocol_is_separate(self):
        from tableqa.longtable import Protocol, predict_longtable
        class SmallTokenizer(CharacterTokenizer):
            def encode(self, text, **kwargs):
                return list(range((len(text) + 3) // 4))
        plan = {'select': [{'fn': 'count'}]}
        result = predict_longtable(sample(), ReplayModel([{'plan': plan},
            {'result_id': 'result', 'format': 'scalar'}]), SmallTokenizer(), Protocol('L2'))
        self.assertEqual(result['answer'], 4)
        self.assertNotIn('operation_protocol', result)

    # 新旧目标不能混合训练；该检查在导入 GPU 依赖前执行。
    def test_training_rejects_mixed_protocols(self):
        from tableqa.training import prepare_training_data
        rows = build_records(sample(), atoms(), 'B2', operation_protocol=FOUR_TYPES)
        rows[-1]['operation_protocol'] = ATOMIC
        with self.assertRaisesRegex(ValueError, 'cannot mix'):
            prepare_training_data({}, rows, CharacterTokenizer())

    # 训练与线上保持相同读出约束，不能用旧常量答案构造新版操作监督。
    def test_short_answer_supervision_rejects_literal_targets(self):
        with self.assertRaisesRegex(ExecutionError, 'read or assert'):
            build_records(sample(), [{'op': 'answer', 'value': ['C', 'D']}], 'B2',
                          operation_protocol=FOUR_TYPES)

    # 第三章专用声明和预测命令默认四类接口；普通预测的元数据也必须登记实际默认。
    def test_declaration_and_prediction_cli_explicit_v1(self):
        from tableqa.thesis import main as thesis_main
        from tableqa.cli import main as cli_main
        condition = {'conditions': [{'id': 'year', 'quote': '2023',
                     'operation': encode_operations(atoms()[:1], FOUR_TYPES)[0]}],
                     'row_domains': {'year': ['r0', 'r1', 'r2', 'r3']}, 'unresolved': False}
        candidate = {'operations': encode_operations(atoms(), FOUR_TYPES)}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data, config, declarations = root/'samples.jsonl', root/'config.json', root/'declarations.jsonl'
            write_jsonl(data, [sample()])
            config.write_text(json.dumps({'backend': 'replay', 'responses': [condition]}), encoding='utf-8')
            thesis_main(['declare3', str(data), str(config), str(declarations), '--operation-protocol', FOUR_TYPES])
            self.assertEqual(read_jsonl(declarations)[0]['conditions'][0]['operation'], atoms()[0])
            self.assertEqual(json.loads(Path(str(declarations)+'.meta.json').read_text())['operation_protocol'], FOUR_TYPES)
            config.write_text(json.dumps({'backend': 'replay', 'responses': [candidate]}), encoding='utf-8')
            out = root/'teacher.jsonl'
            thesis_main(['predict3', 'row_domains', str(data), str(config), str(out), '--declarations', str(declarations), '--operation-protocol', FOUR_TYPES])
            self.assertEqual(read_jsonl(out)[0]['answer'], ['C', 'D'])
            config.write_text(json.dumps({'mode': 'A4', 'settings': {'operation_protocol': FOUR_TYPES}, 'model_config': {'backend': 'replay', 'responses': [candidate]}}), encoding='utf-8')
            out = root/'student.jsonl'
            cli_main(['predict', str(data), str(config), str(out)])
            self.assertEqual(read_jsonl(out)[0]['operation_chain'], candidate['operations'])
            self.assertEqual(json.loads(Path(str(out)+'.meta.json').read_text())['config']['settings']['operation_protocol'], FOUR_TYPES)

    # 无法迁移的来源保留拒绝原因；不先删掉 derive 再把来源伪装成兼容链。
    def test_cli_reports_unsupported_legacy_sources(self):
        from tableqa.cli import main
        source = [{'op': 'derive', 'as': 'unused', 'expression': {'op': 'add', 'args': [1, 2]}},
                  {'op': 'answer', 'columns': ['c1']}]
        s = {**sample(), 'reference': ['A', 'B', 'C', 'D']}
        result = legacy_teacher_prediction(s, ReplayModel([{'operations': source}]), 'dynamic', {}, operation_protocol=ATOMIC)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_jsonl(root/'samples.jsonl', [s]); write_jsonl(root/'predictions.jsonl', [result])
            out = root/'records.jsonl'
            main(['build-records', str(root/'samples.jsonl'), str(root/'predictions.jsonl'), str(out), '--operation-protocol', FOUR_TYPES])
            audit = json.loads(Path(str(out)+'.filter.json').read_text())
            self.assertEqual(read_jsonl(out), [])
            self.assertEqual(audit['protocol_rejections'][0]['id'], s['id'])
            self.assertIn('derive', audit['protocol_rejections'][0]['reason'])


if __name__ == '__main__':
    unittest.main()

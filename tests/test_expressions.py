import unittest

from intent.expressions import ExpressionError, comparison_mutations, compile_expr


class ExpressionTests(unittest.TestCase):
    def evaluate(self, source, **inputs):
        return compile_expr(source, set(inputs))(inputs)

    def test_header_rules(self):
        decode = compile_expr(
            '65536 if hi == 0 and lo == 1 else (hi << 8) | lo', {'hi', 'lo'})
        self.assertEqual(decode({'hi': 0, 'lo': 1}), 65536)
        self.assertEqual(decode({'hi': 2, 'lo': 0}), 512)
        self.assertEqual(decode({'hi': 0x7f, 'lo': 0xff}), 32767)

    def test_operations(self):
        cases = {
            '1 + 2 * 3 - 4': 3,
            '-7 // 3': -3,
            '-7 % 3': 2,
            '((0xff ^ 0xf) >> 3) & 7': 6,
            'not (False or 3 > 4) and True': True,
            '"ok" if 1 < 2 <= 2 else "bad"': 'ok',
            '4 >= 3 > 2 != 1': True,
            '"a" < "z"': True,
            'False == True': False,
            '0xffffffffffffffff': 2**64 - 1,
            '-(1 << 63)': -(2**63),
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                result = self.evaluate(source)
                self.assertEqual(result, expected)
                self.assertIs(type(result), type(expected))

    def test_short_circuit(self):
        self.assertTrue(self.evaluate('True or 1 // 0 == 1'))
        self.assertFalse(self.evaluate('False and 1 // 0 == 1'))
        self.assertFalse(self.evaluate('2 < 1 < 1 // 0'))
        self.assertEqual(self.evaluate('"empty" if n == 0 else 5 // n', n=0), 'empty')

    def test_unknown_and_missing_inputs(self):
        with self.assertRaisesRegex(ExpressionError, 'unknown name'):
            compile_expr('True or bad', set())
        with self.assertRaisesRegex(ExpressionError, 'missing input'):
            compile_expr('x', {'x'})({})

    def test_reject_syntax_and_features(self):
        for source in ['', 'a = 1', 'a +', 'None', '...', '1.0', 'b"x"', '1j',
                       'open("anything")', 'False and a()', 'a.field', 'a[0]',
                       '[x for x in a]', '{}', '()', '(a := 1)', 'lambda: a',
                       'f"{a}"', 'a ** 2', 'a / 2', 'a in "a"', 'a is True']:
            with self.subTest(source=source), self.assertRaises(ExpressionError):
                compile_expr(source, {'a', 'open'})

    def test_strict_types(self):
        for source in ['True + 3', 'True == 1', '0 != False', '1 < "1"',
                       'True < False', '-False', 'not 0', '1 and True', 'False or 1',
                       '1 if "ok" else 0', '"hello" + "!"', '"a" * 3', '"%s" % 2']:
            with self.subTest(source=source), self.assertRaises(ExpressionError):
                self.evaluate(source)

        class CustomInt(int):
            def __add__(self, other):
                raise AssertionError('custom input operator executed')

        for bad in [CustomInt(1), None, 3.14, [0], {}, 's' * 1025, 1 << 64, -2**63-1]:
            with self.subTest(value=type(bad)), self.assertRaises(ExpressionError):
                self.evaluate('x + 1', x=bad)

    def test_limits(self):
        for source in ['1 % 0', '1 // 0', '0x10000000000000000', '-9223372036854775809',
                       '0xffffffffffffffff + 1', '0xffffffffffffffff * 2',
                       '1 << 64', '0 >> -1', '1 << 0xffffffffffffffff',
                       repr('x' * 1025), '-' * 33 + '1', '1' + ' ' * 4096,
                       ' or '.join(['True'] * 260)]:
            with self.subTest(source=source[:30]), self.assertRaises(ExpressionError):
                self.evaluate(source)

    def test_mutations(self):
        variants = list(comparison_mutations('0 < x <= 9 and x != y'))
        self.assertCountEqual(variants, [
            '0 <= x <= 9 and x != y',
            '0 < x < 9 and x != y',
            '0 < x <= 9 and x == y',
        ])
        for x, y, expected in [(0, 2, 1), (9, 2, 1), (1, 1, 1), (1, 2, 2)]:
            successes = sum(self.evaluate(v, x=x, y=y) for v in variants)
            self.assertEqual(successes, expected)
        self.assertEqual(list(comparison_mutations('x + 1')), [])
        self.assertEqual(list(comparison_mutations('x >= 0')), ['x > 0'])
        self.assertEqual(list(comparison_mutations('x > 0')), ['x >= 0'])
        self.assertEqual(list(comparison_mutations('x == 0')), ['x != 0'])
        with self.assertRaises(ExpressionError):
            list(comparison_mutations('x() == 0'))

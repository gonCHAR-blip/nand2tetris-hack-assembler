#!/usr/bin/env python3
"""Модульные тесты лексера, парсера, таблицы символов и генератора кода."""

import unittest

from assembler.codegen import COMP_TABLE, CodeGen, MachineCode
from assembler.errors import AssemblyError
from assembler.lexer import Lexer, Token
from assembler.parser import (
    AInstruction,
    CInstruction,
    LInstruction,
    Parser,
)
from assembler.symbol_table import SymbolTable


class LexerTests(unittest.TestCase):
    """Проверка токенов, удаления комментариев и позиции ошибок."""

    def test_valid_source_is_tokenized_with_lines(self):
        source = "// заголовок\n(LOOP)\n  @R0  // адрес\n D = M\n"
        tokens = Lexer(source).tokenize()
        self.assertEqual(
            tokens,
            [
                Token("L", "LOOP", 2),
                Token("A", "R0", 3),
                Token("C", "D=M", 4),
            ],
        )

    def test_bom_and_inner_whitespace_are_ignored(self):
        tokens = Lexer("\ufeff( LOOP\tX )\n@a b\nD = M ; JGT").tokenize()
        self.assertEqual(
            tokens,
            [
                Token("L", "LOOPX", 1),
                Token("A", "ab", 2),
                Token("C", "D=M;JGT", 3),
            ],
        )

    def test_malformed_label_has_source_line(self):
        with self.assertRaises(AssemblyError) as context:
            Lexer("// заголовок\n(LOOP").tokenize()
        self.assertEqual(context.exception.line, 2)
        self.assertIn("malformed label", context.exception.message)

    def test_invalid_label_name_is_rejected(self):
        with self.assertRaises(AssemblyError):
            Lexer("(2FAST)").tokenize()

    def test_invalid_a_instruction_is_rejected(self):
        for source in ("@", "@-1", "@1x", "@A-B", "@٣"):
            with self.subTest(source=source):
                with self.assertRaises(AssemblyError):
                    Lexer(source).tokenize()


class ParserTests(unittest.TestCase):
    """Проверка структурированных A-, C- и L-инструкций."""

    def test_instruction_objects_keep_line_numbers(self):
        instructions = Parser(
            Lexer("// заголовок\n@R0\nD=D+M\n(LOOP)\n@LOOP").tokenize()
        ).parse()
        self.assertEqual(
            instructions,
            [
                AInstruction("R0", 2),
                CInstruction("D", "D+M", "", 3),
                LInstruction("LOOP", 4),
                AInstruction("LOOP", 5),
            ],
        )

    def test_c_instruction_fields(self):
        instruction = Parser(Lexer("AMD=A-1;JLE").tokenize()).parse()[0]
        self.assertEqual(
            (instruction.dest, instruction.comp, instruction.jump),
            ("AMD", "A-1", "JLE"),
        )

    def test_c_instruction_without_dest(self):
        instruction = Parser(Lexer("0;JMP").tokenize()).parse()[0]
        self.assertEqual(
            (instruction.dest, instruction.comp, instruction.jump),
            ("", "0", "JMP"),
        )

    def test_malformed_c_instruction_is_rejected(self):
        for source in ("D==A", "D;A;JMP", "=D", "D=", "0;"):
            with self.subTest(source=source):
                with self.assertRaises(AssemblyError):
                    Parser(Lexer(source).tokenize()).parse()

    def test_unknown_token_type_is_rejected(self):
        with self.assertRaises(AssemblyError):
            Parser([Token("X", "?", 7)]).parse()


class SymbolTableTests(unittest.TestCase):
    """Встроенные символы и работа пользовательской таблицы."""

    def test_builtin_symbols(self):
        table = SymbolTable()
        expected = {
            "R0": 0,
            "R15": 15,
            "SP": 0,
            "LCL": 1,
            "ARG": 2,
            "THIS": 3,
            "THAT": 4,
            "SCREEN": 0x4000,
            "KBD": 0x6000,
        }
        for symbol, address in expected.items():
            with self.subTest(symbol=symbol):
                self.assertTrue(table.contains(symbol))
                self.assertEqual(table.get_address(symbol), address)

    def test_user_symbols(self):
        table = SymbolTable()
        table.add_entry("LOOP", 7)
        table.add_entry("counter", 16)
        self.assertEqual(table.get_address("LOOP"), 7)
        self.assertEqual(table.get_address("counter"), 16)

    def test_missing_symbol_raises_key_error(self):
        with self.assertRaises(KeyError):
            SymbolTable().get_address("missing")


class CodeGenTests(unittest.TestCase):
    """Проверка таблиц мнемоник и 16-битного кодирования."""

    def setUp(self):
        self.codegen = CodeGen()

    def test_machine_code_is_limited_to_16_bits(self):
        self.assertEqual(MachineCode(0).to_binary(), "0000000000000000")
        self.assertEqual(MachineCode(0xFFFF).to_binary(), "1111111111111111")
        with self.assertRaises(ValueError):
            MachineCode(0x10000)

    def test_a_instruction_encoding(self):
        self.assertEqual(self.codegen.encode_a(0).to_binary(), "0" * 16)
        self.assertEqual(
            self.codegen.encode_a(32767).to_binary(), "0111111111111111"
        )
        with self.assertRaises(ValueError):
            self.codegen.encode_a(32768)
        with self.assertRaises(ValueError):
            self.codegen.encode_a(-1)

    def test_c_instruction_encoding(self):
        examples = (
            (CInstruction("D", "A", "", 1), "1110110000010000"),
            (CInstruction("M", "D", "", 1), "1110001100001000"),
            (CInstruction("", "0", "JMP", 1), "1110101010000111"),
        )
        for instruction, expected in examples:
            with self.subTest(instruction=instruction):
                self.assertEqual(
                    self.codegen.encode_c(instruction).to_binary(), expected
                )

    def test_all_comp_mnemonics_are_encoded(self):
        self.assertEqual(len(COMP_TABLE), 28)
        for comp in COMP_TABLE:
            with self.subTest(comp=comp):
                instruction = CInstruction("AMD", comp, "JMP", 1)
                bits = self.codegen.encode_c(instruction).to_binary()
                self.assertEqual(len(bits), 16)
                self.assertTrue(bits.startswith("111"))
                self.assertTrue(bits.endswith("111111"))

    def test_unknown_mnemonics_are_rejected(self):
        cases = (
            CInstruction("X", "D", "", 1),
            CInstruction("D", "D+E", "", 2),
            CInstruction("", "0", "JXX", 3),
        )
        for instruction in cases:
            with self.subTest(instruction=instruction):
                with self.assertRaises(AssemblyError) as context:
                    self.codegen.encode_c(instruction)
                self.assertEqual(context.exception.line, instruction.line)


if __name__ == "__main__":
    unittest.main(verbosity=2)

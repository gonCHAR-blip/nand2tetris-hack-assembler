#!/usr/bin/env python3
"""Проверки кодировок, символов, эталонных программ и интерфейса CLI."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.fixtures import restore_pong

from hackasm import (
    COMP,
    AsmError,
    assemble,
    assemble_basic,
    classify,
    clean,
    encode_a,
    encode_c,
    parse_c,
)


ROOT = Path(__file__).resolve().parent
ASM_DIR = ROOT / "tests" / "asm"
HACK_DIR = ROOT / "tests" / "hack"

# Большие файлы Pong хранятся в сжатом виде и восстанавливаются здесь.
restore_pong()


class ParserAndEncoderTests(unittest.TestCase):
    """Небольшие проверки отдельных функций ассемблера."""

    def test_clean_preserves_line_numbers(self):
        source = "// heading\n\n @2 // constant\n D = A\n"
        self.assertEqual(clean(source), [(3, "@2"), (4, "D=A")])

    def test_bom_is_ignored(self):
        self.assertEqual(clean("\ufeff@2\nD=A"), [(1, "@2"), (2, "D=A")])

    def test_classify(self):
        self.assertEqual(classify("@value"), "A")
        self.assertEqual(classify("D=M"), "C")
        self.assertEqual(classify("(LOOP)"), "L")

    def test_parse_c_fields(self):
        self.assertEqual(parse_c("D;JGT"), ("", "D", "JGT"))
        self.assertEqual(parse_c("AMD=A-1;JLE"), ("AMD", "A-1", "JLE"))
        self.assertEqual(parse_c("M=0"), ("M", "0", ""))

    def test_a_instruction_encoding(self):
        self.assertEqual(encode_a(0), "0000000000000000")
        self.assertEqual(encode_a(32767), "0111111111111111")
        with self.assertRaises(AsmError):
            encode_a(32768)

    def test_c_instruction_encoding(self):
        self.assertEqual(encode_c("D", "A", ""), "1110110000010000")
        self.assertEqual(encode_c("M", "D", ""), "1110001100001000")
        self.assertEqual(encode_c("", "0", "JMP"), "1110101010000111")

    def test_all_comp_mnemonics_are_encoded(self):
        self.assertEqual(len(COMP), 28)
        for comp in COMP:
            with self.subTest(comp=comp):
                bits = encode_c("AMD", comp, "JMP")
                self.assertEqual(len(bits), 16)
                self.assertTrue(bits.startswith("111"))
                self.assertTrue(bits.endswith("111111"))

    def test_add_example(self):
        source = "@2\nD=A\n@3\nD=D+A\n@0\nM=D\n"
        expected = (
            "0000000000000010\n"
            "1110110000010000\n"
            "0000000000000011\n"
            "1110000010010000\n"
            "0000000000000000\n"
            "1110001100001000\n"
        )
        self.assertEqual(assemble(source), expected)
        self.assertEqual(assemble_basic(source), expected)


class SymbolTests(unittest.TestCase):
    """Метки, переменные и предопределённые символы."""

    def test_variable_allocation_and_label_address(self):
        source = "@i\nM=1\n(LOOP)\n@i\nM=M+1\n@LOOP\n0;JMP\n"
        lines = assemble(source).splitlines()
        self.assertEqual(lines[0], f"{16:016b}")
        self.assertEqual(lines[2], f"{16:016b}")
        self.assertEqual(lines[4], f"{2:016b}")

    def test_forward_label_reference(self):
        source = "@END\n0;JMP\n(END)\n@END\n"
        lines = assemble(source).splitlines()
        self.assertEqual(lines[0], f"{2:016b}")
        self.assertEqual(lines[2], f"{2:016b}")

    def test_builtin_symbols(self):
        source = "@R15\n@SCREEN\n@KBD\n@SP\n"
        self.assertEqual(
            assemble(source).splitlines(),
            [f"{address:016b}" for address in (15, 0x4000, 0x6000, 0)],
        )

    def test_variables_follow_first_use_order(self):
        lines = assemble("@second\n@first\n@second\n").splitlines()
        self.assertEqual(
            lines,
            [f"{address:016b}" for address in (16, 17, 16)],
        )


class InvalidInputTests(unittest.TestCase):
    """Некорректный исходник должен давать понятную ошибку."""

    def test_invalid_sources(self):
        cases = (
            ("@32768", "out of 0..32767"),
            ("@-1", "invalid symbol"),
            ("@1x", "invalid symbol"),
            ("(LOOP", "malformed label"),
            ("(2FAST)", "invalid symbol"),
            ("(LOOP)\n@0\n(LOOP)", "duplicate label"),
            ("(SP)", "duplicate label"),
            ("D+E", "unknown comp"),
            ("X=D", "unknown dest"),
            ("D;JXX", "unknown jump"),
            ("=D", "dest field"),
            ("D=", "comp field"),
            ("0;", "jump field"),
        )
        for source, message in cases:
            with self.subTest(source=source):
                with self.assertRaises(AsmError) as context:
                    assemble(source)
                self.assertIn(message, context.exception.message)
                self.assertIsNotNone(context.exception.line)

    def test_error_keeps_original_line_number(self):
        with self.assertRaises(AsmError) as context:
            assemble("// heading\n\nD+E\n")
        self.assertEqual(context.exception.line, 3)

    def test_basic_assembler_rejects_symbols(self):
        with self.assertRaises(AsmError):
            assemble_basic("@value")


class GoldenFileTests(unittest.TestCase):
    """Сравнение с семью эталонными программами Nand2Tetris."""

    maxDiff = 2000

    def test_reference_programs(self):
        asm_files = sorted(ASM_DIR.glob("*.asm"))
        self.assertEqual(len(asm_files), 7)
        for asm_path in asm_files:
            with self.subTest(program=asm_path.name):
                expected_path = HACK_DIR / f"{asm_path.stem}.hack"
                actual = assemble(asm_path.read_text(encoding="utf-8"))
                expected = expected_path.read_text(encoding="utf-8")
                self.assertEqual(actual.splitlines(), expected.splitlines())


class CommandLineTests(unittest.TestCase):
    """Проверка файлового интерфейса без ручного запуска команд."""

    def setUp(self):
        self._temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary_directory.cleanup)
        self.directory = Path(self._temporary_directory.name)

    def run_cli(self, *arguments: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(ROOT / "hackasm.py"), *arguments],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )

    def test_default_output_path(self):
        source_path = self.directory / "example.asm"
        source_path.write_text("@2\nD=A\n@R0\nM=D\n", encoding="utf-8")
        result = self.run_cli(str(source_path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("4 instructions", result.stdout)
        self.assertTrue(source_path.with_suffix(".hack").exists())

    def test_explicit_output_path(self):
        source_path = self.directory / "input.asm"
        output_path = self.directory / "result.hack"
        source_path.write_text("@1\nD=A\n", encoding="utf-8")
        result = self.run_cli(str(source_path), str(output_path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(output_path.read_text().splitlines()), 2)

    def test_utf8_bom_is_supported(self):
        source_path = self.directory / "bom.asm"
        source_path.write_bytes(b"\xef\xbb\xbf@2\nD=A\n")
        result = self.run_cli(str(source_path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            len(source_path.with_suffix(".hack").read_text().splitlines()),
            2,
        )

    def test_invalid_input_has_position_and_no_output(self):
        source_path = self.directory / "bad.asm"
        output_path = self.directory / "bad.hack"
        source_path.write_text("// heading\nD+E\n", encoding="utf-8")
        result = self.run_cli(str(source_path), str(output_path))
        self.assertEqual(result.returncode, 1)
        self.assertIn(f"Error: {source_path}:2: unknown comp 'D+E'", result.stderr)
        self.assertFalse(output_path.exists())

    def test_missing_input_file(self):
        result = self.run_cli(str(self.directory / "missing.asm"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("cannot read", result.stderr)

    def test_no_arguments_shows_usage(self):
        result = self.run_cli()
        self.assertEqual(result.returncode, 1)
        self.assertIn("Usage:", result.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)

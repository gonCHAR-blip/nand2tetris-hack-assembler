#!/usr/bin/env python3
"""Тесты командного интерфейса assembler.py."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent
ASSEMBLER = ROOT / "assembler.py"


class CommandLineTests(unittest.TestCase):
    """Проверка кодов возврата, файлов и диагностики ошибок."""

    def setUp(self):
        self._temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary_directory.cleanup)
        self.directory = Path(self._temporary_directory.name)

    def run_cli(self, *arguments: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(ASSEMBLER), *arguments],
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
            len(source_path.with_suffix(".hack").read_text().splitlines()), n            2,
        )

    def test_no_arguments_shows_usage(self):
        result = self.run_cli()
        self.assertEqual(result.returncode, 1)
        self.assertIn("Usage:", result.stdout)

    def test_missing_input_file(self):
        result = self.run_cli(str(self.directory / "missing.asm"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("not found", result.stderr)


class CommandLineDiagnosticsTests(unittest.TestCase):
    """Некорректный вход должен оставить диагностику и не создать файл."""

    def setUp(self):
        self._temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary_directory.cleanup)
        self.directory = Path(self._temporary_directory.name)

    def run_cli(self, *arguments: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(ASSEMBLER), *arguments],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )

    def test_unknown_comp_has_original_line(self):
        source_path = self.directory / "bad.asm"
        output_path = self.directory / "bad.hack"
        source_path.write_text("// заголовок\n\nD+E\n", encoding="utf-8")
        result = self.run_cli(str(source_path), str(output_path))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(
            result.stderr,
            f"Error: {source_path}:3: unknown comp 'D+E'\n",
        )
        self.assertFalse(output_path.exists())

    def test_address_out_of_range(self):
        source_path = self.directory / "range.asm"
        source_path.write_text("@32768\n", encoding="utf-8")
        result = self.run_cli(str(source_path))
        self.assertEqual(result.returncode, 1)
        self.assertIn("out of 0..32767", result.stderr)
        self.assertIn(f"{source_path}:1:", result.stderr)

    def test_duplicate_label(self):
        source_path = self.directory / "duplicate.asm"
        source_path.write_text("(LOOP)\n@0\n(LOOP)\n", encoding="utf-8")
        result = self.run_cli(str(source_path))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(
            result.stderr, f"Error: {source_path}:3: duplicate label: LOOP\n"
        )

    def test_invalid_source_writes_no_output(self):
        source_path = self.directory / "invalid.asm"
        output_path = self.directory / "invalid.hack"
        source_path.write_text("D;JXX\n", encoding="utf-8")
        result = self.run_cli(str(source_path), str(output_path))
        self.assertEqual(result.returncode, 1)
        self.assertIn("unknown jump", result.stderr)
        self.assertFalse(output_path.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)

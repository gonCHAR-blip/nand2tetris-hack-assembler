#!/usr/bin/env python3
"""Сравнение результата ассемблера с эталонными программами Nand2Tetris."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.fixtures import restore_pong


ROOT = Path(__file__).resolve().parent
ASSEMBLER = ROOT / "assembler.py"
ASM_DIR = ROOT / "tests" / "asm"
HACK_DIR = ROOT / "tests" / "hack"
PROGRAMS = (
    "Add.asm",
    "Max.asm",
    "MaxL.asm",
    "Rect.asm",
    "RectL.asm",
    "Pong.asm",
    "PongL.asm",
)

# Большие файлы Pong хранятся в сжатом виде и восстанавливаются здесь.
restore_pong()


class GoldenFileTests(unittest.TestCase):
    """Эталонные .asm-файлы должны давать .hack без отличий."""

    def setUp(self):
        self._temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary_directory.cleanup)
        self.directory = Path(self._temporary_directory.name)

    def assemble(self, source_path: Path) -> Path:
        output_path = self.directory / (source_path.stem + ".hack")
        result = subprocess.run(
            [
                sys.executable,
                str(ASSEMBLER),
                str(source_path),
                str(output_path),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return output_path

    def test_reference_programs(self):
        for program in PROGRAMS:
            with self.subTest(program=program):
                actual = self.assemble(ASM_DIR / program).read_text()
                expected = (HACK_DIR / program.replace(".asm", ".hack")).read_text()
                self.assertEqual(actual.splitlines(), expected.splitlines())

    def test_empty_program_produces_empty_output(self):
        source = self.directory / "empty.asm"
        source.write_text("// только комментарий\n\n", encoding="utf-8")
        output = self.assemble(source)
        self.assertEqual(output.read_text(encoding="utf-8"), "")


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1].endswith(".asm"):
        program = sys.argv[1]
        suite = unittest.TestSuite()
        suite.addTest(GoldenFileTests("test_reference_programs"))
        GoldenFileTests.PROGRAMS = (program,)
        unittest.TextTestRunner(verbosity=2).run(suite)
    else:
        unittest.main(verbosity=2)

#!/usr/bin/env python3
"""Двухпроходный ассемблер языка Hack из курса Nand2Tetris.

Usage:
    python3 assembler.py input.asm
    python3 assembler.py input.asm output.hack

Ядро разделено на пакет ``assembler``: лексер, парсер, таблица символов,
генератор кода и типы ошибок. При некорректном входе CLI печатает позицию:

    Error: input.asm:17: unknown comp 'D+E'
"""

import sys
from pathlib import Path
from typing import List, Optional, Sequence

from assembler.codegen import CodeGen
from assembler.errors import AssemblyError
from assembler.lexer import Lexer
from assembler.parser import AInstruction, CInstruction, LInstruction, Parser
from assembler.symbol_table import SymbolTable


def assemble(source: str) -> str:
    """Собрать исходный текст Hack в 16-битные машинные инструкции.

    Первый проход строит список инструкций, записывает метки и выделяет
    переменные адресам RAM, начиная с 16. Второй проход создаёт машинный
    код по уже разрешённым адресам.
    """
    instructions = Parser(Lexer(source).tokenize()).parse()
    symbols = SymbolTable()

    rom_address = 0
    for instruction in instructions:
        if isinstance(instruction, LInstruction):
            if symbols.contains(instruction.label):
                raise AssemblyError(
                    f"duplicate label: {instruction.label}",
                    line=instruction.line,
                )
            symbols.add_entry(instruction.label, rom_address)
        else:
            rom_address += 1

    next_ram_address = 16
    for instruction in instructions:
        if not isinstance(instruction, AInstruction):
            continue
        if instruction.value.isascii() and instruction.value.isdigit():
            continue
        if not symbols.contains(instruction.value):
            symbols.add_entry(instruction.value, next_ram_address)
            next_ram_address += 1

    codegen = CodeGen()
    machine_code: List[str] = []
    for instruction in instructions:
        if isinstance(instruction, LInstruction):
            continue
        if isinstance(instruction, CInstruction):
            machine_code.append(codegen.encode_c(instruction).to_binary())
            continue
        if isinstance(instruction, AInstruction):
            if instruction.value.isascii() and instruction.value.isdigit():
                address = int(instruction.value)
            else:
                address = symbols.get_address(instruction.value)
            try:
                encoded = codegen.encode_a(address)
            except ValueError as error:
                raise AssemblyError(str(error), line=instruction.line) from None
            machine_code.append(encoded.to_binary())

    if not machine_code:
        return ""
    return "".join(line + "\n" for line in machine_code)


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Запустить ассемблер из командной строки и вернуть код завершения."""
    arguments = list(sys.argv if argv is None else argv)
    if len(arguments) not in (2, 3):
        print(f"Usage: {arguments[0]} <input.asm> [output.hack]")
        return 1

    input_path = Path(arguments[1])
    output_path = (
        Path(arguments[2])
        if len(arguments) == 3
        else input_path.with_suffix(".hack")
    )

    if not input_path.exists():
        print(f"Error: {input_path} not found", file=sys.stderr)
        return 1

    try:
        source = input_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        print(f"Error: cannot read {input_path}: {error}", file=sys.stderr)
        return 1

    try:
        result = assemble(source)
    except AssemblyError as error:
        location = (
            f"{input_path}:{error.line}"
            if error.line is not None
            else str(input_path)
        )
        print(f"Error: {location}: {error.message}", file=sys.stderr)
        return 1

    try:
        output_path.write_text(result, encoding="utf-8")
    except OSError as error:
        print(f"Error: cannot write {output_path}: {error}", file=sys.stderr)
        return 1

    instruction_count = len(result.splitlines())
    print(f"OK: {input_path} -> {output_path} ({instruction_count} instructions)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

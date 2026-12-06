#!/usr/bin/env python3
"""Двухпроходный ассемблер языка Hack из курса Nand2Tetris.

Запуск:
    python hackasm.py input.asm
    python hackasm.py input.asm output.hack

Используются только стандартная библиотека Python и спецификация главы 6.
"""

import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple


SYMBOL_PATTERN = re.compile(r"[A-Za-z_.$:][A-Za-z0-9_.$:]*")


class AsmError(ValueError):
    """Ошибка исходной программы с необязательным номером строки."""

    def __init__(self, message: str, line: Optional[int] = None) -> None:
        super().__init__(message)
        self.message = message
        self.line = line


def clean(text: str) -> List[Tuple[int, str]]:
    """Удалить комментарии и пробелы, сохранив номера исходных строк."""
    if text.startswith("\ufeff"):
        text = text[1:]

    result: List[Tuple[int, str]] = []
    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        without_comment = raw_line.split("//", maxsplit=1)[0]
        command = "".join(without_comment.split())
        if command:
            result.append((line_number, command))
    return result


def classify(command: str) -> str:
    """Вернуть тип команды Hack: A, C или L."""
    if command.startswith("@"):
        return "A"
    if command.startswith("("):
        return "L"
    return "C"


def parse_c(command: str) -> Tuple[str, str, str]:
    """Разобрать C-инструкцию на поля dest, comp и jump."""
    if command.count(";") > 1 or command.count("=") > 1:
        raise AsmError(f"malformed C-instruction: {command!r}")

    if ";" in command:
        instruction, jump = command.split(";", maxsplit=1)
        if not jump:
            raise AsmError("jump field cannot be empty after ';'")
    else:
        instruction, jump = command, ""

    if "=" in instruction:
        dest, comp = instruction.split("=", maxsplit=1)
        if not dest:
            raise AsmError("dest field cannot be empty before '='")
    else:
        dest, comp = "", instruction

    if not comp:
        raise AsmError("comp field cannot be empty")
    return dest, comp, jump


DEST: Dict[str, str] = {
    "": "000",
    "M": "001",
    "D": "010",
    "MD": "011",
    "A": "100",
    "AM": "101",
    "AD": "110",
    "AMD": "111",
}

JUMP: Dict[str, str] = {
    "": "000",
    "JGT": "001",
    "JEQ": "010",
    "JGE": "011",
    "JLT": "100",
    "JNE": "101",
    "JLE": "110",
    "JMP": "111",
}

COMP: Dict[str, str] = {
    "0": "0101010",
    "1": "0111111",
    "-1": "0111010",
    "D": "0001100",
    "A": "0110000",
    "!D": "0001101",
    "!A": "0110001",
    "-D": "0001111",
    "-A": "0110011",
    "D+1": "0011111",
    "A+1": "0110111",
    "D-1": "0001110",
    "A-1": "0110010",
    "D+A": "0000010",
    "D-A": "0010011",
    "A-D": "0000111",
    "D&A": "0000000",
    "D|A": "0010101",
    "M": "1110000",
    "!M": "1110001",
    "-M": "1110011",
    "M+1": "1110111",
    "M-1": "1110010",
    "D+M": "1000010",
    "D-M": "1010011",
    "M-D": "1000111",
    "D&M": "1000000",
    "D|M": "1010101",
}


def encode_a(address: int) -> str:
    """Перевести адрес 0..32767 в 16-битную A-инструкцию."""
    if not 0 <= address <= 0x7FFF:
        raise AsmError(
            f"A-instruction address out of 0..32767 range: {address}"
        )
    return f"{address:016b}"


def encode_c(dest: str, comp: str, jump: str) -> str:
    """Перевести поля C-инструкции в 16 бит машинного кода."""
    if comp not in COMP:
        raise AsmError(f"unknown comp {comp!r}")
    if dest not in DEST:
        raise AsmError(f"unknown dest {dest!r}")
    if jump not in JUMP:
        raise AsmError(f"unknown jump {jump!r}")
    return "111" + COMP[comp] + DEST[dest] + JUMP[jump]


BUILTIN: Dict[str, int] = {f"R{number}": number for number in range(16)}
BUILTIN.update(
    {
        "SP": 0,
        "LCL": 1,
        "ARG": 2,
        "THIS": 3,
        "THAT": 4,
        "SCREEN": 0x4000,
        "KBD": 0x6000,
    }
)


def _validate_symbol(symbol: str) -> None:
    """Проверить имя метки или переменной по правилам Hack."""
    if not SYMBOL_PATTERN.fullmatch(symbol):
        raise AsmError(f"invalid symbol name: {symbol!r}")


def _raise_at_line(error: AsmError, line: int) -> None:
    """Добавить номер строки к ошибке, если его ещё нет."""
    if error.line is None:
        error.line = line
    raise error


def assemble_basic(text: str) -> str:
    """Собрать программу без символов; полезно для поэтапной проверки."""
    output: List[str] = []
    for line_number, command in clean(text):
        try:
            kind = classify(command)
            if kind == "L":
                continue
            if kind == "A":
                value = command[1:]
                if not (value.isascii() and value.isdigit()):
                    raise AsmError(
                        "basic assembler accepts only numeric A-instructions"
                    )
                output.append(encode_a(int(value)))
            else:
                output.append(encode_c(*parse_c(command)))
        except AsmError as error:
            _raise_at_line(error, line_number)
    return "".join(instruction + "\n" for instruction in output)


def assemble(text: str) -> str:
    """Собрать исходник Hack в текст из 16-битных машинных команд."""
    commands = clean(text)
    symbols = dict(BUILTIN)

    # Первый проход: метки ссылаются на адрес следующей ROM-инструкции.
    rom_address = 0
    for line_number, command in commands:
        if classify(command) != "L":
            rom_address += 1
            continue

        try:
            if not command.endswith(")"):
                raise AsmError(f"malformed label, missing ')': {command!r}")
            label = command[1:-1]
            _validate_symbol(label)
            if label in symbols:
                raise AsmError(f"duplicate label: {label}")
            symbols[label] = rom_address
        except AsmError as error:
            _raise_at_line(error, line_number)

    # Второй проход: переменные получают RAM[16+] при первом использовании.
    next_ram_address = 16
    output: List[str] = []
    for line_number, command in commands:
        try:
            kind = classify(command)
            if kind == "L":
                continue
            if kind == "C":
                output.append(encode_c(*parse_c(command)))
                continue

            value = command[1:]
            if value.isascii() and value.isdigit():
                address = int(value)
            else:
                _validate_symbol(value)
                if value not in symbols:
                    symbols[value] = next_ram_address
                    next_ram_address += 1
                address = symbols[value]
            output.append(encode_a(address))
        except AsmError as error:
            _raise_at_line(error, line_number)

    return "".join(instruction + "\n" for instruction in output)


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

    try:
        source = input_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        print(f"Error: cannot read {input_path}: {error}", file=sys.stderr)
        return 1

    try:
        result = assemble(source)
    except AsmError as error:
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

    print(
        f"OK: {input_path} -> {output_path} "
        f"({len(result.splitlines())} instructions)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

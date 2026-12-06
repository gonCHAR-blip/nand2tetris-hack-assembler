"""Генератор 16-битного машинного кода для языка Hack."""

from dataclasses import dataclass
from typing import Dict

from assembler.errors import AssemblyError
from assembler.parser import CInstruction


COMP_TABLE: Dict[str, str] = {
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

DEST_TABLE: Dict[str, str] = {
    "": "000",
    "M": "001",
    "D": "010",
    "MD": "011",
    "A": "100",
    "AM": "101",
    "AD": "110",
    "AMD": "111",
}

JUMP_TABLE: Dict[str, str] = {
    "": "000",
    "JGT": "001",
    "JEQ": "010",
    "JGE": "011",
    "JLT": "100",
    "JNE": "101",
    "JLE": "110",
    "JMP": "111",
}


@dataclass(frozen=True)
class MachineCode:
    """Одна инструкция машинного кода из ровно 16 бит."""

    bits: int

    def __post_init__(self) -> None:
        if not 0 <= self.bits <= 0xFFFF:
            raise ValueError(f"machine code must fit into 16 bits: {self.bits}")

    def to_binary(self) -> str:
        """Вернуть инструкцию строкой из 16 символов 0 и 1."""
        return f"{self.bits:016b}"

    def __int__(self) -> int:
        return self.bits


class CodeGen:
    """Кодирует разобранные инструкции Hack в машинные слова."""

    def encode_a(self, address: int) -> MachineCode:
        """Закодировать A-инструкцию с адресом из диапазона 0..32767.

        Raises:
            ValueError: если адрес выходит за пределы 15-битного поля.
        """
        if not 0 <= address <= 0x7FFF:
            raise ValueError(
                f"A-instruction address out of 0..32767 range: {address}"
            )
        return MachineCode(address)

    def encode_c(self, instruction: CInstruction) -> MachineCode:
        """Закодировать C-инструкцию по полям dest, comp и jump.

        Raises:
            AssemblyError: если использована неизвестная мнемоника.
        """
        if instruction.comp not in COMP_TABLE:
            raise AssemblyError(
                f"unknown comp {instruction.comp!r}", line=instruction.line
            )
        if instruction.dest not in DEST_TABLE:
            raise AssemblyError(
                f"unknown dest {instruction.dest!r}", line=instruction.line
            )
        if instruction.jump not in JUMP_TABLE:
            raise AssemblyError(
                f"unknown jump {instruction.jump!r}", line=instruction.line
            )

        bits = (
            "111"
            + COMP_TABLE[instruction.comp]
            + DEST_TABLE[instruction.dest]
            + JUMP_TABLE[instruction.jump]
        )
        return MachineCode(int(bits, 2))

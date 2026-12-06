"""Синтаксический разбор токенов Hack в структурированные инструкции."""

from dataclasses import dataclass
from typing import List, Union

from assembler.errors import AssemblyError
from assembler.lexer import Token


@dataclass(frozen=True)
class AInstruction:
    """A-инструкция вида ``@value``."""

    value: str
    line: int


@dataclass(frozen=True)
class CInstruction:
    """C-инструкция вида ``dest=comp;jump``."""

    dest: str
    comp: str
    jump: str
    line: int


@dataclass(frozen=True)
class LInstruction:
    """L-инструкция (метка) вида ``(LABEL)``."""

    label: str
    line: int


Instruction = Union[AInstruction, CInstruction, LInstruction]


class Parser:
    """Преобразует токены в объекты инструкций с номерами строк."""

    def __init__(self, tokens: List[Token]) -> None:
        self._tokens = tokens
        self._position = 0

    def parse(self) -> List[Instruction]:
        """Разобрать все переданные токены."""
        return [self._parse_next() for _ in self._tokens]

    def _parse_next(self) -> Instruction:
        token = self._tokens[self._position]
        self._position += 1

        if token.type == "A":
            return AInstruction(token.value, token.line)
        if token.type == "L":
            return LInstruction(token.value, token.line)
        if token.type == "C":
            return self._parse_c(token)
        raise AssemblyError(
            f"unknown token type: {token.type}", line=token.line
        )

    @staticmethod
    def _parse_c(token: Token) -> CInstruction:
        """Разделить тело C-инструкции на dest, comp и jump."""
        body = token.value
        if body.count("=") > 1 or body.count(";") > 1:
            raise AssemblyError(
                f"malformed C-instruction: {body!r}", line=token.line
            )

        if ";" in body:
            computation_and_dest, jump = body.split(";", maxsplit=1)
            if not jump:
                raise AssemblyError(
                    "jump field cannot be empty after ';'", line=token.line
                )
        else:
            computation_and_dest, jump = body, ""

        if "=" in computation_and_dest:
            dest, comp = computation_and_dest.split("=", maxsplit=1)
            if not dest:
                raise AssemblyError(
                    "dest field cannot be empty before '='", line=token.line
                )
        else:
            dest, comp = "", computation_and_dest

        if not comp:
            raise AssemblyError("comp field cannot be empty", line=token.line)
        return CInstruction(dest, comp, jump, token.line)

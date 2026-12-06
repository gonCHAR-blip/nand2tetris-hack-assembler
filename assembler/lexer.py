"""Лексер языка ассемблера Hack.

Преобразует исходный текст в токены A-, C- и L-инструкций. Каждый токен
сохраняет номер исходной строки, чтобы дальнейшие ошибки показывали
правильную позицию даже после удаления пустых строк и комментариев.
"""

import re
from dataclasses import dataclass
from typing import List

from assembler.errors import AssemblyError


SYMBOL_PATTERN = re.compile(r"[A-Za-z_.$:][A-Za-z0-9_.$:]*")


@dataclass(frozen=True)
class Token:
    """Токен одной инструкции Hack.

    Args:
        type: ``A``, ``C`` или ``L``.
        value: Число/символ A-инструкции, тело C-инструкции или метка.
        line: Номер строки в исходном файле.
    """

    type: str
    value: str
    line: int


class Lexer:
    """Разбивает исходный текст Hack на токены.

    Удаляются комментарии ``//`` и пробелы внутри инструкций. Пустые строки
    не создают токенов, но нумерация исходных строк сохраняется.
    """

    def __init__(self, source: str) -> None:
        self.source = source

    def tokenize(self) -> List[Token]:
        """Вернуть токены для всех непустых инструкций исходника."""
        if self.source.startswith("\ufeff"):
            self.source = self.source[1:]

        tokens: List[Token] = []
        for line_number, raw_line in enumerate(self.source.splitlines(), 1):
            command = self._clean_line(raw_line)
            if not command:
                continue
            tokens.append(self._tokenize_command(command, line_number))
        return tokens

    @staticmethod
    def _clean_line(raw_line: str) -> str:
        """Убрать комментарий и пробельные символы из одной строки."""
        without_comment = raw_line.split("//", maxsplit=1)[0]
        return "".join(without_comment.split())

    def _tokenize_command(self, command: str, line_number: int) -> Token:
        """Создать один токен и проверить форму его записи."""
        if command.startswith("@"):
            value = command[1:]
            if not (
                (value.isascii() and value.isdigit())
                or SYMBOL_PATTERN.fullmatch(value)
            ):
                raise AssemblyError(
                    f"invalid A-instruction: {command!r}", line=line_number
                )
            return Token("A", value, line_number)

        if command.startswith("("):
            if not command.endswith(")"):
                raise AssemblyError(
                    f"malformed label, missing ')': {command!r}",
                    line=line_number,
                )
            label = command[1:-1]
            if not SYMBOL_PATTERN.fullmatch(label):
                raise AssemblyError(
                    f"invalid label name: {label!r}", line=line_number
                )
            return Token("L", label, line_number)

        return Token("C", command, line_number)

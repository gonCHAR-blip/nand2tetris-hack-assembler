"""Типы ошибок ассемблера Hack с позицией в исходном файле."""

from typing import Optional


class AssemblyError(ValueError):
    """Некорректная программа Hack с необязательным номером строки.

    Attributes:
        message: Понятное описание ошибки без префикса позиции.
        line: Номер строки исходника, начиная с 1, либо None.
    """

    def __init__(self, message: str, line: Optional[int] = None) -> None:
        super().__init__(message)
        self.message = message
        self.line = line

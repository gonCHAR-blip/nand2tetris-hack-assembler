"""Таблица символов двухпроходного ассемблера Hack."""

from typing import Dict


class SymbolTable:
    """Хранит встроенные, метки и переменные Hack.

    Встроенные символы ``R0``–``R15``, ``SP``, ``LCL``, ``ARG``, ``THIS``,
    ``THAT``, ``SCREEN`` и ``KBD`` доступны сразу. Метки и переменные
    добавляются во время проходов ассемблера.
    """

    BUILTIN: Dict[str, int] = {
        **{f"R{number}": number for number in range(16)},
        "SP": 0,
        "LCL": 1,
        "ARG": 2,
        "THIS": 3,
        "THAT": 4,
        "SCREEN": 0x4000,
        "KBD": 0x6000,
    }

    def __init__(self) -> None:
        self._table: Dict[str, int] = dict(self.BUILTIN)

    def add_entry(self, symbol: str, address: int) -> None:
        """Связать символ с адресом ROM или RAM."""
        self._table[symbol] = address

    def contains(self, symbol: str) -> bool:
        """Проверить наличие символа в таблице."""
        return symbol in self._table

    def get_address(self, symbol: str) -> int:
        """Получить адрес символа.

        Raises:
            KeyError: если символа нет в таблице.
        """
        return self._table[symbol]

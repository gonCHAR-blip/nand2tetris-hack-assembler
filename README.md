# Ассемблер Hack — Nand2Tetris

Учебный двухпроходный ассемблер по главе 6 курса Nand2Tetris. Программа
переводит исходный файл на языке ассемблера Hack (`.asm`) в 16-битный
машинный код (`.hack`).

## Требования

- Python 3.8 или новее.
- Сторонние библиотеки не нужны.

## Запуск

Из корня репозитория:

```bash
python3 assembler.py tests/asm/Add.asm
```

Будет создан файл `tests/asm/Add.hack`. Чтобы указать имя результата явно:

```bash
python3 assembler.py tests/asm/Add.asm Add.hack
```

В Windows вместо `python3` можно использовать `py -3`.

Пример исходника:

```asm
@2
D=A
@3
D=D+A
@R0
M=D
```

Каждая строка результата содержит ровно 16 символов `0` или `1`. При ошибке
CLI показывает имя файла и исходную строку:

```text
Error: program.asm:17: unknown comp 'D+E'
```

## Как работает программа

1. `lexer.py` удаляет комментарии `//` и пробелы, разбивает текст на токены
   A-, C- и L-инструкций и сохраняет исходные номера строк.
2. `parser.py` преобразует токены в структурированные инструкции.
3. `symbol_table.py` хранит встроенные символы `R0`–`R15`, `SP`, `LCL`,
   `ARG`, `THIS`, `THAT`, `SCREEN`, `KBD`, а затем метки и переменные.
4. Первый проход `assembler.py` записывает метки по адресам следующих
   ROM-инструкций и выделяет переменным адреса RAM, начиная с 16.
5. Второй проход через `codegen.py` преобразует A- и C-инструкции в 16 бит.
6. `errors.py` определяет `AssemblyError` с номером исходной строки.

## Структура репозитория

- `assembler.py` — CLI и координация двух проходов.
- `assembler/` — модульное ядро ассемблера:
  - `lexer.py` — токенизация A/C/L-инструкций;
  - `parser.py` — инструкции `AInstruction`, `CInstruction`, `LInstruction`;
  - `symbol_table.py` — таблица встроенных и пользовательских символов;
  - `codegen.py` — таблицы `COMP`/`DEST`/`JUMP` и кодирование инструкций;
  - `errors.py` — позиционные ошибки `AssemblyError`.
- `tests/asm/` — семь исходных программ из проекта 6 Nand2Tetris.
- `tests/hack/` — ожидаемый машинный код для сравнения.
- `tests/data/pong/` — сжатые большие эталонные файлы `Pong` и `PongL`.
- `tests/fixtures.py` — восстановление Pong-файлов с проверкой SHA-256.
- `test_units.py` — модульные тесты ядра.
- `test_assembler.py` — сравнение с эталонными `.hack`-файлами.
- `test_cli.py` — тесты командной строки.

## Проверка

Все тесты:

```bash
python3 -m unittest discover -v
```

Отдельные наборы:

```bash
python3 test_units.py
python3 test_assembler.py
python3 test_cli.py
```

Тесты проверяют все 28 вариантов `comp`, лексер, парсер, таблицу символов,
кодирование A- и C-инструкций, метки, переменные, диагностику ошибок, CLI
и эталоны `Add`, `Max`, `MaxL`, `Rect`, `RectL`, `Pong` и `PongL`.

Большие файлы `Pong.asm`, `PongL.asm` и соответствующие `.hack` хранятся в
сжатом виде. Перед эталонными тестами они автоматически восстанавливаются
в `tests/asm/` и `tests/hack/`; SHA-256 архива и каждого результата
проверяется. Восстановить их без запуска тестов можно командой:

```bash
python3 tests/fixtures.py
```

## Клонирование репозитория

```bash
git clone https://github.com/gonCHAR-blip/nand2tetris-hack-assembler.git
cd nand2tetris-hack-assembler
python3 -m unittest discover -v
```

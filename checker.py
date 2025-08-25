#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
check_parts.py

Проверка полноты набора частей файлов с суффиксом .partNNNNNN
(первые 6 цифр – номер части, нумерация начинается с 1).

Пример запуска:
    python check_parts.py 10                # ожидается 10 частей в текущей папке
    python check_parts.py --dir /tmp/files 12   # ожидается 12 частей в /tmp/files

Если в папке несколько наборов (разные префиксы перед ".part"),
скрипт проверит каждый из них отдельно.
"""

import argparse
import os
import re
from collections import defaultdict


def find_missing_parts(total_parts: int, directory: str):
    """
    Возвращает словарь:
        {prefix: [список отсутствующих номеров]}
    Если список пуст – все части присутствуют.
    """
    # Файлы вида <префикс>.partNNNNNN
    part_re = re.compile(r'^(?P<prefix>.+)\.part(?P<num>\d{6})$')

    parts_by_prefix = defaultdict(list)

    for fname in os.listdir(directory):
        m = part_re.match(fname)
        if not m:
            continue

        prefix = m.group('prefix')
        num = int(m.group('num'))          # номер части без ведущих нулей
        parts_by_prefix[prefix].append(num)

    missing_dict = {}
    for prefix, nums in sorted(parts_by_prefix.items()):
        present_set = set(nums)
        expected_set = set(range(1, total_parts + 1))
        missing = sorted(expected_set - present_set)
        missing_dict[prefix] = missing

    return missing_dict


def main():
    parser = argparse.ArgumentParser(
        description="Проверка полноты наборов частей файлов (.partNNNNNN)"
    )
    parser.add_argument(
        "total",
        type=int,
        help="Ожидаемое общее число частей (начинается с 1)",
    )
    parser.add_argument(
        "-d",
        "--dir",
        default=".",
        help="Папка, в которой искать файлы (по умолчанию – текущая)",
    )

    args = parser.parse_args()

    if args.total <= 0:
        raise ValueError("Общее число частей должно быть положительным")

    missing_parts = find_missing_parts(args.total, args.dir)

    if not missing_parts:
        print("В указанной папке нет файлов с суффиксом .partNNNNNN.")
        return

    any_missing = False
    for prefix, missing in sorted(missing_parts.items()):
        if missing:
            any_missing = True
            # выводим номера в виде 000001, 000002 и т.д.
            formatted = ", ".join(f"{n:06d}" for n in missing)
            print(f"Отсутствуют части для '{prefix}': {formatted}")
        else:
            print(f"Все части присутствуют для '{prefix}'.")

    if not any_missing:
        print("\nНи одна часть не отсутствует – все файлы находятся в порядке.")


if __name__ == "__main__":
    main()

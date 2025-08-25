#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
assemble.py – самостоятельный сборщик файлов из кусочков,
полученных через «клавиатурную» передачу.

Требования:
* Python ≥ 3.6
* Без внешних зависимостей (только stdlib)

Автор: <ваше имя>
"""

import argparse
import hashlib
import logging
import os
import sys
import shutil

# ----------------------------------------------------------------------
DEFAULT_BUILD_DIR = "build"
LOG_FORMAT = "%(asctime)s %(levelname)-8s %(message)s"

def setup_logging(log_path: str, verbose: bool):
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        filename=log_path,
        level=level,
        format=LOG_FORMAT,
    )
    # вывод в консоль тоже
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(level)
    console.setFormatter(logging.Formatter("%(message)s"))
    logging.getLogger().addHandler(console)

def sha256_bytes(data: bytes) -> str:
    """Возвращает SHA‑256 в виде шестнадцатеричной строки."""
    return hashlib.sha256(data).hexdigest()

def load_block_checksums(path: str) -> dict:
    """
    Читает файл вида:

        <имя_части> <sha256>

    Возвращает словарь { имя_части : sha256 }.
    Игнорирует пустые строки и комментарии, начинающиеся с '#'.
    """
    checksums = {}
    if not os.path.isfile(path):
        logging.error(f"Файл контрольных сумм не найден: {path}")
        return checksums

    with open(path, "r", encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) != 2:
                logging.warning(
                    f"Строка {lineno} в файле контрольных сумм некорректна: '{line}'"
                )
                continue
            fname, checksum = parts
            checksums[fname] = checksum.lower()
    return checksums

def find_parts(build_dir: str, base_name: str) -> list:
    """
    Возвращает список полных путей к частям файла `base_name`,
    отсортированных по номеру .partXXXX.
    """
    pattern_prefix = f"{base_name}.part"
    candidates = [
        p for p in os.listdir(build_dir)
        if p.startswith(pattern_prefix) and ".part" in p
    ]
    if not candidates:
        return []

    # сортируем по числовому индексу после .part
    def part_index(name: str):
        try:
            idx_str = name.split(".part")[1]
            return int(idx_str)
        except Exception:
            return 0

    candidates.sort(key=part_index)
    full_paths = [os.path.join(build_dir, p) for p in candidates]
    return full_paths

def verify_part(path: str, expected_checksum: str) -> bool:
    """Сравнивает SHA‑256 файла с ожидаемым."""
    with open(path, "rb") as f:
        data = f.read()
    real_sum = sha256_bytes(data)
    if real_sum.lower() != expected_checksum.lower():
        logging.error(
            f"Checksum mismatch for '{os.path.basename(path)}': "
            f"expected {expected_checksum}, got {real_sum}"
        )
        return False
    logging.debug(f"Checksum OK: {os.path.basename(path)}")
    return True

def assemble_file(build_dir: str,
                  base_name: str,
                  output_path: str,
                  block_checksums: dict = None) -> bool:
    """
    Сборка одного файла.
    Возвращает True при успешном завершении, иначе False.
    """
    parts = find_parts(build_dir, base_name)
    if not parts:
        logging.error(f"Не найдено ни одной части для '{base_name}'")
        return False

    # Проверяем контрольные суммы каждой части (если есть)
    if block_checksums:
        for p in parts:
            fname = os.path.basename(p)
            expected = block_checksums.get(fname)
            if expected:
                if not verify_part(p, expected):
                    logging.error(f"Сборка прервана из‑за ошибки в части {fname}")
                    return False
            else:
                logging.debug(
                    f"Контрольная сумма для '{fname}' не указана – проверка пропущена."
                )

    # Сборка
    try:
        with open(output_path, "wb") as out_f:
            for part in parts:
                with open(part, "rb") as pf:
                    shutil.copyfileobj(pf, out_f)
        logging.info(f"Файл успешно собран: {output_path}")
        return True
    except Exception as exc:
        logging.exception(f"Не удалось собрать файл '{base_name}': {exc}")
        return False

def main():
    parser = argparse.ArgumentParser(
        description="Собирает оригинальный файл из кусочков, полученных "
                    "через клавиатурный канал."
    )
    parser.add_argument("-d", "--dir",
                        default=DEFAULT_BUILD_DIR,
                        help=f"Каталог с частями (по умолчанию: '{DEFAULT_BUILD_DIR}').")
    parser.add_argument("-o", "--output",
                        required=True,
                        help="Путь к результирующему файлу.")
    parser.add_argument("-c", "--checksum-file",
                        help="Текстовый файл со списком SHA‑256 отдельных блоков.")
    parser.add_argument("-f", "--file-sha256",
                        help="Ожидаемая SHA‑256 всего файла (проверка после сборки).")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="Выводить более подробный лог.")
    parser.add_argument("-l", "--log-file",
                        default="assemble.log",
                        help="Файл лога (по умолчанию: assemble.log).")

    args = parser.parse_args()

    setup_logging(args.log_file, args.verbose)

    # 1️⃣ Читаем контрольные суммы блоков (если указано)
    block_sums = {}
    if args.checksum_file:
        logging.info(f"Загружаем контрольные суммы блоков из {args.checksum_file}")
        block_sums = load_block_checksums(args.checksum_file)

    # 2️⃣ Определяем «базовое» имя файла.
    #    Если пользователь явно указал базовое имя в output (например, /tmp/out.pdf),
    #    то считаем, что исходный файл имел такое же имя без пути.
    base_name = os.path.basename(args.output)

    # 3️⃣ Сборка
    ok = assemble_file(
        build_dir=args.dir,
        base_name=base_name,
        output_path=args.output,
        block_checksums=block_sums if block_sums else None,
    )
    if not ok:
        logging.error("Сборка завершилась с ошибками.")
        sys.exit(1)

    # 4️⃣ Проверка полной контрольной суммы (если указана)
    if args.file_sha256:
        with open(args.output, "rb") as f:
            whole = f.read()
        real_sum = sha256_bytes(whole)
        if real_sum.lower() == args.file_sha256.lower():
            logging.info("Полная контрольная сумма файла ОК.")
        else:
            logging.error(
                f"Контрольная сумма всего файла НЕ совпадает!\n"
                f"  Ожидалось: {args.file_sha256}\n"
                f"  Получено : {real_sum}"
            )
            sys.exit(2)

    logging.info("Готово.")
    sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logging.info("\nПрервано пользователем (Ctrl+C).")
        sys.exit(130)
    except Exception as exc:
        logging.exception(f"Критическая ошибка: {exc}")
        sys.exit(1)

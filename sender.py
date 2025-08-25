#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
sender.py – отправка файлов «клавиатурой» с разбивкой на блоки.
Новая возможность ``--txt`` создаёт куски‑текстовые файлы (UTF‑8,
Base64) – их удобно копировать в письмо. После создания кусков
скрипт помещает пустой файл‑‑«маркер» с именем исходного файла в каталог
``transfered`` – туда позже можно будет вставить полученный из письма
текст (приёмная программа пока не меняется).
"""

import sys, os, time, base64, argparse, pyautogui, logging, hashlib, shutil, re
from typing import List, Dict

# ----------------------------------------------------------------------
# Конфигурация
CHUNK_SIZE      = 60          # символов Base64 в одной строке (не меняем)
START_DELAY     = 7           # секунд на переключение фокуса
TYPE_INTERVAL   = 0.01        # задержка между клавишами
POST_CHUNK_WAIT = 0.01

CHUNK_RAW_SIZE = (10 * 1024)               # 100 KB «сырого» куска
TRANSFER_DIR    = "transfer"
TRANSFERED_DIR  = "transfered"

os.makedirs(TRANSFER_DIR, exist_ok=True)
os.makedirs(TRANSFERED_DIR, exist_ok=True)

# ----------------------------------------------------------------------
# Логирование
LOG_FILE = "sender.log"
logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(message)s",
)
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setLevel(logging.INFO)
formatter = logging.Formatter("%(message)s")
console_handler.setFormatter(formatter)
logging.getLogger().addHandler(console_handler)

# ----------------------------------------------------------------------
def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def encode_file(path: str) -> str:
    with open(path, "rb") as f:
        data = f.read()
    return base64.b64encode(data).decode("ascii")

def split_into_chunks(text: str, size: int):
    for i in range(0, len(text), size):
        yield text[i:i+size]

def type_line(line: str):
    pyautogui.typewrite(line, interval=TYPE_INTERVAL)
    pyautogui.press('enter')
    time.sleep(POST_CHUNK_WAIT)

# ----------------------------------------------------------------------
#   NEW – вспомогательные функции для режима «повторной отправки»
CHUNK_PATTERN = re.compile(r"\.part(?P<idx>\d{4})")

def _index_from_name(fname: str) -> int:
    """Извлекает номер блока из имени вида <file>.part0001."""
    m = CHUNK_PATTERN.search(fname)
    if not m:
        raise ValueError(f"Не удалось определить номер блока в имени «{fname}»")
    return int(m.group("idx"))

def _collect_chunks_from_dir(dir_path: str) -> List[Dict]:
    """Собирает метаданные всех *.part####* файлов, находящихся в dir_path."""
    metas = []
    for entry in os.scandir(dir_path):
        if not entry.is_file():
            continue
        try:
            idx = _index_from_name(entry.name)
        except ValueError:
            continue          # не блок – пропускаем

        with open(entry.path, "rb") as f:
            raw = f.read()
        metas.append({
            "index":    idx,
            "name":     entry.name,
            "path":     entry.path,
            "size":     len(raw),
            "checksum": sha256_bytes(raw),
        })
    metas.sort(key=lambda d: d["index"])
    return metas
# ----------------------------------------------------------------------


def split_file_to_chunks(src_path: str) -> List[Dict]:
    """Разбивает файл на бинарные куски (для обычного режима)."""
    chunks_meta = []
    with open(src_path, "rb") as src:
        idx = 0
        while True:
            raw_chunk = src.read(CHUNK_RAW_SIZE)
            if not raw_chunk:
                break
            idx += 1
            checksum = sha256_bytes(raw_chunk)

            chunk_name = f"{os.path.basename(src_path)}.part{idx:04d}"
            chunk_path = os.path.join(TRANSFER_DIR, chunk_name)
            with open(chunk_path, "wb") as cf:
                cf.write(raw_chunk)

            chunks_meta.append({
                "index":    idx,
                "name":     chunk_name,
                "path":     chunk_path,
                "size":     len(raw_chunk),
                "checksum": checksum,
            })
    return chunks_meta


def split_file_to_txt_chunks(src_path: str) -> List[Dict]:
    """
    **Новая функция** – разбивает файл на куски, каждый из которых
    сохраняется как UTF‑8 текстовый файл, содержащий Base64‑кодировку.
    Имена файлов: ``<orig>.part0001.txt`` и т.д.
    Возвращает список метаданных (как в бинарном варианте).
    """
    chunks_meta = []
    basename = os.path.basename(src_path)

    with open(src_path, "rb") as src:
        idx = 0
        while True:
            raw_chunk = src.read(CHUNK_RAW_SIZE)
            if not raw_chunk:
                break
            idx += 1

            # Base64‑кодируем кусок и сохраняем как текст
            b64_text = base64.b64encode(raw_chunk).decode("utf-8")
            txt_name = f"{basename}.part{idx:04d}.txt"
            txt_path = os.path.join(TRANSFER_DIR, txt_name)

            with open(txt_path, "w", encoding="utf-8") as tf:
                # Для удобства читаемости разбиваем на строки одинаковой длины
                for line in split_into_chunks(b64_text, CHUNK_SIZE):
                    tf.write(line + "\n")

            chunks_meta.append({
                "index":    idx,
                "name":     txt_name,
                "path":     txt_path,
                "size":     len(b64_text),          # размер уже в Base64‑символах
                "checksum": sha256_bytes(raw_chunk)  # контрольная сумма оригинального куска
            })
    return chunks_meta


def send_chunk(meta: dict):
    """Отправка бинарного блока (старый способ)."""
    with open(meta["path"], "rb") as f:
        raw = f.read()
    b64_text = base64.b64encode(raw).decode("ascii")

    start_marker = (
        f'<BLOCKSTART name="{meta["name"]}" '
        f'index={meta["index"]} total={meta["total"]} '
        f'size={meta["size"]} checksum="{meta["checksum"]}">'
    )
    logging.info(f"Отправка блока {meta['index']}/{meta['total']} – {start_marker}")
    type_line(start_marker)

    for part in split_into_chunks(b64_text, CHUNK_SIZE):
        type_line(part)

    type_line("<BLOCKEND>")
    return True


def send_file(full_path: str) -> bool:
    """Обычная отправка файла (разбивка → имитация ввода)."""
    if not os.path.isfile(full_path):
        logging.error(f"Файл не найден: {full_path}")
        return False

    filename   = os.path.basename(full_path)
    file_size  = os.path.getsize(full_path)

    # ---------- разбиваем ----------
    chunks_meta = split_file_to_chunks(full_path)
    total_chunks = len(chunks_meta)

    # checksum всего файла (для финального сообщения)
    with open(full_path, "rb") as f:
        whole_checksum = sha256_bytes(f.read())

    for m in chunks_meta:
        m["total"] = total_chunks

    # ---------- отправляем ----------
    for meta in chunks_meta:
        if not send_chunk(meta):
            logging.error(f"Не удалось отправить блок {meta['index']}")
            return False
        # перемещаем в transfered/
        dst_path = os.path.join(TRANSFERED_DIR, meta["name"])
        shutil.move(meta["path"], dst_path)

    # ---------- финальное сообщение ----------
    final_msg = f'<FILECHECKSUM name="{filename}" checksum="{whole_checksum}">'
    logging.info("Отправляем итоговое сообщение о контрольной сумме")
    type_line(final_msg)
    return True


# ----------------------------------------------------------------------
#   NEW – функция повторной отправки
def resend_chunks() -> bool:
    """Повторно отправить все *.part####* файлы, находящиеся в каталоге transfer."""
    chunks_meta = _collect_chunks_from_dir(TRANSFER_DIR)

    if not chunks_meta:
        logging.error("В каталоге «transfer» нет файлов‑блоков для повторной отправки.")
        return False

    total_chunks = len(chunks_meta)
    for m in chunks_meta:
        m["total"] = total_chunks

    logging.info(f"Начинаем повторную отправку {total_chunks} блока(ов).")
    for meta in chunks_meta:
        if not send_chunk(meta):
            logging.error(f"Не удалось отправить блок #{meta['index']}")
            return False
        dst_path = os.path.join(TRANSFERED_DIR, meta["name"])
        shutil.move(meta["path"], dst_path)

    logging.info("Повторная отправка завершена успешно.")
    return True
# ----------------------------------------------------------------------


# --------------------------------------------------------------
# NEW – «сырой» (raw) режим, аналогичный simple_send.py
def raw_send_file(path: str) -> bool:
    """
    Читает файл как текст (utf‑8) и печатает его полностью,
    сохраняя все пробелы и переводы строк.
    Поведение максимально приближено к простому скрипту ``simple_send.py``.
    """
    if not os.path.isfile(path):
        logging.error(f"Файл не найден: {path}")
        return False

    try:
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
    except UnicodeDecodeError:
        logging.error(f"Не удалось декодировать файл {path} как UTF‑8.")
        return False

    logging.info(f'RAW‑отправка файла «{os.path.basename(path)}» ({len(text)} байт)')
    pyautogui.write(text, interval=TYPE_INTERVAL)
    logging.info("RAW‑отправка завершена.")
    return True
# --------------------------------------------------------------


def main():
    parser = argparse.ArgumentParser(
        description="Отправитель файлов через имитацию ввода клавиатуры."
    )
    parser.add_argument(
        "files",
        nargs="*",
        help="Путь(и) к файлам, которые нужно передать (режим обычный)."
    )
    parser.add_argument(
        "--resend",
        action="store_true",
        help="Повторно отправить все блоки из папки 'transfer' без разбиения."
    )
    parser.add_argument(
        "--raw",
        action="store_true",
        help=(
            "Отправлять указанные файлы «как есть», без разбивки на части и "
            "без Base64‑кодирования (поведение simple_send.py)."
        ),
    )
    # ----------------- наш новый флаг ---------------------------------
    parser.add_argument(
        "--txt",
        action="store_true",
        help=(
            "Создать текстовые куски (UTF‑8, Base64) из указанных файлов. "
            "Каждый кусок сохраняется в каталоге 'transfer' как *.partXXXX.txt. "
            "После создания будет помещён пустой файл‑маркер с именем исходного файла "
            "в каталог 'transfered'."
        ),
    )
    # -----------------------------------------------------------------
    args = parser.parse_args()

    logging.info("=== Отправитель запущен ===")
    logging.info(f"Будет ждать {START_DELAY} секунд для переключения фокуса...")
    time.sleep(START_DELAY)

    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = 0

    # -------------------------------------------------------------
    # --txt mode -----------------------------------------------------------------
    if args.txt:
        if not args.files:
            parser.error("Для режима --txt необходимо указать хотя бы один файл.")
        for path in args.files:
            logging.info(f"Создаём текстовые куски для: {path}")
            txt_chunks = split_file_to_txt_chunks(path)

            # перемещаем готовые *.partXXXX.txt в каталог transfered как «пустой‑маркер»
            marker_path = os.path.join(
                TRANSFERED_DIR,
                os.path.basename(path)          # просто имя оригинального файла
            )
            open(marker_path, "w", encoding="utf-8").close()   # пустой файл‑маркер

            logging.info(
                f"Создано {len(txt_chunks)} текстовых кусков; "
                f"поставлен маркер «{marker_path}»."
            )

        # После создания кусков всё равно посылаем завершающий маркер,
        # чтобы получатель знал, что передача закончена.
        logging.info("Отправка сигнала завершения (<TRANSMISSION_END>)")
        type_line("<TRANSMISSION_END>")
        logging.info("=== Отправитель закончил работу (TXT) ===")
        return
    # -------------------------------------------------------------------------

    if args.raw:
        if not args.files:
            parser.error("Для режима --raw необходимо указать хотя бы один файл.")
        for path in args.files:
            logging.info(f"Подготовка к RAW‑отправке: {path}")
            raw_send_file(path)

        logging.info("Отправка сигнала завершения (<TRANSMISSION_END>)")
        type_line("<TRANSMISSION_END>")
        logging.info("=== Отправитель закончил работу (RAW) ===")
        return
    # -------------------------------------------------------------------------

    if args.resend:
        if not resend_chunks():
            logging.error("Повторная передача завершилась с ошибкой.")
        elif args.files:                     # файлы заданы – считаем их контрольную сумму
            whole_path = args.files[0]
            with open(whole_path, "rb") as f:
                whole_checksum = sha256_bytes(f.read())
            final_msg = (
                f'<FILECHECKSUM name="{os.path.basename(whole_path)}" '
                f'checksum="{whole_checksum}">'
            )
            logging.info("Отправляем контрольную сумму после повторной передачи")
            type_line(final_msg)

    else:
        if not args.files:
            parser.error(
                "Не указан ни один файл для передачи. "
                "Либо задайте путь к файлу, либо используйте --resend."
            )
        for path in args.files:
            logging.info(f"Подготовка к передаче: {path}")
            if not send_file(path):
                logging.error(f"Не удалось отправить файл: {path}")

    # сообщение о завершении передачи
    logging.info("Отправка сигнала завершения (<TRANSMISSION_END>)")
    type_line("<TRANSMISSION_END>")
    logging.info("=== Отправитель закончил работу ===")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logging.info("\nПрервано пользователем (Ctrl+C).")
    except Exception as exc:                     # pragma: no cover
        logging.exception(f"Критическая ошибка: {exc}")

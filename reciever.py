#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
receiver.py – приём файлов, разбитых на блоки, с проверкой целостности.
"""

import sys, os, re, base64, logging, hashlib, shutil

# ----------------------------------------------------------------------
LOG_FILE = "receiver.log"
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
GET_DIR = "get"
os.makedirs(GET_DIR, exist_ok=True)

START_RE   = re.compile(r'^<FILESTART\s+name="(?P<name>.+?)"\s+size=(?P<size>\d+)\s+chunks=(?P<chunks>\d+)>\s*$')
END_RE     = re.compile(r'^<FILEEND>\s*$')
FINISH_RE  = re.compile(r'^<TRANSMISSION_END>\s*$')

BLOCK_START_RE = re.compile(
    r'^<BLOCKSTART\s+name="(?P<name>.+?)"\s+'
    r'index=(?P<index>\d+)\s+total=(?P<total>\d+)\s+'
    r'size=(?P<size>\d+)\s+checksum="(?P<checksum>[a-f0-9]+)">\s*$',
    re.IGNORECASE
)
BLOCK_END_RE   = re.compile(r'^<BLOCKEND>\s*$', re.IGNORECASE)

FILE_CHECKSUM_RE = re.compile(
    r'^<FILECHECKSUM\s+name="(?P<name>.+?)"\s+checksum="(?P<checksum>[a-f0-9]+)">\s*$',
    re.IGNORECASE
)

# ----------------------------------------------------------------------
def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def assemble_file(original_name: str, expected_checksum: str):
    parts = sorted(
        [p for p in os.listdir(GET_DIR)
         if p.startswith(original_name) and ".part" in p]
    )
    if not parts:
        logging.error(f"Не найдено ни одной части для файла {original_name}")
        return

    out_path = os.path.abspath(original_name)
    with open(out_path, "wb") as outf:
        for part in parts:
            part_path = os.path.join(GET_DIR, part)
            with open(part_path, "rb") as pf:
                shutil.copyfileobj(pf, outf)

    with open(out_path, "rb") as f:
        whole_sum = sha256_bytes(f.read())

    if whole_sum.lower() == expected_checksum.lower():
        logging.info(f"Файл успешно собран: {out_path} (checksum OK)")
    else:
        logging.error(
            f"Собранный файл {out_path} НЕ прошёл проверку контрольной суммы!\n"
            f"  Ожидалось: {expected_checksum}\n"
            f"  Получено : {whole_sum}"
        )

# ----------------------------------------------------------------------
def main():
    logging.info("=== Приёмник запущен ===")
    state = "WAIT_START"
    current_block = {}
    received_chunks = []

    while True:
        line = sys.stdin.readline()
        if not line:               # EOF
            break
        line = line.rstrip("\r\n")

        # ----------------- ОЖИДАНИЕ МАРКЕРОВ -----------------
        if state == "WAIT_START":
            m_block = BLOCK_START_RE.match(line)
            if m_block:
                current_block = {
                    "name":     m_block.group("name"),
                    "index":    int(m_block.group("index")),
                    "total":    int(m_block.group("total")),
                    "size":     int(m_block.group("size")),
                    "checksum": m_block.group("checksum"),
                }
                received_chunks = []
                state = "RECEIVING_BLOCK"
                logging.info(
                    f"Получаем блок {current_block['index']}/{current_block['total']} "
                    f"({current_block['name']})"
                )
                continue

            # Финальное сообщение о checksum всего файла
            m_fin = FILE_CHECKSUM_RE.match(line)
            if m_fin:
                fin_name = m_fin.group("name")
                fin_sum  = m_fin.group("checksum")
                logging.info(f"Получено сообщение о контрольной сумме: {fin_name}")
                assemble_file(fin_name, fin_sum)
                continue

            if FINISH_RE.match(line):
                logging.info("Получена команда завершения передачи. Выходим.")
                break
            # любые другие строки игнорируем
            continue

        # ----------------- ПОЛУЧЕНИЕ ДАННЫХ БЛОКА -----------------
        elif state == "RECEIVING_BLOCK":
            if BLOCK_END_RE.match(line):
                b64_data = "".join(received_chunks)
                try:
                    raw = base64.b64decode(b64_data.encode("ascii"))
                except Exception as exc:
                    logging.error(f"Base64‑ошибка в блоке {current_block['index']}: {exc}")
                    state = "WAIT_START"
                    continue

                # проверка контрольной суммы блока
                calc_sum = sha256_bytes(raw)
                if calc_sum != current_block["checksum"]:
                    logging.error(
                        f"Checksum mismatch block {current_block['index']} – "
                        f"expected {current_block['checksum']}, got {calc_sum}"
                    )
                else:
                    part_path = os.path.join(GET_DIR, current_block["name"])
                    with open(part_path, "wb") as pf:
                        pf.write(raw)
                    logging.info(f"Блок {current_block['index']} сохранён в {part_path}")

                # сброс
                state = "WAIT_START"
                current_block.clear()
                received_chunks.clear()
            else:
                received_chunks.append(line)

        else:
            logging.error(f"Неизвестное состояние: {state}")
            break

    logging.info("=== Приёмник завершил работу ===")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logging.info("\nПрервано пользователем (Ctrl+C).")
    except Exception as exc:
        logging.exception(f"Критическая ошибка: {exc}")

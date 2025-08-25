#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
type_file.py

Печатает содержимое текстового файла имитируя ввод с клавиатуры.
Сохраняет точные пробелы и переводы строк.

Требования:
    pip install pyautogui
"""

import sys
import time
from pathlib import Path

import pyautogui


# ------------------------------------------------------------
# Настройки (можно менять при запуске через аргументы)
# ------------------------------------------------------------
DEFAULT_DELAY = 10          # секунд ожидания перед началом печати
DEFAULT_INTERVAL = 0.02    # пауза между нажатиями клавиш (сек.)
DEFAULT_ENCODING = "utf-8"  # кодировка исходного файла


def print_help() -> None:
    """Вывод справки по использованию скрипта."""
    prog = Path(sys.argv[0]).name
    help_text = f"""
 usage: {prog} <path_to_txt> [delay] [interval]

   <path_to_txt>  – путь к текстовому файлу, который нужно "напечатать".
   delay          – (необязательно) задержка в секундах перед печатью.
                    По умолчанию = {DEFAULT_DELAY}.
   interval       – (необязательно) пауза между отдельными клавишами
                    (float, секунды). Чем больше значение — тем медленнее ввод.
                    По умолчанию = {DEFAULT_INTERVAL}.

 Пример:
    python {prog} my_text.txt 5 0.05

 ВАЖНО! Перед запуском переключитесь в окно, куда нужно «ввести» текст
 (например, открытый документ, чат, консоль и т.п.). 
 При необходимости можно добавить автоматический переход к окну – см.
 раздел «Дополнительные возможности» ниже.
"""
    print(help_text)


def main() -> None:
    # --------------------- разбор аргументов ---------------------
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print_help()
        return

    file_path = Path(sys.argv[1])
    if not file_path.is_file():
        print(f"❌ Ошибка: файл «{file_path}» не найден.", file=sys.stderr)
        sys.exit(1)

    # необязательные параметры
    delay = float(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_DELAY
    interval = float(sys.argv[3]) if len(sys.argv) > 3 else DEFAULT_INTERVAL

    # --------------------- читаем файл -------------------------
    try:
        with file_path.open("r", encoding=DEFAULT_ENCODING) as f:
            text = f.read()          # сохраняются все пробелы и \n
    except UnicodeDecodeError:
        print(f"❌ Ошибка: не удалось декодировать файл как {DEFAULT_ENCODING}. "
              "Попробуйте указать другую кодировку.", file=sys.stderr)
        sys.exit(1)

    # --------------------- подготовка pyautogui ----------------
    # Включаем «failsafe»: перемещение мыши в левый верхний угол отменит скрипт.
    pyautogui.FAILSAFE = True

    print("\n⚙️  Настройки:")
    print(f"   Файл            : {file_path}")
    print(f"   Задержка перед печатью: {delay} сек.")
    print(f"   Интервал между клавишами: {interval:.3f} сек.")
    print("\n🔔 Через 5 секунд скрипт начнёт ждать указанную задержку, "
          "после чего начнётся ввод.\n"
          "Переключитесь в нужное окно (например, документ, чат и т.п.).")
    time.sleep(5)               # небольшая «подготовка» перед таймером

    # --------------------- ожидание ---------------------------------
    print(f"⏳ Ожидаем {delay} сек. ...", flush=True)
    time.sleep(delay)

    # --------------------- печать ------------------------------------
    print("⌨️  Начинаем ввод текста…")
    try:
        pyautogui.write(text, interval=interval)   # сохраняет пробелы и \n
    except KeyboardInterrupt:
        print("\n❌ Ввод прерван пользователем (Ctrl+C).", file=sys.stderr)
        sys.exit(1)

    print("\n✅ Готово! Текст полностью введён.")


# ------------------------------------------------------------
# Дополнительные возможности (необязательно)
# ------------------------------------------------------------

def optional_focus_window():
    """
    Пример функции, которая автоматически переключает фокус на окно с
    заданным заголовком. Требуется дополнительно установить pygetwindow:
        pip install pygetwindow
    """
    import pygetwindow as gw

    target_title = "Блокнот"   # замените на часть названия нужного окна
    windows = [w for w in gw.getAllTitles() if target_title.lower() in w.lower()]
    if not windows:
        print(f"⚠️  Окно с заголовком, содержащим «{target_title}», не найдено.")
        return

    win = gw.getWindowsWithTitle(windows[0])[0]
    win.activate()
    time.sleep(0.5)   # небольшая пауза, пока окно активируется


if __name__ == "__main__":
    main()

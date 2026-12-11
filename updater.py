# -*- coding: utf-8 -*-
"""
Обновления «Складно»: проверка, скачивание с подтверждением и откат.

Работает одинаково на Windows, macOS и Linux: приложение читает latest.json
из публичного репозитория, сравнивает версии, по согласию пользователя
скачивает файл, проверяет SHA-256 и подменяет себя скриптом-заменщиком уже
после выхода. Предыдущая версия сохраняется как <файл>.prev — из неё можно
вернуться.

Android-клавиатура обновляется иначе: там APK и системный установщик.
"""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

ВЕРСИЯ = "1.1"

ИСТОЧНИК = ("https://raw.githubusercontent.com/FilCodeAI/skladno/main/"
            "release/latest.json")

ТАЙМАУТ = 8


def платформа():
    if sys.platform.startswith("win"):
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


def _версии(строка):
    части = []
    for кусок in str(строка).replace("-", ".").split("."):
        цифры = "".join(ch for ch in кусок if ch.isdigit())
        части.append(int(цифры) if цифры else 0)
    return tuple(части + [0, 0, 0])[:3]


def новее(чужая, своя=ВЕРСИЯ):
    return _версии(чужая) > _версии(своя)


def манифест(таймаут=ТАЙМАУТ):
    """Скачивает latest.json. None — если сети нет или файл битый."""
    try:
        запрос = urllib.request.Request(
            ИСТОЧНИК, headers={"User-Agent": "Skladno/" + ВЕРСИЯ})
        with urllib.request.urlopen(запрос, timeout=таймаут) as ответ:
            return json.loads(ответ.read().decode("utf-8"))
    except Exception:
        return None


def предложение(данные=None):
    """(версия, url, sha256, заметки) для этой платформы или None."""
    данные = данные if данные is not None else манифест()
    if not данные:
        return None
    версия = данные.get("version")
    файлы = данные.get("files") or {}
    свой = файлы.get(платформа())
    if not версия or not свой or not новее(версия):
        return None
    return (версия, свой.get("url"), свой.get("sha256"),
            данные.get("notes", ""))


def _sha256(путь):
    хеш = hashlib.sha256()
    with open(путь, "rb") as файл:
        for кусок in iter(lambda: файл.read(1024 * 256), b""):
            хеш.update(кусок)
    return хеш.hexdigest()


def скачать(url, куда, sha256=None, прогресс=None):
    """Скачивает файл и сверяет хеш. Возвращает True при успехе."""
    os.makedirs(os.path.dirname(куда), exist_ok=True)
    try:
        запрос = urllib.request.Request(
            url, headers={"User-Agent": "Skladno/" + ВЕРСИЯ})
        with urllib.request.urlopen(запрос, timeout=60) as ответ, \
                open(куда, "wb") as файл:
            всего = int(ответ.headers.get("Content-Length") or 0)
            прочитано = 0
            while True:
                кусок = ответ.read(1024 * 128)
                if not кусок:
                    break
                файл.write(кусок)
                прочитано += len(кусок)
                if прогресс and всего:
                    прогресс(прочитано, всего)
    except Exception:
        return False
    if sha256 and _sha256(куда).lower() != sha256.lower():
        try:
            os.remove(куда)
        except OSError:
            pass
        return False
    return True


def текущий_файл():
    """Что именно обновляем: exe на Windows, .app на macOS, бинарник на Linux."""
    if not getattr(sys, "frozen", False):
        return os.path.abspath(__file__)
    путь = os.path.abspath(sys.executable)
    if платформа() == "macos":
        # .../Skladno.app/Contents/MacOS/Skladno → .../Skladno.app
        for _ in range(3):
            путь = os.path.dirname(путь)
            if путь.endswith(".app"):
                return путь
    return путь


def _скрипт_замены():
    папка = os.path.join(tempfile.gettempdir(), "skladno-update")
    os.makedirs(папка, exist_ok=True)
    if платформа() == "windows":
        путь = os.path.join(папка, "swap.cmd")
        with open(путь, "w", encoding="utf-8", newline="\r\n") as файл:
            файл.write(
                "@echo off\r\n"
                "setlocal\r\n"
                "set TARGET=%~1\r\n"
                "set NEWFILE=%~2\r\n"
                "set PREV=%~3\r\n"
                "set PID=%~4\r\n"
                ":wait\r\n"
                "timeout /t 1 /nobreak >nul\r\n"
                "tasklist /FI \"PID eq %PID%\" 2>nul | find \"%PID%\" >nul\r\n"
                "if not errorlevel 1 goto wait\r\n"
                "if exist \"%TARGET%\" copy /Y \"%TARGET%\" \"%PREV%\" >nul\r\n"
                "move /Y \"%NEWFILE%\" \"%TARGET%\" >nul\r\n"
                "start \"\" \"%TARGET%\"\r\n"
                "del \"%~f0\"\r\n"
            )
        return путь
    путь = os.path.join(папка, "swap.sh")
    with open(путь, "w", encoding="utf-8", newline="\n") as файл:
        файл.write(
            "#!/bin/sh\n"
            "PID=$1\nTARGET=$2\nNEWFILE=$3\nPREV=$4\n"
            "while kill -0 \"$PID\" 2>/dev/null; do sleep 1; done\n"
            "if [ -e \"$TARGET\" ]; then rm -rf \"$PREV\"; "
            "cp -Rp \"$TARGET\" \"$PREV\" 2>/dev/null; fi\n"
            "rm -rf \"$TARGET\"\n"
            "mv \"$NEWFILE\" \"$TARGET\"\n"
            "if [ -d \"$TARGET\" ]; then open \"$TARGET\"; "
            "else \"$TARGET\" & fi\n"
        )
        os.chmod(путь, 0o755)
    return путь


def _запустить_замену(цель, новый, предыдущий):
    """Готовит замену после выхода приложения. Возвращает True."""
    скрипт = _скрипт_замены()
    наш_pid = os.getpid()
    try:
        if платформа() == "windows":
            subprocess.Popen(
                ["cmd", "/c", скрипт, цель, новый, предыдущий, str(наш_pid)],
                creationflags=0x00000008 | 0x00000200,   # DETACHED | NEW_GROUP
                close_fds=True,
            )
        else:
            subprocess.Popen(
                ["/bin/sh", скрипт, str(наш_pid), цель, новый, предыдущий],
                start_new_session=True,
                close_fds=True,
            )
    except Exception:
        return False
    return True


def установить(url, sha256=None, прогресс=None):
    """
    Скачивает новую версию в temp и ставит её на место текущей.
    Приложение после этого должно закрыться.
    """
    цель = текущий_файл()
    имя = os.path.basename(url) or "update.bin"
    куда = os.path.join(tempfile.gettempdir(), "skladno-update", имя)
    if not скачать(url, куда, sha256, прогресс):
        return False
    return _запустить_замену(цель, куда, цель + ".prev")


def есть_откат():
    return os.path.exists(текущий_файл() + ".prev")


def откатить():
    """Возвращает предыдущую версию на место текущей."""
    цель = текущий_файл()
    прошлый = цель + ".prev"
    if not os.path.exists(прошлый):
        return False
    резерв = цель + ".failed"
    return _запустить_замену(цель, прошлый, резерв)

"""
Проект 1 — «Сервис заметок».

Docker-версия. Отличия от версии для Apache:
  * адрес, порт и пути берутся из переменных окружения;
  * заметки читаются из файла НА КАЖДОМ запросе, поэтому правка файла
    на хосте через bind mount сразу видна в ответе;
  * счётчик заходов пишется в STATE_DIR — в docker compose это named volume,
    который переживает пересоздание контейнера.
"""

import os
import socket
from pathlib import Path

from flask import Flask, Response

app = Flask(__name__)

# 127.0.0.1 — приложение слушает только сам контейнер (его loopback).
# Внутри контейнера это НЕ хост-машина! Чтобы до приложения дошли прокси
# или опубликованный порт, нужен HOST=0.0.0.0.
HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", "8000"))

DATA_FILE = Path(os.getenv("DATA_FILE", "data/notes.txt"))
STATE_DIR = Path(os.getenv("STATE_DIR", "state"))


def text(body: str, status: int = 200) -> Response:
    return Response(body, status=status, mimetype="text/plain")


def read_notes() -> dict[str, str]:
    """Читает файл заметок формата `id=текст` при каждом запросе."""
    notes: dict[str, str] = {}
    if not DATA_FILE.exists():
        return notes
    # utf-8-sig — чтобы не спотыкаться о BOM, который иногда добавляет Блокнот.
    for line in DATA_FILE.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        notes[key.strip()] = value.strip()
    return notes


def bump_visits() -> int:
    """Увеличивает счётчик в STATE_DIR и возвращает новое значение."""
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    counter = STATE_DIR / "visits.txt"
    try:
        current = int(counter.read_text(encoding="utf-8").strip() or "0")
    except (OSError, ValueError):
        current = 0
    current += 1
    counter.write_text(str(current), encoding="utf-8")
    return current


@app.get("/")
def index() -> Response:
    count = len(read_notes())
    visits = bump_visits()
    return text(
        "APP-1: сервис заметок (Docker)\n"
        f"контейнер: {socket.gethostname()}\n"
        f"порт: {PORT}, заметок в файле: {count}\n"
        f"заходов на главную: {visits}\n\n"
        "Доступные адреса:\n"
        "  /api/ping         - проверка живости\n"
        "  /api/notes        - все заметки\n"
        "  /api/note/<id>    - заметка по номеру\n"
        "  /api/visits       - счётчик заходов\n"
        "  /api/info         - переменные окружения\n"
    )


@app.get("/api/ping")
def ping() -> Response:
    return text("pong from app-1")


@app.get("/api/notes")
def notes() -> Response:
    items = read_notes()
    if not items:
        return text(f"Файл {DATA_FILE} пуст или не найден", status=404)
    return text("\n".join(f"{key}: {value}" for key, value in items.items()))


@app.get("/api/note/<note_id>")
def note(note_id: str) -> Response:
    items = read_notes()
    if note_id not in items:
        available = ", ".join(items) if items else "ни одной"
        return text(f"Заметки {note_id} нет. Есть: {available}", status=404)
    return text(items[note_id])


@app.get("/api/visits")
def visits() -> Response:
    counter = STATE_DIR / "visits.txt"
    try:
        value = counter.read_text(encoding="utf-8").strip()
    except OSError:
        value = "0"
    return text(value or "0")


@app.get("/api/info")
def info() -> Response:
    return text(
        "app=app-1\n"
        f"hostname={socket.gethostname()}\n"
        f"host={HOST}\n"
        f"port={PORT}\n"
        f"data_file={DATA_FILE}\n"
        f"state_dir={STATE_DIR}\n"
    )


if __name__ == "__main__":
    # debug=True не включаем: в контейнере он не нужен, а автоперезапуск
    # мешает аккуратно останавливать контейнер.
    app.run(host=HOST, port=PORT, debug=False)

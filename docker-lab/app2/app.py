"""
Проект 2 — «Сервис цитат».

Docker-версия. Адрес, порт и путь к файлу цитат берутся из переменных
окружения. Цитаты читаются из файла при каждом запросе — поэтому правка
файла на хосте через bind mount видна сразу, без перезапуска.
"""

import os
import socket
from datetime import datetime
from pathlib import Path

from flask import Flask, Response

app = Flask(__name__)

# См. комментарий в app1: внутри контейнера 127.0.0.1 — это сам контейнер.
HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", "8000"))

DATA_FILE = Path(os.getenv("DATA_FILE", "data/quotes.txt"))


def text(body: str, status: int = 200) -> Response:
    return Response(body, status=status, mimetype="text/plain")


def read_quotes() -> list[str]:
    """Читает файл цитат: одна цитата на строку, `#` — комментарий."""
    if not DATA_FILE.exists():
        return []
    quotes: list[str] = []
    for line in DATA_FILE.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            quotes.append(line)
    return quotes


@app.get("/")
def index() -> Response:
    quotes = read_quotes()
    return text(
        "APP-2: сервис цитат (Docker)\n"
        f"контейнер: {socket.gethostname()}\n"
        f"порт: {PORT}, цитат в файле: {len(quotes)}\n\n"
        "Доступные адреса:\n"
        "  /api/ping         - проверка живости\n"
        "  /api/quotes       - все цитаты\n"
        "  /api/quote/<n>    - цитата по номеру (с 0)\n"
        "  /api/random       - цитата по секунде\n"
        "  /api/info         - переменные окружения\n"
    )


@app.get("/api/ping")
def ping() -> Response:
    return text("pong from app-2")


@app.get("/api/quotes")
def quotes() -> Response:
    items = read_quotes()
    if not items:
        return text(f"Файл {DATA_FILE} пуст или не найден", status=404)
    return text("\n".join(f"{i}: {q}" for i, q in enumerate(items)))


@app.get("/api/quote/<int:index>")
def quote(index: int) -> Response:
    items = read_quotes()
    if not 0 <= index < len(items):
        if not items:
            return text(f"Файл {DATA_FILE} пуст или не найден", status=404)
        return text(f"Цитаты {index} нет. Есть номера: 0..{len(items) - 1}", status=404)
    return text(items[index])


@app.get("/api/random")
def random_quote() -> Response:
    items = read_quotes()
    if not items:
        return text(f"Файл {DATA_FILE} пуст или не найден", status=404)
    return text(items[datetime.now().second % len(items)])


@app.get("/api/info")
def info() -> Response:
    return text(
        "app=app-2\n"
        f"hostname={socket.gethostname()}\n"
        f"host={HOST}\n"
        f"port={PORT}\n"
        f"data_file={DATA_FILE}\n"
    )


if __name__ == "__main__":
    app.run(host=HOST, port=PORT, debug=False)

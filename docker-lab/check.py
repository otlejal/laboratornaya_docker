"""
Быстрая самопроверка лабораторной.

Запуск из папки docker-lab:
    python check.py

Если прокси поднят на другом порту:
    PowerShell:  $env:BASE_URL="http://localhost:8081"; python check.py
    bash:        BASE_URL=http://localhost:8081 python check.py
"""

import os
import sys
import urllib.error
import urllib.request

BASE = os.getenv("BASE_URL", "http://localhost:8080").rstrip("/")

# Не ходим через системный прокси: localhost должен проверяться напрямую.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

CHECKS = [
    ("Прокси отвечает", "/", "/app1/"),
    ("app1 жив", "/app1/api/ping", "pong from app-1"),
    ("app2 жив", "/app2/api/ping", "pong from app-2"),
    ("app1 читает файл заметок", "/app1/api/notes", ":"),
    ("app2 читает файл цитат", "/app2/api/quotes", "0:"),
    ("app1 слушает 0.0.0.0", "/app1/api/info", "host=0.0.0.0"),
    ("app2 слушает 8000", "/app2/api/info", "port=8000"),
]


def get(path):
    try:
        with OPENER.open(BASE + path, timeout=4) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", "replace")
    except Exception as error:  # noqa: BLE001 - для лабы важнее показать текст ошибки
        return None, str(error)


def main() -> int:
    print(f"Проверяю {BASE}\n")
    failed = 0

    for name, path, expected in CHECKS:
        status, body = get(path)
        ok = status == 200 and expected in body
        print(f"[{'PASS' if ok else 'FAIL'}] {name}  ({path})")
        if not ok:
            failed += 1
            print(f"       status={status}, body={body[:200]!r}")

    status, body = get("/app1/api/visits")
    ok = status == 200 and body.strip().isdigit()
    print(f"[{'PASS' if ok else 'FAIL'}] счётчик посещений доступен  (/app1/api/visits)")
    if not ok:
        failed += 1
        print(f"       status={status}, body={body[:200]!r}")

    print()
    if failed:
        print(f"Провалено проверок: {failed}.")
        print("Смотри: docker compose ps, docker compose logs, docker compose config.")
        return 1

    print("Всё работает.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

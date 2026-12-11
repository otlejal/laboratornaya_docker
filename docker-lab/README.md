# docker-lab — стартовая версия

Это начальное состояние проекта. Готовых `Dockerfile`, `compose.yaml` и
`proxy/default.conf` здесь нет: их нужно создать по шагам из `LAB.md`.

## Что уже есть

| Файл | Назначение |
|---|---|
| `app1/app.py` | сервис заметок, читает `data/notes.txt` |
| `app1/data/notes.txt` | заметки, примонтируются в контейнер |
| `app2/app.py` | сервис цитат, читает `data/quotes.txt` |
| `app2/data/quotes.txt` | цитаты, примонтируются в контейнер |
| `check.py` | самопроверка эндпоинтов после сборки |
| `LAB.md` | полный гайд на 2 пары |
| `TEACHER.md` | конспект преподавателя |

## Что нужно создать самому

| Файл | Шаг в `LAB.md` |
|---|---|
| `app1/Dockerfile` | 1.5 |
| `app2/Dockerfile` | 1.8 |
| `compose.yaml` | 2.2 |
| `proxy/default.conf` | 2.3 |

## После выполнения шагов

```powershell
docker compose up -d --build
docker compose ps
curl.exe -s http://localhost:8080/app1/api/ping
python check.py
```

Подробности, ожидаемые ответы и разбор ошибок — в `LAB.md`.

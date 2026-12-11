# laboratornaya_docker

Стартовая версия лабораторной по Docker и Docker Compose.

В репозитории лежит **только исходный проект**: два Flask-сервиса, их данные,
гайд и скрипт самопроверки. Файлов `Dockerfile`, `compose.yaml` и
`proxy/default.conf` здесь нет — их нужно создать самостоятельно по шагам
из гайда.

## Что внутри

```
docker-lab/
├── LAB.md              <- пошаговый гайд на 2 пары
├── TEACHER.md          <- конспект преподавателя
├── README.md
├── check.py            <- самопроверка после сборки
├── app1/               <- сервис заметок: app.py, data/notes.txt
├── app2/               <- сервис цитат: app.py, data/quotes.txt
└── proxy/              <- пустая папка под конфиг nginx
```

## Порядок работы

1. Клонировать репозиторий:

```bash
git clone https://github.com/otlejal/laboratornaya_docker.git
cd laboratornaya_docker/docker-lab
```

2. Открыть `LAB.md` и идти по шагам.
3. **Пара 1:** создать `app1/Dockerfile`, собрать и запустить контейнер,
   затем сделать `app2/Dockerfile` самостоятельно.
4. **Пара 2:** создать `compose.yaml` и `proxy/default.conf`, поднять стек,
   проверить bind mount и named volume.
5. После выполнения шагов проверить:

```bash
docker compose up -d --build
python check.py
```

## Документация

* [Гайд студента](docker-lab/LAB.md) — все команды и код файлов.
* [Конспект преподавателя](docker-lab/TEACHER.md) — подготовка, тайминг,
  ответы, типовые ошибки.
* [README лабы](docker-lab/README.md) — что уже есть и что нужно создать.

## Что должно получиться

| Механизм | Результат |
|---|---|
| Dockerfile | образы `app1` и `app2` |
| Compose | три сервиса: `app1`, `app2`, `proxy` |
| nginx | `/app1/` и `/app2/` на `localhost:8080` |
| bind mount | правка `notes.txt` на диске сразу видна в API |
| named volume | счётчик переживает `docker compose down` |

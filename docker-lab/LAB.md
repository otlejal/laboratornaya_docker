# Лабораторная работа. Docker и Docker Compose

**Тема:** контейнеризация двух Flask-сервисов, reverse-proxy, volumes.
**Объём:** 2 пары (4 академических часа).
**Стек:** Docker Desktop / Docker Engine, Python 3.12, Flask, nginx, Docker Compose v2.

---

## 0. Что делаем и что сдаём

У нас есть два маленьких Flask-сервиса из прошлой лабы:

| Сервис | Что отдаёт | Порт внутри контейнера |
|---|---|---|
| `app1` | заметки (`/api/note/<id>`) | 8000 |
| `app2` | цитаты (`/api/quote/<n>`) | 8000 |

В прошлой лабе они запускались как демоны, а Apache проксировал на них запросы.
Теперь то же самое, но «по-взрослому»: каждый сервис — в своём контейнере,
nginx — в третьем контейнере, всё поднимается одной командой `docker compose up`.

### Что должно получиться

```
                     браузер / curl
                           |
                           v
                 http://localhost:8080
                           |
                  [ proxy: nginx :80 ]
                      /            \
                     v              v
            [ app1 :8000 ]     [ app2 :8000 ]
               заметки             цитаты
                  |
                  v
        named volume app1_state
             (счётчик заходов)
     ^
     |  bind mount с хоста:
     |  ./app1/data/notes.txt
     |  ./app2/data/quotes.txt
     |  код приложений
     |  конфиг nginx
```

### Что сдать в конце второй пары

1. Вывод `docker compose ps` — все три контейнера `Up`.
2. Три ответа `curl`: `localhost:8080/`, `/app1/api/ping`, `/app2/api/ping`.
3. **Живую демонстрацию:** правишь `app1/data/notes.txt` на диске — ответ
   `/app1/api/note/<id>` меняется **без перезапуска**.
4. Вывод `/app1/api/visits` до `docker compose down` и после `docker compose up`
   (число должно сохраниться).
5. Ответы на 3 контрольных вопроса от преподавателя.

> **Это стартовая версия проекта.** В репозитории нет `Dockerfile`,
> `compose.yaml` и `proxy/default.conf` — ты создаёшь их сам по шагам ниже.
> Все нужные куски кода есть в этом гайде.

### Договоримся о командах

* Команды даны для **Windows PowerShell**. На Linux/macOS те же команды,
  только вместо `curl.exe` пиши `curl`.
* В PowerShell `curl` — это псевдоним другой команды, поэтому используем
  **`curl.exe`** (так честнее).
* Нужен **Docker Compose v2** — команда `docker compose` (через пробел),
  а не старый `docker-compose` (через дефис).
* Все команды выполняются **из папки `docker-lab`** (там, где лежит
  `compose.yaml`).

---

## 1. Минимум теории, без которого не взлетит

| Слово | Смысл | Бытовой аналог |
|---|---|---|
| **Образ (image)** | Замороженный шаблон: ОС + Python + код + зависимости | Чертёж или установочный диск |
| **Контейнер** | Запущенный образ. Живой процесс со своей файловой системой и сетью | Дом, построенный по чертежу |
| **Dockerfile** | Текстовый рецепт, как собрать образ | Инструкция к конструктору |
| **Volume / том** | Хранилище данных вне контейнера | Съёмный диск |
| **Compose** | Файл, где описаны сразу все контейнеры и их связи | Проект дома целиком, а не по комнате |
| **Проброс порта** | `-p 8080:80` = «порт 8080 на хосте → порт 80 в контейнере» | Дверь с улицы в комнату |

Три идеи, на которых держится вся лаба:

1. **Образ неизменен, контейнер одноразовый.** Удалил контейнер — всё, что он
   писал внутри себя, исчезло. Поэтому данные выносят в volume.
2. **У контейнера своя сеть.** `127.0.0.1` внутри контейнера — это сам
   контейнер, а не твой компьютер. Поэтому приложение должно слушать
   `0.0.0.0`, а соседние контейнеры обращаются друг к другу **по имени
   сервиса** (`app1`, `app2`).
3. **Код и данные можно примонтировать с хоста.** Это и есть «поменял файл
   на диске — приложение увидело».

---

# ПАРА 1. Контейнеры и Dockerfile

**Цель пары:** понять образ и контейнер, собрать свои образы для `app1` и
`app2`, запустить их и починить классическую ошибку с `127.0.0.1`.

## 1.1. Проверяем окружение

```powershell
docker --version
docker compose version
docker info
```

Ожидаемо:

```
Docker version 27.x.x, build ...
Docker Compose version v2.x.x
```

`docker info` выдаёт много текста — главное, чтобы в конце не было ошибки
`Cannot connect to the Docker daemon`.

> **Если `docker` не найден или daemon не отвечает:** запусти **Docker Desktop**
> и подожди, пока значок кита в трее перестанет крутиться. На Linux:
> `sudo systemctl start docker`.
>
> **Если Docker вообще не установлен:** Windows/macOS — Docker Desktop
> (нужна виртуализация в BIOS и WSL 2 на Windows); Linux — Docker Engine +
> плагин compose. В компьютерном классе это должно быть сделано заранее.

Проверь, что порт `8080` свободен (его займёт прокси):

```powershell
netstat -ano | findstr :8080
```

Пусто — отлично. Если что-то вывелось — закрой программу или поменяй порт
в `compose.yaml` (`PROXY_PORT`).

## 1.2. Первый контейнер: hello-world

```powershell
docker run hello-world
```

Что произошло:

1. Docker не нашёл образ `hello-world` локально → скачал с Docker Hub.
2. Создал контейнер и выполнил его.
3. Контейнер завершился, но остался в списке остановленных.

```powershell
docker ps        # только запущенные
docker ps -a     # все, включая остановленные
```

## 1.3. Контейнер с nginx: порты, логи, вход внутрь

```powershell
docker run -d --name web -p 8080:80 nginx:1.27-alpine
```

Разбор:

* `-d` — в фоне (detached);
* `--name web` — имя контейнера, чтобы не писать ID;
* `-p 8080:80` — порт 8080 на хосте → порт 80 внутри контейнера.

```powershell
docker ps
curl.exe http://localhost:8080
```

Должен прийти HTML со словами `Welcome to nginx!`. Можно открыть в браузере
<http://localhost:8080>.

```powershell
docker logs web
docker exec -it web sh
```

Внутри контейнера:

```sh
ls /usr/share/nginx/html
cat /etc/nginx/conf.d/default.conf
exit
```

Это **другая файловая система**, не твоя. Ты только что зашёл в неё как в
маленький Linux.

Остановить и удалить:

```powershell
docker stop web
docker rm web
docker ps -a
```

> `docker stop` не удаляет контейнер, а только останавливает. Удаление —
> отдельная команда `docker rm`. Сначала `stop`, потом `rm` (или сразу `rm -f`).

**Чекпоинт 1:** страница nginx открылась, `docker ps` показывает `web`,
после `docker rm` контейнера нет.

## 1.4. Смотрим приложение, которое будем контейнеризовать

Открой `app1/app.py` и найди три вещи:

1. **Настройки из окружения** — `HOST`, `PORT`, `DATA_FILE`, `STATE_DIR`.
   Значит, поведение можно менять, не трогая код.
2. **`read_notes()` вызывается на каждом запросе** — файл перечитывается
   постоянно, а не один раз при старте.
3. **`bump_visits()`** — счётчик пишется в `STATE_DIR`.

Проверить приложение без Docker можно так (необязательно):

```powershell
cd app1
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Но на паре мы этого делать не будем — сразу в Docker. Закрой приложение
(`Ctrl+C`), если запускал, и вернись в папку `docker-lab`.

## 1.5. Пишем Dockerfile для app1

Создай файл `app1/Dockerfile` (без расширения) такого содержания:

```dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATA_FILE=/data/notes.txt

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
COPY data /data

EXPOSE 8000

CMD ["python", "app.py"]
```

Что делает каждая строка:

| Инструкция | Что делает |
|---|---|
| `FROM python:3.12-slim` | Берём готовый образ с Python 3.12. `slim` — без лишних пакетов, меньше размер |
| `ENV ...` | Переменные окружения внутри образа. `PYTHONUNBUFFERED=1` нужен, чтобы логи сразу попадали в `docker logs` |
| `WORKDIR /app` | Создаёт папку `/app` и делает её текущей |
| `COPY requirements.txt .` | Копирует **только** список зависимостей |
| `RUN pip install ...` | Ставит Flask. Это отдельный слой |
| `COPY app.py .` | Копирует код |
| `COPY data /data` | Кладёт данные по умолчанию (в compose их перекроет bind mount) |
| `EXPOSE 8000` | Документация: «приложение слушает 8000». Порт наружу **не** открывает |
| `CMD ["python", "app.py"]` | Что выполнить при старте контейнера |

**Почему `requirements.txt` копируется отдельно, а `app.py` — позже?**
Docker кэширует каждый слой. Пока `requirements.txt` не изменился, `pip install`
не выполняется заново. Если поменять только код — пересборка занимает секунды.
Если положить всё одной командой `COPY . .`, любая правка кода будет заново
тянуть зависимости.

Создай ещё `app1/.dockerignore`:

```
__pycache__/
*.pyc
.venv/
state/
```

Это «мусор», который не должен попадать в образ.

## 1.6. Собираем образ

Из папки `docker-lab`:

```powershell
docker build -t app1:dev ./app1
```

* `-t app1:dev` — имя и тег образа;
* `./app1` — папка с Dockerfile (контекст сборки).

В конце должно быть что-то вроде:

```
 => exporting to image
 => => naming to docker.io/library/app1:dev
```

Проверь:

```powershell
docker images
```

`app1:dev` в списке. Размер — сотни мегабайт, это нормально: внутри Python.

## 1.7. Запускаем и ловим главную ловушку

Запустим **как есть**, без переменной `HOST`:

```powershell
docker run -d --name app1 -p 8081:8000 app1:dev
docker logs app1
```

В логах увидишь:

```
 * Running on http://127.0.0.1:8000
```

Теперь стучимся:

```powershell
curl.exe -v http://localhost:8081/api/ping
```

Ожидаемо — **ошибка**:

```
curl: (52) Empty reply from server
```

или `Connection reset by peer`. Почему?

```
Хост Windows                         Контейнер app1
127.0.0.1:8081  ---docker proxy--->  eth0 172.x.x.x:8000   <-- сюда стучится Docker
                                     loopback 127.0.0.1:8000 <-- а Flask слушает ТОЛЬКО здесь
```

Flask послушался `127.0.0.1` — то есть **сам контейнер**. Docker же приходит
на сетевой интерфейс контейнера (`eth0`), а там никто не слушает.

`127.0.0.1` внутри контейнера — это **не** твой компьютер. Это как квартира:
`localhost` — «у меня в квартире», а не «в соседней».

Лечится переменной `HOST=0.0.0.0` («слушать на всех интерфейсах»).
Пересоздаём контейнер:

```powershell
docker rm -f app1
docker run -d --name app1 -e HOST=0.0.0.0 -p 8081:8000 app1:dev
docker logs app1
```

Теперь в логах:

```
 * Running on all addresses (0.0.0.0)
 * Running on http://127.0.0.1:8000
 * Running on http://172.x.x.x:8000
```

Проверяем:

```powershell
curl.exe -s http://localhost:8081/api/ping
```

```
pong from app-1
```

Отлично. Дальше смотрим остальное:

```powershell
curl.exe -s http://localhost:8081/
curl.exe -s http://localhost:8081/api/note/2
curl.exe -s http://localhost:8081/api/notes
curl.exe -s http://localhost:8081/api/visits
curl.exe -s http://localhost:8081/api/info
```

`/api/info` покажет `hostname` — сравни его с `docker ps` (первые 12 символов
ID контейнера). Это одно и то же: у каждого контейнера своё имя хоста.

Зайди внутрь и посмотри, что реально лежит в контейнере:

```powershell
docker exec -it app1 sh
```

```sh
ls /app
cat /data/notes.txt
env | grep -E "HOST|PORT|DATA_FILE|STATE_DIR"
exit
```

**Чекпоинт 2:** `/api/ping` отвечает `pong from app-1`, `/api/note/2` отдаёт
`Сдать лабу по Docker`.

## 1.8. app2 — самостоятельно

Сделай то же самое для `app2`. Отличия маленькие:

* файл данных называется `quotes.txt` (а не `notes.txt`);
* счётчика и `STATE_DIR` у app2 нет;
* образ назови `app2:dev`, контейнер — `app2`, порт хоста — `8082`.

Порядок:

1. Создай `app2/Dockerfile` по образцу (поменяй `DATA_FILE` на `/data/quotes.txt`).
2. Создай `app2/.dockerignore`.
3. Собери: `docker build -t app2:dev ./app2`.
4. Запусти: `docker run -d --name app2 -e HOST=0.0.0.0 -p 8082:8000 app2:dev`.
5. Проверь: `curl.exe -s http://localhost:8082/api/ping` → `pong from app-2`,
   `curl.exe -s http://localhost:8082/api/quote/1` → вторая цитата.

> Оба контейнера слушают **один и тот же** порт 8000 внутри себя — и это не
> конфликт. У каждого контейнера своя сеть, свои порты. Наружу они выходят
> на разных портах хоста: 8081 и 8082.

**Чекпоинт 3:** оба контейнера работают одновременно, оба отвечают.

## 1.9. Слои и кэш (быстрый эксперимент)

1. Поменяй в `app1/app.py` любую строку, например добавь слово в заголовок
   `APP-1: сервис заметок (Docker)`. Сохрани.
2. Пересобери:

```powershell
docker build -t app1:dev ./app1
```

Обрати внимание: шаг `RUN pip install ...` помечен `CACHED` — зависимости
не ставились заново, потому что `requirements.txt` не менялся.
3. Теперь добавь комментарий в `app1/requirements.txt` и пересобери снова.
   `pip install` выполнится заново: слой с зависимостями «сломался».

**Чекпоинт 4:** можешь объяснить, почему правка кода не заставляет заново
ставить Flask.

## 1.10. Убираемся перед второй парой

```powershell
docker rm -f app1 app2
docker rmi app1:dev app2:dev
docker ps -a
```

Образ `nginx:1.27-alpine` не удаляй — он понадобится.

### Итог первой пары

Ты умеешь:

* запускать готовые контейнеры и пробрасывать порты;
* смотреть логи и заходить внутрь;
* писать Dockerfile и собирать свой образ;
* понимать, почему в контейнере нужен `0.0.0.0`.

**Домашка:** прочитай про `docker compose` (зачем нужен, что такое сервис),
и ответь себе: почему вручную запускать три контейнера с кучей `-e` и `-p` —
неудобно.

---

# ПАРА 2. Docker Compose, сеть и volumes

**Цель пары:** описать весь стек одним файлом, поднять его одной командой,
настроить прокси и добиться, чтобы правка файла на диске сразу влияла на
приложение, а данные переживали пересоздание контейнера.

## 2.1. Зачем Compose

В первой паре на каждый контейнер была своя простыня:

```powershell
docker run -d --name app1 -e HOST=0.0.0.0 -p 8081:8000 app1:dev
docker run -d --name app2 -e HOST=0.0.0.0 -p 8082:8000 app2:dev
docker run -d --name proxy -p 8080:80 nginx:...
```

Проблемы:

* команды надо помнить и повторять;
* контейнеры не знают друг о друге (нет общей сети);
* нет volumes;
* «а как это поднять на другой машине?» — пересказывать команды.

Compose заменяет всё это одним файлом `compose.yaml` и командами
`docker compose up/down`.

| Вручную | В compose |
|---|---|
| `docker run --name app1 ...` | сервис `app1:` |
| `-p 8080:80` | `ports: ["8080:80"]` |
| `-e HOST=0.0.0.0` | `environment: HOST: "0.0.0.0"` |
| `-v ./app1/data:/data` | `volumes: - ./app1/data:/data` |
| общая сеть | `networks: [backend]` + DNS по имени сервиса |

Структура проекта:

```
docker-lab/
├── compose.yaml          <- создашь на шаге 2.2
├── app1/
│   ├── Dockerfile        <- создашь на шаге 1.5
│   ├── app.py
│   └── data/notes.txt
├── app2/
│   ├── Dockerfile        <- создашь на шаге 1.8
│   ├── app.py
│   └── data/quotes.txt
└── proxy/
    └── default.conf      <- создашь на шаге 2.3
```

В стартовой версии репозитория этих четырёх файлов ещё нет.

## 2.2. Пишем compose.yaml

Создай в папке `docker-lab` файл `compose.yaml`:

```yaml
name: flask-lab

services:
  app1:
    build: ./app1
    image: flask-lab/app1:1.0
    environment:
      HOST: "0.0.0.0"
      PORT: "8000"
      DATA_FILE: /data/notes.txt
      STATE_DIR: /var/lib/app1
    volumes:
      - ./app1:/app:ro
      - ./app1/data:/data:ro
      - app1_state:/var/lib/app1
    restart: unless-stopped
    networks:
      - backend

  app2:
    build: ./app2
    image: flask-lab/app2:1.0
    environment:
      HOST: "0.0.0.0"
      PORT: "8000"
      DATA_FILE: /data/quotes.txt
    volumes:
      - ./app2:/app:ro
      - ./app2/data:/data:ro
    restart: unless-stopped
    networks:
      - backend

  proxy:
    image: nginx:1.27-alpine
    ports:
      - "${PROXY_PORT:-8080}:80"
    volumes:
      - ./proxy:/etc/nginx/conf.d:ro
    depends_on:
      - app1
      - app2
    restart: unless-stopped
    networks:
      - backend

networks:
  backend:
    driver: bridge

volumes:
  app1_state:
```

Разбираем по блокам:

* **`name: flask-lab`** — имя проекта. От него зависят имена контейнеров
  (`flask-lab-app1-1`), сети (`flask-lab_backend`) и тома
  (`flask-lab_app1_state`). Если эту строку убрать, имя возьмётся из названия
  папки.
* **`build: ./app1`** — собрать образ из `app1/Dockerfile`.
  **`image: ...`** — под каким именем его сохранить.
* **`environment`** — те же `-e`, что были в `docker run`. `HOST=0.0.0.0`
  обязателен, иначе получим ошибку из шага 1.7.
* **`volumes`** — три вида монтирования:
  * `./app1:/app:ro` — папка с кодом с хоста. `ro` = read-only: контейнер
    не может менять файлы, только читать;
  * `./app1/data:/data:ro` — данные. Стрелка «папка на хосте → папка в
    контейнере»;
  * `app1_state:/var/lib/app1` — **именованный том** (named volume). Не
    привязан к папке проекта, живёт внутри Docker.
* **`ports`** — опубликован только у прокси. Приложения наружу не смотрят:
  к ним ходит только nginx по внутренней сети.
* **`networks: [backend]`** — все три сервиса в одной сети. Внутри неё
  `app1`, `app2`, `proxy` — это **DNS-имена**. Поэтому в конфиге nginx можно
  писать `http://app1:8000`, и это работает.
* **`depends_on`** — сначала запустить app1/app2, потом proxy. Это не
  «дождаться готовности», а только порядок запуска (про healthcheck — см.
  приложение В).
* **`restart: unless-stopped`** — если контейнер упал, Docker поднимет его
  сам. Аналог автозапуска демона из прошлой лабы.

Проверь, что YAML корректный и переменные подставились:

```powershell
docker compose config
```

Команда ничего не запускает, только показывает итоговый конфиг. Если в файле
опечатка — она скажет, где.

## 2.3. Конфиг nginx

Создай `proxy/default.conf` (папка `proxy` уже есть, в ней лежит `.gitkeep`).
Вставь код:

```nginx
server {
    listen 80;
    server_name _;

    charset utf-8;
    default_type text/plain;

    location = / {
        return 200 "Docker lab: reverse proxy is working\n\n/app1/  -> notes service (app1)\n/app2/  -> quotes service (app2)\n";
    }

    location = /app1 { return 301 /app1/; }
    location = /app2 { return 301 /app2/; }

    location /app1/ {
        proxy_pass http://app1:8000/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    location /app2/ {
        proxy_pass http://app2:8000/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

Если ты делал прошлую лабу на Apache, вот соответствие:

| Apache | nginx |
|---|---|
| `ProxyPass /app1/ http://127.0.0.1:5001/` | `proxy_pass http://app1:8000/;` |
| `ProxyPassReverse /app1/ ...` | не нужен |
| `ServerName app1.localhost` | `location /app1/` (или `server_name`) |
| `Listen 80` | `listen 80;` |
| `ErrorLog` | `docker compose logs proxy` |

Главное правило то же, что и в Apache: **завершающий слеш в `proxy_pass`
обязателен**. С ним nginx срезает префикс `/app1/` и отправляет в Flask
обычный `/api/ping`. Без слеша Flask получит `/app1/api/ping` и ответит 404.

## 2.4. Поднимаем стек

Из папки `docker-lab`:

```powershell
docker compose up -d --build
```

* `up` — создать и запустить всё, что описано;
* `-d` — в фоне;
* `--build` — пересобрать образы (первый раз обязателен).

Ожидаемый вывод (порядок и галочки могут отличаться):

```
[+] Building ...
[+] Running 5/5
 ✔ Network flask-lab_backend      Created
 ✔ Volume "flask-lab_app1_state"  Created
 ✔ Container flask-lab-app2-1     Started
 ✔ Container flask-lab-app1-1     Started
 ✔ Container flask-lab-proxy-1    Started
```

Проверяем:

```powershell
docker compose ps
```

```
NAME                IMAGE                  SERVICE   STATUS          PORTS
flask-lab-app1-1    flask-lab/app1:1.0     app1      Up 10 seconds   8000/tcp
flask-lab-app2-1    flask-lab/app2:1.0     app2      Up 10 seconds   8000/tcp
flask-lab-proxy-1   nginx:1.27-alpine      proxy     Up 10 seconds   0.0.0.0:8080->80/tcp
```

Три контейнера `Up`, у прокси порт `8080->80`.

> Если самый первый запрос вернул `502 Bad Gateway` — подожди 2–3 секунды и
> повтори. `depends_on` ждёт запуска контейнера, а не готовности Flask.
> Если `502` не проходит — смотри `docker compose logs app1`.

Теперь проверяем через прокси:

```powershell
curl.exe -s http://localhost:8080/
curl.exe -s http://localhost:8080/app1/api/ping
curl.exe -s http://localhost:8080/app2/api/ping
curl.exe -s http://localhost:8080/app1/api/note/2
curl.exe -s http://localhost:8080/app2/api/quote/1
```

Ожидаемо:

```
Docker lab: reverse proxy is working

/app1/  -> notes service (app1)
/app2/  -> quotes service (app2)
```

```
pong from app-1
```

```
pong from app-2
```

```
Сдать лабу по Docker
```

```
Сначала прочитай логи, потом меняй конфиг.
```

> **Если `localhost` не отвечает, а `127.0.0.1` отвечает** — на Windows
> `localhost` иногда резолвится в IPv6 (`::1`). Используй
> `http://127.0.0.1:8080/...`.

**Чекпоинт 5:** все пять `curl` дали правильный ответ, `docker compose ps`
показывает три `Up`.

### Если не работает: быстрая диагностика

| Что видишь | Куда смотреть |
|---|---|
| `502 Bad Gateway` | приложение не запустилось или слушает не `0.0.0.0`: `docker compose ps`, `docker compose logs app1` |
| `404` на `/app1/...` | нет слеша в `proxy_pass` или лишний/недостающий слеш в `location` |
| `curl: (7) Failed to connect` | прокси не поднялся или порт другой: `docker compose ps` |
| `502`, но `app1` в статусе `Restarting` | приложение падает: `docker compose logs app1` |
| страница nginx по умолчанию | конфиг не примонтирован: проверь `volumes` у proxy и `docker compose logs proxy` |

Проверить связь «изнутри», как будто ты nginx:

```powershell
docker compose exec proxy wget -qO- http://app1:8000/api/ping
docker compose exec proxy nslookup app1
```

Первая команда должна вернуть `pong from app-1`, вторая — IP контейнера app1.
Если это работает, а снаружи нет — проблема в `ports` или конфиге nginx.

## 2.5. Bind mount: меняем данные на диске (главное!)

Это задание, ради которого всё затевалось.

1. Спроси заметку:

```powershell
curl.exe -s http://localhost:8080/app1/api/note/3
```

```
Не забыть про volume
```

2. Открой в редакторе файл `app1/data/notes.txt` (Блокнот или VS Code)
   и измени строку:

```
3=Не забыть про volume и bind mount
```

3. Сохрани файл и **сразу**, ничего не перезапуская, повтори запрос:

```powershell
curl.exe -s http://localhost:8080/app1/api/note/3
```

```
Не забыть про volume и bind mount
```

Изменение видно мгновенно. Почему? В `compose.yaml` написано:

```yaml
- ./app1/data:/data:ro
```

Папка `app1/data` с твоего диска «просвечивает» внутрь контейнера как `/data`.
Приложение читает `/data/notes.txt` на каждом запросе — видит твою правку.

4. Добавь новую заметку — новую строку `4=Привет из хоста` — и проверь:

```powershell
curl.exe -s http://localhost:8080/app1/api/note/4
```

5. То же самое с цитатами:

```powershell
curl.exe -s http://localhost:8080/app2/api/quote/0
```

Поменяй первую строку в `app2/data/quotes.txt`, сохрани, повтори — ответ
изменился.

6. Убедись, что контейнер видит **тот же** файл:

```powershell
docker compose exec app1 cat /data/notes.txt
```

7. А теперь попробуй записать в этот файл **из контейнера**:

```powershell
docker compose exec app1 sh -c "echo '5=Из контейнера' >> /data/notes.txt"
```

Получишь `Read-only file system`. Это из-за `:ro` в монтировании: контейнеру
разрешено только читать. Так безопаснее — приложение не может испортить
исходники.

Если хочешь проверить обратное, убери `:ro` в `compose.yaml` (только для
эксперимента!) и выполни `docker compose up -d` — контейнер пересоздастся с
новым монтированием, и запись пройдёт. Важно: `restart` здесь не поможет,
он не перечитывает `compose.yaml`; изменения в самом compose применяет
`docker compose up -d`.

> **Windows-ловушка №1:** Проводник по умолчанию скрывает расширения.
> Если ты создал «текстовый документ» и назвал его `notes.txt`, реально файл
> может называться `notes.txt.txt`. Включи «Расширения имён файлов» в
> Проводнике или работай в VS Code.
>
> **Windows-ловушка №2:** файл нужно сохранять именно в `docker-lab/app1/data/`.
> Если сохранить в «Документы», контейнер его не увидит.

**Чекпоинт 6 (главный):** правка `notes.txt` на диске меняет ответ API без
перезапуска контейнера. Преподаватель может назвать любую заметку — ты
показываешь.

## 2.6. Bind mount: меняем код

Данные читаются на каждом запросе, а код Python загружает один раз при старте.
Проверим.

1. В `app1/app.py` поменяй строку заголовка:

```python
"APP-1: сервис заметок (Docker)\n"
```

на

```python
"APP-1: сервис заметок (Docker, версия 2)\n"
```

2. Проверь главную:

```powershell
curl.exe -s http://localhost:8080/app1/
```

Пока там старая версия: процесс Python уже запущен и держит старый код в
памяти.

3. Перезапусти **только app1**:

```powershell
docker compose restart app1
```

4. Проверь снова:

```powershell
curl.exe -s http://localhost:8080/app1/
```

Теперь `версия 2`. Контейнер перезапустился, Python заново прочитал
`/app/app.py` — а там примонтированный файл с твоей правкой.

5. То же с конфигом nginx. Поменяй текст на главной странице в
   `proxy/default.conf`, затем:

```powershell
docker compose restart proxy
curl.exe -s http://localhost:8080/
```

> Если менял `requirements.txt` (добавил библиотеку) — перезапуска мало,
> нужна пересборка: `docker compose up -d --build app1`.

**Чекпоинт 7:** можешь объяснить разницу:
* данные (`notes.txt`) — читаются при каждом запросе → меняются сразу;
* код — читается при старте → нужен `restart`;
* зависимости — ставятся при сборке → нужен `--build`.

## 2.7. Named volume: данные, которые переживают контейнер

Теперь наоборот — данные, которые **не** лежат на диске в папке проекта.

1. Зайди на главную app1 несколько раз:

```powershell
curl.exe -s http://localhost:8080/app1/ > $null
curl.exe -s http://localhost:8080/app1/ > $null
curl.exe -s http://localhost:8080/app1/ > $null
curl.exe -s http://localhost:8080/app1/api/visits
```

Запомни число, например `3`.

2. Полностью удали контейнеры (но не тома):

```powershell
docker compose down
docker compose ps -a
```

`ps -a` пуст — контейнеров нет.

3. Подними заново:

```powershell
docker compose up -d
docker compose ps
curl.exe -s http://localhost:8080/app1/api/visits
```

Число **то же**. Счётчик лежал в `/var/lib/app1`, а эта папка — named volume
`flask-lab_app1_state`, который `down` не удаляет.

4. Посмотри на том:

```powershell
docker volume ls
docker volume inspect flask-lab_app1_state
```

В `inspect` будет `Mountpoint` — реальная папка внутри Docker. На Windows она
находится в виртуальной машине WSL 2, руками туда лучше не лезть.

5. Теперь удали контейнеры **вместе с томами**:

```powershell
docker compose down -v
docker compose up -d
curl.exe -s http://localhost:8080/app1/api/visits
```

Счётчик сбросился в `0` (или `1`, если ты уже успел зайти на главную).
`-v` удаляет именованные тома.

> **Важно:** `docker compose down -v` — команда, которая уничтожает данные.
> На чужой машине и на «боевом» сервере её не запускают не подумав.

Сравнение:

| Тип | Где лежит | Переживает `down` | Переживает `down -v` | Когда нужен |
|---|---|---|---|---|
| **bind mount** `./data:/data` | прямо у тебя в папке проекта | да | да | код, конфиги, данные для правки руками |
| **named volume** `app1_state:/var/lib/app1` | внутри Docker (WSL 2) | да | **нет** | база данных, счётчики, всё «рабочее» |
| **папка внутри контейнера** | в слое контейнера | **нет** | нет | временные файлы |

**Чекпоинт 8:** счётчик сохраняется после `down`/`up` и обнуляется после
`down -v`; можешь объяснить, почему.

## 2.8. Переменные окружения и `.env`

1. Посмотри, что реально пришло в контейнер:

```powershell
docker compose exec app1 env
docker compose exec app1 printenv HOST
docker compose exec app1 printenv DATA_FILE
```

```
0.0.0.0
/data/notes.txt
```

2. Создай файл `.env` в папке `docker-lab`:

```powershell
"PROXY_PORT=8081" | Set-Content -Encoding ascii .env
```

3. Примени:

```powershell
docker compose up -d
docker compose ps
```

Теперь у прокси `0.0.0.0:8081->80/tcp`. Проверь:

```powershell
curl.exe -s http://localhost:8081/app1/api/ping
```

4. Верни как было:

```powershell
"PROXY_PORT=8080" | Set-Content -Encoding ascii .env
docker compose up -d
```

Смысл `.env`: значения можно менять, не редактируя `compose.yaml`, и не
коммитить их в git. В `compose.yaml` при этом написано
`"${PROXY_PORT:-8080}:80"` — «взять `PROXY_PORT`, а если её нет — 8080».

**Чекпоинт 9:** меняешь порт через `.env`, стек переезжает на другой порт.

## 2.9. Жизненный цикл и логи

```powershell
docker compose ps                 # что запущено
docker compose logs               # все логи
docker compose logs -f app1       # следить за логами app1 (Ctrl+C — выйти)
docker compose logs --tail=20 proxy
docker compose restart app1       # перезапустить сервис
docker compose stop               # остановить, не удаляя
docker compose start              # запустить обратно
docker compose down               # удалить контейнеры и сеть (тома остаются)
docker compose down -v            # ...и удалить тома
docker rmi flask-lab/app1:1.0 flask-lab/app2:1.0   # удалить собранные образы
```

Полезное:

```powershell
docker compose exec app1 sh       # зайти внутрь
docker compose top                # процессы
docker system df                  # сколько занимают образы/контейнеры/тома
docker ps -a                      # все контейнеры
docker volume ls                  # все тома
```

> `docker system prune -a` удаляет **все** неиспользуемые образы и контейнеры
> на машине. В классе этого лучше не делать: сосед может потерять свою работу.

## 2.10. Самопроверка и сдача

В папке `docker-lab` есть `check.py` — скрипт сам проверяет основные
эндпоинты:

```powershell
python check.py
```

Ожидаемо:

```
Проверяю http://localhost:8080

[PASS] Прокси отвечает  (/)
[PASS] app1 жив  (/app1/api/ping)
[PASS] app2 жив  (/app2/api/ping)
[PASS] app1 читает файл заметок  (/app1/api/notes)
[PASS] app2 читает файл цитат  (/app2/api/quotes)
[PASS] app1 слушает 0.0.0.0  (/app1/api/info)
[PASS] app2 слушает 8000  (/app2/api/info)
[PASS] счётчик посещений доступен  (/app1/api/visits)

Всё работает.
```

Если порт менял — запускай так:

```powershell
$env:BASE_URL="http://localhost:8081"; python check.py
```

Для сдачи покажи:

1. `docker compose ps`.
2. `python check.py` без ошибок.
3. Правку `notes.txt` на диске и изменившийся ответ API.
4. `docker compose down` → `up` → счётчик на месте.
5. Ответы на вопросы.

---

## 3. Если что-то сломалось

| Симптом | Причина | Что делать |
|---|---|---|
| `docker: command not found` | Docker Desktop не запущен / не установлен | запустить Docker Desktop, подождать; проверить `docker --version` |
| `Cannot connect to the Docker daemon` | Docker Desktop ещё стартует | подождать, перезапустить Docker Desktop |
| `port is already allocated` | порт 8080 занят (Apache, IIS, другая лаба) | `netstat -ano | findstr :8080`, закрыть программу или `PROXY_PORT=8081` в `.env` |
| `502 Bad Gateway` | app упал или слушает `127.0.0.1` | `docker compose ps`, `docker compose logs app1`, проверить `HOST: "0.0.0.0"` |
| `curl: (52) Empty reply from server` | Flask слушает `127.0.0.1` внутри контейнера | добавить `HOST=0.0.0.0` |
| `404` на `/app1/api/...` | нет завершающего слеша в `proxy_pass` | `proxy_pass http://app1:8000/;` |
| `404` на всех путях и в логах nginx пусто | запрос попал не туда | проверить `location` и `docker compose config` |
| `nginx: [emerg] ...` | синтаксис конфига | `docker compose logs proxy`; проверить скобки и `;` |
| `Read-only file system` | у монтирования стоит `:ro` | это ожидаемо; убрать `:ro`, если нужно писать |
| Изменения в `notes.txt` не видны | не тот файл (`.txt.txt`), не та папка | `docker compose exec app1 cat /data/notes.txt` |
| Изменения в коде не видны | забыл `docker compose restart app1` | перезапустить; если менял зависимости — `up -d --build` |
| `no such file or directory` на `/data/...` | неправильный путь в volume или `DATA_FILE` | сверить `volumes` и `environment` |
| `no configuration file provided` | команда не в папке с `compose.yaml` | `cd docker-lab` |
| `service "app1" is not running` | контейнер упал | `docker compose logs app1` |
| `pull access denied` / `TLS handshake timeout` | нет интернета / прокси / лимит Docker Hub | повторить, проверить сеть, попросить преподавателя заранее скачать образы |
| `WSL 2 installation is incomplete` | не установлен/не обновлён WSL 2 | `wsl --update`, перезагрузка |
| Контейнеры есть, но `curl` не отвечает | `localhost` → IPv6 | попробовать `127.0.0.1` |
| После `docker compose down -v` пропали данные | том удалён | это и есть смысл `-v`; данные из bind mount остались |
| Русский текст в PowerShell кракозябрами | кодировка консоли | `chcp 65001` перед командами или работать в Windows Terminal |
| Поменял `compose.yaml`, сделал `restart` — ничего не изменилось | `restart` не перечитывает compose | `docker compose up -d` |

Главное правило диагностики:

1. `docker compose ps` — кто вообще жив.
2. `docker compose logs <сервис>` — последние 20 строк.
3. `docker compose config` — правильно ли собран конфиг.
4. `docker compose exec proxy wget -qO- http://app1:8000/api/ping` — жив ли
   бэкенд с точки зрения прокси.

---

## 4. Контрольные вопросы

1. Чем образ отличается от контейнера? Что произойдёт с данными, если удалить
   контейнер?
2. Почему приложение в контейнере нужно запускать на `0.0.0.0`, а не на
   `127.0.0.1`?
3. Почему nginx обращается к `http://app1:8000`, а не к `http://localhost:8000`?
4. Почему оба приложения могут слушать порт 8000 одновременно?
5. Чем bind mount отличается от named volume? Приведи пример, когда нужен
   каждый.
6. Что произойдёт со счётчиком после `docker compose down`? А после
   `docker compose down -v`?
7. Зачем в Dockerfile `COPY requirements.txt` стоит отдельно от `COPY app.py`?
8. Что делает `docker compose up -d --build`? Чем отличается от
   `docker compose restart`?
9. Зачем нужен `:ro` в `./app1/data:/data:ro`?
10. Где на Windows физически лежит named volume? Почему туда не стоит
    писать руками?

---

## 5. Критерии оценки

| Баллы | Что сделано |
|---|---|
| 0–2 | Docker запускается, hello-world и nginx отработали |
| 3–5 | Написаны Dockerfile, оба образа собираются, оба контейнера отвечают напрямую по портам |
| 6–8 | `compose.yaml` поднимает три сервиса, прокси отдаёт `/app1/` и `/app2/`, bind mount данных работает |
| 9–10 | Показаны named volume (счётчик переживает `down`), правка кода через mount, ответы на вопросы без подсказок |

Обязательный минимум для зачёта — 6 баллов и живая демонстрация bind mount.

---

## Приложение А. Шпаргалка команд

```powershell
# Образы
docker images
docker build -t имя:тег ./папка
docker rmi имя:тег

# Контейнеры
docker run -d --name имя -p 8080:80 образ
docker run -d --name имя -e HOST=0.0.0.0 -p 8081:8000 образ
docker ps
docker ps -a
docker logs -f имя
docker exec -it имя sh
docker stop имя
docker rm имя
docker rm -f имя

# Compose
docker compose config
docker compose up -d --build
docker compose ps
docker compose logs -f
docker compose restart app1
docker compose stop
docker compose start
docker compose down
docker compose down -v
docker rmi flask-lab/app1:1.0 flask-lab/app2:1.0

# Тома и сеть
docker volume ls
docker volume inspect имя_тома
docker network ls
docker network inspect имя_сети

# Диагностика
docker system df
docker compose exec proxy wget -qO- http://app1:8000/api/ping
```

---

## Приложение Б. Итоговые файлы

`app1/Dockerfile`:

```dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATA_FILE=/data/notes.txt

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
COPY data /data

EXPOSE 8000
CMD ["python", "app.py"]
```

`app2/Dockerfile` отличается только строкой `DATA_FILE=/data/quotes.txt`.

`compose.yaml` и `proxy/default.conf` — см. шаги 2.2 и 2.3.

---

## Приложение В. Healthcheck (необязательно, для сильных)

`depends_on` ждёт только запуска контейнера, а не готовности приложения.
Можно добавить проверку здоровья:

```yaml
  app1:
    # ...
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/ping', timeout=2)"
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s

  proxy:
    # ...
    depends_on:
      app1:
        condition: service_healthy
      app2:
        condition: service_healthy
```

Тогда `docker compose ps` покажет `(healthy)`, а прокси не стартует, пока
приложения реально не начнут отвечать.

---

## Приложение Г. PostgreSQL рядом (необязательно)

Если нужна база — добавь сервис и том:

```yaml
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: lab
      POSTGRES_PASSWORD: labpass
      POSTGRES_DB: lab
    volumes:
      - pg_data:/var/lib/postgresql/data
    networks:
      - backend

volumes:
  app1_state:
  pg_data:
```

Проверка:

```powershell
docker compose exec db psql -U lab -d lab -c "select version();"
docker compose exec db psql -U lab -d lab -c "create table t(x int);"
docker compose down
docker compose up -d
docker compose exec db psql -U lab -d lab -c "select * from t;"
```

Таблица сохранилась — это тот же принцип named volume. `down -v` её удалит.
Порт `5432` наружу не публикуй: база должна быть доступна только своей сети.

---

## Приложение Д. Что дальше

В реальном проекте вместо `python app.py` ставят **gunicorn** (несколько
воркеров, нормальная обработка сигналов), а dev-сервер Flask используют
только локально. Также полезно:

* `USER` в Dockerfile — запускать не от root;
* multi-stage сборка — меньше образ;
* `docker compose.override.yaml` — отдельный dev-режим;
* CI, который собирает образ на каждый коммит;
* secrets вместо паролей в `environment`.

Но это уже следующая лаба.

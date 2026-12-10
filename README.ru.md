[English](README.md) | **Русский**

# LifeBase

Портал для личного и совместного использования: киносписки, которыми можно делиться по приглашению, и личный учёт тренировок с графиками и статистикой. Работает для небольшой группы людей, но спроектирован так, чтобы выдерживать тысячи пользователей. Один бэкенд с версионируемым API обслуживает веб-приложение (PWA), а в дальнейшем нативные приложения Android и iOS и ассистента, который управляет данными обычными фразами. Интерфейс доступен на русском и английском.

> **Статус: в разработке.** Проект находится на раннем этапе. Функциональность, отмеченная ниже как запланированная, ещё не реализована.

## Возможности

**Киносписок**
- Фильмы, сериалы, мультфильмы, аниме.
- Свои киносписки с возможностью пригласить в них других людей.
- Общий статус записи (хотим посмотреть, смотрим, на паузе, просмотрено) и жанры.
- Оценки у каждого пользователя свои.
- Поиск и подтягивание данных через TMDB.

**Тренировки** (личные данные)
- Многонедельная программа с нагрузкой по фазам, хранится в базе и редактируется.
- Запись реальных подходов (повторы, вес) с возможностью правки задним числом.
- Вес тела, причины пропусков, календарь, графики и статистика.
- Автоматический сдвиг плана после перерыва.

**Ассистент**
- Управление данными обычными фразами, например «отметь последние 5 дней как болезнь».
- Работает через тот же API, что и приложения, с подтверждением массовых действий и журналом операций.

**Аккаунты**
- Вход через Google, пароли не хранятся. Политика конфиденциальности на двух языках.
- Короткая настройка при первом входе (имя, аватар, язык, тема, разделы), которую можно пропустить.
- Профиль: имя, уникальный никнейм, который видят другие, аватар (стандартная картинка или своё фото), язык, светлая или тёмная тема и разделы, которыми вы пользуетесь; изменения сохраняются сразу.
- Каждый пользователь сам включает нужные разделы; в меню и на главной видны только они.
- Удаление аккаунта через 30 дней; его можно отменить, войдя снова.
- Сессии завершаются сразу: выход или отключение пользователя действуют немедленно.

**Два языка**
- Интерфейс на русском и английском, язык выбирается в профиле пользователя.
- API не зависит от языка: он отдаёт данные и коды, а переводят их клиенты.

## Архитектура

```mermaid
flowchart LR
    subgraph Клиенты
        Web[Веб PWA]
        Android[Android]
        iOS[iOS]
        Bot[Telegram-бот и ассистент]
    end
    Web --> API
    Android --> API
    iOS --> API
    Bot --> API
    API[Backend API /api/v1<br/>FastAPI] --> DB[(База данных<br/>SQLite → PostgreSQL)]
    API --> TMDB[TMDB API]
```

- **Единый API для всех клиентов.** Бизнес-логика находится на бэкенде, клиенты только отображают данные и отправляют запросы.
- **Версионирование API** с первого дня, актуальная OpenAPI-схема, по которой можно генерировать клиенты.
- **Вход через Google** (OpenID Connect), без собственных паролей; httpOnly cookie для веба, access- и refresh-токены для мобильных клиентов.
- **Готовность к росту:** бэкенд без состояния, ключи UUID (записи можно создавать офлайн), индексы и постраничная выдача, путь на PostgreSQL.
- **Простая эксплуатация:** один VPS, Docker Compose, Caddy для HTTPS; проект живёт на поддомене за общим Caddy сервера ([infra](https://github.com/Pcinnabon/infra)).

Подробности (на английском): [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Технологии

| Слой | Технологии |
|---|---|
| Бэкенд | Python 3.14, FastAPI, SQLAlchemy 2, Alembic, Pydantic, PyJWT, httpx2 |
| База данных | SQLite (с возможностью перехода на PostgreSQL) |
| Веб | React, TypeScript 7, Vite, Tailwind CSS, shadcn/ui, React Router, TanStack Query, клиент API генерируется orval, PWA |
| Тесты | pytest с покрытием (pytest-cov), Vitest |
| Качество кода | pre-commit, ruff, mypy (строгий режим), oxlint (с учётом типов), Prettier, gitleaks |
| Развёртывание | Docker Compose, Caddy |
| Внешние сервисы | TMDB API, Claude API (ассистент) |
| Мобильные клиенты | Android, затем iOS (технология выбирается перед началом этапа) |

## Безопасность и приватность

- Пароли не хранятся: вход через Google (OpenID Connect со state, nonce и PKCE). Регистрация настраивается (по списку, по приглашению или открытая) и по умолчанию закрыта.
- Сессии: короткоживущие access-токены, refresh-токены хранятся только как хеши и заменяются при каждом использовании (повтор украденного токена завершает сессию), для сайта — httpOnly-cookie и защита от CSRF.
- Личные данные изолированы по пользователю, общие списки видны только их участникам; изоляция проверяется автотестами.
- В репозитории нет секретов и реальных данных: конфигурация передаётся через переменные окружения, демонстрационные данные лежат в `seed/`.
- Секреты используются только на бэкенде, клиенты ключей не содержат.
- Каждый коммит проверяется на утечки ключей (хук gitleaks в pre-commit, GitHub secret scanning).
- Ассистент действует с ограниченными правами, массовые и необратимые операции подтверждаются, все действия журналируются.
- Регулярные шифрованные бэкапы вне сервера.

## Дорожная карта

- [x] Выбор стека и проектирование архитектуры
- [x] Скелет бэкенда: FastAPI, БД, миграции, тесты, CI
- [x] Авторизация и пользователи (вход через Google)
- [x] Каркас сайта: React, переводы, сгенерированный клиент API, вход, профиль
- [x] Развёртывание на VPS, HTTPS, бэкапы, мониторинг
- [ ] Киносписок: общие списки, приглашения, TMDB
- [ ] Тренировки: программа, подходы, статистика
- [ ] PWA: установка на телефон
- [ ] Ассистент: Telegram-бот и MCP-коннектор
- [ ] Нативное приложение Android
- [ ] Нативное приложение iOS
- [ ] Новые разделы (заметки и другое)
- [ ] Витрина портфолио: скриншоты, демо-версия

## Запуск

Нужны [Git](https://git-scm.com/), [Python 3.14](https://www.python.org/downloads/) (минимум 3.12) и [Node.js 26](https://nodejs.org/) (сайт). Команды для Windows PowerShell, выполняются из корня репозитория; команды для Linux/macOS ниже.

```powershell
# 1. Получить код
git clone https://github.com/Pcinnabon/LifeBase.git
cd LifeBase

# 2. Виртуальное окружение и зависимости
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
npm ci --prefix web

# 3. Git-хуки (поиск секретов, линтер, тесты перед push)
.\.venv\Scripts\python.exe -m pre_commit install

# 4. Необязательно: локальные настройки (без них работают значения по умолчанию)
Copy-Item .env.example .env

# 5. Создать локальную базу (SQLite в папке data/)
.\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head

# 6. Запустить тесты (вторая команда ещё и считает покрытие тестами, как CI)
.\.venv\Scripts\python.exe -m pytest backend
.\.venv\Scripts\python.exe -m pytest backend --cov --cov-config=backend/pyproject.toml
npm --prefix web run coverage

# 7. Запустить сервер (остановить: Ctrl+C)
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload

# 8. Во втором терминале: запустить сайт (остановить: Ctrl+C).
#    Необязательные настройки сайта: скопируйте web/.env.example в web/.env.local
npm --prefix web run dev
```

Затем откройте:
- http://127.0.0.1:8000/api/v1/health — должен вернуться `{"status":"ok","app":"LifeBase"}`
- http://127.0.0.1:8000/docs — интерактивная документация API
- http://localhost:5173 — сайт (сервер разработки; он пересылает `/api` бэкенду, поэтому http://localhost:5173/api/v1/health тоже работает)

<details>
<summary>Linux / macOS</summary>

```bash
git clone https://github.com/Pcinnabon/LifeBase.git && cd LifeBase
python3.14 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements-dev.txt
npm ci --prefix web
.venv/bin/python -m pre_commit install
cp .env.example .env  # необязательно
.venv/bin/python -m alembic -c backend/alembic.ini upgrade head
.venv/bin/python -m pytest backend
.venv/bin/python -m uvicorn app.main:app --app-dir backend --reload
npm --prefix web run dev  # во втором терминале
```
</details>

Полезные команды:
- Все проверки по всем файлам: `.\.venv\Scripts\python.exe -m pre_commit run --all-files`
- После изменения API: `.\.venv\Scripts\python.exe scripts\export_openapi.py`, затем `npm --prefix web run api:generate` (обновляют `docs/api/openapi.json` и клиент API сайта)
- Новая миграция после изменения моделей: `.\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini revision --autogenerate -m "описание"`

### Управление пользователями и вход

Страницы публичной регистрации нет: доступом управляет администратор с помощью скрипта (он работает с той же базой `DATABASE_URL`, что и сервер; сначала примените миграции).

```powershell
.\.venv\Scripts\python.exe scripts\manage_users.py create-admin admin@example.test --name "Admin"
.\.venv\Scripts\python.exe scripts\manage_users.py allow friend@example.test     # разрешить регистрацию
.\.venv\Scripts\python.exe scripts\manage_users.py disable friend@example.test   # запретить вход, данные сохраняются
.\.venv\Scripts\python.exe scripts\manage_users.py list
.\.venv\Scripts\python.exe scripts\manage_users.py --help                        # все команды
```

Чтобы войти локально, создайте OAuth-клиент Google и заполните в `.env` значения `SECRET_KEY`, `GOOGLE_CLIENT_ID` и `GOOGLE_CLIENT_SECRET` (см. `.env.example`), создайте себя администратором со своим адресом Google, запустите сервер и сайт, откройте http://localhost:5173 (именно `localhost`, а не `127.0.0.1`) и нажмите «Войти через Google». Сервер разработки сайта пересылает `/api` бэкенду, поэтому `PUBLIC_URL` равен `http://localhost:5173`, а в клиенте Google зарегистрирован адрес возврата `http://localhost:5173/api/v1/auth/google/callback`. После первого входа сайт попросит имя, аватар, язык, тему и разделы (каждый шаг можно пропустить); всё это потом меняется на странице профиля. Войти с телефона по Wi-Fi не получится: Google возвращает на `localhost`; это решается развёртыванием с настоящим доменом.

### Запуск в Docker

Та же схема, что на сервере, но у вас на компьютере: HTTPS-вход вместо общего Caddy сервера, Caddy самого LifeBase (сайт), бэкенд и SQLite в томе Docker. Нужен Docker Desktop.

1. Создайте в корне репозитория `.env.docker` (не попадает в Git) со значениями из `.env.example` и задайте `APP_ENV=production`, `PUBLIC_URL=https://localhost`, `CADDY_HSTS_MAX_AGE=0`, `COMPOSE_FILE=docker-compose.yml;deploy/compose.https.yml` (добавляет HTTPS-вход), а также `SECRET_KEY`, `GOOGLE_CLIENT_ID` и `GOOGLE_CLIENT_SECRET`.
2. Добавьте `https://localhost/api/v1/auth/google/callback` в адреса возврата клиента Google.
3. Запустите, создайте себя администратором, откройте https://localhost:

```powershell
docker compose --env-file .env.docker up --build -d
docker compose --env-file .env.docker exec backend python scripts/manage_users.py create-admin admin@example.test --name "Admin"
docker compose --env-file .env.docker logs -f            # логи (Ctrl+C прекращает просмотр)
docker compose --env-file .env.docker down               # остановить; том с данными сохраняется
```

Caddy выпускает собственный сертификат для `localhost`, поэтому браузер один раз предупредит о нём; перейдите на сайт (или добавьте локальный корневой сертификат Caddy в доверенные). Миграции применяются автоматически перед запуском бэкенда.

## Структура репозитория

```
backend/    API, модели, миграции, тесты, Dockerfile
web/        веб-приложение (PWA)
deploy/     настройки Caddy, образ сайта, дополнения Compose и задачи LifeBase на сервере (docs/OPERATIONS.md)
android/    приложение Android (позже)
ios/        приложение iOS (позже)
seed/       демонстрационные данные
docs/       документация
scripts/    служебные скрипты
```

## О разработке

Проект разрабатывается с помощью Claude Code. Архитектурные решения принимает автор, код покрывается автотестами, каждое изменение автоматически проверяется на секреты.

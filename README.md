**English** | [Russian](README.ru.md)

# LifeBase

A portal for personal and shared use: watchlists shared by invitation and personal workout tracking with charts and statistics. It runs for a small group of people but is designed to scale to thousands of users. One backend with a versioned API serves a web app (PWA) and, later, native Android and iOS apps and an assistant that manages data with plain-language commands. The interface is available in English and Russian.

> **Status: in development.** The project is at an early stage. Features listed below as planned are not implemented yet.

## Features

**Watchlist**
- Movies, series, cartoons, anime.
- Create your own watchlists and invite other people into them.
- Shared entry status (want to watch, watching, paused, watched) and genres.
- Each user has their own ratings.
- Search and metadata via TMDB.

**Workouts** (personal data)
- Multi-week program with phase-based load, stored in the database and editable.
- Logging of actual sets (reps, weight) with editing after the fact.
- Body weight, reasons for missed workouts, calendar, charts and statistics.
- Automatic plan shift after a break.

**Assistant**
- Manage data with plain-language commands, e.g. "mark the last 5 days as sick".
- Uses the same API as the apps, with confirmation for bulk actions and an operation log.

**Accounts**
- Sign-in with Google; no passwords are stored.
- Profile with a display name and the interface language.
- Sessions can be ended at once: signing out or disabling a user takes effect immediately.

**Two languages**
- English and Russian interface; each user picks a language in their profile.
- The API is language-neutral: it returns data and codes, clients translate them.

## Architecture

```mermaid
flowchart LR
    subgraph Clients
        Web[Web PWA]
        Android[Android]
        iOS[iOS]
        Bot[Telegram bot and assistant]
    end
    Web --> API
    Android --> API
    iOS --> API
    Bot --> API
    API[Backend API /api/v1<br/>FastAPI] --> DB[(Database<br/>SQLite → PostgreSQL)]
    API --> TMDB[TMDB API]
```

- **One API for all clients.** Business logic lives in the backend; clients only display data and send requests.
- **API versioning** from day one, with an up-to-date OpenAPI schema for generating clients.
- **Sign-in with Google** (OpenID Connect), no own passwords; httpOnly cookies for the web, access and refresh tokens for mobile clients.
- **Ready to scale:** a stateless backend, UUID keys (records can be created offline), indexes and pagination, a path to PostgreSQL.
- **Simple operations:** one VPS, Docker Compose, Caddy for HTTPS.

Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Tech stack

| Layer | Technologies |
|---|---|
| Backend | Python 3.14, FastAPI, SQLAlchemy 2, Alembic, Pydantic, PyJWT, httpx2 |
| Database | SQLite (ready to move to PostgreSQL) |
| Web | React, TypeScript 7, Vite, PWA |
| Tests | pytest with coverage (pytest-cov), Vitest |
| Code quality | pre-commit, ruff, mypy (strict), oxlint (type-aware), Prettier, gitleaks |
| Deployment | Docker Compose, Caddy |
| External services | TMDB API, Claude API (assistant) |
| Mobile clients | Android, then iOS (technology chosen before that stage) |

## Security and privacy

- No passwords are stored: users sign in with Google (OpenID Connect with state, nonce and PKCE). Registration is configurable (allow-list, invite-only or open) and closed by default.
- Sessions: short-lived access tokens, refresh tokens stored only as hashes and replaced on every use (reuse of a stolen token ends the session), httpOnly cookies and CSRF protection for the web.
- Personal data is isolated per user, shared lists are visible only to their members; isolation is covered by automated tests.
- The repository contains no secrets and no real data: configuration comes from environment variables, demo data lives in `seed/`.
- Secrets are used only by the backend; clients contain no keys.
- Every commit is scanned for leaked keys (gitleaks pre-commit hook, GitHub secret scanning).
- The assistant has limited permissions, bulk and irreversible operations require confirmation, all actions are logged.
- Regular encrypted off-server backups.

## Roadmap

- [x] Stack selection and architecture design
- [x] Backend skeleton: FastAPI, database, migrations, tests, CI
- [x] Authentication and users (Google sign-in)
- [ ] Website skeleton: React, translations, generated API client
- [ ] VPS deployment, HTTPS, backups, monitoring
- [ ] Watchlist: shared lists, invites, TMDB
- [ ] Workouts: program, sets, statistics
- [ ] PWA: install on a phone
- [ ] Assistant: Telegram bot and MCP connector
- [ ] Native Android app
- [ ] Native iOS app
- [ ] New sections (notes and more)
- [ ] Portfolio showcase: screenshots, demo version

## Getting started

Requirements: [Git](https://git-scm.com/), [Python 3.14](https://www.python.org/downloads/) (3.12 is the minimum) and [Node.js 26](https://nodejs.org/) (the website). Commands are for Windows PowerShell and run from the repository root; Linux/macOS commands are below.

```powershell
# 1. Get the code
git clone https://github.com/BeckDenis/LifeBase.git
cd LifeBase

# 2. Virtual environment and dependencies
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
npm ci --prefix web

# 3. Git hooks (secret scan, lint, tests before push)
.\.venv\Scripts\python.exe -m pre_commit install

# 4. Optional: local settings (the defaults work without it)
Copy-Item .env.example .env

# 5. Create the local database (SQLite in data/)
.\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head

# 6. Run the tests (the second command also reports test coverage, as CI does)
.\.venv\Scripts\python.exe -m pytest backend
.\.venv\Scripts\python.exe -m pytest backend --cov --cov-config=backend/pyproject.toml
npm --prefix web run coverage

# 7. Start the server (Ctrl+C to stop)
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload

# 8. In a second terminal: start the website (Ctrl+C to stop)
npm --prefix web run dev
```

Then open:
- http://127.0.0.1:8000/api/v1/health — should return `{"status":"ok","app":"LifeBase"}`
- http://127.0.0.1:8000/docs — interactive API documentation
- http://localhost:5173 — the website (development server; it forwards `/api` to the backend, so http://localhost:5173/api/v1/health works too)

<details>
<summary>Linux / macOS</summary>

```bash
git clone https://github.com/BeckDenis/LifeBase.git && cd LifeBase
python3.14 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements-dev.txt
npm ci --prefix web
.venv/bin/python -m pre_commit install
cp .env.example .env  # optional
.venv/bin/python -m alembic -c backend/alembic.ini upgrade head
.venv/bin/python -m pytest backend
.venv/bin/python -m uvicorn app.main:app --app-dir backend --reload
npm --prefix web run dev  # in a second terminal
```
</details>

Useful commands:
- All checks on all files: `.\.venv\Scripts\python.exe -m pre_commit run --all-files`
- New migration after changing models: `.\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini revision --autogenerate -m "description"`

### Managing users and signing in

There is no public sign-up page: an administrator manages access with a script (it uses the same `DATABASE_URL` as the server; apply migrations first).

```powershell
.\.venv\Scripts\python.exe scripts\manage_users.py create-admin admin@example.test --name "Admin"
.\.venv\Scripts\python.exe scripts\manage_users.py allow friend@example.test     # allow sign-up
.\.venv\Scripts\python.exe scripts\manage_users.py disable friend@example.test   # block sign-in, keep data
.\.venv\Scripts\python.exe scripts\manage_users.py list
.\.venv\Scripts\python.exe scripts\manage_users.py --help                        # all commands
```

To sign in locally, set up a Google OAuth client and fill in `SECRET_KEY`, `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in `.env` (see `.env.example`), create yourself as admin with your Google email, start the server and the website and open http://localhost:5173/api/v1/auth/google/start (use `localhost`, not `127.0.0.1`). The website's development server forwards `/api` to the backend, so `PUBLIC_URL` is `http://localhost:5173` and the redirect URI registered in the Google client is `http://localhost:5173/api/v1/auth/google/callback`. After signing in, http://localhost:5173/api/v1/auth/me shows your profile.

## Repository layout

```
backend/    API, models, migrations, tests
web/        web app (PWA)
android/    Android app (later)
ios/        iOS app (later)
seed/       demo data
docs/       documentation
scripts/    utility scripts
```

## About development

The project is developed with the help of Claude Code. Architecture decisions are made by the author; code is covered by automated tests, and every change is automatically checked for secrets.

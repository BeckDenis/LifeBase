**English** | [Russian](README.ru.md)

# LifeBase

A portal for a small group of users: a shared watchlist and personal workout tracking with charts and statistics. One backend with a versioned API serves a web app (PWA) and, later, native Android and iOS apps and an assistant that manages data with plain-language commands. The interface is available in English and Russian.

> **Status: in development.** The project is at an early stage. Features listed below as planned are not implemented yet.

## Features

**Watchlist**
- Movies, series, cartoons, anime.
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
- **Two authentication schemes:** httpOnly cookie for the web, access and refresh tokens for mobile clients.
- **Simple operations:** one VPS, Docker Compose, Caddy for HTTPS.

Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) (coming with the first features).

## Tech stack

| Layer | Technologies |
|---|---|
| Backend | Python 3.14, FastAPI, SQLAlchemy 2, Alembic, Pydantic |
| Database | SQLite (ready to move to PostgreSQL) |
| Web | React, TypeScript, Vite, PWA |
| Tests | pytest, Vitest |
| Code quality | pre-commit, ruff, gitleaks |
| Deployment | Docker Compose, Caddy |
| External services | TMDB API, Claude API (assistant) |
| Mobile clients | Android, then iOS (technology chosen before that stage) |

## Security and privacy

- Passwords are stored only as hashes (argon2 or bcrypt), login attempts are rate-limited, there is no public sign-up.
- Personal data is isolated per user; isolation is covered by automated tests.
- The repository contains no secrets and no real data: configuration comes from environment variables, demo data lives in `seed/`.
- Secrets are used only by the backend; clients contain no keys.
- Every commit is scanned for leaked keys (gitleaks pre-commit hook, GitHub secret scanning).
- The assistant has limited permissions, bulk and irreversible operations require confirmation, all actions are logged.
- Regular encrypted off-server backups.

## Roadmap

- [x] Stack selection and architecture design
- [ ] Backend skeleton: FastAPI, database, migrations, tests, CI *(in progress)*
- [ ] Authentication and users
- [ ] Watchlist: backend and web
- [ ] Workouts: program, sets, statistics
- [ ] PWA: install on a phone
- [ ] VPS deployment, HTTPS, backups
- [ ] Assistant: Telegram bot and MCP connector
- [ ] Native Android app
- [ ] Native iOS app
- [ ] New sections (notes and more)

## Getting started

Local setup instructions will be added once the backend skeleton is complete.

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

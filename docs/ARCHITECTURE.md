# LifeBase architecture

This document is a map of the project: what each part is responsible for and why it is built this way. Day-to-day rules and conventions live in [CLAUDE.md](../CLAUDE.md); setup instructions are in the [README](../README.md#getting-started); the product vision and the author's decisions are in [PRODUCT.md](PRODUCT.md).

> **Status legend.** ✅ implemented · 🗓️ designed, not implemented yet. The project is early: the backend skeleton and the delivery pipeline exist, features come next.

## 1. Overview

LifeBase is a portal for a small group of users with two sections:

- **Watchlist** (shared): movies, series, cartoons, anime with a shared status and personal ratings.
- **Workouts** (personal): a training program, logged sets, body weight, statistics.

One backend serves every client: a web app (PWA) first, native Android and iOS apps later, and an assistant that changes data from plain-language commands. The interface is bilingual (English and Russian).

Design goals, in priority order:

1. **Privacy.** Personal data is isolated per user; no secrets or real data in the repository.
2. **One source of truth.** All business logic in the backend, exposed through one versioned API.
3. **Simplicity.** One server, one database, one repository. Complexity is added only when needed.
4. **Verifiability.** Every change is checked automatically before it reaches `main`.

## 2. System context

```mermaid
flowchart LR
    subgraph Clients
        Web[Web app PWA]
        Android[Android app]
        iOS[iOS app]
        Bot[Telegram bot]
        MCP[MCP connector]
    end
    Web --> API
    Android --> API
    iOS --> API
    Bot --> API
    MCP --> API
    API[Backend API<br/>FastAPI, /api/v1] --> DB[(Database<br/>SQLite, later PostgreSQL)]
    API --> TMDB[TMDB API<br/>movie metadata]
    Bot --> Claude[Claude API<br/>language understanding]
```

| Component | Status | Responsibility |
|---|---|---|
| Backend API | ✅ skeleton | Business logic, validation, access control, persistence |
| Database | ✅ connection and migrations | Stores all data; the only place real data lives |
| Web app (PWA) | 🗓️ | UI for phones and desktop, installable to the home screen |
| Android, iOS apps | 🗓️ | Native clients of the same API |
| Telegram bot, MCP connector | 🗓️ | Assistant entry points; act through the API with limited permissions |
| TMDB | 🗓️ | Search and metadata for titles, cached in our database |

Clients never talk to the database or to external services directly, and they hold no API keys.

## 3. Repository map

```
LifeBase/
├── README.md, README.ru.md     Project overview (English, Russian)
├── CLAUDE.md                   Project rules: stack, conventions, security, workflow
├── .env.example                Template of environment variables (made-up values)
├── .pre-commit-config.yaml     Git hooks run before commit and before push
├── ruff.toml                   Python lint and format settings
├── .gitattributes              LF line endings in the repository
├── .github/
│   ├── workflows/ci.yml        CI: lint, tests, secret scan
│   └── dependabot.yml          Weekly dependency update PRs
├── backend/
│   ├── requirements.txt        Runtime dependencies (pinned)
│   ├── requirements-dev.txt    + test and tooling dependencies
│   ├── pyproject.toml          pytest settings
│   ├── alembic.ini             Alembic settings (ASCII only)
│   ├── app/
│   │   ├── main.py             Creates the FastAPI app, mounts routers under /api/v1
│   │   ├── core/
│   │   │   ├── config.py       Settings from environment variables
│   │   │   └── db.py           Engine, sessions, SQLite specifics
│   │   ├── models/             SQLAlchemy models (Base with naming convention)
│   │   ├── routers/            HTTP endpoints (health so far)
│   │   ├── schemas/            🗓️ Pydantic request/response schemas
│   │   └── services/           🗓️ Business logic, external APIs, bulk operations
│   ├── migrations/             Alembic environment and versioned migrations
│   └── tests/                  pytest tests
├── scripts/                    Helper scripts (test runner for the pre-push hook)
├── seed/                       Made-up demo data only
├── docs/                       This document, product vision (PRODUCT.md), design notes
├── web/, android/, ios/        🗓️ Clients
└── private/, data/             Excluded from Git: real import data, local database
```

## 4. Backend

### 4.1 Layers

```mermaid
flowchart TB
    Client[HTTP client] --> Router
    subgraph Backend
        Router[routers/<br/>HTTP, auth, input/output schemas] --> Service[services/<br/>business rules]
        Service --> Model[models/<br/>SQLAlchemy ORM]
        Router -. dependencies .-> Core[core/<br/>settings, DB session, security]
        Service -. uses .-> Core
    end
    Model --> DB[(Database)]
```

- **routers/** translate HTTP into function calls: parse and validate input with Pydantic schemas, call a service, return a schema. No business rules here.
- **services/** hold the rules (for example, the plan shift after a break, the 70% threshold for a completed workout, bulk status changes). They are plain Python and easy to test.
- **models/** describe tables. Every personal table has `user_id`, and every query for personal data filters by it.
- **core/** provides shared building blocks through FastAPI dependencies: settings (`get_settings`), a database session per request (`get_db`), and later the current user.

Dependencies point downwards only. Using FastAPI's dependency injection means tests can replace settings or the database without touching the code (see `backend/tests/conftest.py`).

### 4.2 Configuration

`backend/app/core/config.py` defines a `Settings` class (pydantic-settings). Values come from environment variables or the `.env` file; the code only has safe development defaults. `.env.example` documents every variable with made-up values, and a test checks that it matches `Settings` exactly.

Why: the same code runs on a laptop, in CI and on the server, and nothing environment-specific (addresses, secrets, names) is ever committed.

### 4.3 Database and migrations

- `DATABASE_URL` selects the database. The default is a SQLite file in `data/` (resolved from the repository root, excluded from Git).
- `backend/app/core/db.py` is the only place that knows about SQLite specifics: enabling foreign keys, allowing multi-threaded access, creating the data directory. The rest of the code uses plain SQLAlchemy.
- Models share a `Base` with a constraint naming convention, so Alembic produces the same constraint names on SQLite and PostgreSQL and can alter SQLite tables.
- Alembic takes the URL from the same settings. Tests apply all migrations to a temporary database, roll them back, and check that the models match the migrations (`alembic check`).

Why SQLite first: zero administration and trivial backups for a handful of users. Why SQLAlchemy and Alembic: moving to PostgreSQL is a change of `DATABASE_URL` plus a data transfer, not a rewrite.

### 4.4 API conventions

- Everything is under `/api/v1`. A breaking change means a new version; installed mobile apps keep working on the old one.
- The OpenAPI schema is generated from the code (`/docs`) and is the contract for generated clients.
- Dates are ISO 8601 with a time zone; units are kg, meters and seconds.
- 🗓️ Authentication: users sign in with Google (OpenID Connect); the portal stores no passwords. After Google confirms the identity, the backend checks the allow-list (users added by a script) and issues its own session: a short-lived access token and a revocable refresh token (stored as a hash). The web gets them in httpOnly, Secure, SameSite cookies; mobile clients will get them in the response body. Telegram sign-in is planned through the same protocol.

```mermaid
sequenceDiagram
    participant B as Browser
    participant API as Backend
    participant G as Google
    B->>API: GET /auth/google/start
    API-->>B: redirect to Google (state, nonce, PKCE)
    B->>G: sign in
    G-->>B: redirect with a one-time code
    B->>API: GET /auth/google/callback?code=...
    API->>G: exchange code, verify ID token
    API->>API: email on the allow-list? user active?
    API-->>B: session cookies (access + refresh)
```

- 🗓️ Ready for mobile apps: all logic is in the API, auth sessions record the client type, personal tables have `updated_at` for future offline sync, and the OpenAPI schema is kept clean for generated Kotlin and Swift clients.

## 5. Two languages

The portal is bilingual (English and Russian) from day one. The rule that makes this cheap: **the API is language-neutral.**

- The API returns data and codes: statuses (`want`, `done`), kinds (`movie`, `anime`), error codes (`title_not_found`). It never returns UI phrases.
- 🗓️ Each client translates codes with its own translation files; a test checks that all languages have the same keys.
- 🗓️ The user's language is stored in the profile (`users.locale`); before login the browser language is used.
- 🗓️ Reference data that users see (genres) stores names in both languages; user-generated content (notes, exercise names) is not translated.

Why: translations live where the text is shown, so web, mobile and the bot can each format text for their screen, and adding a language does not touch the backend logic.

The repository itself is written in English; a pre-commit hook rejects Cyrillic outside the Russian README, Russian translation files and demo data.

## 6. Delivery pipeline

```mermaid
flowchart LR
    Dev[Change on a branch] --> Commit{git commit}
    Commit -->|pre-commit hooks:<br/>gitleaks, ruff, english-only,<br/>file hygiene| Push{git push}
    Push -->|pre-push hook: tests| PR[Pull request]
    PR --> CI[CI on GitHub:<br/>lint, tests 3.12 and 3.14,<br/>gitleaks full history]
    CI -->|all green| Review[Author approves]
    Review --> Merge[Squash merge into main]
```

Each layer catches problems as early and as cheaply as possible:

| Layer | Where | What it checks |
|---|---|---|
| pre-commit hooks | Developer machine, on commit | Secrets (gitleaks), lint and format (ruff), English-only text, line endings, large files |
| pre-push hook | Developer machine, on push | Backend tests |
| Push protection | GitHub, on push | Known secret formats |
| CI | GitHub Actions, on every PR | All hooks on all files, tests on the minimum and current Python, secret scan of the full history |
| Branch protection | GitHub, on merge | `main` changes only through a PR with all CI checks green, also for the owner |

Supporting decisions: CI has read-only permissions and pins third-party actions to commit SHAs; Dependabot proposes dependency updates weekly; secret scanning watches the public repository.

## 7. Security and privacy

- No public sign-up and no own passwords: users sign in with Google, and only emails added by a script are allowed. Disabling a user revokes all their sessions. 🗓️
- Personal data is isolated by `user_id`, and tests verify that one user cannot read another user's data. 🗓️
- Secrets exist only in the server environment and in GitHub Actions secrets; clients contain none. A leaked secret is rotated, not just deleted from history.
- Real data lives only in the server database and in `private/` for import; examples, tests and screenshots use made-up data from `seed/`.
- 🗓️ The assistant uses a separate account with limited permissions, asks for confirmation before bulk or irreversible actions, and logs every operation.
- 🗓️ Backups are encrypted, stored off the server, and restores are tested.

The full list of rules is in [CLAUDE.md](../CLAUDE.md#security-and-privacy).

## 8. Deployment 🗓️

One VPS running Docker Compose: the backend container, the web app's static files and Caddy as a reverse proxy with automatic HTTPS. Configuration comes from environment variables on the server. There are no microservices, queues or orchestrators: for a small group of users they would add operational cost without benefit. If the load ever requires it, the first steps are PostgreSQL and a second backend container behind the same proxy.

## 9. Key decisions

| Decision | Alternatives considered | Why |
|---|---|---|
| Python + FastAPI | Django, Node.js | Typed request validation and an OpenAPI schema out of the box; small and explicit |
| SQLAlchemy 2 + Alembic | Raw SQL, Django ORM | Database-independent code, versioned schema changes, mature tooling |
| SQLite first, PostgreSQL later | PostgreSQL from day one | No administration for a few users; the switch is a configuration change |
| One versioned API for all clients | Separate backends per client | Business logic in one place; clients stay thin |
| Sign-in with Google (OpenID Connect), own sessions | Own passwords; hosted auth services (Firebase Auth, Auth0) | No passwords to hash, reset or protect from brute force; a standard protocol that Telegram also supports; no third-party service holding the user list |
| Website first, native apps later | Web and apps in parallel | One client at a time; the API is designed for apps from the start, so they need no backend rewrite |
| Language-neutral API | Translated API responses | One set of translations per client, no UI text in the backend |
| Monorepo | One repository per client | Shared history, one CI, API and clients change together |
| One VPS with Docker Compose | Kubernetes, serverless | Matches the scale; simple to run, back up and restore |
| PR-only `main` with CI and squash merge | Direct commits | Every change on `main` is reviewed, tested and easy to read in history |

## 10. Keeping this document current

Update this document in the same PR whenever the structure, a component's responsibility or a key decision changes, and move items from 🗓️ to ✅ as they are implemented.

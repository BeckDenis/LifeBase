# LifeBase architecture

This document is a map of the project: what each part is responsible for and why it is built this way. Day-to-day rules and conventions live in [CLAUDE.md](../CLAUDE.md); setup instructions are in the [README](../README.md#getting-started).

> **Status legend.** ✅ implemented · 🚧 partly implemented · 🗓️ designed, not implemented yet. The backend, the delivery pipeline, authentication (Google sign-in, sessions, profile, avatars, account deletion), the website's foundation (welcome screen, onboarding, profile, navigation built from the enabled sections), the Docker setup and the production server (releases, backups, monitoring) exist; the data sections come next.

## 1. Overview

LifeBase is a portal for personal and shared use. The real deployment serves a small group of people, but the design must scale to thousands of users. Two sections:

- **Watchlist** (shared by invitation): users create watchlists of movies, series, cartoons and anime and invite others into them; the status is shared within a watchlist, ratings are personal.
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
| Backend API | ✅ skeleton, authentication and profile | Business logic, validation, access control, persistence |
| Database | ✅ users, identities, sessions, enabled sections, watchlists and members | Stores all data; the only place real data lives |
| Web app (PWA) | 🚧 sign-in, onboarding, profile, layout; sections and PWA next | UI for phones and desktop, installable to the home screen |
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
├── docker-compose.yml          The whole system on one machine: migrations, backend, Caddy (no published ports)
├── .dockerignore               What never enters an image (secrets, data, local tools)
├── deploy/caddy/               Caddyfile (security headers, routing) and the web image
├── deploy/compose.edge.yml     Server: joins the website container to the shared Caddy (infra repository)
├── deploy/compose.https.yml    Local: an HTTPS front at https://localhost in its place
├── deploy/server/              LifeBase's scripts and timers on the server (backups, restore, account purge, site check); see docs/OPERATIONS.md
├── .pre-commit-config.yaml     Git hooks run before commit and before push
├── ruff.toml                   Python lint and format settings
├── .gitattributes              LF line endings in the repository
├── .github/
│   ├── workflows/ci.yml        CI: lint, backend tests, website checks, secret scan
│   ├── workflows/release.yml   On main: build the images and push them to ghcr.io
│   └── dependabot.yml          Weekly dependency update PRs (pip, npm, actions)
├── backend/
│   ├── Dockerfile              Backend image (also runs migrations and manage_users)
│   ├── requirements.txt        Runtime dependencies (pinned)
│   ├── requirements-dev.txt    + test and tooling dependencies
│   ├── pyproject.toml          pytest, coverage (threshold) and mypy settings
│   ├── alembic.ini             Alembic settings (ASCII only)
│   ├── app/
│   │   ├── main.py             Creates the FastAPI app, mounts public and protected routers under /api/v1
│   │   ├── core/
│   │   │   ├── config.py       Settings from environment variables
│   │   │   ├── db.py           Engine, sessions, SQLite specifics
│   │   │   ├── errors.py       ApiError and conversion of every error to the one format
│   │   │   ├── security.py     require_auth: the dependency that protects endpoints
│   │   │   └── storage.py      File storage for user uploads (a directory now, S3-compatible later)
│   │   ├── models/             SQLAlchemy models: Base, shared column types (common.py), users, watchlists
│   │   ├── routers/            HTTP endpoints (health, auth, Google sign-in, avatars, watchlists)
│   │   ├── schemas/            Pydantic request/response schemas (error format, pagination, users, auth, watchlists)
│   │   ├── services/           Business logic (users, profile, avatars, account deletion, watchlists; later external APIs, bulk operations)
│   │   └── cli/                Command-line tools for administrators (manage_users)
│   ├── migrations/             Alembic environment and versioned migrations
│   └── tests/                  pytest tests
├── web/                        🚧 Website (React, TypeScript, Vite): sign-in, onboarding, profile; sections come with their stages
│   ├── package.json            npm scripts (dev, build, lint, format, typecheck) and dependencies
│   ├── .node-version           Node.js version (26 LTS)
│   ├── .oxlintrc.json          Lint rules (oxlint, type-aware)
│   ├── vite.config.ts          Build, dev server and test settings (coverage threshold)
│   ├── orval.config.ts         API client generation from docs/api/openapi.json
│   ├── components.json         shadcn/ui settings (where `npx shadcn add` puts components)
│   ├── .env.example            Build settings (VITE_*): compiled into the website, never secrets
│   ├── public/avatars/         Default avatar pictures (temporary until the author's illustrations)
│   └── src/                    Application code; tests next to the code (*.test.tsx)
│       ├── index.css           Theme variables for light and dark (the whole look in one place)
│       ├── components/ui/      shadcn/ui components, copied into the repository and ours to change
│       ├── components/         Our own shared components (choice buttons)
│       ├── auth/               Session gate, welcome screen, pending-deletion page, profile query helpers
│       ├── profile/            Avatars: default picker, user picture, upload limits
│       ├── layout/             Page frame: bottom tabs on phones, side menu on desktop
│       ├── pages/              Pages: home summary, onboarding, profile, privacy policy, placeholders
│       ├── test/               Test helpers: rendering with providers, an in-memory fake API
│       ├── theme/              Light / dark / system theme
│       ├── sections.ts         Registry of sections; navigation and home cards are built from it
│       ├── router.tsx          Addresses of pages (React Router)
│       ├── api/  i18n/  locales/  Generated API client, translations
├── scripts/                    Entry points: deploy.py (release to the server), manage_users.py (users, allow-list, purge of deleted accounts), export_openapi.py (API schema), run_in_venv.py and run_in_web.py (hooks)
├── seed/                       Made-up demo data only
├── docs/                       This document, design notes and api/openapi.json (the API contract)
├── android/, ios/              🗓️ Native clients
└── private/, data/             Excluded from Git: real import data, local notes, local database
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
- **models/** describe tables. Primary keys are UUIDs. Every personal table has `user_id`, and every query for personal data filters by it; shared data (watchlists) is reached only through membership.
- **core/** provides shared building blocks through FastAPI dependencies: settings (`get_settings`), a database session per request (`get_db`), the current user (`CurrentUser`) and the file storage (`get_storage`).

Dependencies point downwards only. Using FastAPI's dependency injection means tests can replace settings or the database without touching the code (see `backend/tests/conftest.py`).

### 4.2 Configuration

`backend/app/core/config.py` defines a `Settings` class (pydantic-settings). Values come from environment variables or the `.env` file; the code only has safe development defaults. `.env.example` documents every variable with made-up values, and a test checks that it matches `Settings` exactly.

Secrets (`SECRET_KEY`, `GOOGLE_CLIENT_SECRET`) have no defaults and are hidden in logs. With `APP_ENV=production` the settings refuse to load unless every security setting is present and strong enough (secret key length, Google client, an `https://` public URL), so a misconfigured server fails at start instead of running insecurely.

Why: the same code runs on a laptop, in CI and on the server, and nothing environment-specific (addresses, secrets, names) is ever committed.

### 4.3 Database and migrations

- `DATABASE_URL` selects the database. The default is a SQLite file in `data/` (resolved from the repository root, excluded from Git).
- `backend/app/core/db.py` is the only place that knows about SQLite specifics: enabling foreign keys, the write-ahead log (WAL: readers do not wait for a writer, and backups copy the database while the server runs; the file must be on a local disk, so in Docker the data directory is a volume), allowing multi-threaded access, creating the data directory. The rest of the code uses plain SQLAlchemy.
- Models share a `Base` with a constraint naming convention, so Alembic produces the same constraint names on SQLite and PostgreSQL and can alter SQLite tables.
- Shared column conventions (`models/common.py`) keep both databases identical:
  - primary keys are UUIDs (native type in PostgreSQL, 32 characters in SQLite), generated in Python, so clients can create records offline;
  - every point in time is timezone-aware UTC in Python; SQLite, which has no time zone type, stores naive UTC that is converted back on read; naive values are rejected;
  - enums are stored as short strings with a CHECK constraint instead of PostgreSQL's native ENUM, which is hard to change in migrations.
- Migrations do not import application code (it changes over time); project column types are written as plain SQLAlchemy types.
- ✅ Tables so far: `users` (with profile settings: language, theme, default avatar code or uploaded avatar token, when onboarding was finished, scheduled deletion), `user_sections` (the sections a user enabled; none by default), `user_identities` (provider accounts linked to a user), `auth_sessions` (sign-in sessions: refresh token hashes, client type, expiry, revocation), `allowed_emails` (the allow-list for the `allowlist` registration mode).
- Alembic takes the URL from the same settings. Tests apply all migrations to a temporary database, roll them back, and check that the models match the migrations (`alembic check`).

Why SQLite first: zero administration and trivial backups for a handful of users. Why SQLAlchemy and Alembic: moving to PostgreSQL is a change of `DATABASE_URL` plus a data transfer, not a rewrite.

### 4.4 API conventions

- Everything is under `/api/v1`. A breaking change means a new version; installed mobile apps keep working on the old one.
- The OpenAPI schema is generated from the code (`/docs`) and is the contract for generated clients.
- Dates are ISO 8601 with a time zone; units are kg, meters and seconds.
- ✅ Health check: `GET /api/v1/health` (public) answers `ok` only when the database answers too, otherwise `503 service_unavailable`, so external monitoring sees a broken database, not just a running process.
- ✅ Errors: one body for every error, `{"error": {"code": "not_found"}}`, with optional `details` (location and type of each invalid field, never the submitted values). Codes come from one list (`ErrorCode`) that clients translate. Unexpected errors are logged on the server and answered with `internal_error` only. The format is in the OpenAPI schema, so generated clients get it typed.
- ✅ Secure by default: routers are registered either as public or as protected; protected ones get the `require_auth` dependency and are marked with a security scheme in OpenAPI (cookie for the web, bearer token for apps). A test reads the OpenAPI schema and calls every protected endpoint without credentials, so a forgotten check cannot reach `main`.
- ✅ Authentication: users sign in with Google (OpenID Connect); the portal stores no passwords. After Google confirms the identity, the backend applies the registration mode from configuration (`allowlist` by default, `invite` or `open`) and issues its own session: a short-lived access token and a revocable refresh token (stored as a hash). The web gets them in httpOnly, Secure, SameSite cookies; mobile clients will get them in the response body. Telegram sign-in is planned through the same protocol.
  - ✅ Sessions (`services/auth_sessions.py`, table `auth_sessions`): the access token is a JWT signed with `SECRET_KEY` (HS256 only, 15 minutes) that names the user and the session; the refresh token is a random string (30 days) of which only the SHA-256 hash is stored. Every request checks the signature *and* the session row (not revoked, not expired, user active), so signing out or disabling a user takes effect at once. The check reads the database, never process memory, so the backend stays stateless.
  - ✅ `require_auth` returns the signed-in user (`CurrentUser` in endpoint signatures); it accepts the token from the `access_token` cookie (`__Host-access_token` over HTTPS, see below; web) or an `Authorization: Bearer` header (mobile apps). `GET /auth/me` returns the user's profile; `PATCH /auth/me` changes only the profile settings: display name, nickname, language, theme, default avatar, enabled sections and the onboarding mark (unknown fields such as `role` or `email` are rejected; `null` is not a value, except for the default avatar, where it removes the choice).
  - ✅ Google sign-in (`services/google_oidc.py`, `routers/auth_google.py`): authorization code flow with `state`, `nonce` and PKCE (S256). The three one-time values live in a signed, httpOnly cookie for 10 minutes instead of server memory. The callback exchanges the code directly with Google and checks the ID token's issuer, audience, expiry, nonce and verified email; the signature is not checked separately because the token comes straight from Google over HTTPS (OpenID Connect Core 3.1.3.7). PyJWT skips every claim check when the signature check is off, so the checks are switched on explicitly and each is covered by a test.
  - ✅ Who gets in (`services/sign_in.py`): a known Google account signs in its user; otherwise a user with the same verified email gets the account linked (the first admin from `manage_users`); otherwise a new user is created only if the registration mode allows it. Disabled users are refused. Both sign-in endpoints are public (listed in the access test); failures return the browser to the site with `?sign_in_error=<code>`.
  - ✅ Keeping a session (`routers/auth_tokens.py`, public, the refresh token is the credential): `POST /auth/refresh` replaces the refresh token on every use and extends the session (sliding 30 days). The previous token's hash is kept; if it is ever presented again, a copy exists elsewhere, so the session is revoked. Web clients get tokens in cookies, mobile clients in the body. `POST /auth/logout` revokes the session and clears the cookies; it always succeeds.
  - ✅ CSRF (`core/csrf.py`): a data-changing request that carries session cookies must have an `Origin` (or `Referer`) equal to `PUBLIC_URL`; otherwise `403 csrf_failed`. Browsers set these headers themselves, so another site cannot forge them. Requests with an `Authorization` header carry no cookies to abuse and are not checked. SameSite=Lax cookies are the second layer. Chosen over a CSRF token because it needs no extra state or client code and is recommended by OWASP.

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
    API->>API: allowed by the registration mode? user active?
    API-->>B: session cookies (access + refresh)
```

- ✅ Pagination (`schemas/pagination.py`): every list endpoint takes `limit` (1-100, default 50) and `offset` and answers `{items, total, limit, offset}`, with its own page model per list (`WatchlistPage`) so generated clients get clear type names. Lists have a stable order (creation time, then id) backed by indexes.
- ✅ Watchlists (`services/watchlists.py`, `routers/watchlists.py`): everything is reached through `watchlist_members`; a non-member gets `404 watchlist_not_found`, the same as for a watchlist that does not exist, so its existence is not revealed. Owner-only actions (rename, delete, remove a member, transfer ownership) answer members with `403 watchlist_owner_only`. Members see each other's display name, nickname, avatar and role (`GET /watchlists/{id}/members`), never the email. `DELETE /watchlists/{id}/members/{user_id}` with one's own ID means leaving. A manual transfer (`PUT /watchlists/{id}/owner`) checks the new owner's limit of owned watchlists; the automatic hand-over (owner leaves or is purged) does not, so a watchlist is never left without an owner. The owner is stored both as `watchlists.owner_id` and as the member with the `owner` role; only the service changes them, together. When the owner leaves or their account is purged, the longest-standing member becomes the owner; the last member leaving deletes the watchlist. `watchlists.owner_id` has no `ON DELETE CASCADE` on purpose: the purge hands the watchlists over first. Per-user limits come from settings (`MAX_WATCHLISTS_PER_OWNER`, 50; `MAX_WATCHLIST_MEMBERS`, 50) and answer `409` with a dedicated code.
- ✅ Watchlist entries (`models/title.py`): `titles` with the shared status, note, watch date and series progress; `title_ratings` per member (1-10, checked by the database); `watchlist_labels` per watchlist; `genres` is a fixed list of TMDB's movie and TV genres in English and Russian, inserted by its migration with fixed UUID5 IDs (the Russian names are written as escapes, since code stays free of Cyrillic). A TMDB title is identified by its type and ID together (TMDB numbers movies and TV shows separately) and appears in a watchlist once; entries added by hand have neither. Deleting a watchlist deletes its entries, labels and ratings through foreign keys; a purged account's ratings go with it, its entries stay.
- ✅ Entries API (`services/titles.py`, `routers/titles.py`): `GET /titles?watchlist_id=` lists one watchlist's entries with filters (statuses, kinds, a genre, text in the title or original title) and a sort (newest, oldest, title, year either way, recently watched), always ending with the ID so pages never overlap; genres are loaded in one extra query per page. Any member adds, edits (only the fields sent change; the TMDB link and the watchlist never change) and deletes entries; a non-member gets `404 watchlist_not_found` or `404 title_not_found`. Marking an entry watched records today's UTC date unless the client sends the user's local date. A TMDB title already in the watchlist answers `409 title_already_in_watchlist`; entries per watchlist are limited (`MAX_TITLES_PER_WATCHLIST`, 5000). `GET /genres` returns the fixed genre list unpaginated, a small reference list clients keep. Text search lowercases both sides; on SQLite `core/db.py` replaces `lower()` with a Unicode-aware one, so Russian is case-insensitive as on PostgreSQL.
- ✅ Labels and ratings (`services/labels.py`, `routers/labels.py`, the rating endpoints in `routers/titles.py`): any member creates, renames, recolours and deletes the watchlist's labels (names unique ignoring case, colours from a fixed palette of codes the clients draw, `MAX_LABELS_PER_WATCHLIST`, 50) and puts them on entries; a label of another watchlist answers `422 label_not_found`. Each member sets or removes their own rating (`PUT/DELETE /titles/{id}/rating`); every entry carries the viewer's own rating, the average and the count, computed for a whole page in two grouped queries, and `GET /titles/{id}/ratings` lists everyone's ratings with name, nickname and avatar, never the email. Filters by label and "not rated by me" (the quick rating screen); sort by top rated. A member who leaves or is removed takes their ratings in that watchlist with them, so averages count current members only.
- ✅ Title search (`services/tmdb.py`, `routers/media.py`): `GET /media/search?q=` asks TMDB's multi search in the user's language (`en-US` / `ru-RU`) and returns movies and TV shows only (people and malformed items are dropped), each ready to become an entry: title, original title, year, poster path, overview, our genre IDs mapped from TMDB's, and a suggested kind (Japanese animation is anime, other animation a cartoon or an animated series). With `watchlist_id` (members only) results already in that watchlist carry the entry's ID. Only the backend holds the token (`TMDB_API_TOKEN`, sent in the `Authorization` header, never in the URL); TMDB receives the query text and the language, nothing about the user. Without a token, or when TMDB fails or is slow (5-second timeout), search answers `503 media_search_unavailable` and entries can still be added by hand. Searches are rate-limited per user (`RATE_LIMIT_MEDIA_SEARCH`, 60 a minute). TMDB's API terms require attribution, forbid keeping its data longer than 6 months and forbid using it with AI applications; the stored data and its refresh are described next.
- ✅ TMDB data on entries (`services/tmdb.py` `fetch_details`, `services/tmdb_refresh.py`, `cli/refresh_tmdb.py`): adding a TMDB entry makes one TMDB request (details in English with all translations) and stores both names (`title_en`, `title_ru`), the original name, year and poster; these replace what the client sent, and if TMDB cannot be reached the client's values stay until the next refresh. Each member sees the name in their own language (Russian falls back to English, then to the entry's own `title`); sorting by name and text search use the same rule, and search matches either language. Renaming an entry clears its TMDB names (`title_edited`), so everyone sees the new name and refreshes keep it; the original name, year and poster of a linked entry come only from TMDB (`422 tmdb_field_not_editable`). The TMDB API terms forbid keeping TMDB data longer than 6 months: `scripts/refresh_tmdb.py`, run daily on the server, fetches again up to `TMDB_REFRESH_BATCH` (1000) TMDB titles not refreshed for `TMDB_REFRESH_AFTER_DAYS` (120, at most 170) days, never-fetched ones first, one request per TMDB title for every watchlist that holds it, committing after each; a refresh that changes nothing leaves `updated_at` alone (clients sync by it). A title TMDB no longer has loses its link and poster and becomes a hand entry with its name. Entries are the only copy of TMDB data: deleting an entry deletes it.
- ✅ TMDB on the website and the server: posters are loaded by the browser straight from `https://image.tmdb.org` (the only outside address in the CSP `img-src`), so TMDB sees the visitor's IP address; the privacy policy says so and that searches send TMDB only the query text and the language. The attribution the TMDB terms require (TMDB's logo, smaller than ours, and the "not endorsed by TMDB" notice) is the `TmdbAttribution` component on the privacy page and at the bottom of the profile. On the server `lifebase-tmdb.timer` runs `scripts/refresh_tmdb.py` daily and reports to monitoring like the other jobs (`docs/OPERATIONS.md`).
- ✅ Demo data (`seed/watchlist.json`, `scripts/load_demo.py`): made-up people, two watchlists, entries, labels and ratings for local development and screenshots. Demo people cannot sign in, so `--member` adds the developer's own local account to the demo watchlists. The loader refuses `APP_ENV=production` and refuses to load twice.
- ✅ Invites (`services/invites.py`, `routers/invites.py`, the invite endpoints in `routers/watchlists.py`): the owner creates a one-time link (`POST /watchlists/{id}/invites`) that works for `INVITE_LIFETIME_DAYS` (7) days. The token (32 random bytes) is in that response only, together with the link to the website's `/invite/<token>` page (the website also shows it as a QR code); the database keeps its SHA-256 hash, so a copy of the database gives no working links. The owner lists open invites without their links and revokes them (the row is deleted). A signed-in person opens the link (`GET /invites/{token}`: watchlist name, member count, the inviter's name, nickname and avatar, never the email) and accepts it (`POST /invites/{token}/accept`): they join as a member and the watchlist section is enabled for them. The invite is marked used by one conditional `UPDATE`, so two people cannot use one link; an existing member does not use it up. Unknown, used, revoked and expired links all answer `404 invite_not_found`, so nothing about them is revealed. Limits: open invites per watchlist (`MAX_OPEN_INVITES_PER_WATCHLIST`, 20), members (`MAX_WATCHLIST_MEMBERS`, 50, checked on creating and on accepting) and invites created per user (`RATE_LIMIT_INVITES`, 30/1h). The daily `purge-deleted` job deletes used and expired invites; a purged account's invites go with it.
- ✅ Signing in with an invite: the website sends a signed-out visitor to `/auth/google/start?invite=<token>`; the token waits in a short-lived httpOnly cookie (`pending_invite`, as long as the sign-in flow) and is read in the callback. In the `invite` registration mode a new person is signed up only with an open invite and joins its watchlist in the same transaction, which uses the invite up (one link, one person); if the watchlist is full, nobody is signed up. In every other case (an existing account, another mode) the browser returns to `/invite/<token>`, where the person sees the preview and accepts.
- ✅ Rate limiting (`services/rate_limits.py`, `core/rate_limiting.py`): fixed-window counters in the `rate_limit_counters` table, one row per key (`<bucket>:user:<id>` or `<bucket>:ip:<hash>`), incremented by one atomic `INSERT ... ON CONFLICT DO UPDATE ... RETURNING` on SQLite and PostgreSQL, so several backend instances share them. A request over a limit answers `429 rate_limited` with `Retry-After`; Google sign-in, a browser navigation, returns to the site with `?sign_in_error=rate_limited` instead. Limits come from settings as `<count>/<number><s|m|h|d>`: sign-in per client address (`RATE_LIMIT_SIGN_IN`, 30/15m; start and callback both count), avatar uploads per user (`RATE_LIMIT_UPLOADS`, 20/1h), nickname checks per user (`RATE_LIMIT_USERNAME_CHECKS`, 60/1m), invites created per user (`RATE_LIMIT_INVITES`, 30/1h); search gets its own in its step. The client address comes from `X-Forwarded-For`: the server's shared Caddy replaces any value a client sends, LifeBase's Caddy trusts only the private Docker network, and uvicorn takes the address the shared Caddy wrote. The daily `purge-deleted` job also deletes expired counters.
- 🚧 Ready for mobile apps: all logic is in the API, auth sessions record the client type (refresh and sign-out already accept tokens in the body for mobile clients), UUID keys and `updated_at` allow future offline sync, and the OpenAPI schema is kept clean for generated Kotlin and Swift clients.
- 🚧 Ready to scale: the backend keeps no state in process memory (sessions live in the database, the sign-in flow state in a signed cookie), so several instances can run behind the proxy; lists are paginated and queried through indexes.

## 5. Two languages

The portal is bilingual (English and Russian) from day one. The rule that makes this cheap: **the API is language-neutral.**

- The API returns data and codes: statuses (`want`, `done`), kinds (`movie`, `anime`), error codes (`title_not_found`). It never returns UI phrases.
- ✅ Each client translates codes with its own translation files. The website uses react-i18next with one JSON file per language (`web/src/locales/`); keys are typed, and tests check that every language has the same keys and that every API error code is translated.
- ✅ The user's language is stored in the profile (`users.locale`, changed with `PATCH /auth/me`). Before sign-in the website uses the browser's preferred language (or the build-time default `VITE_DEFAULT_LOCALE`); after sign-in it switches to the profile's language, except during onboarding, where the language chosen on the welcome screen stays until the user saves one. `<html lang>` follows the current language. Dates are formatted with the browser's `Intl` in the current language.
- 🗓️ Reference data that users see (genres) stores names in both languages; user-generated content (notes, exercise names) is not translated.

Why: translations live where the text is shown, so web, mobile and the bot can each format text for their screen, and adding a language does not touch the backend logic.

The repository itself is written in English; a pre-commit hook rejects Cyrillic outside the Russian README, Russian translation files and demo data.

## 6. Delivery pipeline

```mermaid
flowchart LR
    Dev[Change on a branch] --> Commit{git commit}
    Commit -->|pre-commit hooks:<br/>gitleaks, ruff, mypy,<br/>english-only, file hygiene| Push{git push}
    Push -->|pre-push hook: tests| PR[Pull request]
    PR --> CI[CI on GitHub:<br/>lint, mypy and tests 3.12 and 3.14,<br/>website checks and build,<br/>gitleaks full history]
    CI -->|all green| Review[Author approves]
    Review --> Merge[Squash merge into main]
```

Each layer catches problems as early and as cheaply as possible:

| Layer | Where | What it checks |
|---|---|---|
| pre-commit hooks | Developer machine, on commit | Secrets (gitleaks), lint and format (ruff; oxlint and Prettier for the website), strict type check (mypy; TypeScript for the website), English-only text, line endings, large files |
| pre-push hook | Developer machine, on push | Backend and website tests |
| Push protection | GitHub, on push | Known secret formats |
| CI | GitHub Actions, on every PR | All hooks on all files, type check and tests on the minimum and current Python with a coverage threshold; website format, lint, type check, tests (Vitest) with a coverage threshold and build; secret scan of the full history |
| Branch protection | GitHub, on merge | `main` changes only through a PR with all CI checks green, also for the owner |

Supporting decisions: CI has read-only permissions and pins third-party actions to commit SHAs; Dependabot proposes dependency updates weekly; secret scanning watches the public repository.

## 7. Security and privacy

- No own passwords: users sign in with Google. Registration is configurable (`allowlist`, `invite`, `open`) and closed by default; the first admin is created by a script. Disabling a user revokes all their sessions. Refresh tokens rotate; data-changing cookie requests pass a CSRF check. ✅
- Uploaded avatars (`services/avatars.py`): only JPEG, PNG or WebP recognized by content (Pillow), up to 5 MB and 50 million pixels (a small file can describe a huge image); stored as a centered 512x512 WebP rebuilt from the pixels, so the photo's metadata (location, camera) is dropped. The picture is served without sign-in by an address containing a random token (`GET /api/v1/avatars/{token}`, the only public endpoint with user data, agreed with the author): the API gives the address only to people allowed to see the user, and a new upload or removal makes the old address stop working. ✅
- Rate limiting stores client addresses only as SHA-256 hashes keyed with `SECRET_KEY` (`sign_in:ip:<hash>`), for at most two days; the privacy policy says so. ✅
- Users delete their own accounts with a grace period (`services/account_deletion.py`): the request (confirmed by typing the account's email) schedules the deletion `ACCOUNT_DELETION_GRACE_DAYS` ahead and ends every session; signing in again only allows reading the profile and cancelling; a daily `manage_users.py purge-deleted` deletes due accounts. Every table with personal data references `users` with `ON DELETE CASCADE`, and a test checks generically that no such table keeps a purged user's rows, so new tables are covered automatically. Copies in encrypted backups disappear as old backups expire. ✅
- Shared watchlists are visible only to their members; invites are one-time, expire and are stored as hashes. 🗓️
- Personal data is isolated by `user_id`, and tests verify that one user cannot read another user's data. The test fixtures `user_a` and `user_b` (two signed-in users) are ready; each data section adds its own isolation tests. 🚧
- Secrets exist only in the server environment and in GitHub Actions secrets; clients contain none. A leaked secret is rotated, not just deleted from history.
- Real data lives only in the server database and in `private/` for import; examples, tests and screenshots use made-up data from `seed/`.
- 🗓️ The assistant uses a separate account with limited permissions, asks for confirmation before bulk or irreversible actions, and logs every operation.
- Backups are encrypted, stored off the server, and restores are tested (see [Deployment](#8-deployment-)). ✅

The full list of rules is in [CLAUDE.md](../CLAUDE.md#security-and-privacy).

### Website and the API

- The OpenAPI schema is committed as `docs/api/openapi.json`, written by `scripts/export_openapi.py`. A backend test fails when the file no longer matches the code, so the contract cannot drift silently. The schema's title and version are constants, not settings, so it is identical on every machine.
- The website's client (`web/src/api/generated.ts`) is generated from that file by orval: one typed function and one TanStack Query hook per operation. CI regenerates it and fails if the committed file differs. Android and iOS clients will be generated from the same file.
- Every request goes through `web/src/api/http.ts`: it sends the session cookies, turns error answers into `ApiError` with the code from the API (clients translate codes), and on `401` refreshes the session once and repeats the request. Refreshes are serialized within a tab and across tabs (Web Locks API): the backend rotates the refresh token on each use and revokes the session when a replaced token comes back, so parallel refreshes would sign the user out.
- TanStack Query caches server data and retries only network and server failures (5xx), never client errors (4xx).

### Website pages and the session

- Public pages: the welcome screen (`/welcome`: Google sign-in, the privacy notice, a language switch and the reason a sign-in failed), the privacy policy (`/privacy`, both languages, the operator's email from the build setting `VITE_PRIVACY_CONTACT_EMAIL`) and onboarding (`/onboarding`).
- Every other page sits behind `SessionGate` (`web/src/auth/`), which reads the profile (`GET /auth/me`): visitors go to the welcome screen, users who have not finished onboarding go to it, and an account scheduled for deletion sees only the page that cancels the deletion or signs out. The backend enforces the same rules; the gate only shows the right page.
- ✅ Nicknames (`services/usernames.py`): every user has a unique `username` that other people see next to the display name, so they can tell who is who; the email is never shown to others. It is stored in lower case (Latin letters, digits, `_`, 3-30 characters), so uniqueness ignores case. Sign-up suggests one from the display name (Russian letters transliterated), never from the email, which would leak it. Onboarding may change it freely; afterwards it changes at most once in 30 days, so nobody can quickly take a name another person just gave up. A few names (`admin`, `support`, ...) are reserved. `GET /auth/username-availability` lets clients say "free" or "taken" while the user types; a unique constraint still decides when two people pick the same name at once.
- Onboarding has at most three steps (name, nickname and avatar, language and theme, sections with nothing preselected), each can be skipped, and the profile is saved once at the end. Sections get their own short setup when they are first used.
- The profile page (`/profile`) saves every change at once, like phone settings (the name and the nickname have their own Save buttons): name, nickname, avatar (a default picture or an upload, checked for size before it is sent), language, theme, enabled sections, sign-out and account deletion, which needs the account's email typed in and then shows the deletion date on the welcome screen.
- After sign-in the profile decides the language (`LocaleSync`), the theme (`ThemeSync`) and which sections appear in the navigation and on the home page.
- Pages get the signed-in user from the gate (`useCurrentUser`, a React context), not from the query cache directly, so a page never renders without a user when the cache is cleared at sign-out or deletion.
- Website tests (Vitest, Testing Library) render whole routes against an in-memory fake API (`web/src/test/fakeApi.ts`) with made-up users, so flows such as onboarding or account deletion are tested end to end in the browser code without a backend.
- Website build settings (`VITE_*`, see `web/.env.example`) are compiled into the website and visible to everyone, so they never hold secrets.

### Local development

The website's development server (Vite, http://localhost:5173) forwards every `/api` request to the backend (port 8000). The browser sees the website and the API on one origin, exactly as in production behind Caddy, so session cookies, the CSRF `Origin` check and the Google redirect work locally without CORS. Locally `PUBLIC_URL` is therefore the development server's address.

## 8. Deployment ✅

One VPS running Docker Compose (`docker-compose.yml`). The same file runs locally in Docker Desktop, which is the rehearsal for every release; there is no separate staging server.

```mermaid
flowchart LR
    User[Browser / app] -->|HTTPS 443| Edge
    subgraph Server[One VPS]
        Edge[shared Caddy<br/>infra repository<br/>HTTPS, routing by host] -->|LifeBase host| Caddy
        Edge -->|other host names| Other[other projects]
        Caddy[caddy<br/>headers,<br/>website files] -->|/api/*| Backend[backend<br/>uvicorn, FastAPI]
        Migrate[migrate<br/>runs once per release] --> Data
        Backend --> Data[(data volume<br/>SQLite + uploaded files)]
    end
```

- ✅ **Images.** `backend/Dockerfile` (Python, the application, migrations and `manage_users.py`, running as an unprivileged user) and `deploy/caddy/Dockerfile` (builds the website with Node.js, then keeps only the static files in a Caddy image). `.dockerignore` keeps `.env` files, `data/`, `private/` and local tools out of every image.
- ✅ **Subdomains.** The server hosts several projects on subdomains of one domain: the bare domain is the author's own site, LifeBase has its own subdomain, a later demo gets another. One shared Caddy from the [infra](https://github.com/Pcinnabon/infra) repository owns ports 80 and 443, obtains every certificate and forwards each host name over the Docker network `edge` to the project's own Caddy (`deploy/compose.edge.yml` joins LifeBase with the alias `lifebase-web`). LifeBase publishes no ports and keeps its own headers and routing, tested here. Sibling subdomains share cookies set for the parent domain, so LifeBase's cookies are `__Host-` cookies over HTTPS: the browser accepts them only from LifeBase's own host. Locally `deploy/compose.https.yml` puts a small Caddy at `https://localhost` in the shared Caddy's place, so the rehearsal has the same two layers.
- ✅ **Caddy** of LifeBase speaks plain HTTP inside Docker behind the HTTPS front (it keeps the client address and scheme the front sends), forwards only `/api/*` to the backend (so its `/docs` stays private), serves the website with browser routing, and adds security headers: HSTS (`CADDY_HSTS_MAX_AGE`, 0 locally), a strict Content Security Policy (own scripts only), no framing, no MIME sniffing, a limited referrer and permissions. Request bodies over 6 MB stop at Caddy. Built assets are cached for a year (their names change with content), `index.html` is revalidated on every visit, so a release reaches users at once.
- ✅ **Migrations** run in a one-shot `migrate` container; the backend starts only after it succeeds, so several backend instances never migrate at once.
- ✅ **Backend** runs one uvicorn process (SQLite has one writer), is not published on the host, and trusts the forwarded headers of Caddy on the private Compose network, so logs see the real client address and scheme. A Docker health check calls `/api/v1/health`; Caddy starts once the backend is healthy.
- ✅ **Configuration.** One env file next to `docker-compose.yml` (`.env` on the server, `.env.docker` locally, both outside Git). Compose passes each backend setting by name (a test checks the list against `Settings`), so nothing else in the file reaches a container. Website settings (`VITE_*`) are build arguments. Containers default to `APP_ENV=production`, which refuses to start without the security settings.
- ✅ **Data** lives in the `data` volume (database and uploaded files), the one thing backups must cover. Container logs are capped at 3 x 10 MB each.
- ✅ **Server.** A VPS in Europe (2 vCPU, 4 GB) with Ubuntu LTS; the domain's DNS points to it directly (no proxy in front, the shared Caddy holds the certificates). Hardening: SSH by key only (no passwords, no root), a firewall that admits only SSH (rate limited), HTTP and HTTPS, daily automatic security updates with a nightly reboot when a kernel needs it. Docker publishes ports past the firewall, so only the shared Caddy publishes any. Every step and the config files live in the separate [infra](https://github.com/Pcinnabon/infra) repository, which serves several projects from this server (see Subdomains below).
- ✅ **Releases.** GitHub Actions builds both images on every change to `main` and pushes them to GitHub Container Registry, tagged with the commit; the server never builds. `scripts/deploy.py` (run by hand from the administrator's machine, so the server key never goes to GitHub) copies the Compose files, records the release tag on the server and restarts the containers; deploying an older tag is the rollback. A systemd timer runs the daily purge of deleted accounts. Details: [docs/OPERATIONS.md](OPERATIONS.md).
- ✅ **Backups.** Daily, encrypted on the server by restic and sent to a private Cloudflare R2 bucket (another company than the hosting provider); about three months of snapshots; the token is limited to that bucket and the server's addresses; the encryption password is also kept outside the server. A restore script saves the current state first, so a restore can be undone; the restore was tested on the live server. Details: [docs/OPERATIONS.md](OPERATIONS.md), section 3.
- ✅ **Monitoring.** Healthchecks.io receives heartbeats: the server checks its own site through the public address every 5 minutes, and the daily backup and account purge report success or failure. A missing or failed heartbeat alerts the administrator in Telegram; a dead server is noticed because its heartbeats stop. Logs are size-capped. Details: [docs/OPERATIONS.md](OPERATIONS.md), section 4.

If the load ever grows, the steps are PostgreSQL and more backend containers behind the same proxy, which the stateless backend allows. There are no microservices, queues or orchestrators: one backend serves thousands of users.

## 9. Key decisions

| Decision | Alternatives considered | Why |
|---|---|---|
| Python + FastAPI | Django, Node.js | Typed request validation and an OpenAPI schema out of the box; small and explicit |
| SQLAlchemy 2 + Alembic | Raw SQL, Django ORM | Database-independent code, versioned schema changes, mature tooling |
| SQLite first, PostgreSQL later | PostgreSQL from day one | No administration for a few users; the switch is a configuration change |
| One versioned API for all clients | Separate backends per client | Business logic in one place; clients stay thin |
| Sign-in with Google (OpenID Connect), own sessions | Own passwords; hosted auth services (Firebase Auth, Auth0) | No passwords to hash, reset or protect from brute force; a standard protocol that Telegram also supports; no third-party service holding the user list |
| Designed for thousands of users, hosted for a few | Design only for the small group | A portfolio project must show code that scales; hosting costs stay matched to real use |
| UUID primary keys | Auto-increment integers | Clients (offline PWA, mobile apps) can create records without the server; IDs do not reveal record counts |
| Watchlists owned by a user, shared by invitation; registration mode in configuration | One watchlist for all users; no sign-up at all | Works both for a closed group and for many unrelated users; the real deployment stays closed |
| Website first, native apps later | Web and apps in parallel | One client at a time; the API is designed for apps from the start, so they need no backend rewrite |
| react-i18next for website translations | react-intl (FormatJS), Lingui | The most used React translation library, supports TypeScript 7 and typed keys; plain JSON files that other clients (the bot) can reuse |
| OVHcloud VPS in Europe, Cloudflare Registrar for the domain (DNS only) | Hetzner, netcup, regional providers; Cloudflare proxy | Most resources for the price among the compared providers; Compose makes moving easy; DNS-only keeps Caddy in charge of certificates and avoids depending on the proxy's reachability |
| restic backups to Cloudflare R2 | Provider snapshots only, rsync to another server, Backblaze B2 | Encrypted before upload, deduplicated, with retention built in; R2's free tier and free downloads fit the size; a different company than the hosting provider |
| Heartbeat monitoring with Healthchecks.io | An uptime service polling the site, own Telegram bot, scheduled GitHub Actions | One free service covers the site and the scheduled jobs and alerts in Telegram; a watcher outside the server notices when the server itself is gone; own bot on the same server could not report its own outage |
| Caddy as the reverse proxy | nginx + certbot, Traefik | Automatic HTTPS certificates and renewal with no extra tools, a short readable configuration, HTTP/3 |
| Projects on subdomains of one domain behind one shared Caddy | A domain or a server per project; paths (`/lifebase`) on one site | No extra cost; each project keeps its own origin, cookies and PWA scope; only one process can own ports 80 and 443 |
| `__Host-` cookie names over HTTPS | Bare names with narrow paths; `__Secure-` prefix | Sibling subdomains could otherwise set a cookie for the parent domain and push a session of their choosing; the price is Path `/`, so the refresh token also reaches the other API paths of the same host |
| Tailwind CSS + shadcn/ui for the website | MUI, Mantine, Chakra UI | The whole look (colors of both themes, radii, fonts) lives in CSS variables in one file, and the component code is ours, so a custom design does not fight a library's own style; Radix primitives underneath keep menus and dialogs accessible |
| Profile changes save at once, like phone settings | One Save button for the whole page | Nothing is lost by leaving the page, and it is how settings work on the phones the portal is mostly used on; only the free-text name has its own Save button |
| React Router | TanStack Router | The most used React router, mature and simple; used for plain browser routing without server rendering, since all logic lives in the API |
| Files: product files in the repository, user files behind a storage layer (`core/storage.py`) | Files in the database; an object storage service from day one | A directory inside the backed-up data folder costs nothing and is simple to back up; the storage interface lets configuration switch to an S3-compatible bucket when several backend instances or many files need it; user files never enter the public repository |
| Offset pagination (`limit`, `offset`, `total`) | Cursor (keyset) pagination | Simplest for every client and enough at the expected sizes with indexes on the sort columns; a cursor can be added to a list later without breaking the old parameters |
| Rate-limit counters in the database (fixed windows) | Counters in process memory; Redis; limits only in Caddy | Several backend instances share the counters without another service; fixed windows need one row per key and one atomic statement; limits per user, not only per address, need the application |
| Language-neutral API | Translated API responses | One set of translations per client, no UI text in the backend |
| oxlint + Prettier for the website | ESLint | The official Vite template uses oxlint; it is much faster and checks types through the TypeScript 7 compiler, which typescript-eslint does not support yet |
| orval + TanStack Query for the web client | openapi-typescript + openapi-fetch, hey-api; hand-written fetch code | Typed functions and React hooks generated from the schema; the popular alternatives use TypeScript's compiler API, which TypeScript 7 no longer provides |
| Monorepo | One repository per client | Shared history, one CI, API and clients change together |
| One VPS with Docker Compose | Kubernetes, serverless | Matches the scale; simple to run, back up and restore |
| No separate staging server; the local Docker Compose setup is the rehearsal | A staging VPS | Halves hosting cost and upkeep for a small group; the same images and Compose file run locally before every release |
| PR-only `main` with CI and squash merge | Direct commits | Every change on `main` is reviewed, tested and easy to read in history |

## 10. Keeping this document current

Update this document in the same PR whenever the structure, a component's responsibility or a key decision changes, and move items from 🗓️ to ✅ as they are implemented.

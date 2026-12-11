# LifeBase

A portal for personal and shared use: watchlists shared by invitation and personal workout tracking with charts and statistics. The real deployment serves a small group (2-10 people, so hosting is sized for that), but as a portfolio project the design must scale to thousands of users. One backend with a versioned API serves a web app (PWA) and, later, native Android and iOS apps and an assistant that manages data with plain-language commands.

## Key traits
- **One API for all clients.** Web, Android, iOS, the Telegram bot and the assistant use the same endpoints. All business logic lives in the backend; clients only display data.
- **Personal data isolation.** Every query for personal data is filtered by user, and shared data by list membership; isolation is covered by automated tests.
- **Designed to scale, sized small.** Nothing that blocks growth: a stateless backend, indexes and pagination everywhere, a path to PostgreSQL and several backend instances. Still no microservices, queues or orchestrators: one well-built backend serves thousands of users.
- **No secrets or real data in the repository.** Configuration comes from the environment; demo data lives in `seed/`.
- **Configuration over hardcoding.** Names, addresses, domains and access lists come from configuration and user profiles.
- **Two languages.** The interface is in English and Russian from day one (see "Language and internationalization").
- **Simple operations.** One VPS, Docker Compose, SQLite with a path to PostgreSQL, regular backups.
- **Natural-language assistant.** Commands like "mark the last 5 days as sick" go through the same API, with confirmation of bulk actions and a log.

## Sections
- **Watchlist:** movies, series, cartoons, anime. A user creates watchlists and can invite other people into them. Entry status is shared within a watchlist; ratings are per user and visible to the other members; entries have genres from a fixed list and the watchlist's own labels; titles are found through TMDB search.
- **Workouts:** training program, actual sets (reps, weight) editable after the fact, body weight, reasons for missed workouts, calendar, charts and statistics, automatic plan shift after a break. Personal data.
- **Later:** notes, to-dos and other sections.

The portal is a hub of sections (mini-apps): each user enables the sections they use. Navigation and the home page (a summary of cards, one per enabled section) are built from the enabled sections; a section may ask for its own data when it is enabled (for example height and weight for workouts).

## Language and internationalization
**Project language**
- Everything in the repository is in English: code, comments, docstrings, configs, commit messages, PRs, documentation, this file.
- The README exists in two separate files: `README.md` (English, shown by GitHub) and `README.ru.md` (Russian), with a language switcher at the top. Any README change updates both files.
- Conversation with the author is in Russian (personal instructions), the project itself is in English.
- The GitHub Wiki is the exception: plain-language guides for the author in Russian (see "Wiki" under "Task tracking"). It lives outside the repository, so the `english-only` hook does not apply.
- The `english-only` pre-commit hook rejects Cyrillic everywhere except `README.ru.md`, `seed/` and Russian UI translation files (`web/**/locales/ru/`).

**Bilingual portal (en, ru)**
- The API is language-neutral: it returns data, enum codes (`want`, `done`, `movie`, ...) and machine-readable error codes (e.g. `title_not_found`), never UI phrases. Clients translate codes into the user's language, so web, mobile and the bot share the same keys.
- UI strings live in translation files (one per language, `web/src/locales/<language>/translation.json`, react-i18next), never in components. Keys are typed: a misspelled key fails the type check. Tests check that all languages have the same keys (plural forms aside) and that every `ErrorCode` has a translation (`errors.<code>`); error messages come from `errorMessage()` in `web/src/i18n/errors.ts`.
- The user's language is stored in the profile (`users.locale`: `en` / `ru`). Before login the client uses the browser language, falling back to the configured default (`VITE_DEFAULT_LOCALE` at build time, English if unset); after sign-in the profile language wins (`LocaleSync`), except during onboarding, where the language chosen on the welcome screen stays until the user saves one.
- Dates and numbers are formatted on the client according to the user's locale.
- User-visible reference data (genres) stores names in both languages. User-generated content (notes, exercise names, program) is not translated.
- External data (TMDB) is requested in the user's language. An entry from TMDB keeps TMDB's names in English and Russian, and every member sees it in their own language; a name edited by hand is the same for everyone. TMDB data is fetched again before the TMDB API terms' 6-month limit (`scripts/refresh_tmdb.py`).
- The assistant understands both languages and replies in the user's language.

## Tech stack
- **Backend:** Python 3.14 (minimum 3.12), FastAPI, SQLAlchemy 2, Alembic (migrations), Pydantic, pydantic-settings, PyJWT (signed access tokens), httpx2 (outgoing HTTP calls and the test client; the successor of httpx with the same API), Pillow (uploaded images), python-multipart (file uploads). Virtual environment `.venv` in the repository root. Pinned dependencies: `backend/requirements.txt` (runtime), `backend/requirements-dev.txt` (plus tests and tooling).
- **Database:** SQLite to start, code kept compatible with PostgreSQL.
- **Sign-in:** Google via OpenID Connect (no own passwords); Telegram later through the same protocol (backlog issue). The backend issues its own session after the provider confirms the identity.
- **Web:** React + TypeScript 7 + Vite in `web/`, Node.js 26 LTS (`web/.node-version`, npm with `package-lock.json`; install scripts of dependencies stay denied in `allowScripts`), API client generated by orval, server data through TanStack Query, PWA (installable to the home screen on Android and iOS), mobile-first, react-i18next for translations, Tailwind CSS with shadcn/ui components (their code lives in `web/src/components/ui/`, added with `npx shadcn add <name>`), React Router (plain browser routing, no server rendering), lucide icons.
- **Charts:** Recharts or Chart.js.
- **Movie data:** TMDB API (Read Access Token in `TMDB_API_TOKEN`, sent only by the backend in a header), cached in our own database. The TMDB API terms forbid keeping TMDB data longer than 6 months and using it with AI applications.
- **Tests:** pytest with coverage (pytest-cov) for the backend, Vitest for the web.
- **Code quality:** pre-commit with gitleaks, ruff and file hygiene hooks; oxlint (type-aware, through `oxlint-tsgolint`) and Prettier for the website; GitHub Actions CI; Dependabot.
- **Deployment:** Docker Compose on one VPS; one shared Caddy for HTTPS in front of every project on the server (the `infra` repository), LifeBase's own Caddy behind it serves the website and `/api`. Local development on Windows (Docker Desktop + WSL2).
- **Mobile clients:** Android, then iOS (cloud builds). The technology is chosen before the Android stage, favouring shared code for both platforms (Kotlin/Compose Multiplatform or Flutter).

## Architecture principles
- The API is versioned from day one (`/api/v1/...`); the OpenAPI schema is always current and clients are generated from it. The schema is committed as `docs/api/openapi.json` (`scripts/export_openapi.py`; a backend test fails when it is stale); every operation has an explicit `operation_id` (clients name their functions after it). After an API change: export the schema, then `npm --prefix web run api:generate` (CI checks that `web/src/api/generated.ts` matches). All web requests go through `web/src/api/http.ts` (cookies, `ApiError` with the API's error code, automatic session refresh serialized across tabs).
- API changes stay backward compatible while installed apps exist.
- Authentication supports web and mobile: a short-lived access token and a refresh token (only its hash is stored), delivered in httpOnly cookies to the web and in the response body to mobile clients.
- Dates in ISO 8601 with time zone; units in one system (kg, meters, seconds).
- Every personal table has `user_id`; shared data is reached through membership (for example `watchlist_members`).
- Primary keys are UUIDs, so clients can create records offline; personal and shared tables have `updated_at`.
- The backend is stateless: sessions, rate-limit counters and similar state live in the database, never in process memory, so several instances can run side by side.
- Errors have one format: `{"error": {"code": "...", "details": [...]}}`. Codes are listed in `ErrorCode` (`backend/app/schemas/errors.py`); code raises `ApiError(status, ErrorCode.X)`, and `backend/app/core/errors.py` converts every error (including validation and unexpected ones) to this format. Validation details carry only the location and type of a problem, never the submitted values; unexpected errors reveal nothing about internals. A new code is added to `ErrorCode` and to the clients' translations.
- Every endpoint requires authentication unless its router is in `PUBLIC_ROUTERS` (`backend/app/main.py`); new routers go to `PROTECTED_ROUTERS`. `backend/tests/test_access.py` checks through the OpenAPI schema and real requests that only the endpoints in its `PUBLIC_ENDPOINTS` list are reachable without sign-in; making an endpoint public is a security decision agreed with the author.

**Ready for mobile apps.** The website is built first and completely; native apps come after it. While building the website:
- All logic stays in the API: no server-rendered pages and no web-only endpoints, so an app can do everything the website does.
- Auth sessions record the client type; mobile sign-in later needs only one new endpoint (exchange a Google token from the native SDK for our session).
- The OpenAPI schema is kept clean (clear operation names, documented errors), because Kotlin and Swift clients will be generated from it.
- UUID primary keys and `updated_at` make offline sync possible later (offline logging in the gym is a likely need).
- Lists are paginated (`limit`, `offset`, `total`; `backend/app/schemas/pagination.py`); responses use ISO dates and codes instead of text.
- Once the first app is installed, `/api/v1` is never broken.

## Repository layout
One repository for all clients.
```
LifeBase/
  README.md          # English
  README.ru.md       # Russian
  CLAUDE.md
  .env.example
  docker-compose.yml # migrate, backend, caddy; settings from an env file
  deploy/caddy/      # Caddyfile and the web image (website build + Caddy, plain HTTP behind the shared Caddy)
  deploy/compose.*.yml # Compose overrides: edge (the server's shared Caddy), https (local HTTPS front)
  deploy/server/     # LifeBase's scripts and timers on the server (backups, restore, account purge, site check)
  backend/           # Dockerfile at the top
    app/
      main.py
      core/        # settings, database, security, dependencies
      models/      # SQLAlchemy models
      schemas/     # Pydantic schemas
      routers/     # auth, titles, sessions, program, assistant
      services/    # business logic (external APIs, bulk operations)
    migrations/
    tests/
  web/             # website (PWA): pages, components, api, locales
  android/         # later
  ios/             # later
  seed/            # demo data
  docs/            # architecture, decisions, diagrams
  scripts/         # user creation, backup, restore, import, dev helpers
  private/         # excluded from Git: real data for import, product notes
```

## Data model
ISO 8601 dates, weight in kg, time in seconds. All `id` columns are UUIDs. People's names are not in the code; the UI uses `users.display_name`.

**Common**
- `users`: id, email (unique, stored in lower case), display_name, locale (en / ru), telegram_id (nullable), role (user / admin / assistant), is_active, theme (system / light / dark), onboarding_completed_at (null until the first-visit setup is done), default_avatar (code of a default picture, plain text so codes can be added without migrations), avatar_token (random name of the uploaded picture; it is part of the picture's public address and changes with every upload; an uploaded and a default avatar are never set together; never the provider's photo), deletion_scheduled_at (when a requested account deletion is carried out; null if none), username (unique nickname shown to other people next to the display name: Latin letters, digits and underscores, 3-30 characters, unique ignoring case; suggested from the display name at sign-up, never from the email; chosen freely in onboarding, afterwards changed at most once in 30 days (`USERNAME_CHANGE_INTERVAL`); a few names such as `admin` or `support` are reserved), username_changed_at, created_at, updated_at. No passwords. Other users see only display_name, username and avatar, never the email.
- `user_sections`: user_id, section (watchlist / workouts), created_at. One row per enabled section; a new user has none (nothing is imposed, sections are chosen in onboarding or later). Changing the list updates `users.updated_at`.
- `allowed_emails`: email, created_at. Used when the registration mode is `allowlist`.
- `user_identities`: id, user_id, provider (google / telegram), subject (the provider's user ID), created_at. Unique (provider, subject) and (user_id, provider): one account per provider per user. Deleted together with the user.
- `auth_sessions`: id, user_id, refresh_token_hash, previous_refresh_token_hash (detects reuse of a replaced token), client (web / mobile), created_at, expires_at, revoked_at

**Watchlist** (shared by invitation, ratings are separate)
- `watchlists`: id, owner_id, name, created_at, updated_at. When the owner's account is purged, the watchlist passes to its longest-standing member; with no other members it is deleted.
- `watchlist_members`: watchlist_id, user_id, role (owner / member), created_at. The owner manages the watchlist and its people (rename, delete, invite, remove, transfer ownership); members add, edit and delete entries and labels and rate; anyone may leave. When the owner leaves, the watchlist passes to its longest-standing member, as on account purge; the last member leaving deletes it. A `viewer` role may be added later.
- `watchlist_invites`: id, watchlist_id, token_hash, created_by, expires_at, used_by, used_at. One-time and expiring. In the `invite` registration mode, a valid invite also lets a new person sign up.
- `titles`: id, watchlist_id, title (the entry's own name: typed, edited by hand, or TMDB's), title_en and title_ru (TMDB's names, shown to each member in their language; cleared when the name is edited by hand), title_edited, original_title (from TMDB), kind (movie / series / cartoon / animated_series / anime), year, status (want / now / pause / done), tmdb_type (movie / tv: TMDB numbers movies and TV shows separately) and tmdb_id (both or neither; tmdb_synced_at records the last TMDB fetch; one entry per TMDB title in a watchlist, any number of entries added by hand), poster_path (TMDB image path; the client picks the size and loads it from TMDB), note, watched_on (a date: set when the status becomes done, editable), season and episode (series progress), created_at, updated_at. Status, note, watched_on and progress are shared by the watchlist's members.
- `genres`: id, tmdb_id, name_en, name_ru. A fixed reference list (TMDB's movie and TV genres, 27), filled by a migration with fixed IDs; users cannot create genres.
- `title_genres`: title_id, genre_id
- `watchlist_labels`: id, watchlist_id, name (unique in the watchlist), color (a palette code the clients draw), created_at, updated_at. The watchlist's own labels, visible only to its members, not translated.
- `title_labels`: title_id, label_id
- `title_ratings`: title_id, user_id, rating (1-10), created_at, updated_at. Deleted with the account, and when the member leaves or is removed from the watchlist (the average counts current members only); the entry stays. Visible to all members of the watchlist (own rating, average, everyone's ratings).
- Per-user limits come from settings (watchlists per owner `MAX_WATCHLISTS_PER_OWNER`, members `MAX_WATCHLIST_MEMBERS`, open invites `MAX_OPEN_INVITES_PER_WATCHLIST`, entries per watchlist `MAX_TITLES_PER_WATCHLIST`, labels per watchlist `MAX_LABELS_PER_WATCHLIST`); exceeding one returns an error code.

**Workouts** (personal)
The program is stored in the database, not in code. `seed/` contains a sample program.
- `program_templates`: id, user_id, name, weeks, days_of_week
- `template_workouts`: id, template_id, order_no, day_type, variant_name, warmup
- `template_exercises`: id, template_workout_id, order_no, name, tip, load_by_phase
- `workout_sessions`: id, user_id, date, template_workout_id, status (done / partial / skipped_lazy / skipped_sick / skipped_busy / rest), note, finished
- `set_logs`: id, session_id, exercise_name, set_no, reps, weight_kg, duration_sec, done
- `body_weights`: id, user_id, date, weight_kg
- `plan_pointer`: user_id, current position in the program. The plan shift after a break is computed in the backend: up to 7 days no shift, 8-14 days back by 3 workouts, 15-28 by 6, longer by 12. A workout counts as done when at least 70% of sets are completed.

## API
All paths are under `/api/v1`.
- Auth: `GET /auth/google/start`, `GET /auth/google/callback`, `POST /auth/refresh`, `POST /auth/logout`, `GET/PATCH /auth/me`, `GET /auth/username-availability?username=`, `POST /auth/me/deletion` (schedules deletion of the account and all personal data after a grace period; confirmed by typing the email in the body, never in the URL), `DELETE /auth/me/deletion` (cancels it), `PUT/DELETE /auth/me/avatar` (upload or remove the avatar picture), `GET /avatars/{token}` (public: the picture by its unguessable address)
- Watchlists and sharing: `GET/POST /watchlists`, `GET/PATCH/DELETE /watchlists/{id}`, `PUT /watchlists/{id}/owner` (transfer ownership), `GET /watchlists/{id}/members`, `DELETE /watchlists/{id}/members/{user_id}` (remove a member or leave), `GET/POST /watchlists/{id}/invites`, `DELETE /watchlists/{id}/invites/{invite_id}`, `GET /invites/{token}` (preview for a signed-in user: watchlist name, inviter), `POST /invites/{token}/accept`. No invite endpoint is public: a signed-out visitor signs in first and the invite survives the sign-in.
- Watchlist entries: `GET/POST /titles` (filtered by `watchlist_id`; also by status, kind, genre, text, with a sort), `GET/PATCH/DELETE /titles/{id}`, `PUT/DELETE /titles/{id}/rating`, `GET /titles/{id}/ratings` (everyone's ratings), `GET /genres`, `GET/POST /watchlists/{id}/labels`, `PATCH/DELETE /labels/{id}`, `GET /media/search?q=` (TMDB movies and TV in the user's language with a suggested kind and genres; `watchlist_id` marks titles already there; up to 20 best matches, not paginated)
- Workouts: `GET/POST /sessions`, `PATCH/DELETE /sessions/{id}`, `PUT /sessions/{id}/sets`, `GET/PUT /body-weights`, `GET/PUT /program`
- Bulk operations: `POST /sessions/bulk-status` (mark a period in one request)
- Statistics: `GET /stats/workouts?from=&to=`

## Assistant
The assistant acts through the same API under a separate account (`role = assistant`), with no direct database access.
- The assistant has no Google account: it uses a service token issued by a script (designed in the assistant stage).
- The assistant token has limited permissions. Actions run on behalf of the calling user; other users' personal data is inaccessible.
- Bulk and irreversible actions require confirmation; all operations are logged.
- Connection options: Telegram bot (webhook in FastAPI, allow-list of users from settings, Claude API calls), the portal's MCP server as a Claude connector, Claude Code for bulk edits.

## Security and privacy

**Authentication and access**
- No own passwords: users sign in with Google (OpenID Connect with state, nonce and PKCE). The portal stores no passwords.
- The registration mode comes from configuration: `allowlist` (only emails added by a script; the default), `invite` (only with a valid invite) or `open` (anyone with a provider account). The real deployment uses a closed mode. The first admin is created by a script; the same script disables a user and revokes all their sessions.
- Shared data is accessible only to members of the list; invites are one-time, expire, and are stored as hashes.
- Refresh tokens are stored only as hashes, rotate on every refresh and can be revoked. Presenting an already replaced refresh token revokes the whole session (a copy was stolen); the web client therefore refreshes one request at a time.
- Cookies have httpOnly, Secure and SameSite flags; over HTTPS their names carry the `__Host-` prefix (Path `/`, no Domain), so other projects on sibling subdomains cannot plant or overwrite them (`cookie_name` in `backend/app/core/security.py`). CSRF: every data-changing request (POST, PUT, PATCH, DELETE) that carries session cookies must have an `Origin` (or `Referer`) matching `PUBLIC_URL` (`backend/app/core/csrf.py`); requests with an `Authorization` header are not checked. Traffic is protected by HTTPS.
- Personal data is isolated by `user_id`; automated tests verify that other users' data is inaccessible. Tests use the `user_a` / `user_b` fixtures (or `sign_in(email)`) from `backend/tests/conftest.py`: every new endpoint with personal or shared data gets a test that user B cannot read or change user A's data.

**Secrets and configuration**
- Secrets (API keys, tokens, passwords) are never stored in the repository. They come from environment variables. `.env` is excluded from Git; `.env.example` lists the required variables with made-up values (a test checks it matches the `Settings` fields); CI uses GitHub Actions secrets.
- Secrets are used only by the backend. Web, Android and iOS clients contain no keys; mobile signing keys are stored outside the repository.
- User names, addresses, domains, Telegram IDs and access lists come from configuration or user profiles, not code.
- Security does not rely on closed source: no default passwords, server parameters come from configuration.
- Secret settings are `SecretStr` (hidden in logs and output). With `APP_ENV=production` the server refuses to start unless `SECRET_KEY` (32+ characters), the Google client and an `https://` `PUBLIC_URL` are set; the error names the missing settings, never their values. Empty values in `.env` mean "not set".
- Leaks are prevented by automated checks: the gitleaks pre-commit hook (blocks the commit), GitHub secret scanning and push protection. A secret that reached a commit is considered compromised and must be rotated; removing it from history is not enough.

**Data**
- Real data lives only in the database on the server. The repository has no databases, dumps, backups, logs or exports of real data.
- Examples, tests, documentation and screenshots use made-up demo data from `seed/`. Real data for import lives in `private/`, excluded from Git.
- Backups are encrypted, stored off the server and outside the repository; restore is tested.
- The repository is already public, so the history is checked continuously: gitleaks scans the full history in CI, and every change is checked for personal data before commit.

## Git and GitHub: branches, pull requests, merging
- The repository is public on GitHub, in an organization that holds the projects of the shared server together with the `infra` repository (the shared Caddy and server setup). Enabled: secret scanning, push protection, Dependabot alerts and security updates, automatic deletion of merged branches.
- `main` is protected by GitHub (also for the owner): changes only through a PR, the 5 CI checks must pass, no force pushes or deletion. Required checks are matched by job name: when a job in `ci.yml` is renamed, added or removed, update the branch protection (`gh api -X PUT repos/<owner>/<repo>/branches/main/protection`) in the same PR, otherwise every PR waits forever for the old check.
- `main` changes only through pull requests; never commit or push to `main` directly.
- Each task or step gets its own branch: `feat/...` (new functionality), `fix/...` (bug fix), `chore/...` (infrastructure, settings), `docs/...` (documentation).
- Claude creates the branch, commits, pushes the branch and opens the PR (`gh pr create`) after checking that tests pass and the changes contain no secrets or personal data.
- **Claude performs the merge into `main`, not the author manually, but only after the author explicitly answers "yes" to the question about merging that specific PR.** Permission covers one PR and does not carry over to the next.
- **Waiting for CI** (no polling, no conditional "merge if green" questions):
  1. After pushing and opening the PR, Claude keeps the reply short and ends it with a status line as the very last line (in the author's language, starting with ⏳): CI checks are running for PR #N, they usually take about a minute, Claude will report back on its own when they finish. While CI runs, the last visible text must be this status, never other content. The end-of-turn status says the same. Claude starts a background listener for the PR's CI completion event: `gh event listen --resource <PR URL> --event com.github.pull_request.check_suite.status.changed.v1 --timeout 30m`. Right after it attaches, Claude reads the current checks once, in case CI already finished.
  2. When the listener exits (event or timeout), Claude reads the checks (`gh pr checks <number>`). If some are still pending, Claude starts the listener again.
  3. All checks green: Claude goes through the PR's test-plan checklist, ticks every completed item in the description (including "CI green") and confirms no item is left unticked; an item that cannot be done yet is named in the merge question with the reason. Then Claude briefly states what the PR contains and asks the author whether to merge, and checks the list once more right before merging. Any check red: Claude reads the log, fixes the problem on the same branch, pushes and goes back to step 1, without asking about merging.
- CI (`.github/workflows/ci.yml`, GitHub Actions) runs on every PR and every push to `main`: lint (all pre-commit hooks except gitleaks), type check and tests on Python 3.12 and 3.14 with a coverage threshold, the website (format, lint, type check, tests with a coverage threshold, build), gitleaks over the full history. A PR is merged only with green CI. Actions are pinned to commit SHAs; the workflow has read-only permissions.
- Dependabot (`.github/dependabot.yml`) opens weekly PRs for pip, npm (`web/`), Docker base images and GitHub Actions updates (minor and patch grouped). They go through the same CI and merge rule. Pre-commit hook versions are updated manually with `pre-commit autoupdate`.
- Write PR descriptions to a file and pass `--body-file`: Windows PowerShell 5.1 mangles arguments with embedded quotes. Edit an existing description in Bash, never through a PowerShell variable: PowerShell splits command output into lines and joins them with spaces when writing, which destroys the Markdown.
- Merge method: `gh pr merge <number> --squash --delete-branch`. The whole PR becomes one commit in `main`, the branch is deleted on GitHub. After merging: `git switch main` and `git pull`.

## Development
- Commands (PowerShell, from the repository root): tests `.\.venv\Scripts\python.exe -m pytest backend`, tests with coverage (as in CI) `... -m pytest backend --cov --cov-config=backend/pyproject.toml`, type check `.\.venv\Scripts\python.exe scripts\run_in_venv.py backend mypy --config-file pyproject.toml`, user administration `.\.venv\Scripts\python.exe scripts\manage_users.py --help`, demo data from `seed/` into the local database `.\.venv\Scripts\python.exe scripts\load_demo.py --member <your local email>` (never in production), refresh entries' TMDB data `.\.venv\Scripts\python.exe scripts\refresh_tmdb.py` (needs `TMDB_API_TOKEN`), server `.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload`. Website (from the root): dev server `npm --prefix web run dev` (http://localhost:5173; forwards `/api` to the backend at `API_PROXY_TARGET`, default `http://127.0.0.1:8000`, so locally `PUBLIC_URL` is `http://localhost:5173`), build `npm --prefix web run build`, lint `npm --prefix web run lint`, format `npm --prefix web run format`, type check `npm --prefix web run typecheck`, tests `npm --prefix web test`, tests with coverage (as in CI) `npm --prefix web run coverage`. Website tests use Vitest and Testing Library; a test file sits next to the code it tests (`App.test.tsx`). Backend settings are defined in `backend/app/core/config.py`; tests get settings without `.env` (fixture in `backend/tests/conftest.py`).
- Git hooks (`.pre-commit-config.yaml`): before commit gitleaks (secrets), ruff (lint and format, settings in `ruff.toml`), `english-only`, mypy (strict type check of `backend/`, settings in `backend/pyproject.toml`) and file hygiene checks; before push the backend and website tests. Hooks that need the project's dependencies (mypy, tests) run through `scripts/run_in_venv.py`; in CI the mypy hook is skipped in the lint job and mypy runs in the test jobs. Every new function has type annotations; `# type: ignore` only with a specific error code and a comment why. Once after cloning: `.\.venv\Scripts\python.exe -m pre_commit install` and `npm ci --prefix web`. Website hooks (`web-format`, `web-lint`, `web-typecheck`, `web-tests`) run the npm scripts of `web/package.json` through `scripts/run_in_web.py`; CI skips them in the lint job and runs the same scripts in the web job. All checks manually: `.\.venv\Scripts\python.exe -m pre_commit run --all-files`. If a hook fixed files itself, stage them again (`git add`) and repeat the commit. Hooks are never bypassed with `--no-verify`.
- Docker (from the root, Docker Desktop running): `docker compose --env-file .env.docker up --build -d`, logs `docker compose --env-file .env.docker logs -f`, stop `docker compose --env-file .env.docker down`. `.env.docker` (outside Git) holds local values with `APP_ENV=production`, `PUBLIC_URL=https://localhost`, `CADDY_HSTS_MAX_AGE=0` and `COMPOSE_FILE=docker-compose.yml;deploy/compose.https.yml` (adds the local HTTPS front that stands in for the server's shared Caddy). A new backend setting is added to `Settings`, `.env.example` and the backend environment in `docker-compose.yml` (a test checks all three).
- Deployment (from the root, the server key in ssh-agent: `ssh-add $HOME\.ssh\lifebase_server` after a reboot of the author's machine): `.\.venv\Scripts\python.exe scripts\deploy.py --host ubuntu@<server>` deploys the tip of `origin/main` once the `Release images` workflow for it has finished; `--tag sha-<12>` deploys or rolls back to a given release. The server address is in `private/product-notes.md`, never in the repository. LifeBase on the server (releases, jobs, backups, monitoring): `docs/OPERATIONS.md`; the server itself and the shared Caddy: the `infra` repository.
- Line endings in the repository are LF only (`.gitattributes`), except `*.ps1`, `*.bat`, `*.cmd`.
- Database: the URL comes from `DATABASE_URL` (default `sqlite:///data/lifebase.db`; a relative path is resolved from the repository root; `data/` is excluded from Git). The connection lives in `backend/app/core/db.py`, all SQLite specifics are kept there (foreign keys, WAL, a Unicode-aware `lower()` for case-insensitive search in every alphabet). Models inherit `Base` from `backend/app/models/base.py` and are imported in `backend/app/models/__init__.py`. Building blocks in `backend/app/models/common.py`: `UUIDPrimaryKey` (the `id` column), `Timestamps` / `CreatedAt`, `UTCDateTime` for every point in time (timezone-aware UTC in Python; naive datetimes are rejected) and `str_enum` for enum columns (VARCHAR with a CHECK constraint, no native PostgreSQL ENUM). Migrations never import application code: `render_item` in `backend/migrations/env.py` writes project types as plain SQLAlchemy types. Review every autogenerated migration before committing.
- Migrations (from the root): apply `.\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head`, create from model changes `... revision --autogenerate -m "description"`. The `test_models_match_migrations` test fails if a model changed without a migration. `backend/alembic.ini` must be ASCII only (Alembic on Windows reads it as cp1251).
- Work in small steps: one feature at a time; after each step the code runs, tests pass, changes are committed.
- Every endpoint and every piece of business logic is covered by tests; tests are run before finishing a task.
- Before every commit, changes are checked for secrets and personal data.
- **Only project files go into Git; the repository is public.** Before every commit, Claude reviews the list of staged files (`git diff --cached --stat`) and confirms each belongs in the public project: code, tests, configuration, user and architecture documentation. Development-process material stays out: working notes, questions to the author, drafts, plans, scratch files, PR description files. These go to `private/` or the session scratchpad. When unsure whether a file belongs, ask the author before committing.
- Dependencies are added only when needed; the architecture stays simple: no microservices, queues or orchestrators.
- Irreversible actions (deleting data, migrations that lose data, server changes, spending money) are agreed in advance. The same applies to any task that would break the security and privacy principles above.
- When the stack, structure or agreements change, this file is updated. `docs/ARCHITECTURE.md` (project map, responsibilities, key decisions) is updated in the same PR when structure, responsibilities or key decisions change.
- A task is done when the code runs, tests pass, access rights are verified, the changes contain no secrets or personal data, and the changes are committed.

## Sessions and context
Knowledge lives in the repository, not in a chat. Every decision that should outlive the current session goes into this file, `docs/ARCHITECTURE.md` or a GitHub issue (see "Task tracking").
- **One Claude Code session per roadmap stage.** Within a stage, keep working in the same session and let the app compact the context automatically when it fills up. At a stage boundary, start a new session instead of carrying a long, repeatedly compacted history.
- **At the start of a session:** read this file, `docs/ARCHITECTURE.md` and `private/product-notes.md` (if present); switch to `main` and pull; find the first roadmap stage not marked done; review the open `backlog` issues for items that are due; then tell the author (in Russian) where the project stands.
- **Before starting a stage, review the whole roadmap, not only the current stage:** stage order and dependencies between stages, gaps (security, privacy, two languages, tests, deployment, documentation, readiness for mobile apps), outdated items and due `backlog` issues. Propose corrections to the author first; only after they are agreed (and written here), propose a plan of small steps for the stage, starting with any due `backlog` issues; every step of the agreed plan gets an issue in the stage's milestone. Do not start work before the author agrees.
- **The author takes part in product decisions.** Product questions and the author's answers live in a local file, `private/product-notes.md` (excluded from Git). As part of every roadmap review, Claude reads it, adds the questions the coming stages raise and asks the author the ones due by the coming stage. Claude asks early and generously: before a stage or step, every question whose answer could change a technical decision, the plan or cause rework later; for each, Claude states what changes under each likely answer. Questions are asked one at a time, each with a few ready answers and a free-text option. Claude never silently assumes a product decision: when a technical choice depends on an unrecorded answer, Claude asks first. The resulting decisions (impersonal, without personal details) go into `docs/ARCHITECTURE.md`, this file or the roadmap.
- **At the end of a stage:** make sure every decision and agreement from the session is written down here, in `docs/ARCHITECTURE.md` or in an issue; mark the stage as done in the roadmap; then suggest the author start a new session for the next stage.

## Roadmap
Stages marked *(done)* are finished; the first unmarked stage is the current one. The website (stages 3-8) is built completely before the native apps. Stages after the website are detailed when they come closer. Each sub-step is usually one PR.

1. Development environment: Git, Python, Node, Docker, repository. *(done)*
2. Backend skeleton: FastAPI, database, migrations, tests, secret scanning, CI. *(done)*
3. **Authentication and users (Google sign-in).** *(done)*
   1. Test coverage in CI (Backlog). *(done)*
   2. Type checking with mypy (Backlog). *(done)*
   3. One error format with codes; a test that every endpoint requires authentication unless listed as public. *(done)*
   4. UUID primary keys as the project convention; `users`, `user_identities` and `allowed_emails` tables and migration. *(done)*
   5. Script to create the first admin, add an allowed email and disable a user (`scripts/manage_users.py`). *(done; revoking the sessions of a disabled user is added in step 7 together with the sessions table)*
   6. Author's part, with step-by-step instructions: Google Cloud project and OAuth client. Settings `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `SECRET_KEY`, `REGISTRATION_MODE`, `PUBLIC_URL`. *(done)*
   7. Google sign-in (`/auth/google/start`, `/auth/google/callback`) with the registration mode check, own session (access token + refresh token in `auth_sessions`), `GET /auth/me`. Google is mocked in tests. Disabling a user revokes their sessions. The `invite` mode is completed in stage 6, when invites exist. *(done)*
   8. `POST /auth/refresh` with rotation, `POST /auth/logout`, CSRF protection. *(done)*
   9. `PATCH /auth/me` (language, display name); "current user" dependency and two-user fixtures for isolation tests. *(done)*
   10. httpx2 (Backlog), `docs/ARCHITECTURE.md` and READMEs. *(done)*
4. **Website skeleton.** *(done)*
   1. Vite + React + TypeScript in `web/`; pinned Node version (current LTS); oxlint and Prettier as pre-commit hooks. *(done; oxlint instead of ESLint: the official Vite template uses it, and typescript-eslint does not support TypeScript 7 yet)*
   2. Vitest with a coverage threshold; a `web` CI job (lint, type check, tests, build) with the branch protection and the CI check count in this file updated in the same PR; Dependabot for npm. *(done)*
   3. Local development: the Vite dev server proxies `/api` to the backend (same origin, no CORS); `PUBLIC_URL` points to the dev server. Author's part: add the dev server's callback URL to the Google OAuth client. *(done)*
   4. API client generated from OpenAPI; a snapshot of the schema is committed and CI checks that it and the client match the backend. The client refreshes an expired access token automatically, one refresh at a time, and retries the request. *(done; orval, because openapi-typescript and hey-api do not work with TypeScript 7; TanStack Query for server data)*
   5. Translations en/ru (library chosen at this step), a key-parity test, browser language before login and profile language after; error codes translated. *(done; react-i18next)*
   6. Layout and navigation for phone and desktop (both must look complete: bottom tabs on phones, side menu and multi-column layouts on desktop); light and dark themes through theme variables only; home page as a summary of section cards (placeholders); navigation built from the enabled sections. *(done; Tailwind CSS + shadcn/ui, because the author plans a separate design pass and needs full control over the look; React Router; the theme choice is kept in the browser until step 7 stores it in the profile)*
   7. Backend profile. *(done)*
      1. Theme, onboarding completed, default avatar code, enabled sections (`user_sections`, empty for a new user) in `GET/PATCH /auth/me`. *(done)*
      2. Account deletion with a grace period: `POST /auth/me/deletion` (confirmed by typing the email) schedules deletion in `ACCOUNT_DELETION_GRACE_DAYS` (30) days and revokes all sessions; signing in again only allows reading the profile and cancelling (`DELETE /auth/me/deletion`; other endpoints answer `account_pending_deletion`); `manage_users.py purge-deleted` deletes due accounts with all their data; a generic test checks that no table referencing `users` keeps the user's rows. *(done; a POST to a sub-resource instead of `DELETE /auth/me` with a body, which some HTTP clients drop, and the email must not go into the URL)*
   8. Backend avatar upload: size and type limits checked by content, resizing. *(done; Pillow; JPEG, PNG or WebP up to 5 MB, centered square 512x512 WebP without metadata, static only; served publicly by an unguessable address that the API gives only to people allowed to see the user)* Files go through a file storage layer: a directory on the server (included in backups) now, an S3-compatible bucket later by configuration. User files never go to the repository; product files (default avatars, illustrations, exercise animations) live in the repository while small.
   9. Web first visit *(done; minimal welcome screen, three-step onboarding that can be skipped, operator email from `VITE_PRIVACY_CONTACT_EMAIL`)*: welcome screen with Google sign-in and a privacy policy notice; a basic privacy policy page in both languages (operator contact from configuration); onboarding after the first sign-in: display name (prefilled from Google, editable), language, theme, avatar, and the available sections with nothing preselected (choosing none is allowed; the home page then suggests enabling sections in the profile). Temporary default avatar pictures until the author's own illustrations are ready.
   10. Web profile *(done; every change saves at once, like phone settings; the name has its own Save button)*: display name, language, theme, avatar (default or upload), enabled sections, sign-out, account deletion with confirmation.
   11. Documentation: the web app in `docs/ARCHITECTURE.md`, both READMEs (how to run the website), web commands in this file. *(done)*
5. **Deployment** *(done)* (spending is agreed with the author in advance). Audience regions, budget and domain choice are recorded in `private/product-notes.md`; the domain name lives only in configuration. No separate staging server: the local Docker Compose setup is the rehearsal.
   1. Backend ready for a server: SQLite in WAL mode (reads do not wait for writes, consistent copies while running), `/health` also checks the database. *(done)*
   2. Backend Docker image, web build (`VITE_*` passed at build time, never in the repository), Caddy with automatic HTTPS, security headers (HSTS, CSP, no framing) and a request size limit, uvicorn trusting Caddy's forwarded headers, `docker-compose.yml`. Built and checked locally in Docker Desktop before anything is bought. *(done; migrations in a one-shot `migrate` service; local run with `.env.docker` and `https://localhost`)*
   3. Choose a VPS and a domain (compare current prices; the server region is decided here, weighing data localization laws in the users' countries and network blocking of hosting providers in those countries, checked from there); DNS. *(done; OVHcloud VPS-1 in Europe, Ubuntu 26.04 LTS; domain at Cloudflare Registrar, DNS only, not proxied)*
   4. Server hardening before the app goes live: SSH keys only, firewall, automatic security updates. *(done; Docker installed; since step 6.2 in the `infra` repository)*
   5. First release and the release process: migrations run as a separate step before the backend starts (never by several instances at once); where images are built (on the server or in GitHub Actions) and whether to deploy automatically after a merge are decided here. A daily scheduled run of `manage_users.py purge-deleted` (carries out due account deletions). *(done; images built by GitHub Actions and pushed to GitHub Container Registry; deployment started by hand with `scripts/deploy.py`, so the server key stays off GitHub; a systemd timer runs `purge-deleted`)*
   6. Production domain in the Google OAuth client (the OAuth app stays in Testing until step 6.10); the privacy policy names where data is stored and which services receive it (hosting, backup storage). *(done; backup storage is added to the policy in step 7)*
   7. Encrypted off-server backups with a stated retention period (a deleted account stays in old backups until they expire; the privacy policy says so and names the backup storage) and a tested restore. *(done; restic to a Cloudflare R2 bucket, daily, about three months; restore tested on the live server; `docs/OPERATIONS.md`, section 3)*
   8. Monitoring: external `/health` check with alerts, alerts when a scheduled job (backup, `purge-deleted`) did not run, log rotation; Dependabot for Docker images. *(done; Healthchecks.io heartbeats with Telegram alerts; `docs/OPERATIONS.md`, section 4)*
6. **Watchlist.** The real deployment moves to the `invite` registration mode at the end of this stage.
   1. Nickname: `users.username` (generated for existing users by the migration), availability check, change limit; onboarding (first screen) and profile on the web. *(done)*
   2. Subdomains: the bare domain becomes the author's own site, every project (LifeBase, its later demo, future projects) gets a subdomain on the same server; no extra domains or servers. *(done; the repositories live in a GitHub organization, whose new container images had to be made public by the author)*
      1. A separate public `infra` repository: one shared Caddy for the whole server (HTTPS for every subdomain, routing by host name) and the server-wide setup moved from `deploy/server/` and `docs/SERVER.md` (SSH, firewall, updates, Docker, logs). What belongs to LifeBase's data stays here: its backups, restore, account purge and site check. *(done)*
      2. LifeBase as one project behind the shared Caddy: its own Caddy stops publishing ports 80/443 (a local override keeps the standalone HTTPS rehearsal); session cookies get the `__Host-` prefix, which needs the path `/`, so sibling subdomains cannot set them (everyone signs in again once). *(done)*
      3. Moving the server (agreed with the author first): DNS record and the Google OAuth redirect URL for the LifeBase subdomain (author), `PUBLIC_URL`, the image addresses (`LIFEBASE_*_IMAGE`: since the move to the organization new images are published under its name), the shared Caddy, monitoring; the bare domain redirects to LifeBase until the author's site is ready. *(done)*
   3. Watchlists and members: tables, API (create, rename, delete, members with name, nickname, avatar and role, leave, remove, transfer ownership), the owner's account purge passes the watchlist on, per-user limits from settings, tests that non-members have no access. *(done; offset pagination; a manual transfer checks the new owner's limit; the member limit comes with invites in step 5)*
   4. Rate limiting (#58): counters in the database, for sign-in, uploads, invites and search. *(done; fixed windows, limits from settings as `<count>/<period>`; invites and search get their limits in steps 5 and 8)*
   5. Invites (#59): create, revoke, accept; a rate limit on creating invites; the member limit (`MAX_WATCHLIST_MEMBERS`, 50) and open-invite limit checked here; one-time, expiring, stored as hashes; a signed-out visitor keeps the invite through Google sign-in; the `invite` mode signs up a new person; the invite shows the inviter's nickname; accepting enables the watchlist section. *(done; the link is the website's `/invite/<token>` page, shown also as a QR code in step 9; invites last `INVITE_LIFETIME_DAYS` (7) days; in the `invite` mode a new person joins the watchlist as part of signing up, so one link signs up one person)*
   6. Titles, genres (#60) (fixed TMDB list in both languages, filled by a migration), labels and ratings tables, migration, demo data in `seed/`. *(done; entries also keep the original title, a note, the watch date and series progress; demo data loads with `scripts/load_demo.py`)*
   7. API (#61): entries with filters (including "not rated by me", for the quick rating screen, #67) and pagination, create, edit, delete, labels, ratings visible to members with the average; a test that ratings are per user. *(done; any member manages entries and labels; label colours are palette codes; a member's ratings go when they leave the watchlist)*
   8. TMDB (#62): API key (author), search in the user's language with a rate limit, caching of localized data, posters loaded by the browser from TMDB (allowed in the CSP), required TMDB attribution, TMDB named in the privacy policy. *(done; every member sees TMDB names in their own language; TMDB data is refreshed daily by `lifebase-tmdb.timer` before the terms' 6-month limit; the logo and notice are on the privacy page and the profile; the entry list shows no posters, a decision for the web step)*
   9. Web (#63): watchlists, the empty section screen (create a watchlist or ask for an invite), members, the invite page, entries, filters, add via search, status changes, ratings, labels. *(done; one watchlist opens directly, several show the list of watchlists; entries in ticket-like cards with status pills, filters kept in the address, every member's rating in watchlists of up to 4 people; an entry opens in a bottom sheet (a dialog on desktop) with the poster; adding starts with TMDB search; invite links with QR codes (uqr))*
   10. Opening sign-up by invitation (#64): the full privacy policy (reviewed by the author), the privacy contact mailbox (author), the Google OAuth app out of Testing with brand verification (author, step-by-step instructions; check whether local development needs a separate Google project), the server switched to `invite`, a release.
   11. Import (#65) of the author's real data from `private/` directly to the server.
   12. Documentation (#66): `docs/ARCHITECTURE.md`, both READMEs, this file.
7. **Workouts.**
   1. Decide how time zones define a workout's date.
   2. Program: tables, sample program in `seed/`, `GET/PUT /program`, program page.
   3. Sessions and sets: logging, editing after the fact, the 70% rule.
   4. Missed workouts: bulk status for a period, plan shift after a break, calendar.
   5. Body weight.
   6. Statistics and charts (Recharts or Chart.js, chosen at this step).
   7. Import of the real workout history to the server.
8. **PWA.**
   1. Manifest, icons, service worker.
   2. Offline scope: from "the app opens" to "sets can be logged offline" (decided at the start of the stage).
   3. Install check on Android; decide how to check on iOS (the author has no Apple devices).
9. Assistant: Telegram bot, Telegram sign-in (#68), MCP connector, operation log, assistant service token. Check the TMDB terms (they forbid machine-learning use of their data) before the assistant handles TMDB data; set a spending limit for the Claude API.
10. Decision on native apps, then the Android app.
11. Native iOS app.
12. New sections.
13. Portfolio showcase: README with screenshots, demo version on its own subdomain with made-up data (needs a demo sign-in mode), architecture diagram.

## Task tracking (GitHub Issues)
Work items live in the repository's GitHub Issues, not in this file. The roadmap above stays the overview of stages; issues hold the details and the history of each step. The repository is public: issues are written in English, with no personal data (people's names, real data, server addresses).
- **Labels:** `roadmap` (a step of the roadmap), `backlog` (a deferred improvement with a trigger, not part of a step yet), `bug`, `enhancement`, `tech-debt`, `documentation`, the area (`area: backend`, `area: web`, `area: ops`) and `needs: author` (waits for a decision or an action of the author).
- **Milestones:** one per roadmap stage (`Stage 6. Watchlist`, ...). A roadmap step's issue goes to its stage; a backlog issue goes to the stage its trigger names, or to none.
- **Project board:** the organization's "LifeBase" project (Todo, In progress, Done) shows all issues of the repository.
- **Workflow:** a new idea or a found bug becomes an issue at once (Claude creates it with `gh issue create --project LifeBase`, since the board does not add issues by itself; the author's raw product thoughts stay in `private/product-notes.md`). When work on an issue starts, Claude moves it to "In progress" on the board and assigns it to the author (`gh project item-edit`, `gh issue edit N --add-assignee @me`); merging the PR moves it to Done. Every PR names its issue in the description (`Fixes #N`), so merging closes it; a roadmap step done in several PRs uses `Part of #N` until the last one. When a backlog issue's trigger is met, Claude proposes it to the author.
- **Commands:** due items `gh issue list --label backlog`, the stage `gh issue list --milestone "Stage 6. Watchlist"`, everything open `gh issue list`.
- **Wiki:** the repository's GitHub Wiki (a separate git repository, cloned as `LifeBase.wiki` next to this one) explains the project to the author in Russian: a technology guide (what each technology is and why it was chosen) and step-by-step instructions (local development, releases and rollback, backups and restore, users and access, tasks and PRs). `docs/` stays the source of truth; when a merged PR changes the stack, commands or operations, Claude updates the matching wiki page right after the merge. The wiki is public and not reviewed through PRs, so it never contains server addresses, the domain, secrets or personal data (placeholders like `<server>` instead).

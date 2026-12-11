# Operations

How LifeBase runs on the production server: releases, scheduled jobs, backups and monitoring. The server itself (SSH, firewall, updates, Docker, logs) and the shared Caddy that gives every project on it HTTPS are set up in the [infra](https://github.com/Pcinnabon/infra) repository (its `docs/SERVER.md`); LifeBase is one project behind that Caddy. Addresses, the domain and secrets are not in the repository: they live in the provider's panel, the DNS settings and the author's password manager. Commands run from Windows PowerShell on the administrator's machine unless marked "on the server".

## 1. Releases

Images are never built on the server. On every change to `main`, GitHub Actions (`.github/workflows/release.yml`) builds the backend and web images and pushes them to GitHub Container Registry with two tags: `sha-<12 characters of the commit>` and `latest`. Website build settings come from repository variables (`VITE_DEFAULT_LOCALE`, `VITE_PRIVACY_CONTACT_EMAIL`; Settings -> Secrets and variables -> Actions -> Variables). The packages are public, like the repository; they contain no secrets.

The server keeps one directory, `~/lifebase`:

| File | Content |
|---|---|
| `docker-compose.yml`, `compose.edge.yml` | Copied by every deployment; the second connects the website container to the shared Caddy (Docker network `edge`, alias `lifebase-web`) |
| `.env` | Settings and secrets (mode 600): `APP_ENV=production`, `PUBLIC_URL=https://<LifeBase host name>`, `SECRET_KEY`, the Google client, `REGISTRATION_MODE`, `LIFEBASE_BACKEND_IMAGE`, `LIFEBASE_WEB_IMAGE` (see `.env.example`). Created once, by hand |
| `release.env` | `LIFEBASE_TAG=sha-...`, the release that runs; written by every deployment |
| `release.env.previous` | The release before it, for a quick rollback |

A new `SECRET_KEY` is generated on the server and never leaves it (changing it signs everyone out):
```bash
python3 -c "import secrets; print('SECRET_KEY=' + secrets.token_urlsafe(48))" >> ~/lifebase/.env
```

Deploying is one command from the administrator's machine, after the release workflow for that commit has finished:
```powershell
.\.venv\Scripts\python.exe scripts\deploy.py --host ubuntu@<server>                       # the tip of origin/main
.\.venv\Scripts\python.exe scripts\deploy.py --host ubuntu@<server> --tag sha-0123456789ab  # a given release, also a rollback
```
It copies the Compose files, writes `release.env`, downloads the images and runs `docker compose up -d --no-build --wait`: the `migrate` container applies migrations, then the backend starts and must become healthy, then the website container. The shared Caddy must be running first: it creates the `edge` network. A rollback across a migration needs the migration's downgrade first, so migrations are written to be backward compatible.

The server's firewall allows 6 SSH connections in 30 seconds from one address and blocks the address for 30 more seconds after that (every new attempt restarts the wait); a deployment uses three, so avoid other SSH commands right before it. SSH runs without questions (`BatchMode`): if the key is not in ssh-agent or the address is not in `~/.ssh/known_hosts` yet, the script stops at once with a hint instead of waiting for an answer. Use the address SSH already knows, or connect once by hand to confirm a new one.

Deployments are started by hand on purpose: the key to the server stays on the administrator's machine instead of in GitHub secrets, and every release is deliberate.

The first admin is created inside the running backend:
```bash
cd ~/lifebase && docker compose --env-file .env --env-file release.env exec backend python scripts/manage_users.py create-admin <email> --name "<name>"
```

## 2. Scheduled jobs

`deploy/server/lifebase-purge.service` and `lifebase-purge.timer` go to `/etc/systemd/system/`. Every day at 21:00 UTC they run `manage_users.py purge-deleted` inside the backend container, which deletes the accounts whose deletion grace period has ended the expired rate-limit counters and the used or expired invites. A run missed while the server was off happens at the next boot.
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now lifebase-purge.timer
systemctl list-timers lifebase-purge.timer
```

`deploy/server/lifebase-tmdb.service` and `lifebase-tmdb.timer` (also to `/etc/systemd/system/`) run `scripts/refresh_tmdb.py` inside the backend container every day at 22:00 UTC. The TMDB API terms forbid keeping TMDB data for longer than 6 months; the job fetches again the TMDB data of entries not refreshed for `TMDB_REFRESH_AFTER_DAYS` (120) days, up to `TMDB_REFRESH_BATCH` (1000) TMDB titles per run. It needs `TMDB_API_TOKEN` in the server's `.env` and fails (and alerts) without it or when TMDB cannot be reached; the next run continues where it stopped.
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now lifebase-tmdb.timer
systemctl list-timers lifebase-tmdb.timer
```

## 3. Backups

Every day at 20:30 UTC `lifebase-backup` (`deploy/server/`, installed to `/usr/local/bin/`, run by `lifebase-backup.timer`) saves:
- a consistent copy of the database, made with SQLite's online backup API while the app runs;
- uploaded files (avatars);
- the server's `.env` and `release.env`, so a new server can be set up from the backup alone.

[restic](https://restic.net/) encrypts everything on the server and sends it to a private Cloudflare R2 bucket (S3-compatible storage; the free tier covers 10 GB, and a budget alert in the Cloudflare account warns if anything is ever billed). restic stores only changes and keeps **7 daily, 4 weekly and 3 monthly snapshots, about three months**; the privacy policy states this period, so both change together. Once a week a tenth of the stored data is read back and verified.

Why restic and R2: encryption happens before the data leaves the server, so the storage provider sees only encrypted chunks; deduplication keeps the size tiny; R2 has no download fees, so a restore costs nothing; and the bucket is with a different company than the server, so losing the hosting account does not lose the backups.

**Secrets.** `/etc/lifebase/backup.env` (root only) holds the bucket address, an R2 API token limited to this one bucket with object read and write, usable only from the server's addresses, and the restic repository password. The password is also kept in the administrator's password manager: without it the backups cannot be decrypted, and the server may be the thing that is lost. The file is written by `sudo lifebase-backup-setup`, which asks for the values without showing them. The repository is created once:
```bash
sudo sh -c 'set -a; . /etc/lifebase/backup.env; restic init'
sudo systemctl enable --now lifebase-backup.timer
```

**Checking.** `sudo lifebase-restore-check` downloads the latest backup into a temporary directory, checks the database and compares row counts and settings with the live ones; it changes nothing.

**Restoring** into the running installation: `sudo lifebase-restore` restores the latest daily snapshot (`--list` shows them, a snapshot ID restores that one). It first saves the current data as a snapshot tagged `pre-restore`, so a restore can itself be undone, then stops the containers, replaces the database and files and starts again; migrations run first. Everything written after the chosen snapshot is lost.

**A new server** from scratch: prepare it and start the shared Caddy as described in the infra repository, install restic and the scripts, run `lifebase-backup-setup` with the same values, restore the latest snapshot into a temporary directory (`restic restore latest --target /tmp/r`), copy `server.env` to `~/lifebase/.env`, deploy with `scripts/deploy.py`, then `sudo lifebase-restore`, and point DNS to the new address.

## 4. Monitoring

[Healthchecks.io](https://healthchecks.io/) (free plan) watches four "heartbeats" and alerts in Telegram (and by email) when one is late or reports a failure:

| Check | Sent by | Expected | Alert after |
|---|---|---|---|
| Site | `lifebase-sitecheck.timer`, every 5 minutes: `lifebase-sitecheck` requests `/api/v1/health` through the public address, so DNS, the certificate, the shared Caddy, LifeBase's Caddy, the backend and the database are all checked | every 5 minutes | 10 minutes without a report |
| Backup | `lifebase-backup.service` | daily | 2 hours late, or at once on failure |
| Account purge | `lifebase-purge.service` | daily | 2 hours late, or at once on failure |
| TMDB refresh | `lifebase-tmdb.service` | daily | 2 hours late, or at once on failure |

Each job reports through `lifebase-ping`, set as `ExecStopPost=` in its systemd unit: it runs after success and after failure and sends `/fail` when systemd's `SERVICE_RESULT` is not `success`. If the server itself is down, no reports arrive and the missing heartbeat raises the alert; that is why the watcher is outside. A case it does not catch: the server is up and can reach out, but incoming traffic is blocked.

The ping URLs live in `/etc/lifebase/monitoring.env` (`SITE_URL`, `HC_SITE_URL`, `HC_BACKUP_URL`, `HC_PURGE_URL`, `HC_TMDB_URL`; root and the `ubuntu` group only), never in the repository. An empty URL disables that report.

**Logs.** Container logs are capped in `docker-compose.yml` (3 files of 10 MB per container); the system journal is capped by the server setup (infra repository). Read them with `docker compose ... logs` in `~/lifebase` and `journalctl -u lifebase-backup` (or another unit).

**Updates of the images.** Dependabot proposes new base images (`python`, `node`, `caddy`) weekly; the images are rebuilt on every merge to `main` and reach the server with the next deployment.

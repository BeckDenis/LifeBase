# Server setup

How the production server is prepared, step by step, so it can be rebuilt from scratch. Addresses, the domain and secrets are not in the repository: they live in the provider's panel, the DNS settings and the author's password manager. Commands run from Windows PowerShell on the administrator's machine unless marked "on the server".

## 1. Server and domain

- **VPS:** OVHcloud VPS-1 (2 vCPU, 4 GB RAM, 40 GB NVMe, unlimited traffic), a datacenter in Europe, Ubuntu 26.04 LTS, no commitment. The provider's daily backup is included; our own encrypted backups are described in section 10.
- **Domain and DNS:** registered with Cloudflare Registrar (sold at cost). DNS records `A` and `AAAA` for the bare domain point to the server and are **DNS only** (not proxied): Caddy on the server obtains the HTTPS certificates itself.
- Why: the best price for the resources among the compared providers; 4 GB leaves room for PostgreSQL and the assistant later. The whole system is in Docker Compose, so moving to another provider is a matter of copying the data volume and changing DNS.

## 2. SSH key and first login

1. A dedicated key with a passphrase (kept in a password manager):
   ```powershell
   ssh-keygen -t ed25519 -f "$HOME\.ssh\lifebase_server" -C "lifebase server"
   ```
2. Install the OS from the provider's panel with the public key (`lifebase_server.pub`) in the "public SSH key" field. The provider emails a one-time password for the `ubuntu` user; it is changed at the first login and kept only as a fallback for the provider's web console.
3. The Windows SSH agent holds the unlocked key, so tools can connect without retyping the passphrase (administrator PowerShell once, then a normal one):
   ```powershell
   Set-Service ssh-agent -StartupType Automatic; Start-Service ssh-agent
   ssh-add "$HOME\.ssh\lifebase_server"
   ```

## 3. Updates

On the server:
```bash
sudo apt-get update
sudo DEBIAN_FRONTEND=noninteractive apt-get -y full-upgrade
sudo systemctl reboot   # when /var/run/reboot-required exists
```

## 4. SSH: keys only

`deploy/server/sshd-lifebase.conf` goes to `/etc/ssh/sshd_config.d/00-lifebase.conf` (the `00` prefix wins over the image's own files, because sshd uses the first value it reads): no passwords, no root login, only the `ubuntu` user, three attempts.
```bash
sudo sshd -t && sudo systemctl restart ssh
```
Check from a second terminal before closing the first one: a key login works, and `ssh -o PubkeyAuthentication=no ubuntu@<server>` is refused with `Permission denied (publickey)`.

Windows PowerShell 5.1 adds a byte order mark when it pipes text to `ssh`, and sshd rejects such a file. Copy files with `scp`, or pass them base64-encoded.

## 5. Firewall

On the server:
```bash
sudo apt-get install -y ufw
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw limit 22/tcp     # SSH; more than 6 connections in 30 seconds from one address are refused
sudo ufw allow 80/tcp     # HTTP: redirect to HTTPS and certificate challenges
sudo ufw allow 443/tcp    # HTTPS
sudo ufw allow 443/udp    # HTTP/3
sudo ufw --force enable
```
Docker publishes container ports through its own iptables rules, which bypass ufw. Only Caddy publishes ports (80 and 443, open anyway); the backend is reachable only inside the Compose network. A new published port in `docker-compose.yml` is therefore open to the internet regardless of ufw.

## 6. Automatic security updates

`deploy/server/20auto-upgrades` and `deploy/server/52lifebase-unattended` go to `/etc/apt/apt.conf.d/`: security updates are installed daily, and when an update needs a reboot (a new kernel), the server reboots at 22:00 UTC, night for the main users. Containers have `restart: unless-stopped`, so the site comes back on its own.

## 7. Docker

Docker Engine and the Compose plugin from Docker's own repository (`deploy/server/docker.sources` goes to `/etc/apt/sources.list.d/`):
```bash
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker ubuntu   # docker without sudo; members of this group are effectively root
sudo docker run --rm hello-world
```

## 8. Releases

Images are never built on the server. On every change to `main`, GitHub Actions (`.github/workflows/release.yml`) builds the backend and web images and pushes them to GitHub Container Registry with two tags: `sha-<12 characters of the commit>` and `latest`. Website build settings come from repository variables (`VITE_DEFAULT_LOCALE`, `VITE_PRIVACY_CONTACT_EMAIL`; Settings -> Secrets and variables -> Actions -> Variables). The packages are public, like the repository; they contain no secrets.

The server keeps one directory, `~/lifebase`:

| File | Content |
|---|---|
| `docker-compose.yml` | Copied by every deployment |
| `.env` | Settings and secrets (mode 600): `APP_ENV=production`, `PUBLIC_URL=https://<domain>`, `SECRET_KEY`, the Google client, `REGISTRATION_MODE`, `LIFEBASE_BACKEND_IMAGE`, `LIFEBASE_WEB_IMAGE` (see `.env.example`). Created once, by hand |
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
It copies `docker-compose.yml`, writes `release.env`, downloads the images and runs `docker compose up -d --no-build --wait`: the `migrate` container applies migrations, then the backend starts and must become healthy, then Caddy. A rollback across a migration needs the migration's downgrade first, so migrations are written to be backward compatible.

SSH runs without questions (`BatchMode`): if the key is not in ssh-agent or the address is not in `~/.ssh/known_hosts` yet, the script stops at once with a hint instead of waiting for an answer. Use the address SSH already knows, or connect once by hand to confirm a new one.

Deployments are started by hand on purpose: the key to the server stays on the administrator's machine instead of in GitHub secrets, and every release is deliberate.

The first admin is created inside the running backend:
```bash
cd ~/lifebase && docker compose --env-file .env --env-file release.env exec backend python scripts/manage_users.py create-admin <email> --name "<name>"
```

## 9. Scheduled jobs

`deploy/server/lifebase-purge.service` and `lifebase-purge.timer` go to `/etc/systemd/system/`. Every day at 21:00 UTC they run `manage_users.py purge-deleted` inside the backend container, which deletes the accounts whose deletion grace period has ended. A run missed while the server was off happens at the next boot.
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now lifebase-purge.timer
systemctl list-timers lifebase-purge.timer
```

## 10. Backups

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

**A new server** from scratch: prepare it with sections 2-7, install restic and the scripts, run `lifebase-backup-setup` with the same values, restore the latest snapshot into a temporary directory (`restic restore latest --target /tmp/r`), copy `server.env` to `~/lifebase/.env`, deploy with `scripts/deploy.py`, then `sudo lifebase-restore`, and point DNS to the new address.

## 11. Monitoring

[Healthchecks.io](https://healthchecks.io/) (free plan) watches three "heartbeats" and alerts in Telegram (and by email) when one is late or reports a failure:

| Check | Sent by | Expected | Alert after |
|---|---|---|---|
| Site | `lifebase-sitecheck.timer`, every 5 minutes: `lifebase-sitecheck` requests `/api/v1/health` through the public address, so DNS, the certificate, Caddy, the backend and the database are all checked | every 5 minutes | 10 minutes without a report |
| Backup | `lifebase-backup.service` | daily | 2 hours late, or at once on failure |
| Account purge | `lifebase-purge.service` | daily | 2 hours late, or at once on failure |

Each job reports through `lifebase-ping`, set as `ExecStopPost=` in its systemd unit: it runs after success and after failure and sends `/fail` when systemd's `SERVICE_RESULT` is not `success`. If the server itself is down, no reports arrive and the missing heartbeat raises the alert; that is why the watcher is outside. A case it does not catch: the server is up and can reach out, but incoming traffic is blocked.

The ping URLs live in `/etc/lifebase/monitoring.env` (`SITE_URL`, `HC_SITE_URL`, `HC_BACKUP_URL`, `HC_PURGE_URL`; root and the `ubuntu` group only), never in the repository. An empty URL disables that report.

**Logs.** Container logs are capped in `docker-compose.yml` (3 files of 10 MB per container). The system journal is capped at 500 MB and one month by `deploy/server/journald-lifebase.conf` (installed to `/etc/systemd/journald.conf.d/lifebase.conf`). Read them with `docker compose ... logs` in `~/lifebase` and `journalctl -u lifebase-backup` (or another unit).

**Updates of the images.** Dependabot proposes new base images (`python`, `node`, `caddy`) weekly; the images are rebuilt on every merge to `main` and reach the server with the next deployment.

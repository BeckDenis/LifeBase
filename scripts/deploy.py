"""Deploy a release of LifeBase to the server.

The images are built by GitHub Actions (.github/workflows/release.yml) and tagged
sha-<12 characters of the commit>. This script copies the Compose files to the server,
records the tag in release.env, downloads the images and restarts the containers
(migrations run first, in the one-shot migrate service). It never builds on the server.
The website container joins the server's shared Caddy (the infra repository) through
deploy/compose.edge.yml; that Caddy must be running, because it creates the network.

Run from the repository root (Windows PowerShell), with the server key in ssh-agent:
    .\\.venv\\Scripts\\python.exe scripts\\deploy.py --host ubuntu@<server>
    .\\.venv\\Scripts\\python.exe scripts\\deploy.py --host ubuntu@<server> --tag sha-0123456789ab
The host can also come from the LIFEBASE_DEPLOY_HOST environment variable. Without
--tag the commit at the tip of origin/main is deployed; its images must be built.
Rolling back is deploying an older tag. The previous tag is kept in release.env.previous.
SSH never asks questions here: an unknown host or a key missing from ssh-agent stops the
script at once with a hint, instead of waiting for an answer nobody can give.
"""

import argparse
import os
import re
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
# Copied to the server under their own names, in the order Compose merges them.
COMPOSE_FILES = (REPO_ROOT / "docker-compose.yml", REPO_ROOT / "deploy" / "compose.edge.yml")
REMOTE_DIR = "lifebase"  # in the deploy user's home directory
TAG_PATTERN = re.compile(r"^sha-[0-9a-f]{12}$")
# No prompts (unknown host key, passphrase): fail instead, and give up on a dead address.
SSH_OPTIONS = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=15"]
CONNECTION_HINT = (
    "Cannot connect to {host} over SSH without questions. Check that:\n"
    "  - the server key is in ssh-agent: ssh-add $HOME\\.ssh\\lifebase_server\n"
    "  - the address is the one SSH already knows (see ~/.ssh/known_hosts); for a new\n"
    "    address connect once by hand to confirm the host key: ssh {host}"
)


def tag_for_commit(commit: str) -> str:
    """The image tag the release workflow gives a commit."""
    if not re.fullmatch(r"[0-9a-f]{12,40}", commit):
        raise ValueError(f"not a commit hash: {commit!r}")
    return f"sha-{commit[:12]}"


def remote_script(tag: str) -> str:
    """Shell commands run on the server for one release."""
    if not TAG_PATTERN.fullmatch(tag):
        raise ValueError(f"not a release tag: {tag!r}")
    files = " ".join(f"-f {path.name}" for path in COMPOSE_FILES)
    compose = f"docker compose {files} --env-file .env --env-file release.env"
    return " && ".join(
        [
            "set -e",
            f"cd ~/{REMOTE_DIR}",
            "test -f .env",
            "if [ -f release.env ]; then cp release.env release.env.previous; fi",
            f"echo LIFEBASE_TAG={tag} > release.env",
            f"{compose} pull --quiet",
            f"{compose} up -d --no-build --remove-orphans --wait",
            f"{compose} ps --format 'table {{{{.Service}}}}\\t{{{{.Status}}}}'",
            "docker image prune -f > /dev/null",
        ]
    )


def run(command: Sequence[str]) -> str:
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    return result.stdout.strip()


def can_connect(host: str) -> bool:
    """Whether SSH reaches the host with the agent's key and a known host key.

    The same connection creates the release directory: the server's firewall allows
    6 SSH connections in 30 seconds, so a deployment uses as few as it can (three).
    """
    command = ["ssh", *SSH_OPTIONS, host, f"mkdir -p ~/{REMOTE_DIR}"]
    return subprocess.run(command, check=False).returncode == 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Deploy a LifeBase release to the server.")
    parser.add_argument(
        "--host",
        default=os.environ.get("LIFEBASE_DEPLOY_HOST"),
        help="SSH destination, user@address (default: LIFEBASE_DEPLOY_HOST)",
    )
    parser.add_argument("--tag", help="release tag sha-<12 characters> (default: origin/main)")
    args = parser.parse_args(argv)
    if not args.host:
        parser.error("set --host or LIFEBASE_DEPLOY_HOST")

    if args.tag:
        tag = args.tag
    else:
        run(["git", "-C", str(REPO_ROOT), "fetch", "--quiet", "origin", "main"])
        tag = tag_for_commit(run(["git", "-C", str(REPO_ROOT), "rev-parse", "origin/main"]))
    if not can_connect(args.host):
        print(CONNECTION_HINT.format(host=args.host), file=sys.stderr)
        return 1
    print(f"Deploying {tag} to {args.host}")

    files = [str(path) for path in COMPOSE_FILES]
    subprocess.run(["scp", "-q", *SSH_OPTIONS, *files, f"{args.host}:{REMOTE_DIR}/"], check=True)
    subprocess.run(["ssh", *SSH_OPTIONS, args.host, remote_script(tag)], check=True)
    print(f"Deployed {tag}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""scripts/deploy.py: release tags and the commands run on the server."""

import importlib.util
import subprocess
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from app.core.config import REPO_ROOT


def load_deploy() -> ModuleType:
    spec = importlib.util.spec_from_file_location("deploy", REPO_ROOT / "scripts" / "deploy.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


deploy = load_deploy()


def test_tag_for_commit_matches_the_release_workflow() -> None:
    assert deploy.tag_for_commit("0123456789abcdef0123456789abcdef01234567") == "sha-0123456789ab"


@pytest.mark.parametrize("commit", ["", "main", "0123456789ab; rm -rf /", "XYZ456789abc"])
def test_tag_for_commit_rejects_anything_but_a_hash(commit: str) -> None:
    with pytest.raises(ValueError):
        deploy.tag_for_commit(commit)


def test_remote_script_records_the_tag_and_never_builds() -> None:
    script = deploy.remote_script("sha-0123456789ab")

    assert "echo LIFEBASE_TAG=sha-0123456789ab > release.env" in script
    assert "release.env.previous" in script
    assert "pull" in script
    assert "--no-build" in script
    assert "--build" not in script.replace("--no-build", "")


def test_server_joins_the_shared_caddy() -> None:
    script = deploy.remote_script("sha-0123456789ab")

    assert "docker compose -f docker-compose.yml -f compose.edge.yml " in script
    assert all(path.is_file() for path in deploy.COMPOSE_FILES)


def test_both_compose_files_are_copied(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeRun()
    monkeypatch.setattr(deploy.subprocess, "run", fake)

    deploy.main(["--host", "ubuntu@203.0.113.10", "--tag", "sha-0123456789ab"])

    (scp,) = [command for command in fake.commands if command[0] == "scp"]
    assert scp[-1] == "ubuntu@203.0.113.10:lifebase/"
    assert [Path(arg).name for arg in scp[-3:-1]] == ["docker-compose.yml", "compose.edge.yml"]


@pytest.mark.parametrize("tag", ["latest", "sha-0123", "sha-0123456789ab && reboot", ""])
def test_remote_script_rejects_unexpected_tags(tag: str) -> None:
    with pytest.raises(ValueError):
        deploy.remote_script(tag)


def test_main_requires_a_host(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LIFEBASE_DEPLOY_HOST", raising=False)

    with pytest.raises(SystemExit):
        deploy.main(["--tag", "sha-0123456789ab"])


class FakeRun:
    """Records the commands main() runs; `fail_first` makes the first one fail."""

    def __init__(self, *, fail_first: bool = False) -> None:
        self.commands: list[list[str]] = []
        self.fail_first = fail_first

    def __call__(self, command: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        self.commands.append(command)
        failed = self.fail_first and len(self.commands) == 1
        return subprocess.CompletedProcess(command, 255 if failed else 0, "", "")


def test_unreachable_host_stops_with_a_hint(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = FakeRun(fail_first=True)
    monkeypatch.setattr(deploy.subprocess, "run", fake)

    code = deploy.main(["--host", "ubuntu@203.0.113.10", "--tag", "sha-0123456789ab"])

    assert code == 1
    assert len(fake.commands) == 1
    assert "ssh-add" in capsys.readouterr().err


def test_every_ssh_and_scp_call_never_prompts(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeRun()
    monkeypatch.setattr(deploy.subprocess, "run", fake)

    code = deploy.main(["--host", "ubuntu@203.0.113.10", "--tag", "sha-0123456789ab"])

    assert code == 0
    assert [command[0] for command in fake.commands] == ["ssh", "scp", "ssh"]
    for command in fake.commands:
        assert "BatchMode=yes" in command
        assert "ConnectTimeout=15" in command


@pytest.mark.parametrize(
    "name",
    ["lifebase-backup", "lifebase-restore", "lifebase-purge.service", "lifebase-tmdb.service"],
)
def test_server_jobs_use_the_same_compose_files(name: str) -> None:
    # A job that restarts containers without compose.edge.yml would cut the site off
    # the shared Caddy.
    text = (deploy.REPO_ROOT / "deploy" / "server" / name).read_text(encoding="utf-8")

    assert "docker-compose.yml" in text and "compose.edge.yml" in text

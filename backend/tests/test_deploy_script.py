"""scripts/deploy.py: release tags and the commands run on the server."""

import importlib.util
from types import ModuleType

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


@pytest.mark.parametrize("tag", ["latest", "sha-0123", "sha-0123456789ab && reboot", ""])
def test_remote_script_rejects_unexpected_tags(tag: str) -> None:
    with pytest.raises(ValueError):
        deploy.remote_script(tag)


def test_main_requires_a_host(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LIFEBASE_DEPLOY_HOST", raising=False)

    with pytest.raises(SystemExit):
        deploy.main(["--tag", "sha-0123456789ab"])

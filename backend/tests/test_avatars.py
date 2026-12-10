"""Uploading avatars and serving them by address. Pictures are generated in the test."""

import io
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import User
from app.models.common import utc_now
from app.services.avatars import MAX_UPLOAD_BYTES
from tests.conftest import SignedInUser

ME = "/api/v1/auth/me"
AVATAR = "/api/v1/auth/me/avatar"
WEB_ORIGIN = {"Origin": "http://localhost:5173"}
GPS_TAG = 0x8825
ORIENTATION_TAG = 0x0112


@pytest.fixture
def client(make_client: Callable[[], TestClient]) -> TestClient:
    return make_client()


def picture(fmt: str, size: tuple[int, int] = (800, 600), **save: object) -> bytes:
    image = Image.new("RGB" if fmt != "PNG" else "RGBA", size, (200, 30, 30))
    # Mark the left half so cropping and rotation can be checked.
    image.paste((30, 30, 200), (0, 0, size[0] // 2, size[1]))
    output = io.BytesIO()
    image.save(output, format=fmt, **save)
    return output.getvalue()


def photo_with_location() -> bytes:
    exif = Image.Exif()
    exif[GPS_TAG] = {1: "N", 2: (55.0, 45.0, 0.0)}
    exif[0x0110] = "Made-up Phone"
    return picture("JPEG", exif=exif.tobytes())


def upload(
    client: TestClient, user: SignedInUser, data: bytes, name: str = "me.jpg"
) -> dict[str, object]:
    response = client.put(AVATAR, files={"file": (name, data, "image/jpeg")}, headers=user.headers)
    assert response.status_code == 200, response.text
    body: dict[str, object] = response.json()
    return body


def stored_files() -> list[Path]:
    root = get_settings().storage_dir
    return sorted(path for path in root.rglob("*") if path.is_file()) if root.exists() else []


def load(client: TestClient, url: object) -> Image.Image:
    response = client.get(str(url))
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/webp"
    return Image.open(io.BytesIO(response.content))


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP"])
def test_upload_becomes_a_square_webp(client: TestClient, user_a: SignedInUser, fmt: str) -> None:
    me = upload(client, user_a, picture(fmt))

    image = load(client, me["avatar_url"])
    assert (image.format, image.size) == ("WEBP", (512, 512))
    # Cut from the center: both halves of the original are visible.
    left, right = image.getpixel((10, 256)), image.getpixel((500, 256))
    assert isinstance(left, tuple) and isinstance(right, tuple)
    assert left[2] > left[0] and right[0] > right[2]


def test_address_is_unguessable_and_cached_for_good(
    client: TestClient, user_a: SignedInUser
) -> None:
    me = upload(client, user_a, picture("JPEG"))
    url = str(me["avatar_url"])

    assert url.startswith("/api/v1/avatars/")
    assert len(url.rsplit("/", 1)[1]) >= 32
    response = client.get(url)
    assert "immutable" in response.headers["cache-control"]
    assert response.headers["x-content-type-options"] == "nosniff"


def test_photo_metadata_is_removed(client: TestClient, user_a: SignedInUser) -> None:
    me = upload(client, user_a, photo_with_location())

    image = load(client, me["avatar_url"])
    assert not image.getexif()
    assert b"Made-up Phone" not in client.get(str(me["avatar_url"])).content


def test_phone_rotation_is_applied(client: TestClient, user_a: SignedInUser) -> None:
    exif = Image.Exif()
    exif[ORIENTATION_TAG] = 3  # upside down: left and right swap
    me = upload(client, user_a, picture("JPEG", exif=exif.tobytes()))

    left = load(client, me["avatar_url"]).getpixel((10, 256))
    assert isinstance(left, tuple) and left[0] > left[2]


def test_new_upload_replaces_the_old_file_and_address(
    client: TestClient, user_a: SignedInUser
) -> None:
    first = upload(client, user_a, picture("JPEG"))
    second = upload(client, user_a, picture("PNG"))

    assert first["avatar_url"] != second["avatar_url"]
    assert client.get(str(first["avatar_url"])).status_code == 404
    assert client.get(str(second["avatar_url"])).status_code == 200
    assert len(stored_files()) == 1


def test_upload_and_default_avatar_exclude_each_other(
    client: TestClient, user_a: SignedInUser
) -> None:
    client.patch(ME, json={"default_avatar": "avatar_03"}, headers=user_a.headers)
    me = upload(client, user_a, picture("JPEG"))
    assert me["default_avatar"] is None

    chosen = client.patch(ME, json={"default_avatar": "avatar_05"}, headers=user_a.headers)
    assert chosen.json()["avatar_url"] is None
    assert client.get(str(me["avatar_url"])).status_code == 404
    assert stored_files() == []


def test_delete_avatar(client: TestClient, user_a: SignedInUser) -> None:
    me = upload(client, user_a, picture("JPEG"))

    response = client.delete(AVATAR, headers=user_a.headers)

    assert response.status_code == 200
    assert response.json()["avatar_url"] is None
    assert client.get(str(me["avatar_url"])).status_code == 404
    assert stored_files() == []
    assert client.delete(AVATAR, headers=user_a.headers).status_code == 200


@pytest.mark.parametrize(
    "data",
    [
        b"just some text, not a picture",
        b"\x89PNG\r\n\x1a\n broken",
        picture("GIF"),
        picture("BMP"),
    ],
    ids=["text", "damaged", "gif", "bmp"],
)
def test_only_supported_pictures_are_accepted(
    client: TestClient, db_session: Session, user_a: SignedInUser, data: bytes
) -> None:
    # The declared name and type are ignored: only the content counts.
    response = client.put(
        AVATAR, files={"file": ("me.png", data, "image/png")}, headers=user_a.headers
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "unsupported_image"
    assert stored_files() == []


def test_huge_picture_is_refused_before_decoding(client: TestClient, user_a: SignedInUser) -> None:
    # A tiny file that describes 64 million pixels.
    bomb = io.BytesIO()
    Image.new("1", (8000, 8000)).save(bomb, format="PNG")
    assert len(bomb.getvalue()) < MAX_UPLOAD_BYTES

    response = client.put(
        AVATAR, files={"file": ("bomb.png", bomb.getvalue(), "image/png")}, headers=user_a.headers
    )

    assert response.json()["error"]["code"] == "unsupported_image"


def test_file_over_5_mb_is_refused(client: TestClient, user_a: SignedInUser) -> None:
    data = picture("PNG") + b"\0" * MAX_UPLOAD_BYTES

    response = client.put(
        AVATAR, files={"file": ("big.png", data, "image/png")}, headers=user_a.headers
    )

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "file_too_large"


def test_users_change_only_their_own_avatar(
    client: TestClient, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    a = upload(client, user_a, picture("JPEG"))
    b = upload(client, user_b, picture("PNG"))

    client.delete(AVATAR, headers=user_b.headers)

    assert client.get(str(a["avatar_url"])).status_code == 200
    assert client.get(str(b["avatar_url"])).status_code == 404
    assert client.get(ME, headers=user_a.headers).json()["avatar_url"] == a["avatar_url"]


def test_hidden_when_the_account_is_disabled_or_pending_deletion(
    client: TestClient, db_session: Session, user_a: SignedInUser
) -> None:
    me = upload(client, user_a, picture("JPEG"))
    user = db_session.get_one(User, user_a.user.id)
    db_session.refresh(user)

    user.is_active = False
    db_session.commit()
    assert client.get(str(me["avatar_url"])).status_code == 404

    user.is_active = True
    user.deletion_scheduled_at = utc_now() + timedelta(days=30)
    db_session.commit()
    assert client.get(str(me["avatar_url"])).status_code == 404

    user.deletion_scheduled_at = None
    db_session.commit()
    assert client.get(str(me["avatar_url"])).status_code == 200


def test_unknown_or_malformed_address(client: TestClient, db_session: Session) -> None:
    assert client.get("/api/v1/avatars/unknown-token").status_code == 404
    assert client.get("/api/v1/avatars/" + "x" * 65).status_code == 422
    assert client.get("/api/v1/avatars/bad.token").status_code == 422


def test_upload_needs_sign_in_and_our_site(client: TestClient, user_a: SignedInUser) -> None:
    files = {"file": ("me.jpg", picture("JPEG"), "image/jpeg")}
    assert client.put(AVATAR, files=files).status_code == 401

    client.cookies.set("access_token", user_a.tokens.access_token, path="/api")
    foreign = client.put(AVATAR, files=files, headers={"Origin": "https://evil.example.test"})
    own = client.put(AVATAR, files=files, headers=WEB_ORIGIN)
    assert (foreign.status_code, own.status_code) == (403, 200)

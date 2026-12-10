"""Avatars users upload: checked, cropped, resized and stored without metadata.

A picture is accepted only if Pillow recognizes its content as JPEG, PNG or WebP (the
file name and declared type are ignored). It is cut to a centered square, reduced to
AVATAR_SIZE and saved as WebP. Saving a new image from the pixels alone drops all
metadata, such as the location and camera model in phone photos. Animated pictures
keep their first frame. Functions do not commit: the caller does.
"""

import io
import secrets
import warnings

from PIL import Image, ImageOps

from app.core.storage import FileStorage
from app.models import User

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
AVATAR_SIZE = 512
ALLOWED_FORMATS = frozenset({"JPEG", "PNG", "WEBP"})
# Refuse pictures with more pixels than this before decoding them: a small file can
# describe a huge image that would fill the memory ("decompression bomb").
MAX_PIXELS = 50_000_000


class UnsupportedImageError(Exception):
    """Not a supported picture, or a damaged one."""


# Served by routers/avatars.py.
AVATAR_PATH_PREFIX = "/api/v1/avatars/"


def avatar_url(token: str | None) -> str | None:
    """The address clients load the picture from, relative to the site."""
    return None if token is None else f"{AVATAR_PATH_PREFIX}{token}"


def avatar_key(token: str) -> str:
    return f"avatars/{token}.webp"


def process_avatar(data: bytes) -> bytes:
    """Turn an uploaded picture into the stored square WebP."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as source:
                if source.format not in ALLOWED_FORMATS:
                    raise UnsupportedImageError
                width, height = source.size
                if width * height > MAX_PIXELS:
                    raise UnsupportedImageError
                # Phones store rotation separately; apply it before dropping metadata.
                image = ImageOps.exif_transpose(source).convert("RGBA")
    except (OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise UnsupportedImageError from None
    square = ImageOps.fit(image, (AVATAR_SIZE, AVATAR_SIZE), Image.Resampling.LANCZOS)
    clean = Image.new("RGBA", square.size)
    clean.paste(square)
    output = io.BytesIO()
    clean.save(output, format="WEBP", quality=85)
    return output.getvalue()


def set_uploaded_avatar(storage: FileStorage, user: User, data: bytes) -> None:
    """Store a new avatar under a new random name and drop the previous one.

    The uploaded picture replaces a chosen default avatar.
    """
    picture = process_avatar(data)
    token = secrets.token_urlsafe(24)
    storage.save(avatar_key(token), picture)
    remove_uploaded_avatar(storage, user)
    user.avatar_token = token
    user.default_avatar = None


def remove_uploaded_avatar(storage: FileStorage, user: User) -> None:
    if user.avatar_token is not None:
        storage.delete(avatar_key(user.avatar_token))
        user.avatar_token = None

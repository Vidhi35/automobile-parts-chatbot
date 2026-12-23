"""Product image upload storage and validation."""
from __future__ import annotations

import uuid
from pathlib import Path
from typing import Optional

from .config import STATIC_DIR

PRODUCT_IMAGE_DIR = STATIC_DIR / "uploads" / "products"
PRODUCT_IMAGE_URL_PREFIX = "/static/uploads/products"
MAX_PRODUCT_IMAGE_BYTES = 5 * 1024 * 1024

_SIGNATURES = (
    (b"\xff\xd8\xff", "jpg"),
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"GIF87a", "gif"),
    (b"GIF89a", "gif"),
)


def detect_image_extension(content: bytes) -> Optional[str]:
    """Return a safe file extension based on the file's magic bytes."""
    for signature, extension in _SIGNATURES:
        if content.startswith(signature):
            return extension
    if len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "webp"
    return None


def save_product_image(
    content: bytes,
    upload_dir: Optional[Path] = None,
    url_prefix: str = PRODUCT_IMAGE_URL_PREFIX,
) -> str:
    """Validate and persist an uploaded image, returning its public URL."""
    if not content:
        raise ValueError("Uploaded file is empty.")
    if len(content) > MAX_PRODUCT_IMAGE_BYTES:
        raise ValueError("Image is too large. Maximum allowed size is 5 MB.")
    extension = detect_image_extension(content)
    if extension is None:
        raise ValueError("Unsupported image format. Please upload a JPG, PNG, WebP or GIF image.")

    target_dir = upload_dir or PRODUCT_IMAGE_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}.{extension}"
    (target_dir / filename).write_bytes(content)
    return f"{url_prefix}/{filename}"

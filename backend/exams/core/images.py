"""What the app accepts as an image: the types, the size limit and the link a stored upload is served at."""

from django.conf import settings

MAX_IMAGE_BYTES = 5 * 1024 * 1024


SIGNATURES = [(b"\x89PNG\r\n\x1a\n", "png"), (b"\xff\xd8\xff", "jpg"), (b"GIF87a", "gif"), (b"GIF89a", "gif")]


CONTENT_TYPES = {"png": "image/png", "jpg": "image/jpeg", "gif": "image/gif", "webp": "image/webp"}


def image_extension(head):
    """Detect the image type from its first bytes; SVG is refused because it can carry scripts."""
    for signature, extension in SIGNATURES:
        if head.startswith(signature):
            return extension
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


def validated_image_extension(image):
    if image.size > MAX_IMAGE_BYTES:
        raise ValueError("Images can be at most 5 MB.")
    extension = image_extension(image.read(12))
    image.seek(0)
    if extension is None:
        raise ValueError("Upload a PNG, JPEG, GIF or WebP image.")
    return extension


def upload_url(name):
    return f"{settings.UPLOAD_URL}{name}" if name else None

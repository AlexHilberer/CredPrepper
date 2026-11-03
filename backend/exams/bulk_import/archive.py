"""Reads an uploaded .json or .zip safely: size limits, no path tricks, images by content."""
import io
import json
import zipfile
import zlib
from posixpath import normpath

from rest_framework.exceptions import ValidationError

from ..uploads import MAX_IMAGE_BYTES, image_extension

MAX_JSON_BYTES = 50 * 1024 * 1024
MAX_ENTRIES = 3000
MAX_TOTAL_BYTES = 100 * 1024 * 1024
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".webp")
PANEL_FOLDERS = ("scenarios/", "case_studies/")


def parse_json(data):
    if len(data) > MAX_JSON_BYTES:
        raise ValidationError({"file": "The JSON file is too large (50 MB at most)."})
    try:
        return json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError, RecursionError) as error:
        raise ValidationError({"file": f"The file is not valid JSON: {error}"}) from error


def safe_name(name):
    """The normalised entry name, or None for absolute paths, `..`, backslashes and control characters."""
    if not name or name.startswith("/") or "\\" in name or any(ord(char) < 32 for char in name):
        return None
    cleaned = normpath(name)
    return None if cleaned.startswith("..") or cleaned == "." else cleaned


def read_upload(data):
    """(decoded document, {path: image bytes}) for JSON bytes or a ZIP."""
    if data[:2] != b"PK":
        return parse_json(data), {}
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as error:
        raise ValidationError({"file": "The ZIP file is damaged."}) from error
    entries = [entry for entry in archive.infolist() if not entry.is_dir()]
    if len(entries) > MAX_ENTRIES or sum(entry.file_size for entry in entries) > MAX_TOTAL_BYTES:
        raise ValidationError({"file": f"The ZIP has too many or too large files ({MAX_ENTRIES} files, {MAX_TOTAL_BYTES // 2**20} MB)."})
    names = {}
    for entry in entries:
        name = safe_name(entry.filename)
        if name is None:
            raise ValidationError({"file": f"The ZIP contains an unsafe path: {entry.filename!r}."})
        names[name] = entry
    prefix = common_folder(names)
    names = {name[len(prefix):]: entry for name, entry in names.items()}
    documents = [name for name in names if name.lower().endswith(".json") and not name.startswith(PANEL_FOLDERS)]
    if len(documents) != 1:
        raise ValidationError({"file": f"Put exactly one JSON file in the ZIP (found {len(documents)})."})
    try:
        document = parse_json(read_entry(archive, names[documents[0]], MAX_JSON_BYTES))
        images = {name: read_entry(archive, entry, MAX_IMAGE_BYTES) for name, entry in names.items() if name.lower().endswith(IMAGE_SUFFIXES)}
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, zlib.error) as error:
        raise ValidationError({"file": f"The ZIP cannot be read (damaged, encrypted or unsupported compression): {error}"}) from error
    return document, images


def common_folder(names):
    """`exam/` when every file sits in one top folder, else an empty prefix."""
    tops = {name.split("/", 1)[0] for name in names if "/" in name}
    return f"{tops.pop()}/" if len(tops) == 1 and all("/" in name for name in names) else ""


def read_entry(archive, entry, limit):
    """Read at most `limit` bytes, whatever size the entry claims."""
    with archive.open(entry) as handle:
        data = handle.read(limit + 1)
    if len(data) > limit:
        raise ValidationError({"file": f"{entry.filename!r} is larger than {limit // 2**20} MB."})
    return data


def checked_image(data):
    """The extension of a valid image, or None."""
    return image_extension(data[:12]) if len(data) <= MAX_IMAGE_BYTES else None

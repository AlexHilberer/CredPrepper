"""Reads an uploaded .zip safely: size limits, no path tricks, images by content."""

import io
import json
import zipfile
import zlib
from posixpath import normpath

from rest_framework.exceptions import ValidationError

from config.system_config import setting
from exams.core.images import MAX_IMAGE_BYTES, image_extension

MAX_JSON_BYTES = setting("imports", "max_json_document_mb") * 1024 * 1024
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".webp")
PANEL_FOLDERS = ("scenarios/", "case_studies/")
NOT_A_ZIP = "Upload a PDF or a ZIP with the questions as JSON."


def parse_json(data):
    if len(data) > MAX_JSON_BYTES:
        raise ValidationError({"file": f"The JSON document is too large ({MAX_JSON_BYTES // 2**20} MB at most)."})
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


def read_upload(source):
    """(decoded document, {path: image bytes}) for the path of a ZIP file, or its bytes."""
    handle = io.BytesIO(source) if isinstance(source, bytes) else open(source, "rb")
    try:
        head = handle.read(2)
        handle.seek(0)
        if head != b"PK":
            raise ValidationError({"file": NOT_A_ZIP})
        return read_zip(handle)
    except BaseException:
        handle.close()
        raise


class ZipImages:
    """The images of a ZIP by path, each read from the archive only when it is asked for; `close()`
    when done (the archive stays open until then).
    """

    def __init__(self, archive, handle, entries):
        self.archive, self.handle, self.entries = archive, handle, entries

    def __contains__(self, name):
        return name in self.entries

    def __iter__(self):
        return iter(self.entries)

    def __len__(self):
        return len(self.entries)

    def __getitem__(self, name):
        try:
            return read_entry(self.archive, self.entries[name], MAX_IMAGE_BYTES)
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError, zlib.error) as error:
            raise ValidationError({"file": f"The image {name!r} cannot be read: {error}"}) from error

    def get(self, name, default=None):
        return self[name] if name in self else default

    def close(self):
        self.archive.close()
        self.handle.close()


def read_zip(handle):
    try:
        archive = zipfile.ZipFile(handle)
    except zipfile.BadZipFile as error:
        raise ValidationError({"file": "The ZIP file is damaged."}) from error
    entries = [entry for entry in archive.infolist() if not entry.is_dir()]
    names = {}
    for entry in entries:
        name = safe_name(entry.filename)
        if name is None:
            raise ValidationError({"file": f"The ZIP contains an unsafe path: {entry.filename!r}."})
        names[name] = entry
    prefix = common_folder(names)
    names = {name[len(prefix) :]: entry for name, entry in names.items()}
    documents = [name for name in names if name.lower().endswith(".json") and not name.startswith(PANEL_FOLDERS)]
    if len(documents) != 1:
        raise ValidationError({"file": f"Put exactly one JSON file in the ZIP (found {len(documents)})."})
    try:
        document = parse_json(read_entry(archive, names[documents[0]], MAX_JSON_BYTES))
        pictures = {name: entry for name, entry in names.items() if name.lower().endswith(IMAGE_SUFFIXES)}
        too_big = next((name for name, entry in pictures.items() if entry.file_size > MAX_IMAGE_BYTES), None)
        if too_big:
            raise ValidationError({"file": f"{too_big!r} is larger than {MAX_IMAGE_BYTES // 2**20} MB."})
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, zlib.error) as error:
        raise ValidationError(
            {"file": f"The ZIP cannot be read (damaged, encrypted or unsupported compression): {error}"}
        ) from error
    return document, ZipImages(archive, handle, pictures)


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

import json
from uuid import uuid4

from exams.core.images import CONTENT_TYPES
from exams.store import files


def store_image(image, folder, extension):
    name = f"{folder}/{uuid4().hex}.{extension}"
    files.put("uploads", name, image.read(), CONTENT_TYPES[extension])
    return name


CROP_SUFFIX = ".crop.json"


def crop_record_name(image_name):
    return f"{image_name}{CROP_SUFFIX}"


def is_crop_record(name):
    return name.endswith(CROP_SUFFIX)


def store_crop_source(image_name, original, box):
    """Remembers which picture a cropped copy was cut from and where, so the crop can be widened again."""
    data = json.dumps({"original": original, "box": box}).encode()
    files.put("uploads", crop_record_name(image_name), data, "application/json")


def crop_source_of(image_name):
    data = files.get("uploads", crop_record_name(image_name))
    return json.loads(data) if data else None

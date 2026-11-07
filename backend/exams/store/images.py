from uuid import uuid4

from exams.core.images import CONTENT_TYPES
from exams.store import files


def store_image(image, folder, extension):
    name = f"{folder}/{uuid4().hex}.{extension}"
    files.put("uploads", name, image.read(), CONTENT_TYPES[extension])
    return name

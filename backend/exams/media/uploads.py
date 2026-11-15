import io
import json
import re

from django.conf import settings
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from exams.accounts.quota import consume
from exams.core.images import upload_url, validated_image_extension
from exams.store import files, imports
from exams.store.images import crop_source_of, store_crop_source, store_image
from exams.store.import_files import wide_blob

PICTURE_LINK = re.compile(r"^/api/(?:uploads|media)/[A-Za-z0-9._/-]+$")
IMPORT_IMAGE = re.compile(r"^/api/imports/([0-9a-f]+)/images/([0-9a-f]+\.[a-z]+)$")
UPLOAD_NAME = re.compile(r"^questions/[0-9a-f]{32}\.(?:png|jpg|gif|webp)$")
MAX_PIXELS = 100_000


def readable_job(user, job_id, include_deleting=True):
    """The import job when `user` is an admin or its owner, else None."""
    job = imports.get_job(job_id)
    if job is None or (job.status == "deleting" and not include_deleting):
        return None
    return job if user.is_admin or job.user == user.username else None


def permanent_copy(user, original):
    """The link of an upload holding a staged import picture's bytes, so the original outlives the import."""
    job_id, name = IMPORT_IMAGE.match(original).groups()
    content = files.get("imports", f"{job_id}/images/{name}") if readable_job(user, job_id, False) else None
    if content is None:
        raise ValidationError({"original": "That picture does not exist."})
    return upload_url(store_image(io.BytesIO(content), "questions", name.rsplit(".", 1)[1]))


def crop_record(data, user):
    """(original link, [x, y, width, height]) from the form, None when the upload is no crop; ValidationError when odd."""
    original, box = data.get("original"), data.get("box")
    if not original and not box:
        return None
    is_staged = bool(original and IMPORT_IMAGE.match(original))
    if not original or not (PICTURE_LINK.match(original) or is_staged) or ".." in original:
        raise ValidationError({"original": "Give the link of a picture of this app."})
    try:
        numbers = [int(part) for part in str(box).split(",")]
    except ValueError:
        numbers = []
    if len(numbers) != 4 or any(not 0 <= number <= MAX_PIXELS for number in numbers):
        raise ValidationError({"box": "Give the crop box as x,y,width,height in pixels."})
    return (permanent_copy(user, original) if is_staged else original), numbers


class ImageUploadView(APIView):
    parser_classes = [MultiPartParser]

    def post(self, request):
        image = request.FILES.get("image")
        if image is None:
            raise ValidationError({"image": "Attach an image file."})
        try:
            extension = validated_image_extension(image)
        except ValueError as refusal:
            raise ValidationError({"image": str(refusal)}) from refusal
        crop = crop_record(request.data, request.user)
        consume(request.user, "uploads")
        name = store_image(image, "questions", extension)
        if crop:
            store_crop_source(name, *crop)
        return Response({"url": upload_url(name)}, status=201)


class CropSourceView(APIView):
    """GET ?url=<picture link> gives {original, box} when the picture is a crop, else {}."""

    def get(self, request):
        link = request.query_params.get("url", "")
        staged = IMPORT_IMAGE.match(link)
        if staged:
            job_id, name = staged.groups()
            record = files.get("imports", wide_blob(job_id, name)) if readable_job(request.user, job_id, False) else None
            if not record:
                return Response({})
            wide = json.loads(record)
            return Response({"original": f"/api/imports/{job_id}/images/{wide['image']}", "box": wide["box"]})
        name = link.removeprefix(settings.UPLOAD_URL) if link.startswith(settings.UPLOAD_URL) else ""
        return Response((UPLOAD_NAME.match(name) and crop_source_of(name)) or {})

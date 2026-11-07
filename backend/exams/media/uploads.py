import re

from django.conf import settings
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from exams.core.images import upload_url, validated_image_extension
from exams.store.images import crop_source_of, store_crop_source, store_image

PICTURE_LINK = re.compile(r"^/api/(?:uploads|media)/[A-Za-z0-9._/-]+$")
UPLOAD_NAME = re.compile(r"^questions/[0-9a-f]{32}\.(?:png|jpg|gif|webp)$")
MAX_PIXELS = 100_000


def crop_record(data):
    """(original link, [x, y, width, height]) from the form, None when the upload is no crop; ValidationError when odd."""
    original, box = data.get("original"), data.get("box")
    if not original and not box:
        return None
    if not original or not PICTURE_LINK.match(original) or ".." in original:
        raise ValidationError({"original": "Give the link of a picture of this app."})
    try:
        numbers = [int(part) for part in str(box).split(",")]
    except ValueError:
        numbers = []
    if len(numbers) != 4 or any(not 0 <= number <= MAX_PIXELS for number in numbers):
        raise ValidationError({"box": "Give the crop box as x,y,width,height in pixels."})
    return original, numbers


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
        crop = crop_record(request.data)
        name = store_image(image, "questions", extension)
        if crop:
            store_crop_source(name, *crop)
        return Response({"url": upload_url(name)}, status=201)


class CropSourceView(APIView):
    """GET ?url=<upload link> gives {original, box} when the picture is a crop, else {}."""

    def get(self, request):
        link = request.query_params.get("url", "")
        name = link.removeprefix(settings.UPLOAD_URL) if link.startswith(settings.UPLOAD_URL) else ""
        return Response((UPLOAD_NAME.match(name) and crop_source_of(name)) or {})

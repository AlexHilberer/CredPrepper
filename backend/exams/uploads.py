from uuid import uuid4

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.files.storage import default_storage
from django.views.static import serve
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

MAX_IMAGE_BYTES = 5 * 1024 * 1024
SIGNATURES = [(b"\x89PNG\r\n\x1a\n", "png"), (b"\xff\xd8\xff", "jpg"), (b"GIF87a", "gif"), (b"GIF89a", "gif")]


def image_extension(head):
    """Detect the image type from its first bytes; SVG is refused because it can carry scripts."""
    for signature, extension in SIGNATURES:
        if head.startswith(signature):
            return extension
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


def validated_image_extension(image):
    """Return the image's file extension, or raise ValueError explaining why it is refused."""
    if image.size > MAX_IMAGE_BYTES:
        raise ValueError("Images can be at most 5 MB.")
    extension = image_extension(image.read(12))
    image.seek(0)
    if extension is None:
        raise ValueError("Upload a PNG, JPEG, GIF or WebP image.")
    return extension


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
        name = default_storage.save(f"questions/{uuid4().hex}.{extension}", image)
        return Response({"url": default_storage.url(name)}, status=201)


@login_required
def serve_upload(request, path):
    return serve(request, path, document_root=settings.UPLOAD_ROOT)

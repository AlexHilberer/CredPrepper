from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from exams.core.images import upload_url, validated_image_extension
from exams.store.images import store_image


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
        return Response({"url": upload_url(store_image(image, "questions", extension))}, status=201)

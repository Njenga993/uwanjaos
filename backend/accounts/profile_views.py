"""
Profile: a person's name and picture. (Changing the email address goes through
django-allauth, which checks the password and confirms the new address.)

A profile picture is checked, turned upright, cropped to a square, shrunk to
256 px and re-saved as JPEG, so nothing the user uploads is served as it came
(no SVG, no hidden data, no huge files).
"""

import io

from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .views import me_payload

MAX_BYTES = 8 * 1024 * 1024  # phone photos are big; we shrink them
MAX_SIDE = 256
MIN_SIDE = 64
ALLOWED = {"PNG", "JPEG", "WEBP"}
NAME_MAX = 150  # the length of User.first_name and last_name
Image.MAX_IMAGE_PIXELS = 40_000_000  # refuse decompression bombs


def normalise_photo(upload):
    """Return (ContentFile, None) for a good image, or (None, message)."""
    if upload.size > MAX_BYTES:
        return None, "The photo must be under 8 MB."
    try:
        image = Image.open(upload)
        if image.format not in ALLOWED:
            return None, "Use a PNG, JPEG or WebP image."
        image.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError):
        return None, "That file is not a valid image."
    image = ImageOps.exif_transpose(image)  # phones store "rotate me" in the file
    if min(image.size) < MIN_SIDE:
        return None, f"The photo is too small. Use at least {MIN_SIDE} x {MIN_SIDE} pixels."
    image = image.convert("RGBA")
    flat = Image.new("RGB", image.size, (255, 255, 255))  # transparent areas become white
    flat.paste(image, mask=image.getchannel("A"))
    flat = ImageOps.fit(flat, (MAX_SIDE, MAX_SIDE), Image.LANCZOS)  # centred square crop
    out = io.BytesIO()
    flat.save(out, format="JPEG", quality=88, optimize=True)  # a new file: no metadata carried over
    return ContentFile(out.getvalue()), None


def problem(message):
    return Response({"detail": message}, status=status.HTTP_400_BAD_REQUEST)


class ProfileView(APIView):
    """PATCH {first_name, last_name} updates the name. Either may be empty."""

    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser]

    def patch(self, request):
        user = request.user
        changed = []
        for field in ("first_name", "last_name"):
            if field in request.data:
                value = request.data.get(field)
                if not isinstance(value, str):
                    return problem("Enter your name as text.")
                value = " ".join(value.split())
                if len(value) > NAME_MAX:
                    return problem(f"Names can be at most {NAME_MAX} characters.")
                setattr(user, field, value)
                changed.append(field)
        if changed:
            user.save(update_fields=changed)
        return Response(me_payload(user))


class ProfilePhotoView(APIView):
    """POST (multipart, field "photo") sets the picture. DELETE removes it."""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        upload = request.FILES.get("photo")
        if upload is None:
            return problem("Choose a photo.")
        content, message = normalise_photo(upload)
        if message:
            return problem(message)
        user = request.user
        old = user.photo.name if user.photo else None
        user.photo.save("photo.jpg", content, save=False)
        user.save(update_fields=["photo"])
        if old and old != user.photo.name:
            user.photo.storage.delete(old)
        return Response(me_payload(user))

    def delete(self, request):
        user = request.user
        if user.photo:
            old = user.photo.name
            user.photo = ""
            user.save(update_fields=["photo"])
            user.photo.storage.delete(old)
        return Response(me_payload(user))

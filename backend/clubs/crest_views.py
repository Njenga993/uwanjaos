"""
Club crests: an optional badge a club admin uploads. Whatever is sent is
checked, shrunk to at most 512 px and re-saved as PNG, so nothing the user
uploads is served as it came (no SVG, no hidden data, no huge files).
"""

import io

from django.core.files.base import ContentFile
from PIL import Image, UnidentifiedImageError
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import CLUB_MANAGE, Authority

from .portal_views import error, load_club

MAX_BYTES = 2 * 1024 * 1024
MAX_SIDE = 512
MIN_SIDE = 48
ALLOWED = {"PNG", "JPEG", "WEBP"}
Image.MAX_IMAGE_PIXELS = 25_000_000  # refuse decompression bombs


def normalise_crest(upload):
    """Return (ContentFile, None) for a good image, or (None, message)."""
    if upload.size > MAX_BYTES:
        return None, "The crest must be under 2 MB."
    try:
        image = Image.open(upload)
        if image.format not in ALLOWED:
            return None, "Use a PNG, JPEG or WebP image."
        image.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError):
        return None, "That file is not a valid image."
    if min(image.size) < MIN_SIDE:
        return None, f"The crest is too small. Use at least {MIN_SIDE} x {MIN_SIDE} pixels."
    image = image.convert("RGBA")
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    out = io.BytesIO()
    image.save(out, format="PNG")  # a new file: metadata is not carried over
    return ContentFile(out.getvalue()), None


class ClubCrestView(APIView):
    """POST (multipart, field "crest") sets the crest. DELETE removes it."""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, pk):
        club, _ = load_club(Authority(request.user), pk, CLUB_MANAGE)
        upload = request.FILES.get("crest")
        if upload is None:
            return error("Choose an image for the crest.")
        content, problem = normalise_crest(upload)
        if problem:
            return error(problem)
        old = club.crest.name if club.crest else None
        club.crest.save("crest.png", content, save=False)
        club.save(update_fields=["crest"])
        if old:
            club.crest.storage.delete(old)
        return Response({"crest": club.crest_url}, status=status.HTTP_200_OK)

    def delete(self, request, pk):
        club, _ = load_club(Authority(request.user), pk, CLUB_MANAGE)
        if club.crest:
            old = club.crest.name
            club.crest = ""
            club.save(update_fields=["crest"])
            club.crest.storage.delete(old)
        return Response(status=status.HTTP_204_NO_CONTENT)

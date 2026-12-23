"""Serves the built React site: index.html for every page that is not the API."""

from django.conf import settings
from django.http import Http404, HttpResponse


def spa_index(request, *args, **kwargs):
    index = settings.FRONTEND_DIST / "index.html"
    if not index.is_file():
        raise Http404("The website has not been built.")
    response = HttpResponse(index.read_text(encoding="utf-8"), content_type="text/html")
    response["Cache-Control"] = "no-cache"  # always pick up a new build
    return response

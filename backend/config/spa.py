"""Serves the built React site: index.html for every page that is not the API."""

from html import escape

from django.conf import settings
from django.http import Http404, HttpResponse


def spa_index(request, *args, **kwargs):
    index = settings.FRONTEND_DIST / "index.html"
    if not index.is_file():
        raise Http404("The website has not been built.")
    page = index.read_text(encoding="utf-8")
    # Link previews (WhatsApp, Facebook, X) need full addresses, so index.html
    # carries a placeholder that becomes the real site address, whatever it is.
    page = page.replace("__SITE_URL__", escape(request.build_absolute_uri("/"), quote=True))
    response = HttpResponse(page, content_type="text/html")
    response["Cache-Control"] = "no-cache"  # always pick up a new build
    return response

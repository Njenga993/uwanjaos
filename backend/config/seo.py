"""robots.txt and sitemap.xml, so search engines know what to index."""

from xml.sax.saxutils import escape

from django.http import HttpResponse

# Pages anyone can open. Competition, team and player pages are linked from these
# and from each other; the sitemap lists the fixed entry points.
PUBLIC_PATHS = ["", "news", "players", "contact", "privacy", "terms"]

# Private or machine-only areas that should never appear in search results.
PRIVATE_PATHS = ["admin/", "api/", "_allauth/", "portal/", "account/"]


def robots_txt(request):
    lines = ["User-agent: *", "Allow: /"]
    lines += [f"Disallow: /{path}" for path in PRIVATE_PATHS]
    lines.append(f"Sitemap: {request.build_absolute_uri('/sitemap.xml')}")
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain")


def sitemap_xml(request):
    urls = "".join(
        f"  <url><loc>{escape(request.build_absolute_uri('/' + path))}</loc></url>\n"
        for path in PUBLIC_PATHS
    )
    body = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "</urlset>\n"
    )
    return HttpResponse(body, content_type="application/xml")

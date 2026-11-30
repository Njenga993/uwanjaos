from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET
from rest_framework.decorators import api_view
from rest_framework.response import Response


@api_view(["GET"])
def health(request):
    return Response({"status": "ok", "service": "uwanjaos-api"})


@require_GET
@ensure_csrf_cookie
def csrf(request):
    """The React app calls this once on load so the csrftoken cookie exists."""
    return JsonResponse({"csrfToken": get_token(request)})
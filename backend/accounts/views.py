from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView


def _ref(obj, *fields):
    return None if obj is None else {f: getattr(obj, f) for f in fields}


def photo_url(user):
    if not user.photo:
        return None
    try:
        return user.photo.url
    except Exception:  # storage unreachable: show initials rather than fail the page
        return None


def me_payload(user):
    memberships = user.memberships.select_related("organisation", "club", "admin_unit")
    return {
        "id": user.id,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "photo": photo_url(user),
        "is_staff": user.is_staff,
        "tours_seen": user.tours_seen or {},
        "memberships": [
            {
                "id": m.id,
                "role": m.role,
                "role_label": m.get_role_display(),
                "organisation": _ref(m.organisation, "id", "slug", "name"),
                "club": _ref(m.club, "id", "name"),
                "admin_unit": _ref(m.admin_unit, "id", "name", "level"),
            }
            for m in memberships
        ],
    }


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(me_payload(request.user))


TOUR_IDS = {"team", "organiser", "official", "start"}
TOUR_OUTCOMES = {"done", "skipped"}


class TourSeenView(APIView):
    """Remember that this person finished or skipped a guided tour."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        tour = request.data.get("tour")
        outcome = request.data.get("outcome")
        if tour not in TOUR_IDS or outcome not in TOUR_OUTCOMES:
            return Response({"detail": "Unknown tour or outcome."}, status=status.HTTP_400_BAD_REQUEST)
        user = request.user
        seen = dict(user.tours_seen or {})
        seen[tour] = outcome
        user.tours_seen = seen
        user.save(update_fields=["tours_seen"])
        return Response({"tours_seen": seen})

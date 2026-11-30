from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView


def _ref(obj, *fields):
    return None if obj is None else {f: getattr(obj, f) for f in fields}


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        memberships = user.memberships.select_related(
            "organisation", "club", "admin_unit"
        )
        return Response(
            {
                "id": user.id,
                "email": user.email,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "is_staff": user.is_staff,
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
        )
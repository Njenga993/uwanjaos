from django.http import Http404
from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import Authority

from .models import Organisation


class OrganisationDetailView(APIView):
    """
    The organiser workspace: the organisation plus what THIS user may do in it.
    Non-members get 404, so the existence of an organisation is not revealed.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, slug):
        organisation = get_object_or_404(Organisation, slug=slug, is_active=True)
        authority = Authority(request.user)
        if not authority.is_member_of(organisation):
            raise Http404

        scopes = []
        for m in authority.memberships_in(organisation):
            unit = m.admin_unit
            scopes.append(
                {
                    "role": m.role,
                    "role_label": m.get_role_display(),
                    "admin_unit": (
                        {"id": unit.id, "name": unit.name, "level": unit.level}
                        if unit
                        else None
                    ),
                }
            )

        return Response(
            {
                "id": organisation.id,
                "slug": organisation.slug,
                "name": organisation.name,
                "kind": organisation.kind,
                "primary_colour": organisation.primary_colour,
                "actions": sorted(authority.actions_in(organisation)),
                "scopes": scopes,
            }
        )
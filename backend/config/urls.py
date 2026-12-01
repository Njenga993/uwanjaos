from django.contrib import admin
from django.urls import include, path

from accounts.views import MeView
from core.views import csrf, health
from matches.views import FixtureListView, StandingsView
from organisations.views import OrganisationDetailView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health),
    path("api/csrf/", csrf),
    path("api/me/", MeView.as_view()),
    path(
        "api/competitions/<int:competition_id>/fixtures/",
        FixtureListView.as_view(),
    ),
    path(
        "api/competitions/<int:competition_id>/standings/",
        StandingsView.as_view(),
    ),
    path("api/organisations/<slug:slug>/", OrganisationDetailView.as_view()),
    path("accounts/", include("allauth.urls")),
    path("_allauth/", include("allauth.headless.urls")),
]
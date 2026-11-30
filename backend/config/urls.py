from django.contrib import admin
from django.urls import path

from core.views import health
from matches.views import FixtureListView, StandingsView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health),
    path(
        "api/competitions/<int:competition_id>/fixtures/",
        FixtureListView.as_view(),
    ),
    path(
        "api/competitions/<int:competition_id>/standings/",
        StandingsView.as_view(),
    ),
]
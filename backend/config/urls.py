from django.contrib import admin
from django.urls import include, path

from accounts.views import MeView
from core.views import csrf, health
from matches.views import FixtureListView, StandingsView
from organisations.views import OrganisationDetailView
from federation.organiser_views import (
    CompetitionManageView,
    FixtureResultView,
    GenerateFixturesView,
    OrganisationCompetitionsView,
    OrganisationSeasonsView,
    TeamReviewView,
    DrawNextRoundView,
    UndoLastRoundView,
)
from clubs.portal_views import (
    ClubCreateView,
    ClubDetailView,
    ClubEntriesView,
    ClubEntryDetailView,
    CountiesView,
    OpenCompetitionsView,
    

)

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
        path("api/organisations/<slug:slug>/competitions/", OrganisationCompetitionsView.as_view()),
    path("api/organisations/<slug:slug>/seasons/", OrganisationSeasonsView.as_view()),
    path("api/manage/competitions/<int:pk>/", CompetitionManageView.as_view()),
    path("api/manage/competitions/<int:pk>/generate-fixtures/", GenerateFixturesView.as_view()),
    path("api/manage/teams/<int:pk>/review/", TeamReviewView.as_view()),
    path("api/manage/fixtures/<int:pk>/result/", FixtureResultView.as_view()),
    path("api/manage/competitions/<int:pk>/draw-next-round/", DrawNextRoundView.as_view()),
    path("api/manage/competitions/<int:pk>/rounds/last/", UndoLastRoundView.as_view()),
    path("accounts/", include("allauth.urls")),
    path("_allauth/", include("allauth.headless.urls")),
        path("api/clubs/", ClubCreateView.as_view()),
    path("api/clubs/counties/", CountiesView.as_view()),
    path("api/clubs/<int:pk>/", ClubDetailView.as_view()),
    path("api/clubs/<int:pk>/entries/", ClubEntriesView.as_view()),
    path("api/clubs/<int:pk>/entries/<int:team_id>/", ClubEntryDetailView.as_view()),
    path("api/competitions/open/", OpenCompetitionsView.as_view()),
]
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path

from .spa import spa_index
from .seo import robots_txt, sitemap_xml

from accounts.views import MeView, TourSeenView
from accounts.profile_views import ProfilePhotoView, ProfileView
from clubs.player_views import (
    CompetitionRegistrationsView,
    PlayerCardView,
    PlayerDetailView,
    PlayerListView,
    PlayerRegistrationDetailView,
    PlayerRegistrationsView,
    RegistrationReviewView,
)
from clubs.portal_views import (
    ClubCreateView,
    ClubDetailView,
    ClubEntriesView,
    ClubEntryDetailView,
    CountiesView,
    OpenCompetitionsView,
)
from clubs.crest_views import ClubCrestView
from matches.preview_views import MatchPreviewView
from matches.archive_views import CompetitionArchiveView
from matches.directory_views import PlayersDirectoryView
from matches.home_views import HomeView
from content.views import ContactView, NewsDetailView, NewsListView
from clubs.squad_views import SquadView
from matches.lineup_views import FixtureLineupsView, FormationsView, TeamLineupsView, TeamLineupView
from core.backup import backup_download
from core.views import csrf, health
from federation.organiser_views import (
    CompetitionManageView,
    DrawNextRoundView,
    FixtureResultView,
    GenerateFixturesView,
    OrganisationCompetitionsView,
    OrganisationSeasonsView,
    TeamReviewView,
    UndoLastRoundView,
)

from officials.views import (AbandonView, AutoAssignView, CompetitionIssuesView,
          FixtureOfficialsView, MyOfficiatingView, OfficialDetailView,
          OrganisationOfficialsView, ResolveAbandonmentView)

from matches.event_views import (
    EventDetailView,
    FixtureEventsView,
    FullTimeView,
    MatchReportView,
    WalkoverView,
)
from matches.search_views import SearchView
from matches.stats_views import FairplayView, RecentFormView
from matches.public_views import (TopScorersView, PlayerProfileView, PublicTeamView,
            PublicCompetitionsView, PublicCompetitionView)
from matches.views import FixtureListView, StandingsView
from organisations.views import OrganisationDetailView
from payments.views import CheckPaymentView, EntryPaymentView, MpesaCallbackView, SimulatePaymentView

urlpatterns = [
    path("admin/backup/", backup_download, name="backup_download"),
    path("admin/", admin.site.urls),
    path("api/health/", health),
    path("api/csrf/", csrf),
    path("api/me/", MeView.as_view()),
    path("api/me/tours/", TourSeenView.as_view()),
    path("api/me/profile/", ProfileView.as_view()),
    path("api/me/photo/", ProfilePhotoView.as_view()),
    path("api/competitions/<int:competition_id>/fixtures/", FixtureListView.as_view()),
    path("api/competitions/<int:competition_id>/standings/", StandingsView.as_view()),
    path("api/competitions/<int:pk>/top-scorers/", TopScorersView.as_view()),
    path("api/players/<int:pk>/profile/", PlayerProfileView.as_view()),
    path("api/teams/<int:pk>/public/", PublicTeamView.as_view()),
    path("api/search/", SearchView.as_view()),
    path("api/players/", PlayersDirectoryView.as_view()),
    path("api/competitions/<int:pk>/archive/", CompetitionArchiveView.as_view()),
    path("api/news/", NewsListView.as_view()),
    path("api/news/<slug:slug>/", NewsDetailView.as_view()),
    path("api/contact/", ContactView.as_view()),
    path("api/competitions/<int:pk>/recent-form/", RecentFormView.as_view()),
    path("api/competitions/<int:pk>/fairplay/", FairplayView.as_view()),
    path("api/fixtures/<int:pk>/report/", MatchReportView.as_view()),
    path("api/fixtures/<int:pk>/preview/", MatchPreviewView.as_view()),
    path("api/fixtures/<int:pk>/lineups/", FixtureLineupsView.as_view()),
    path("api/formations/", FormationsView.as_view()),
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
    path("api/clubs/<int:pk>/crest/", ClubCrestView.as_view()),
    path("api/clubs/<int:pk>/entries/", ClubEntriesView.as_view()),
    path("api/clubs/<int:pk>/entries/<int:team_id>/", ClubEntryDetailView.as_view()),
    path("api/competitions/open/", OpenCompetitionsView.as_view()),
    path("api/clubs/<int:pk>/players/", PlayerListView.as_view()),
    path("api/clubs/<int:pk>/players/<int:player_id>/", PlayerDetailView.as_view()),
    path("api/clubs/<int:pk>/players/<int:player_id>/registrations/", PlayerRegistrationsView.as_view()),
    path("api/clubs/<int:pk>/registrations/<int:registration_id>/", PlayerRegistrationDetailView.as_view()),
    path("api/clubs/<int:pk>/registrations/<int:registration_id>/card/", PlayerCardView.as_view()),
    path("api/manage/competitions/<int:pk>/registrations/", CompetitionRegistrationsView.as_view()),
    path("api/manage/registrations/<int:pk>/review/", RegistrationReviewView.as_view()),
    path("api/clubs/<int:pk>/entries/<int:team_id>/squad/", SquadView.as_view()),
    path("api/clubs/<int:pk>/entries/<int:team_id>/lineups/", TeamLineupsView.as_view()),
    path("api/clubs/<int:pk>/entries/<int:team_id>/lineups/<int:fixture_id>/", TeamLineupView.as_view()),
    path("api/manage/fixtures/<int:pk>/events/", FixtureEventsView.as_view()),
    path("api/manage/fixtures/<int:pk>/full-time/", FullTimeView.as_view()),
    path("api/manage/events/<int:pk>/", EventDetailView.as_view()),
    path("api/manage/fixtures/<int:pk>/walkover/", WalkoverView.as_view()),
    path("api/clubs/<int:pk>/entries/<int:team_id>/payment/", EntryPaymentView.as_view()),
    path("api/clubs/<int:pk>/entries/<int:team_id>/payment/check/", CheckPaymentView.as_view()),
    path(
        "api/clubs/<int:pk>/entries/<int:team_id>/payment/<int:payment_id>/simulate/",
        SimulatePaymentView.as_view(),
    ),
    path("api/mpesa/callback/<str:token>/", MpesaCallbackView.as_view()),
    path("api/home/", HomeView.as_view()),
    path("api/competitions/public/", PublicCompetitionsView.as_view()),
    path("api/competitions/<int:pk>/", PublicCompetitionView.as_view()),

    path("api/organisations/<slug:slug>/officials/", OrganisationOfficialsView.as_view()),
    path("api/organisations/<slug:slug>/officials/<int:official_id>/", OfficialDetailView.as_view()),
    path("api/manage/fixtures/<int:pk>/officials/", FixtureOfficialsView.as_view()),
    path("api/manage/competitions/<int:pk>/officials/auto-assign/", AutoAssignView.as_view()),
    path("api/manage/fixtures/<int:pk>/abandon/", AbandonView.as_view()),
    path("api/manage/competitions/<int:pk>/issues/", CompetitionIssuesView.as_view()),
    path("api/manage/abandonments/<int:pk>/resolve/", ResolveAbandonmentView.as_view()),
    path("api/officials/me/", MyOfficiatingView.as_view()),
]
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
urlpatterns += [
    path("robots.txt", robots_txt),
    path("sitemap.xml", sitemap_xml),
]

# On a server the built React site is served from the same address as the API.
# Any other address (/competitions/7/results, /portal/...) gets index.html and the
# React router takes over. The paths below belong to Django and must keep 404ing.
if settings.FRONTEND_DIST.is_dir():
    urlpatterns += [re_path(r"^(?!api/|_allauth/|admin/|static/|media/).*$", spa_index)]

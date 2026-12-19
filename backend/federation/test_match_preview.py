from datetime import datetime, timezone

from clubs.models import Team
from federation.models import Competition
from matches.models import Fixture

from .test_fairplay_form import StatsCase


class PreviewCase(StatsCase):
    def setUp(self):
        super().setUp()
        self.competition.fixtures.all().delete()
        self.t1, self.t2, self.t3 = list(self.competition.teams.order_by("id"))[:3]
        self.day = 0

    def play(self, home, away, hg, ag, competition=None, played=True):
        self.day += 1
        return Fixture.objects.create(
            competition=competition or self.competition, round_number=self.day, home_team=home, away_team=away,
            kickoff=datetime(2026, 3, self.day, 13, 0, tzinfo=timezone.utc),
            status="played" if played else "scheduled",
            home_goals=hg if played else None, away_goals=ag if played else None,
        )

    def preview(self, fixture):
        return self.client.get(f"/api/fixtures/{fixture.id}/preview/")

    def other_competition_teams(self):
        """The same two clubs entered in a second competition."""
        other = Competition.objects.create(
            organisation=self.competition.organisation, season=self.competition.season,
            name="Other cup", format=Competition.Format.LEAGUE,
        )
        a = Team.objects.create(club=self.t1.club, competition=other, status="approved")
        b = Team.objects.create(club=self.t2.club, competition=other, status="approved")
        return other, a, b


class FormGoingInTests(PreviewCase):
    def test_form_uses_only_matches_before_this_one_and_only_the_last_five(self):
        for hg, ag in [(1, 0), (0, 1), (1, 0), (2, 0), (1, 1), (0, 2), (3, 0)]:   # t1 at home: W L W W D L W
            self.play(self.t1, self.t3, hg, ag)
        target = self.play(self.t1, self.t2, 0, 0, played=False)
        self.play(self.t1, self.t3, 5, 0)   # a LATER match must not count
        body = self.preview(target).json()
        self.assertEqual(body["home"]["form"], ["W", "W", "D", "L", "W"])
        self.assertEqual((body["home"]["form_goals_for"], body["home"]["form_goals_against"]), (7, 3))
        self.assertEqual(body["away"]["form"], [])

    def test_the_match_itself_is_not_counted_in_its_own_preview(self):
        self.play(self.t1, self.t3, 1, 0)
        target = self.play(self.t1, self.t2, 4, 0)   # already played
        body = self.preview(target).json()
        self.assertEqual(body["home"]["form"], ["W"])

    def test_away_results_are_seen_from_the_teams_side(self):
        self.play(self.t3, self.t2, 3, 0)   # t2 lost away
        self.play(self.t3, self.t2, 0, 1)   # t2 won away
        target = self.play(self.t1, self.t2, 0, 0, played=False)
        self.assertEqual(self.preview(target).json()["away"]["form"], ["L", "W"])

    def test_table_position_and_points_are_included(self):
        self.play(self.t2, self.t3, 2, 0)
        target = self.play(self.t1, self.t2, 0, 0, played=False)
        body = self.preview(target).json()
        self.assertEqual((body["away"]["position"], body["away"]["points"], body["away"]["played"]), (1, 3, 1))
        self.assertEqual(body["home"]["points"], 0)
        self.assertEqual(body["home"]["team"], self.t1.club.name)


class HeadToHeadTests(PreviewCase):
    def test_summary_is_from_the_home_clubs_point_of_view_whatever_the_venue(self):
        self.play(self.t1, self.t2, 2, 1)   # t1 win at home
        self.play(self.t2, self.t1, 0, 3)   # t1 win away
        self.play(self.t2, self.t1, 1, 1)   # draw
        self.play(self.t1, self.t2, 0, 2)   # t1 loss
        target = self.play(self.t1, self.t2, 0, 0, played=False)
        h = self.preview(target).json()["head_to_head"]
        self.assertEqual((h["played"], h["home_wins"], h["draws"], h["away_wins"]), (4, 2, 1, 1))
        self.assertEqual((h["home_goals"], h["away_goals"]), (6, 4))
        newest = h["meetings"][0]
        self.assertEqual((newest["home_team"], newest["result_for_home"]), (self.t1.club.name, "L"))

    def test_meetings_in_other_competitions_count_and_name_the_competition(self):
        other, a, b = self.other_competition_teams()
        self.play(a, b, 1, 0, competition=other)
        target = self.play(self.t1, self.t2, 0, 0, played=False)
        h = self.preview(target).json()["head_to_head"]
        self.assertEqual((h["played"], h["home_wins"]), (1, 1))
        self.assertEqual(h["meetings"][0]["competition"], "Other cup")

    def test_only_earlier_meetings_and_never_the_match_itself(self):
        self.play(self.t1, self.t2, 1, 0)
        target = self.play(self.t1, self.t2, 5, 0)
        self.play(self.t1, self.t2, 0, 4)   # later
        h = self.preview(target).json()["head_to_head"]
        self.assertEqual(h["played"], 1)
        self.assertEqual(h["meetings"][0]["fixture_id"] != target.id, True)

    def test_a_match_without_a_kickoff_time_does_not_count_itself(self):
        a = self.play(self.t1, self.t2, 1, 0)
        a.kickoff = None
        a.save()
        b = self.play(self.t1, self.t2, 0, 2)
        b.kickoff = None
        b.save()
        h = self.preview(a).json()["head_to_head"]
        self.assertEqual(h["played"], 1)
        self.assertEqual(h["meetings"][0]["fixture_id"], b.id)

    def test_unplayed_meetings_are_ignored_and_the_list_is_capped_at_five(self):
        for _ in range(7):
            self.play(self.t1, self.t2, 1, 0)
        self.play(self.t1, self.t2, 0, 0, played=False)
        target = self.play(self.t2, self.t1, 0, 0, played=False)
        h = self.preview(target).json()["head_to_head"]
        self.assertEqual(h["played"], 7)
        self.assertEqual(len(h["meetings"]), 5)
        self.assertEqual((h["home_wins"], h["away_wins"]), (0, 7))   # home club here is t2

    def test_other_pairings_do_not_leak_in(self):
        self.play(self.t1, self.t3, 3, 0)
        self.play(self.t2, self.t3, 3, 0)
        target = self.play(self.t1, self.t2, 0, 0, played=False)
        self.assertEqual(self.preview(target).json()["head_to_head"]["played"], 0)


class PreviewPrivacyTests(PreviewCase):
    def test_unknown_fixture_is_404(self):
        self.assertEqual(self.client.get("/api/fixtures/999999/preview/").status_code, 404)

    def test_fixture_with_an_unapproved_team_is_hidden(self):
        target = self.play(self.t1, self.t2, 0, 0, played=False)
        self.t2.status = "pending"
        self.t2.save()
        self.assertEqual(self.preview(target).status_code, 404)

    def test_inactive_organisation_is_hidden(self):
        target = self.play(self.t1, self.t2, 0, 0, played=False)
        org = self.competition.organisation
        org.is_active = False
        org.save()
        self.assertEqual(self.preview(target).status_code, 404)

    def test_response_has_names_and_scores_only(self):
        self.play(self.t1, self.t2, 1, 0)
        target = self.play(self.t1, self.t2, 0, 0, played=False)
        text = self.preview(target).content.decode().lower()
        for word in ("phone", "id_number", "email", "date_of_birth"):
            self.assertNotIn(word, text)

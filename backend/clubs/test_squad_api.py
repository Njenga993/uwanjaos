from django.utils import timezone

from accounts.models import Membership
from accounts.test_permissions import PermissionTestCase
from federation.models import Competition
from matches.models import Fixture

from .models import SquadMember, Team

Role = Membership.Role


def squad(n, start=1):
    return {"players": [{"shirt_number": start + i, "name": f"Player {start + i}"} for i in range(n)]}


class SquadCase(PermissionTestCase):
    def setUp(self):
        self.cup = Competition.objects.create(
            organisation=self.fkf, season=self.gilgil_cup.season, name="Mini Cup",
            format=Competition.Format.CUP,
        )
        self.team = Team.objects.create(club=self.club_a, competition=self.cup, status=Team.Status.APPROVED)
        self.other_team = Team.objects.create(club=self.club_b, competition=self.cup, status=Team.Status.APPROVED)
        self.mgr = self.grant("mgr@x.test", Role.CLUB_ADMIN, club=self.club_a)

    def url(self, team=None, club=None):
        team = team or self.team
        return f"/api/clubs/{(club or team.club).id}/entries/{team.id}/squad/"

    def put(self, data, user=None, team=None):
        self.client.force_login(user or self.mgr)
        return self.client.put(self.url(team), data=data, content_type="application/json")

    def get(self, user=None, team=None):
        self.client.force_login(user or self.mgr)
        return self.client.get(self.url(team))


class SubmitSquadTests(SquadCase):
    def test_submit_a_full_thirty_man_list(self):
        response = self.put(squad(30))
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(len(response.json()["players"]), 30)
        self.assertEqual(SquadMember.objects.filter(team=self.team).count(), 30)
        self.assertEqual(self.get().json()["players"][0], {"id": SquadMember.objects.get(shirt_number=1).id,
                                                           "shirt_number": 1, "name": "Player 1", "position": ""})

    def test_empty_list_before_submitting(self):
        body = self.get().json()
        self.assertEqual((body["players"], body["max"], body["locked"]), ([], 30, False))

    def test_thirty_one_is_too_many(self):
        self.assertEqual(self.put(squad(31)).status_code, 400)
        self.assertFalse(SquadMember.objects.exists())

    def test_empty_list_is_refused(self):
        self.assertEqual(self.put({"players": []}).status_code, 400)

    def test_validation(self):
        base = {"shirt_number": 9, "name": "Okay"}
        for bad in (
            {"players": [{"shirt_number": 0, "name": "A"}]},
            {"players": [{"shirt_number": 100, "name": "A"}]},
            {"players": [{"shirt_number": 5, "name": "  "}]},
            {"players": [{"shirt_number": 5}]},
            {"players": [base, {"shirt_number": 9, "name": "Other"}]},            # same number
            {"players": [base, {"shirt_number": 10, "name": "okay"}]},            # same name
            {"nonsense": True},
        ):
            self.assertEqual(self.put(bad).status_code, 400, bad)
        self.assertFalse(SquadMember.objects.exists())

    def test_names_are_tidied(self):
        body = self.put({"players": [{"shirt_number": 7, "name": "  Peter   Mwangi "}]}).json()
        self.assertEqual(body["players"][0]["name"], "Peter Mwangi")


class ReplaceSquadTests(SquadCase):
    def test_a_shirt_number_that_stays_keeps_its_row(self):
        self.put(squad(3))
        kept = SquadMember.objects.get(shirt_number=2)
        self.put({"players": [{"shirt_number": 2, "name": "Renamed"}, {"shirt_number": 9, "name": "New"}]})
        kept.refresh_from_db()
        self.assertEqual(kept.name, "Renamed")
        self.assertEqual(sorted(SquadMember.objects.values_list("shirt_number", flat=True)), [2, 9])

    def test_resubmitting_the_same_list_changes_nothing(self):
        self.put(squad(5))
        ids = list(SquadMember.objects.order_by("id").values_list("id", flat=True))
        self.put(squad(5))
        self.assertEqual(list(SquadMember.objects.order_by("id").values_list("id", flat=True)), ids)

    def test_two_teams_can_use_the_same_numbers(self):
        self.put(squad(3))
        rival = self.grant("mgr2@x.test", Role.CLUB_ADMIN, club=self.club_b)
        self.assertEqual(self.put(squad(3), user=rival, team=self.other_team).status_code, 200)
        self.assertEqual(SquadMember.objects.count(), 6)


class SquadRulesTests(SquadCase):
    def test_league_entries_do_not_take_a_squad_list(self):
        self.assertEqual(self.put(squad(3), team=self.team_a).status_code, 400)

    def test_groups_competitions_do_take_one(self):
        self.cup.format = Competition.Format.GROUPS_KNOCKOUT
        self.cup.save()
        self.assertEqual(self.put(squad(3)).status_code, 200)

    def test_rejected_entry_has_no_squad(self):
        self.team.status = Team.Status.REJECTED
        self.team.save()
        self.assertEqual(self.put(squad(3)).status_code, 400)

    def test_closed_once_a_match_has_been_played(self):
        self.put(squad(3))
        Fixture.objects.create(
            competition=self.cup, round_number=1, home_team=self.team, away_team=self.other_team,
            kickoff=timezone.now(), home_goals=1, away_goals=0,
        )
        self.assertEqual(self.put(squad(4)).status_code, 409)
        self.assertTrue(self.get().json()["locked"])
        self.assertEqual(SquadMember.objects.filter(team=self.team).count(), 3)

    def test_unplayed_fixtures_do_not_lock_it(self):
        Fixture.objects.create(
            competition=self.cup, round_number=1, home_team=self.team, away_team=self.other_team,
            kickoff=timezone.now(),
        )
        self.assertEqual(self.put(squad(4)).status_code, 200)


class SquadPermissionTests(SquadCase):
    def test_another_clubs_manager_gets_404(self):
        stranger = self.grant("x@x.test", Role.CLUB_ADMIN, club=self.club_b)
        self.assertEqual(self.get(user=stranger).status_code, 404)
        self.assertEqual(self.put(squad(3), user=stranger).status_code, 404)

    def test_cannot_reach_a_team_through_the_wrong_club(self):
        self.client.force_login(self.mgr)
        response = self.client.get(f"/api/clubs/{self.club_a.id}/entries/{self.other_team.id}/squad/")
        self.assertEqual(response.status_code, 404)

    def test_organiser_staff_are_not_club_members(self):
        owner = self.grant("owner@x.test", Role.ORG_OWNER, organisation=self.fkf)
        self.assertEqual(self.put(squad(3), user=owner).status_code, 404)

    def test_coach_can_edit_the_list(self):
        coach = self.grant("coach@x.test", Role.COACH, club=self.club_a)
        self.assertEqual(self.put(squad(3), user=coach).status_code, 200)

    def test_anonymous_is_refused(self):
        self.client.logout()
        self.assertIn(self.client.get(self.url()).status_code, (401, 403))
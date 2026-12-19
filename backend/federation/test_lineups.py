from datetime import datetime, timezone
from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError

from accounts.models import Membership
from accounts.test_permissions import PermissionTestCase
from clubs.models import Player, PlayerRegistration, SquadMember, Team
from federation.models import Competition
from matches.lineups import FORMATIONS, MAX_BENCH
from matches.models import Fixture, Lineup, LineupEntry, MatchEvent

Role = Membership.Role
POSITIONS = ["GK"] * 3 + ["DF"] * 10 + ["MF"] * 10 + ["FW"] * 7


class LineupCase(PermissionTestCase):
    def setUp(self):
        self.cup = Competition.objects.create(
            organisation=self.fkf, season=self.gilgil_cup.season, name="Lineup Cup",
            format=Competition.Format.CUP,
        )
        self.home = Team.objects.create(club=self.club_a, competition=self.cup, status=Team.Status.APPROVED)
        self.away = Team.objects.create(club=self.club_b, competition=self.cup, status=Team.Status.APPROVED)
        self.home_squad = self.make_squad(self.home)
        self.away_squad = self.make_squad(self.away)
        self.fixture = Fixture.objects.create(
            competition=self.cup, round_number=1, home_team=self.home, away_team=self.away,
            kickoff=datetime(2027, 1, 10, 13, 0, tzinfo=timezone.utc),
        )
        self.coach = self.grant("coach@x.test", Role.COACH, club=self.club_a)
        self.away_coach = self.grant("awaycoach@x.test", Role.COACH, club=self.club_b)

    def make_squad(self, team):
        return [
            SquadMember.objects.create(team=team, shirt_number=i + 1, name=f"{team.club.name} P{i + 1}", position=pos)
            for i, pos in enumerate(POSITIONS)
        ]

    def url(self, team=None, fixture=None):
        team = team or self.home
        return f"/api/clubs/{team.club_id}/entries/{team.id}/lineups/{(fixture or self.fixture).id}/"

    def sheet(self, formation="4-4-2", players=None, bench=None, published=True, squad=None):
        squad = squad or self.home_squad
        players = squad[:11] if players is None else players
        bench = squad[11:16] if bench is None else bench
        return {
            "formation": formation, "published": published,
            "starters": [{"slot": i, "member": m.id} for i, m in enumerate(players)],
            "bench": [m.id for m in bench],
        }

    def put(self, data, user=None, team=None, fixture=None):
        self.client.force_login(user or self.coach)
        return self.client.put(self.url(team, fixture), data=data, content_type="application/json")

    def get(self, user=None, team=None, fixture=None):
        self.client.force_login(user or self.coach)
        return self.client.get(self.url(team, fixture))

    def public(self, fixture=None):
        self.client.logout()
        return self.client.get(f"/api/fixtures/{(fixture or self.fixture).id}/lineups/")


class FormationTests(LineupCase):
    def test_every_formation_has_ten_outfield_players_and_a_sensible_shape(self):
        self.assertGreaterEqual(len(FORMATIONS), 15)
        for name, rows in FORMATIONS.items():
            self.assertEqual(sum(c for _, c in rows), 10, name)
            self.assertEqual(name, "-".join(str(c) for _, c in rows), name)
            self.assertEqual([r for r, _ in rows][0], "DF", name)
            self.assertEqual([r for r, _ in rows][-1], "FW", name)

    def test_formation_list_is_public(self):
        self.client.logout()
        response = self.client.get("/api/formations/")
        self.assertEqual(response.status_code, 200)
        body = {f["name"]: f for f in response.json()}
        self.assertEqual(body["4-2-3-1"]["rows"], [
            {"role": "DF", "count": 4}, {"role": "MF", "count": 2}, {"role": "MF", "count": 3}, {"role": "FW", "count": 1},
        ])


class SaveLineupTests(LineupCase):
    def test_save_and_read_back_a_published_lineup(self):
        response = self.put(self.sheet("4-3-3"))
        self.assertEqual(response.status_code, 200, response.content)
        body = self.get().json()
        self.assertEqual(body["lineup"]["formation"], "4-3-3")
        self.assertTrue(body["lineup"]["published"])
        self.assertEqual(len(body["lineup"]["starters"]), 11)
        self.assertEqual(body["lineup"]["bench"], [m.id for m in self.home_squad[11:16]])
        self.assertEqual(len(body["squad"]), 30)
        self.assertEqual({p["position"] for p in body["squad"]}, {"GK", "DF", "MF", "FW"})
        self.assertEqual(body["fixture"]["opponent"], self.away.club.name)
        self.assertEqual(body["lineup"]["starters"][0], {"slot": 0, "member": self.home_squad[0].id})

    def test_saving_again_replaces_the_old_lineup(self):
        self.put(self.sheet("4-4-2"))
        second = self.sheet("3-5-2", players=self.home_squad[3:14], bench=self.home_squad[:3])
        self.assertEqual(self.put(second).status_code, 200)
        self.assertEqual(Lineup.objects.filter(fixture=self.fixture, team=self.home).count(), 1)
        entries = LineupEntry.objects.filter(lineup__team=self.home)
        self.assertEqual(entries.count(), 14)
        self.assertFalse(entries.filter(member=self.home_squad[15]).exists())
        self.assertEqual(Lineup.objects.get().formation, "3-5-2")

    def test_a_draft_can_be_incomplete_but_cannot_be_published(self):
        draft = self.sheet(players=self.home_squad[:6], bench=[], published=False)
        self.assertEqual(self.put(draft).status_code, 200)
        draft["published"] = True
        response = self.put(draft)
        self.assertEqual(response.status_code, 400)
        self.assertIn("11 starters", response.json()["detail"])
        self.assertFalse(Lineup.objects.get().published)

    def test_each_team_has_its_own_lineup_for_the_match(self):
        self.put(self.sheet())
        self.put(self.sheet("5-3-2", squad=self.away_squad), user=self.away_coach, team=self.away)
        self.assertEqual(Lineup.objects.filter(fixture=self.fixture).count(), 2)
        body = self.public().json()
        self.assertEqual((body["home"]["formation"], body["away"]["formation"]), ("4-4-2", "5-3-2"))

    def test_delete_removes_the_lineup(self):
        self.put(self.sheet())
        self.client.force_login(self.coach)
        self.assertEqual(self.client.delete(self.url()).status_code, 204)
        self.assertFalse(Lineup.objects.exists())
        self.assertEqual(self.public().json(), {"home": None, "away": None})

    def test_matches_list_shows_each_lineup_state(self):
        other = Fixture.objects.create(competition=self.cup, round_number=2, home_team=self.away, away_team=self.home)
        self.put(self.sheet(published=False))
        self.put(self.sheet(), fixture=other)
        self.client.force_login(self.coach)
        body = self.client.get(f"/api/clubs/{self.club_a.id}/entries/{self.home.id}/lineups/").json()
        states = {f["id"]: f["lineup"] for f in body["fixtures"]}
        self.assertEqual(states, {self.fixture.id: "draft", other.id: "published"})
        line = {f["id"]: f for f in body["fixtures"]}[other.id]
        self.assertFalse(line["home"])
        self.assertEqual(line["opponent"], self.away.club.name)


class ValidationTests(LineupCase):
    def bad(self, data, text):
        response = self.put(data)
        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn(text, response.json()["detail"])
        self.assertFalse(Lineup.objects.exists())

    def test_unknown_formation(self):
        self.bad(self.sheet("9-9-9"), "formation")

    def test_twelve_starters(self):
        data = self.sheet()
        data["starters"].append({"slot": 3, "member": self.home_squad[20].id})
        self.bad(data, "at most")

    def test_two_players_in_one_spot(self):
        data = self.sheet()
        data["starters"][1]["slot"] = 0
        self.bad(data, "same spot")

    def test_spot_outside_the_pitch(self):
        data = self.sheet()
        data["starters"][10]["slot"] = 11
        self.bad(data, "place on the pitch")

    def test_player_picked_twice(self):
        data = self.sheet()
        data["bench"] = [self.home_squad[0].id]
        self.bad(data, "twice")

    def test_player_from_the_other_team(self):
        data = self.sheet()
        data["bench"] = [self.away_squad[0].id]
        self.bad(data, "not in your squad")

    def test_bench_too_big(self):
        data = self.sheet(bench=self.home_squad[11:11 + MAX_BENCH + 1])
        self.bad(data, "bench")

    def test_nine_on_the_bench_is_allowed(self):
        self.assertEqual(self.put(self.sheet(bench=self.home_squad[11:11 + MAX_BENCH])).status_code, 200)

    def test_garbage_in_the_lists(self):
        data = self.sheet()
        data["starters"] = ["x"]
        self.bad(data, "expected shape")
        data = self.sheet()
        data["bench"] = ["x"]
        self.bad(data, "expected shape")
        self.bad({"formation": "4-4-2", "starters": "no"}, "expected shape")

    def test_an_inactive_league_player_cannot_be_picked(self):
        # league squads only include approved registrations: a stray member id is refused
        stray = SquadMember.objects.create(team=self.home, shirt_number=60, name="Gone", active=False)
        data = self.sheet()
        data["bench"] = [stray.id]
        self.bad(data, "not in your squad")


class AccessTests(LineupCase):
    def test_another_clubs_coach_cannot_see_or_save(self):
        self.assertEqual(self.get(user=self.away_coach).status_code, 404)
        self.assertEqual(self.put(self.sheet(), user=self.away_coach).status_code, 404)
        self.assertFalse(Lineup.objects.exists())

    def test_anonymous_is_refused(self):
        self.client.logout()
        self.assertIn(self.client.put(self.url(), data=self.sheet(), content_type="application/json").status_code, (401, 403))

    def test_a_match_the_team_is_not_in_is_not_found(self):
        other_cup = Competition.objects.create(
            organisation=self.fkf, season=self.gilgil_cup.season, name="Other", format=Competition.Format.CUP)
        x = Team.objects.create(club=self.club_a, competition=other_cup, status=Team.Status.APPROVED)
        y = Team.objects.create(club=self.club_b, competition=other_cup, status=Team.Status.APPROVED)
        stranger = Fixture.objects.create(competition=other_cup, round_number=1, home_team=x, away_team=y)
        # self.home belongs to the first cup, so it is not a side in this match
        self.assertEqual(self.get(fixture=stranger).status_code, 404)
        self.assertEqual(self.put(self.sheet(), fixture=stranger).status_code, 404)
        self.assertFalse(Lineup.objects.exists())

    def test_pending_entries_cannot_pick_a_lineup(self):
        self.home.status = Team.Status.PENDING
        self.home.save()
        response = self.put(self.sheet())
        self.assertEqual(response.status_code, 400)
        self.assertIn("approved", response.json()["detail"])


class PublicTests(LineupCase):
    def test_a_draft_is_private(self):
        self.put(self.sheet(published=False))
        self.assertEqual(self.public().json(), {"home": None, "away": None})

    def test_public_body_has_names_shape_and_bench_but_nothing_private(self):
        self.put(self.sheet("4-3-3"))
        body = self.public().json()["home"]
        self.assertEqual(body["team"], self.club_a.name)
        self.assertEqual(body["formation"], "4-3-3")
        self.assertEqual([r["count"] for r in body["rows"]], [4, 3, 3])
        self.assertEqual([s["slot"] for s in body["starters"]], list(range(11)))
        self.assertEqual(len(body["bench"]), 5)
        first = body["starters"][0]
        self.assertEqual(set(first), {"slot", "member_id", "name", "shirt_number", "position",
                                      "goals", "yellow", "red", "off", "on"})
        self.assertEqual((first["name"], first["position"], first["shirt_number"]), (self.home_squad[0].name, "GK", 1))
        self.assertEqual(body["bench"][0]["member_id"], self.home_squad[11].id)
        self.assertIsNone(self.public().json()["away"])

    def test_bench_keeps_the_coachs_order(self):
        order = [self.home_squad[20], self.home_squad[12], self.home_squad[25]]
        self.put(self.sheet(bench=order))
        names = [b["name"] for b in self.public().json()["home"]["bench"]]
        self.assertEqual(names, [m.name for m in order])

    def test_match_marks_goals_cards_and_substitutions(self):
        self.put(self.sheet())
        starter, sub_on = self.home_squad[9], self.home_squad[11]
        MatchEvent.objects.create(fixture=self.fixture, kind="goal", minute=12, member=starter)
        MatchEvent.objects.create(fixture=self.fixture, kind="goal", minute=30, member=starter)
        MatchEvent.objects.create(fixture=self.fixture, kind="yellow", minute=33, member=starter)
        MatchEvent.objects.create(fixture=self.fixture, kind="red", minute=80, member=self.home_squad[3])
        MatchEvent.objects.create(fixture=self.fixture, kind="sub", minute=60, member=self.home_squad[5], related=sub_on)
        body = self.public().json()["home"]
        by_id = {p["member_id"]: p for p in body["starters"] + body["bench"]}
        scorer = by_id[starter.id]
        self.assertEqual((scorer["goals"], scorer["yellow"], scorer["red"]), (2, 1, 0))
        self.assertEqual(by_id[self.home_squad[3].id]["red"], 1)
        self.assertEqual(by_id[self.home_squad[5].id]["off"], 60)
        self.assertEqual(by_id[sub_on.id]["on"], 60)
        self.assertEqual(by_id[self.home_squad[0].id]["goals"], 0)

    def test_the_other_teams_events_do_not_leak_into_marks(self):
        self.put(self.sheet())
        MatchEvent.objects.create(fixture=self.fixture, kind="goal", minute=5, member=self.away_squad[9])
        body = self.public().json()["home"]
        self.assertEqual(sum(p["goals"] for p in body["starters"]), 0)

    def test_unknown_match_is_404(self):
        self.client.logout()
        self.assertEqual(self.client.get("/api/fixtures/99999/lineups/").status_code, 404)

    def test_played_match_is_locked_but_stays_public(self):
        self.put(self.sheet())
        Fixture.objects.filter(pk=self.fixture.pk).update(status="played", home_goals=1, away_goals=0)
        self.assertEqual(self.put(self.sheet("3-5-2")).status_code, 409)
        self.client.force_login(self.coach)
        self.assertEqual(self.client.delete(self.url()).status_code, 409)
        self.assertEqual(Lineup.objects.get().formation, "4-4-2")
        self.assertEqual(self.public().json()["home"]["formation"], "4-4-2")
        self.assertTrue(self.get().json()["locked"])


class PositionTests(LineupCase):
    def test_tournament_squad_list_keeps_positions(self):
        self.client.force_login(self.coach)
        body = {"players": [
            {"shirt_number": 1, "name": "Gk One", "position": "GK"},
            {"shirt_number": 2, "name": "Plain Two"},
        ]}
        team = Team.objects.create(
            club=self.club_a, competition=Competition.objects.create(
                organisation=self.fkf, season=self.gilgil_cup.season, name="Squad Cup", format=Competition.Format.CUP),
            status=Team.Status.APPROVED)
        url = f"/api/clubs/{self.club_a.id}/entries/{team.id}/squad/"
        response = self.client.put(url, data=body, content_type="application/json")
        self.assertEqual(response.status_code, 200, response.content)
        by_number = {p["shirt_number"]: p["position"] for p in response.json()["players"]}
        self.assertEqual(by_number, {1: "GK", 2: ""})
        # changing a position keeps the same row
        body["players"][1]["position"] = "FW"
        member_id = SquadMember.objects.get(team=team, shirt_number=2).id
        self.client.put(url, data=body, content_type="application/json")
        self.assertEqual(SquadMember.objects.get(team=team, shirt_number=2).id, member_id)
        self.assertEqual(SquadMember.objects.get(team=team, shirt_number=2).position, "FW")

    def test_invalid_position_is_refused(self):
        self.client.force_login(self.coach)
        response = self.client.put(
            f"/api/clubs/{self.club_a.id}/entries/{self.home.id}/squad/",
            data={"players": [{"shirt_number": 1, "name": "X", "position": "ST"}]}, content_type="application/json")
        self.assertEqual(response.status_code, 400)

    def test_a_league_member_takes_the_registered_players_position(self):
        league = Competition.objects.create(
            organisation=self.fkf, season=self.gilgil_cup.season, name="L", format=Competition.Format.LEAGUE)
        team = Team.objects.create(club=self.club_a, competition=league, status=Team.Status.APPROVED)
        player = Player.objects.create(
            club=self.club_a, first_name="Dee", last_name="Fender", date_of_birth="2000-01-01",
            id_type="national_id", id_number="Z1", position="DF", photo="x.png")
        member = SquadMember.objects.create(team=team, player=player, name="Dee Fender", position="FW")
        self.assertEqual(member.role, "DF")   # the registered position wins
        player.position = ""
        player.save()
        member.refresh_from_db()
        self.assertEqual(member.role, "FW")   # falls back to the member's own


class SeedCommandTests(LineupCase):
    def run_seed(self, *args):
        out = StringIO()
        call_command("seed_test_squad", *args, stdout=out)
        return out.getvalue()

    def make_empty_team(self, fmt):
        comp = Competition.objects.create(
            organisation=self.fkf, season=self.gilgil_cup.season, name=f"Seed {fmt}", format=fmt)
        return Team.objects.create(club=self.club_c if hasattr(self, "club_c") else self.club_a, competition=comp,
                                   status=Team.Status.APPROVED)

    def check_split(self, squad):
        self.assertEqual(len(squad), 30)
        counts = {}
        for m in squad:
            counts[m.role] = counts.get(m.role, 0) + 1
        self.assertEqual(counts, {"GK": 3, "DF": 10, "MF": 10, "FW": 7})
        numbers = [m.shirt_number for m in squad]
        self.assertEqual(sorted(numbers), list(range(1, 31)))
        self.assertEqual(len({m.name for m in squad}), 30)

    def test_tournament_team_gets_thirty_players(self):
        team = self.make_empty_team(Competition.Format.CUP)
        self.assertIn("30 test players", self.run_seed("--team-id", str(team.id)))
        self.check_split(list(team.squad.all()))

    def test_league_team_gets_registered_approved_players(self):
        team = self.make_empty_team(Competition.Format.LEAGUE)
        self.run_seed("--team-id", str(team.id))
        self.assertEqual(team.registrations.filter(status="approved").count(), 30)
        self.check_split(list(team.squad.filter(active=True).select_related("player")))
        # and they can be picked for a lineup
        other = Team.objects.create(club=self.club_b, competition=team.competition, status=Team.Status.APPROVED)
        fixture = Fixture.objects.create(competition=team.competition, round_number=1, home_team=team, away_team=other)
        members = list(team.squad.all())
        data = {"formation": "4-4-2", "published": True,
                "starters": [{"slot": i, "member": m.id} for i, m in enumerate(members[:11])],
                "bench": [m.id for m in members[11:16]]}
        self.client.force_login(self.coach)
        response = self.client.put(f"/api/clubs/{team.club_id}/entries/{team.id}/lineups/{fixture.id}/",
                                   data=data, content_type="application/json")
        self.assertEqual(response.status_code, 200, response.content)

    def test_refuses_a_team_that_already_has_players_and_can_remove_them(self):
        team = self.make_empty_team(Competition.Format.LEAGUE)
        self.run_seed("--team-id", str(team.id))
        with self.assertRaises(CommandError):
            self.run_seed("--team-id", str(team.id))
        self.assertIn("Removed 30", self.run_seed("--team-id", str(team.id), "--remove"))
        self.assertFalse(Player.objects.filter(id_number__startswith="TEST").exists())
        self.assertFalse(team.squad.exists())
        self.run_seed("--team-id", str(team.id))   # can be filled again
        self.assertEqual(team.registrations.count(), 30)

    def test_default_picks_the_first_approved_team_without_players(self):
        team = self.make_empty_team(Competition.Format.CUP)
        self.run_seed()
        self.assertEqual(team.squad.count(), 30)

    def test_unknown_team_id(self):
        with self.assertRaises(CommandError):
            self.run_seed("--team-id", "999999")

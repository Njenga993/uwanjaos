from datetime import date, datetime, timezone

from clubs.models import SquadMember, Team
from federation.models import Competition, League, Season
from matches.archive_views import champion_of
from matches.models import Fixture

from .test_fairplay_form import StatsCase


class EditionCase(StatsCase):
    """A league competition per season, with the same clubs, built by hand."""

    def setUp(self):
        super().setUp()
        self.org = self.competition.organisation
        # Its own league, so season names never clash with the ones the base test data already uses
        # (a league cannot have two seasons with the same name).
        self.league_obj = League.objects.create(organisation=self.org, name="Archive League")
        self.clubs = [t.club for t in self.competition.teams.order_by("id")][:3]

    def edition(self, name="Nakuru League", season="2025", start=date(2025, 1, 1), fmt="league", org=None, scores=None, unplayed=0):
        season_obj, _ = Season.objects.get_or_create(
            league=self.league_obj, name=season, defaults={"start_date": start, "end_date": date(start.year, 12, 1)}
        )
        comp = Competition.objects.create(organisation=org or self.org, season=season_obj, name=name, format=fmt)
        teams = [Team.objects.create(club=c, competition=comp, status="approved") for c in self.clubs]
        day = 0
        for hi, ai, hg, ag in scores or []:
            day += 1
            Fixture.objects.create(
                competition=comp, round_number=day, home_team=teams[hi], away_team=teams[ai],
                kickoff=datetime(start.year, 3, day, 13, 0, tzinfo=timezone.utc),
                status="played", home_goals=hg, away_goals=ag,
            )
        for _ in range(unplayed):
            day += 1
            Fixture.objects.create(competition=comp, round_number=day, home_team=teams[0], away_team=teams[1])
        return comp, teams

    def archive(self, comp):
        return self.client.get(f"/api/competitions/{comp.id}/archive/")


class ArchiveTests(EditionCase):
    def test_other_editions_of_the_same_name_newest_season_first(self):
        old, _ = self.edition(season="2024", start=date(2024, 1, 1))
        mid, _ = self.edition(season="2025", start=date(2025, 1, 1))
        now, _ = self.edition(season="2026", start=date(2026, 1, 1))
        body = self.archive(now).json()
        self.assertEqual([e["id"] for e in body["editions"]], [mid.id, old.id])
        self.assertEqual([e["season"] for e in body["editions"]], ["2025", "2024"])

    def test_name_match_ignores_case_and_other_names_and_organisations_are_left_out(self):
        now, _ = self.edition(season="2026", start=date(2026, 1, 1))
        same, _ = self.edition(name="NAKURU LEAGUE", season="2025", start=date(2025, 1, 1))
        self.edition(name="Women's League", season="2024", start=date(2024, 1, 1))
        self.edition(name="Nakuru League Cup", season="2024", start=date(2024, 1, 1))
        self.edition(season="2023", start=date(2023, 1, 1), org=self.sponsor)
        ids = [e["id"] for e in self.archive(now).json()["editions"]]
        self.assertEqual(ids, [same.id])

    def test_no_other_editions_gives_an_empty_list(self):
        only, _ = self.edition()
        self.assertEqual(self.archive(only).json()["editions"], [])

    def test_champion_is_the_top_of_a_finished_league_table(self):
        now, _ = self.edition(season="2026", start=date(2026, 1, 1))
        done, teams = self.edition(season="2025", start=date(2025, 1, 1), scores=[(0, 1, 3, 0), (1, 2, 1, 1), (2, 0, 0, 2)])
        edition = self.archive(now).json()["editions"][0]
        self.assertEqual(edition["state"], "finished")
        self.assertEqual(edition["champion"]["team_id"], teams[0].id)
        self.assertEqual(edition["champion"]["points"], 6)
        self.assertEqual((edition["matches_played"], edition["matches_total"], edition["teams"]), (3, 3, 3))

    def test_no_champion_while_matches_are_still_to_play(self):
        now, _ = self.edition(season="2026", start=date(2026, 1, 1))
        self.edition(season="2025", start=date(2025, 1, 1), scores=[(0, 1, 3, 0)], unplayed=1)
        edition = self.archive(now).json()["editions"][0]
        self.assertEqual(edition["state"], "live")
        self.assertIsNone(edition["champion"])

    def test_no_champion_when_there_are_no_fixtures(self):
        now, _ = self.edition(season="2026", start=date(2026, 1, 1))
        old, _ = self.edition(season="2025", start=date(2025, 1, 1))
        self.assertEqual(self.archive(now).json()["editions"][0]["state"], "upcoming")
        self.assertIsNone(champion_of(old))

    def test_cup_champion_is_the_winner_of_the_final(self):
        comp, teams = self.edition(name="Cup", fmt="cup")
        for stage, hg, ag in (("Semi-final", 1, 0), ("Final", 2, 1)):
            Fixture.objects.create(
                competition=comp, round_number=1, stage=stage, home_team=teams[1], away_team=teams[2],
                status="played", home_goals=hg, away_goals=ag,
                kickoff=datetime(2025, 5, 1 if stage == "Final" else 2, tzinfo=timezone.utc),
            )
        self.assertEqual(champion_of(comp)["team_id"], teams[1].id)

    def test_cup_final_decided_on_penalties_and_undecided_final(self):
        comp, teams = self.edition(name="Cup", fmt="cup")
        final = Fixture.objects.create(
            competition=comp, round_number=1, stage="Final", home_team=teams[0], away_team=teams[1],
            status="played", home_goals=1, away_goals=1, home_pens=3, away_pens=5,
        )
        self.assertEqual(champion_of(comp)["team_id"], teams[1].id)
        final.home_pens = final.away_pens = None
        final.save()
        self.assertIsNone(champion_of(comp))

    def test_inactive_organisation_and_unknown_competition_are_404(self):
        comp, _ = self.edition()
        self.assertEqual(self.client.get("/api/competitions/999999/archive/").status_code, 404)
        self.org.is_active = False
        self.org.save()
        self.assertEqual(self.archive(comp).status_code, 404)


class DirectoryTests(StatsCase):
    def get(self, **params):
        return self.client.get("/api/players/", params).json()

    def test_lists_active_players_of_approved_teams(self):
        body = self.get(page_size=60)
        self.assertEqual(body["count"], 20)   # 4 teams x 5 players
        row = body["results"][0]
        for key in ("member_id", "name", "shirt_number", "team_id", "club", "crest", "competition", "goals", "yellow", "red"):
            self.assertIn(key, row)

    def test_hidden_players_and_teams_do_not_appear(self):
        team = self.match.home_team
        SquadMember.objects.filter(team=team, shirt_number=1).update(active=False)
        self.assertEqual(self.get(page_size=60)["count"], 19)
        other = self.match.away_team
        other.status = "pending"
        other.save()
        self.assertEqual(self.get(page_size=60)["count"], 14)
        org = self.competition.organisation
        org.is_active = False
        org.save()
        self.assertEqual(self.get()["count"], 0)

    def test_search_by_player_or_club_name(self):
        club = self.match.home_team.club.name
        SquadMember.objects.filter(team=self.match.home_team).update(name="Someone Else")
        self.assertEqual(self.get(q=club.lower(), page_size=60)["count"], 5)   # found through the club name
        self.assertEqual(self.get(q="p3", page_size=60)["count"], 3)
        self.assertEqual(self.get(q="zzzz")["count"], 0)

    def test_filter_by_competition(self):
        self.assertEqual(self.get(competition=self.competition.id)["count"], 20)
        self.assertEqual(self.get(competition=self.gilgil_cup.id)["count"], 0)
        self.assertEqual(self.get(competition="abc")["count"], 0)

    def test_sort_by_goals_counts_played_matches_only(self):
        SquadMember.objects.filter(pk=self.home(1).pk).update(name="Zed Last")   # last by name, first by goals
        self.finish(self.match, 2, 0)
        self.add("goal", self.away(2, self.fixtures[1]), 5, fixture=self.fixtures[1])   # not full time: ignored
        top = self.get(sort="goals")["results"][0]
        self.assertEqual((top["member_id"], top["goals"]), (self.home(1).id, 2))
        self.assertEqual(self.get(sort="goals", page_size=60)["results"][1]["goals"], 0)

    def test_default_sort_is_by_name_and_bad_sort_falls_back(self):
        names = [r["name"] for r in self.get(page_size=60)["results"]]
        self.assertEqual(names, sorted(names))
        self.assertEqual(self.get(sort="nonsense")["sort"], "name")

    def test_pagination(self):
        first = self.get(page_size=8)
        self.assertEqual((first["count"], first["pages"], first["page"], len(first["results"])), (20, 3, 1, 8))
        last = self.get(page_size=8, page=3)
        self.assertEqual(len(last["results"]), 4)
        ids = {r["member_id"] for p in (1, 2, 3) for r in self.get(page_size=8, page=p)["results"]}
        self.assertEqual(len(ids), 20)
        self.assertEqual(self.get(page_size=8, page=99)["page"], 3)   # clamped
        self.assertEqual(self.get(page=0)["page"], 1)

    def test_page_size_is_capped_and_bad_values_fall_back(self):
        from unittest import mock

        with mock.patch("matches.directory_views.MAX_PAGE_SIZE", 5):
            self.assertEqual(len(self.get(page_size=1000)["results"]), 5)
        self.assertEqual(self.get(page_size="x")["pages"], 1)

    def test_names_and_numbers_only(self):
        text = self.client.get("/api/players/").content.decode().lower()
        for word in ("phone", "id_number", "date_of_birth", "photo", "email"):
            self.assertNotIn(word, text)

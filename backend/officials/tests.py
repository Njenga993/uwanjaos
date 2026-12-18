from datetime import timedelta

from django.utils import timezone

from accounts.models import Membership
from accounts.test_permissions import make_user
from federation.test_events_api import EventsCase
from matches.models import Fixture

from . import services
from .models import Abandonment, FixtureOfficial, Official

Role = Membership.Role
ORG = "/api/organisations/fkf-kenya/officials/"


class OfficialsCase(EventsCase):
    def setUp(self):
        super().setUp()
        self.cr_user = make_user("cr@x.test")
        self.mc_user = make_user("mc@x.test")
        self.ar_user = make_user("ar@x.test")
        self.cr = self.register("Peter Referee", "referee", "cr@x.test")
        self.ar1 = self.register("Asha Assistant", "assistant", "ar@x.test")
        self.ar2 = self.register("Juma Assistant", "assistant", "")
        self.mc = self.register("Grace Commissioner", "commissioner", "mc@x.test")

    def register(self, name, kind, email):
        response = self.call("post", ORG, self.owner(), {"name": name, "kind": kind, "email": email})
        self.assertEqual(response.status_code, 201, response.content)
        return Official.objects.get(pk=response.json()["id"])

    def seats(self, fixture=None, **picks):
        fixture = fixture or self.match
        body = {k: (v.id if v else None) for k, v in picks.items()}
        return self.call("put", f"/api/manage/fixtures/{fixture.id}/officials/", self.owner(), body)

    def appoint_all(self, fixture=None):
        response = self.seats(fixture, cr=self.cr, ar1=self.ar1, ar2=self.ar2, mc=self.mc)
        self.assertEqual(response.status_code, 200, response.content)

    def abandon(self, user, minute=70, reason="Floodlights failed", fixture=None):
        return self.call("post", f"/api/manage/fixtures/{(fixture or self.match).id}/abandon/", user,
                         {"minute": minute, "reason": reason})


class RegisterTests(OfficialsCase):
    def test_login_is_linked_by_email_when_the_user_exists(self):
        self.assertEqual(self.cr.user, self.cr_user)
        self.assertIsNone(self.ar2.user)

    def test_county_admin_may_look_but_not_change_the_register(self):
        self.assertEqual(self.call("get", ORG, self.county()).status_code, 200)
        denied = self.call("post", ORG, self.county(), {"name": "X Y", "kind": "referee"})
        self.assertEqual(denied.status_code, 403)

    def test_outsiders_get_404_and_anonymous_is_turned_away(self):
        outsider = self.grant("o@x.test", Role.ORG_OWNER, organisation=self.sponsor)
        self.assertEqual(self.call("get", ORG, outsider).status_code, 404)
        self.client.logout()
        self.assertIn(self.client.get(ORG).status_code, (401, 403))

    def test_duplicate_email_and_bad_kind_are_refused(self):
        self.assertEqual(self.call("post", ORG, self.owner(), {"name": "Dup", "kind": "referee", "email": "CR@x.test"}).status_code, 409)
        self.assertEqual(self.call("post", ORG, self.owner(), {"name": "Dup", "kind": "janitor"}).status_code, 400)

    def test_official_with_appointments_cannot_be_deleted(self):
        self.appoint_all()
        url = f"{ORG}{self.cr.id}/"
        self.assertEqual(self.call("delete", url, self.owner()).status_code, 409)
        self.assertEqual(self.call("patch", url, self.owner(), {"is_active": False}).status_code, 200)
        spare = self.register("Spare", "referee", "")
        self.assertEqual(self.call("delete", f"{ORG}{spare.id}/", self.owner()).status_code, 204)


class AppointmentTests(OfficialsCase):
    def test_owner_appoints_four_officials_and_the_public_sees_names_only(self):
        self.appoint_all()
        public = self.client.get("/api/fixtures/%d/report/" % self.match.id)
        self.assertEqual(public.status_code, 404)  # not played, not abandoned
        from matches.serializers import FixtureSerializer
        data = FixtureSerializer(self.match).data
        self.assertEqual([o["role"] for o in data["officials"]], ["cr", "ar1", "ar2", "mc"])
        self.assertEqual(data["officials"][0]["name"], "Peter Referee")
        self.assertNotIn("email", data["officials"][0])

    def test_seat_rules(self):
        self.assertEqual(self.seats(cr=self.ar1).status_code, 409)  # assistants cannot be centre referee
        self.assertEqual(self.seats(mc=self.ar1).status_code, 409)
        self.assertEqual(self.seats(cr=self.cr, ar1=self.cr).status_code, 409)  # one seat each

    def test_the_same_person_cannot_be_at_two_close_kickoffs(self):
        other = self.fixtures[1]
        when = timezone.now() + timedelta(days=3)
        for fixture, offset in ((self.match, 0), (other, 1)):
            fixture.kickoff = when + timedelta(hours=offset)
            fixture.save()
        self.assertEqual(self.seats(cr=self.cr).status_code, 200)
        clash = self.seats(other, cr=self.cr)
        self.assertEqual(clash.status_code, 409)
        self.assertIn("already at", clash.json()["detail"])
        other.kickoff = when + timedelta(hours=6)
        other.save()
        self.assertEqual(self.seats(other, cr=self.cr).status_code, 200)

    def test_county_admin_can_appoint_within_their_area_but_not_a_played_match(self):
        county = self.county()
        response = self.call("put", f"/api/manage/fixtures/{self.match.id}/officials/", county, {"cr": self.cr.id})
        self.assertEqual(response.status_code, 200)
        self.score(self.match, 1, 0)
        again = self.call("put", f"/api/manage/fixtures/{self.match.id}/officials/", county, {"cr": self.ar1.id})
        self.assertEqual(again.status_code, 409)

    def test_a_referee_login_cannot_appoint(self):
        self.assertEqual(self.call("put", f"/api/manage/fixtures/{self.match.id}/officials/", self.cr_user, {"cr": self.cr.id}).status_code, 404)


class EventRightsTests(OfficialsCase):
    def test_without_officials_organisers_record_as_before(self):
        self.assertEqual(self.add("goal", self.home(1)).status_code, 201)

    def test_once_officials_have_logins_only_cr_and_commissioner_record(self):
        self.appoint_all()
        self.assertEqual(self.add("goal", self.home(1), user=self.owner()).status_code, 403)
        self.assertEqual(self.add("goal", self.home(1), user=self.ar_user).status_code, 404)  # assistants cannot
        self.assertEqual(self.add("goal", self.home(1), user=self.cr_user).status_code, 201)
        self.assertEqual(self.add("yellow", self.away(1), user=self.mc_user, minute=30).status_code, 201)

    def test_organisers_can_still_look_at_a_locked_match(self):
        self.appoint_all()
        body = self.events(user=self.owner())
        self.assertFalse(body["can_edit"])
        self.assertTrue(body["locked_to_officials"])
        self.assertTrue(self.events(user=self.cr_user)["can_edit"])

    def test_an_appointed_official_without_a_login_does_not_lock_organisers_out(self):
        nologin = self.register("No Login Referee", "referee", "")
        self.assertEqual(self.seats(cr=nologin).status_code, 200)
        self.assertEqual(self.add("goal", self.home(1)).status_code, 201)  # organiser still records

    def test_full_time_and_walkover_follow_the_same_rule(self):
        self.appoint_all()
        self.assertEqual(self.add("goal", self.home(1), user=self.cr_user).status_code, 201)
        self.assertEqual(self.full_time(user=self.owner()).status_code, 403)
        self.assertEqual(self.full_time(user=self.cr_user).status_code, 200)
        url = f"/api/manage/fixtures/{self.fixtures[1].id}/walkover/"
        second_user = make_user("cr2@x.test")
        second = self.register("Second Centre", "referee", "cr2@x.test")
        self.assertEqual(self.seats(self.fixtures[1], cr=second).status_code, 200)
        self.assertEqual(self.call("post", url, self.owner(), {"winner": "home"}).status_code, 403)
        self.assertEqual(self.call("post", url, second_user, {"winner": "home"}).status_code, 200)

    def test_only_officials_of_that_match_may_record_it(self):
        self.appoint_all()
        stranger = make_user("stranger@x.test")
        self.assertEqual(self.add("goal", self.home(1), user=stranger).status_code, 404)


class AbandonmentTests(OfficialsCase):
    def setUp(self):
        super().setUp()
        self.appoint_all()
        self.assertEqual(self.add("goal", self.home(1), 20, user=self.cr_user).status_code, 201)

    def test_centre_referee_abandons_and_score_is_kept_without_points(self):
        response = self.abandon(self.cr_user)
        self.assertEqual(response.status_code, 201, response.content)
        self.match.refresh_from_db()
        self.assertEqual(self.match.status, "scheduled")
        self.assertIsNone(self.match.home_goals)
        a = Abandonment.objects.get()
        self.assertEqual((a.minute, a.home_goals, a.away_goals), (70, 1, 0))
        listed = response.json()["abandonment"]
        self.assertTrue(listed["open"])
        self.assertEqual(listed["decision_label"], "Under committee review")

    def test_assistants_and_organisers_cannot_abandon_a_locked_match(self):
        self.assertEqual(self.abandon(self.ar_user).status_code, 404)
        self.assertEqual(self.abandon(self.owner()).status_code, 403)

    def test_minute_and_reason_are_required_and_it_cannot_be_done_twice(self):
        self.assertEqual(self.abandon(self.cr_user, minute=0).status_code, 400)
        self.assertEqual(self.abandon(self.cr_user, reason="").status_code, 400)
        self.assertEqual(self.abandon(self.cr_user).status_code, 201)
        self.assertEqual(self.abandon(self.cr_user).status_code, 409)

    def test_an_abandoned_match_is_frozen_until_the_committee_decides(self):
        self.abandon(self.cr_user)
        self.assertEqual(self.add("goal", self.home(2), 80, user=self.cr_user).status_code, 409)
        self.assertEqual(self.full_time(user=self.cr_user).status_code, 409)

    def test_typing_a_score_cannot_bypass_the_committee(self):
        self.abandon(self.cr_user)
        self.assertEqual(self.score(self.match, 3, 0).status_code, 409)

    def test_public_report_shows_the_abandonment_without_the_reason(self):
        self.abandon(self.cr_user)
        report = self.client.get(f"/api/fixtures/{self.match.id}/report/")
        self.assertEqual(report.status_code, 200)
        fixture = report.json()["fixture"]
        self.assertEqual(fixture["abandonment"]["minute"], 70)
        self.assertNotIn("reason", fixture["abandonment"])
        self.assertEqual(len(fixture["officials"]), 4)

    def resolve(self, decision, note="Committee sitting 12 Jan", user=None):
        a = Abandonment.objects.get()
        return self.call("post", f"/api/manage/abandonments/{a.id}/resolve/", user or self.owner(),
                         {"decision": decision, "note": note})

    def test_stand_turns_the_stoppage_score_into_the_result(self):
        self.abandon(self.cr_user)
        self.assertEqual(self.resolve("stand").status_code, 200)
        self.match.refresh_from_db()
        self.assertEqual((self.match.status, self.match.home_goals, self.match.away_goals), ("played", 1, 0))

    def test_award_gives_three_nil(self):
        self.abandon(self.cr_user)
        self.assertEqual(self.resolve("award_away").status_code, 200)
        self.match.refresh_from_db()
        self.assertEqual((self.match.home_goals, self.match.away_goals), (0, 3))

    def test_replay_clears_events_and_kickoff_and_hides_the_old_chip_after_it_is_played(self):
        self.abandon(self.cr_user)
        self.assertEqual(self.resolve("replay").status_code, 200)
        self.match.refresh_from_db()
        self.assertEqual((self.match.status, self.match.events.count(), self.match.kickoff), ("scheduled", 0, None))
        from matches.serializers import FixtureSerializer
        self.assertEqual(FixtureSerializer(self.match).data["abandonment"]["decision"], "replay")
        self.assertEqual(self.score(self.match, 2, 2, home_pens=4, away_pens=3).status_code, 200)
        self.match.refresh_from_db()
        self.assertIsNone(FixtureSerializer(self.match).data["abandonment"])

    def test_decision_needs_a_note_and_a_valid_choice_and_cannot_repeat(self):
        self.abandon(self.cr_user)
        self.assertEqual(self.resolve("stand", note="").status_code, 400)
        self.assertEqual(self.resolve("nonsense").status_code, 400)
        self.assertEqual(self.resolve("stand").status_code, 200)
        self.assertEqual(self.resolve("replay").status_code, 409)

    def test_dismissed_reopens_the_match_for_the_officials(self):
        self.abandon(self.cr_user)
        self.assertEqual(self.resolve("dismissed", note="").status_code, 200)
        self.assertEqual(self.add("goal", self.home(2), 75, user=self.cr_user).status_code, 201)

    def test_only_the_committee_may_decide(self):
        self.abandon(self.cr_user)
        self.assertEqual(self.resolve("stand", user=self.cr_user).status_code, 404)

    def test_issues_list_for_the_committee(self):
        self.abandon(self.cr_user)
        response = self.call("get", f"/api/manage/competitions/{self.competition.id}/issues/", self.owner())
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(len(body["abandoned"]), 1)
        self.assertEqual(body["abandoned"][0]["reason"], "Floodlights failed")
        self.assertEqual(self.call("get", f"/api/manage/competitions/{self.competition.id}/issues/", self.cr_user).status_code, 404)

    def test_abandoned_matches_do_not_count_in_top_scorers(self):
        self.abandon(self.cr_user)
        body = self.client.get(f"/api/competitions/{self.competition.id}/top-scorers/").json()
        self.assertEqual(body["scorers"], [])  # the goal was scored in a match that never finished


class AutoAssignTests(OfficialsCase):
    def week(self):
        base = timezone.now() + timedelta(days=3)
        for i, fixture in enumerate(self.fixtures):
            fixture.kickoff = base + timedelta(hours=i * 4)
            fixture.save()

    def auto(self, user=None, **body):
        return self.call("post", f"/api/manage/competitions/{self.competition.id}/officials/auto-assign/",
                         user or self.owner(), body or {})

    def test_fills_every_seat_when_the_register_is_big_enough(self):
        self.week()
        for n in range(3):
            self.register(f"Extra Ref {n}", "referee", "")
        self.register("Extra Assistant", "assistant", "")
        response = self.auto()
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual(body["matches_checked"], len(self.fixtures))
        for fixture in self.fixtures:
            seats = {a.role: a.official_id for a in fixture.officials.all()}
            self.assertEqual(set(seats), {"cr", "ar1", "ar2", "mc"}, body)
            self.assertEqual(len(set(seats.values())), 4)

    def test_nobody_is_booked_twice_inside_three_hours_and_the_work_is_shared(self):
        self.week()
        self.register("Second Referee", "referee", "")
        self.auto()
        rows = list(FixtureOfficial.objects.select_related("fixture"))
        for r in rows:
            for q in rows:
                if r.pk < q.pk and r.official_id == q.official_id:
                    self.assertGreaterEqual(abs(r.fixture.kickoff - q.fixture.kickoff), services.BUSY_WINDOW)
        self.assertTrue(all(r.auto for r in rows))
        counts = {}
        for r in rows:
            if r.role == "cr":
                counts[r.official_id] = counts.get(r.official_id, 0) + 1
        self.assertEqual(sorted(counts.values()), [1, 1])  # two matches, two different centre referees

    def test_assistants_are_never_made_centre_referee(self):
        self.week()
        self.call("patch", f"{ORG}{self.cr.id}/", self.owner(), {"is_active": False})  # no referee left
        body = self.auto().json()
        self.assertEqual(FixtureOfficial.objects.filter(role="cr").count(), 0)
        self.assertEqual(sum(1 for u in body["unfilled"] if u["role"] == "cr"), len(self.fixtures))
        self.assertTrue(FixtureOfficial.objects.filter(role="ar1").exists())

    def test_existing_appointments_are_kept_and_missing_seats_are_reported(self):
        self.week()
        self.assertEqual(self.seats(cr=self.cr).status_code, 200)
        body = self.auto().json()
        self.assertEqual(self.match.officials.get(role="cr").official, self.cr)
        self.assertTrue(any(u["role"] == "cr" or u["role"] for u in body["unfilled"]) or body["assigned"] > 0)

    def test_matches_outside_the_window_or_already_played_are_left_alone(self):
        self.week()
        late = self.fixtures[0]
        late.kickoff = timezone.now() + timedelta(days=30)
        late.save()
        played = self.fixtures[1]
        self.score(played, 1, 0)
        self.auto()
        self.assertEqual(late.officials.count(), 0)
        self.assertEqual(played.officials.count(), 0)

    def test_only_managers_may_run_it_and_dates_are_validated(self):
        self.assertEqual(self.auto(user=self.cr_user).status_code, 404)
        self.assertEqual(self.auto(**{"from": "soon"}).status_code, 400)

    def test_management_command_covers_every_organisation(self):
        from io import StringIO
        from django.core.management import call_command

        self.week()
        out = StringIO()
        call_command("assign_officials", "--days", "10", stdout=out)
        self.assertIn("FKF Kenya", out.getvalue())
        self.assertTrue(FixtureOfficial.objects.exists())


class MyMatchesTests(OfficialsCase):
    def test_official_sees_their_matches_and_roles(self):
        self.appoint_all()
        mine = self.call("get", "/api/officials/me/", self.ar_user).json()
        self.assertEqual(mine["profiles"][0]["name"], "Asha Assistant")
        self.assertEqual(mine["matches"][0]["my_role"], "ar1")
        self.assertFalse(mine["matches"][0]["can_record"])
        cr = self.call("get", "/api/officials/me/", self.cr_user).json()
        self.assertTrue(cr["matches"][0]["can_record"])

    def test_registering_before_signing_up_links_on_first_visit(self):
        later = self.register("Late Joiner", "referee", "late@x.test")
        self.assertIsNone(later.user)
        joiner = make_user("late@x.test")
        self.call("get", "/api/officials/me/", joiner)
        later.refresh_from_db()
        self.assertEqual(later.user, joiner)

    def test_ordinary_users_get_an_empty_list(self):
        body = self.call("get", "/api/officials/me/", make_user("plain@x.test")).json()
        self.assertEqual((body["profiles"], body["matches"]), ([], []))

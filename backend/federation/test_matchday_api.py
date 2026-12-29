"""Match-day mode: events carry an id made on the phone, so a retry never doubles them."""

from matches.models import MatchEvent

from .test_events_api import EventsCase


class ClientIdTests(EventsCase):
    def add_with_id(self, client_id, member=None, kind="goal", minute=10, fixture=None):
        member = member or self.home(1, fixture)
        body = {"kind": kind, "member": member.id, "minute": minute, "client_id": client_id}
        return self.call("post", self.event_url(fixture), self.owner(), body)

    def test_the_id_is_saved_and_returned(self):
        response = self.add_with_id("phone-abc-1")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["events"][0]["client_id"], "phone-abc-1")
        self.assertEqual(MatchEvent.objects.get().client_id, "phone-abc-1")

    def test_sending_the_same_event_twice_records_it_once(self):
        first = self.add_with_id("phone-abc-1")
        again = self.add_with_id("phone-abc-1")
        self.assertEqual((first.status_code, again.status_code), (201, 200))
        self.assertEqual(MatchEvent.objects.count(), 1)
        self.assertEqual(again.json()["live_score"], {"home": 1, "away": 0})

    def test_two_real_goals_with_different_ids_both_count(self):
        self.add_with_id("a-1", self.home(1), minute=10)
        self.add_with_id("a-2", self.home(1), minute=10)  # same player, same minute: still a second goal
        self.assertEqual(MatchEvent.objects.count(), 2)
        self.assertEqual(self.events()["live_score"], {"home": 2, "away": 0})

    def test_events_without_an_id_still_work_and_never_clash(self):
        self.add("goal", self.home(1), 5)
        self.add("goal", self.home(1), 6)
        self.assertEqual(MatchEvent.objects.filter(client_id="").count(), 2)

    def test_the_same_id_on_another_match_is_a_different_event(self):
        other = self.fixtures[1]
        self.add_with_id("same", fixture=self.match)
        response = self.add_with_id("same", member=self.home(1, other), fixture=other)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(MatchEvent.objects.count(), 2)

    def test_a_retry_after_full_time_is_answered_not_refused(self):
        self.add_with_id("g-1")
        self.full_time()
        retry = self.add_with_id("g-1")  # the first send did arrive; only the answer was lost
        self.assertEqual(retry.status_code, 200)
        self.assertEqual(MatchEvent.objects.count(), 1)

    def test_a_bad_id_is_refused(self):
        self.assertEqual(self.add_with_id("x" * 41).status_code, 400)
        response = self.call("post", self.event_url(), self.owner(),
                             {"kind": "goal", "member": self.home().id, "minute": 3, "client_id": {"a": 1}})
        self.assertEqual(response.status_code, 400)

    def test_someone_without_access_gets_nothing_even_with_a_known_id(self):
        from accounts.models import Membership

        self.add_with_id("g-1")
        outsider = self.grant("mom@x.test", Membership.Role.COUNTY_ADMIN,
                              organisation=self.fkf, admin_unit=self.mombasa)
        body = {"kind": "goal", "member": self.home().id, "minute": 3, "client_id": "g-1"}
        self.assertEqual(self.call("post", self.event_url(), outsider, body).status_code, 404)

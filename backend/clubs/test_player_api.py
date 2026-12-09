import io
import shutil
import tempfile
from datetime import date

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image

from accounts.models import Membership
from accounts.test_permissions import PermissionTestCase
from federation.models import Competition

from .models import Player, PlayerRegistration, Team

Role = Membership.Role
MEDIA = tempfile.mkdtemp()


def photo(name="face.png", size=(40, 50)):
    buffer = io.BytesIO()
    Image.new("RGB", size, "green").save(buffer, "PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


@override_settings(MEDIA_ROOT=MEDIA)
class PlayerCase(PermissionTestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def _cached(self, key, make):
        if not hasattr(self, "_users"):
            self._users = {}
        if key not in self._users:
            self._users[key] = make()
        return self._users[key]

    def manager(self, club=None):
        club = club or self.club_a
        return self._cached(("mgr", club.id), lambda: self.grant(
            f"mgr{club.id}@x.test", Role.CLUB_ADMIN, club=club))

    def owner(self):
        return self._cached("owner", lambda: self.grant(
            "owner@x.test", Role.ORG_OWNER, organisation=self.fkf))

    def post(self, url, user, data=None):
        self.client.force_login(user)
        return self.client.post(url, data=data or {})

    def call(self, method, url, user, data=None):
        self.client.force_login(user)
        kwargs = {"content_type": "application/json"} if data is not None else {}
        return getattr(self.client, method)(url, data=data, **kwargs)

    def payload(self, **over):
        data = {
            "first_name": "Peter", "last_name": "Mwangi", "date_of_birth": "2000-03-04",
            "id_type": "national_id", "id_number": "12345678", "position": "FW",
            "phone": "0712345678", "photo": photo(),
        }
        data.update(over)
        return data

    def add_player(self, user=None, club=None, **over):
        club = club or self.club_a
        response = self.post(f"/api/clubs/{club.id}/players/", user or self.manager(club), self.payload(**over))
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()

    def register(self, player_id, team, user=None, club=None):
        club = club or team.club
        return self.call("post", f"/api/clubs/{club.id}/players/{player_id}/registrations/",
                         user or self.manager(club), {"team": team.id})

    def review(self, reg_id, status, user=None, note=""):
        return self.call("post", f"/api/manage/registrations/{reg_id}/review/",
                         user or self.owner(), {"status": status, "note": note})


class AddPlayerTests(PlayerCase):
    def test_manager_adds_a_player_with_photo(self):
        body = self.add_player()
        self.assertEqual(body["age"], date.today().year - 2000 - (date.today() < date(date.today().year, 3, 4)))
        self.assertTrue(body["photo"].startswith("http"))
        self.assertEqual(body["registrations"], [])
        self.assertEqual(Player.objects.get().club, self.club_a)

    def test_id_number_is_cleaned(self):
        body = self.add_player(id_number=" 12 345-678 ")
        self.assertEqual(body["id_number"], "12345678")

    def test_photo_is_required(self):
        data = self.payload()
        del data["photo"]
        response = self.post(f"/api/clubs/{self.club_a.id}/players/", self.manager(), data)
        self.assertEqual(response.status_code, 400)
        self.assertIn("photo", response.json())

    def test_not_an_image_and_too_large_are_refused(self):
        url = f"/api/clubs/{self.club_a.id}/players/"
        bad = SimpleUploadedFile("x.png", b"not an image", content_type="image/png")
        self.assertEqual(self.post(url, self.manager(), self.payload(photo=bad)).status_code, 400)
        big = SimpleUploadedFile("big.png", photo().read() + b"0" * (2 * 1024 * 1024), content_type="image/png")
        self.assertEqual(self.post(url, self.manager(), self.payload(photo=big)).status_code, 400)
        self.assertFalse(Player.objects.exists())

    def test_id_rules_follow_age(self):
        url = f"/api/clubs/{self.club_a.id}/players/"
        junior = str(date.today().year - 15) + "-06-01"
        self.assertEqual(self.post(url, self.manager(), self.payload(date_of_birth=junior)).status_code, 400)
        ok = self.post(url, self.manager(), self.payload(date_of_birth=junior, id_type="birth_certificate",
                                                          id_number="BC0001234", photo=photo()))
        self.assertEqual(ok.status_code, 201, ok.content)
        adult = self.post(url, self.manager(), self.payload(id_type="birth_certificate", id_number="BC0009999", photo=photo()))
        self.assertEqual(adult.status_code, 400)

    def test_other_validation(self):
        url = f"/api/clubs/{self.club_a.id}/players/"
        for over in ({"date_of_birth": "2999-01-01"}, {"id_number": "12"}, {"first_name": ""},
                     {"position": "XX"}, {"date_of_birth": "not a date"}):
            self.assertEqual(self.post(url, self.manager(), self.payload(**over)).status_code, 400, over)
        self.assertFalse(Player.objects.exists())

    def test_same_id_twice_in_one_club_is_refused(self):
        self.add_player()
        response = self.post(f"/api/clubs/{self.club_a.id}/players/", self.manager(), self.payload(photo=photo()))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Player.objects.count(), 1)

    def test_list_shows_only_this_clubs_players(self):
        self.add_player()
        self.add_player(club=self.club_b, user=self.manager(self.club_b))
        response = self.call("get", f"/api/clubs/{self.club_a.id}/players/", self.manager())
        self.assertEqual(len(response.json()), 1)


class PlayerPermissionTests(PlayerCase):
    def test_other_clubs_manager_gets_404(self):
        self.add_player()
        stranger = self.manager(self.club_b)
        self.assertEqual(self.call("get", f"/api/clubs/{self.club_a.id}/players/", stranger).status_code, 404)
        self.assertEqual(self.post(f"/api/clubs/{self.club_a.id}/players/", stranger, self.payload(photo=photo())).status_code, 404)

    def test_anonymous_is_refused(self):
        self.assertIn(self.client.get(f"/api/clubs/{self.club_a.id}/players/").status_code, (401, 403))

    def test_organiser_staff_cannot_add_players_to_a_club(self):
        self.assertEqual(self.post(f"/api/clubs/{self.club_a.id}/players/", self.owner(), self.payload()).status_code, 404)

    def test_coach_can_add_players(self):
        coach = self.grant("coach@x.test", Role.COACH, club=self.club_a)
        self.add_player(user=coach)


class EditAndDeleteTests(PlayerCase):
    def test_edit_phone_position_and_photo(self):
        player = self.add_player()
        url = f"/api/clubs/{self.club_a.id}/players/{player['id']}/"
        response = self.call("patch", url, self.manager(), {"phone": "0799000111", "position": "MF"})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual((response.json()["phone"], response.json()["position"]), ("0799000111", "MF"))

    def test_identity_is_frozen_while_registered(self):
        player = self.add_player()
        reg = self.register(player["id"], self.team_a).json()
        url = f"/api/clubs/{self.club_a.id}/players/{player['id']}/"
        self.assertEqual(self.call("patch", url, self.manager(), {"last_name": "Kamau"}).status_code, 409)
        self.assertEqual(self.call("patch", url, self.manager(), {"phone": "0700"}).status_code, 200)
        self.call("delete", f"/api/clubs/{self.club_a.id}/registrations/{reg['id']}/", self.manager())
        self.assertEqual(self.call("patch", url, self.manager(), {"last_name": "Kamau"}).status_code, 200)

    def test_changing_to_an_id_already_in_the_club_is_refused(self):
        self.add_player()
        second = self.add_player(id_number="87654321", photo=photo())
        url = f"/api/clubs/{self.club_a.id}/players/{second['id']}/"
        self.assertEqual(self.call("patch", url, self.manager(), {"id_number": "12345678"}).status_code, 400)

    def test_delete_blocked_while_registered_then_allowed(self):
        player = self.add_player()
        reg = self.register(player["id"], self.team_a).json()
        url = f"/api/clubs/{self.club_a.id}/players/{player['id']}/"
        self.assertEqual(self.call("delete", url, self.manager()).status_code, 409)
        self.call("delete", f"/api/clubs/{self.club_a.id}/registrations/{reg['id']}/", self.manager())
        self.assertEqual(self.call("delete", url, self.manager()).status_code, 204)
        self.assertFalse(Player.objects.exists())


class RegistrationTests(PlayerCase):
    def test_register_with_a_league_entry(self):
        player = self.add_player()
        response = self.register(player["id"], self.team_a)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["status"], "pending")
        self.assertFalse(response.json()["flagged"])
        self.assertEqual(response.json()["card_number"], "")

    def test_twice_in_the_same_competition_is_refused(self):
        player = self.add_player()
        self.register(player["id"], self.team_a)
        self.assertEqual(self.register(player["id"], self.team_a).status_code, 400)

    def test_cannot_use_another_clubs_entry(self):
        player = self.add_player()
        response = self.call("post", f"/api/clubs/{self.club_a.id}/players/{player['id']}/registrations/",
                             self.manager(), {"team": self.team_b.id})
        self.assertEqual(response.status_code, 400)

    def test_tournaments_use_squad_lists_not_registration(self):
        cup = Competition.objects.create(organisation=self.fkf, season=self.gilgil_cup.season,
                                         name="Cup", format=Competition.Format.CUP)
        team = Team.objects.create(club=self.club_a, competition=cup)
        player = self.add_player()
        self.assertEqual(self.register(player["id"], team).status_code, 400)

    def test_rejected_entry_cannot_register_players(self):
        self.team_a.status = Team.Status.REJECTED
        self.team_a.save()
        player = self.add_player()
        self.assertEqual(self.register(player["id"], self.team_a).status_code, 400)

    def test_withdrawn_and_rejected_can_be_registered_again(self):
        player = self.add_player()
        reg = self.register(player["id"], self.team_a).json()
        self.review(reg["id"], "rejected", note="Blurry photo")
        again = self.register(player["id"], self.team_a)
        self.assertEqual(again.status_code, 201)
        self.assertEqual((again.json()["id"], again.json()["status"], again.json()["note"]),
                         (reg["id"], "pending", ""))
        self.call("delete", f"/api/clubs/{self.club_a.id}/registrations/{reg['id']}/", self.manager())
        self.assertEqual(self.register(player["id"], self.team_a).status_code, 201)


class ReviewTests(PlayerCase):
    def pending(self):
        player = self.add_player()
        return player, self.register(player["id"], self.team_a).json()

    def test_queue_lists_registrations_with_player_and_club(self):
        self.pending()
        rows = self.call("get", f"/api/manage/competitions/{self.gilgil_cup.id}/registrations/?status=pending",
                         self.owner()).json()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["player"]["name"], "Peter Mwangi")
        self.assertEqual(rows[0]["club"]["name"], "Gilgil Town FC")
        self.assertIsNone(rows[0]["conflict_club"])

    def test_approve_issues_a_card_number(self):
        player, reg = self.pending()
        response = self.review(reg["id"], "approved")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["status"], "approved")
        self.assertEqual(response.json()["card_number"], f"UOS-{self.gilgil_cup.id:04d}-{reg['id']:06d}")
        stored = PlayerRegistration.objects.get(pk=reg["id"])
        self.assertIsNotNone(stored.reviewed_at)

    def test_reject_keeps_the_reason_and_gives_no_card(self):
        _, reg = self.pending()
        response = self.review(reg["id"], "rejected", note="Photo is blurry")
        self.assertEqual((response.json()["status"], response.json()["note"], response.json()["card_number"]),
                         ("rejected", "Photo is blurry", ""))

    def test_review_twice_or_with_a_bad_status_is_refused(self):
        _, reg = self.pending()
        self.assertEqual(self.review(reg["id"], "maybe").status_code, 400)
        self.review(reg["id"], "approved")
        self.assertEqual(self.review(reg["id"], "rejected").status_code, 409)

    def test_withdrawn_registration_cannot_be_approved(self):
        _, reg = self.pending()
        self.call("delete", f"/api/clubs/{self.club_a.id}/registrations/{reg['id']}/", self.manager())
        self.assertEqual(self.review(reg["id"], "approved").status_code, 409)

    def test_permissions(self):
        _, reg = self.pending()
        manager, referee = self.manager(), self.grant("ref@x.test", Role.REFEREE, organisation=self.fkf)
        mombasa_admin = self.grant("mom@x.test", Role.COUNTY_ADMIN, organisation=self.fkf, admin_unit=self.mombasa)
        nakuru_admin = self.grant("nak@x.test", Role.COUNTY_ADMIN, organisation=self.fkf, admin_unit=self.nakuru)
        url = f"/api/manage/registrations/{reg['id']}/review/"
        self.assertEqual(self.call("post", url, manager, {"status": "approved"}).status_code, 404)
        self.assertEqual(self.call("post", url, mombasa_admin, {"status": "approved"}).status_code, 404)
        self.assertEqual(self.call("post", url, referee, {"status": "approved"}).status_code, 403)
        queue = f"/api/manage/competitions/{self.gilgil_cup.id}/registrations/"
        self.assertEqual(self.call("get", queue, referee).status_code, 403)
        self.assertEqual(self.call("get", queue, manager).status_code, 404)
        self.assertEqual(self.call("post", url, nakuru_admin, {"status": "approved"}).status_code, 200)


class DuplicateIdTests(PlayerCase):
    def setUp(self):
        self.mgr_b = self.manager(self.club_b)
        self.first = self.add_player()
        self.reg_a = self.register(self.first["id"], self.team_a).json()
        self.second = self.add_player(club=self.club_b, user=self.mgr_b, photo=photo())
        self.reg_b = self.register(self.second["id"], self.team_b).json()

    def test_second_registration_of_the_same_id_is_flagged(self):
        self.assertTrue(self.reg_b["flagged"])
        self.assertFalse(self.reg_a["flagged"])
        rows = self.call("get", f"/api/manage/competitions/{self.gilgil_cup.id}/registrations/", self.owner()).json()
        by_club = {r["club"]["name"]: r for r in rows}
        self.assertEqual(by_club["Naivasha United"]["conflict_club"], "Gilgil Town FC")
        self.assertIsNone(by_club["Gilgil Town FC"]["conflict_club"])  # asked first: not flagged

    def test_flagged_registration_cannot_be_approved(self):
        response = self.review(self.reg_b["id"], "approved")
        self.assertEqual(response.status_code, 409)
        self.assertIn("Gilgil Town FC", response.json()["detail"])
        self.assertEqual(PlayerRegistration.objects.get(pk=self.reg_b["id"]).status, "pending")

    def test_first_club_to_ask_can_be_approved_and_then_blocks_the_other(self):
        self.assertEqual(self.review(self.reg_a["id"], "approved").status_code, 200)
        self.assertEqual(self.review(self.reg_b["id"], "approved").status_code, 409)

    def test_the_later_club_cannot_jump_the_queue(self):
        self.assertEqual(self.review(self.reg_b["id"], "approved").status_code, 409)
        self.assertEqual(self.review(self.reg_a["id"], "approved").status_code, 200)

    def test_rejecting_the_other_clears_the_flag(self):
        self.review(self.reg_a["id"], "rejected")
        self.assertEqual(self.review(self.reg_b["id"], "approved").status_code, 200)

    def test_withdrawing_releases_the_id(self):
        self.call("delete", f"/api/clubs/{self.club_a.id}/registrations/{self.reg_a['id']}/", self.manager())
        self.assertEqual(self.review(self.reg_b["id"], "approved").status_code, 200)

    def test_same_id_in_a_different_competition_is_fine(self):
        other = Competition.objects.create(organisation=self.fkf, season=self.gilgil_cup.season, name="Other League")
        team = Team.objects.create(club=self.club_b, competition=other)
        again = self.register(self.second["id"], team, user=self.mgr_b)
        self.assertEqual(again.status_code, 201)
        self.assertFalse(again.json()["flagged"])

    def test_birth_certificate_and_national_id_with_the_same_digits_do_not_clash(self):
        junior = str(date.today().year - 15) + "-06-01"
        kid = self.add_player(club=self.club_b, user=self.mgr_b, first_name="Kid", date_of_birth=junior,
                              id_type="birth_certificate", id_number="12345678", photo=photo())
        reg = self.register(kid["id"], self.team_b, user=self.mgr_b).json()
        self.assertFalse(reg["flagged"])


class CardTests(PlayerCase):
    def test_card_only_after_approval(self):
        player = self.add_player()
        reg = self.register(player["id"], self.team_a).json()
        url = f"/api/clubs/{self.club_a.id}/registrations/{reg['id']}/card/"
        self.assertEqual(self.call("get", url, self.manager()).status_code, 409)
        self.review(reg["id"], "approved")
        card = self.call("get", url, self.manager()).json()
        self.assertEqual(card["player"]["name"], "Peter Mwangi")
        self.assertEqual(card["club"]["name"], "Gilgil Town FC")
        self.assertEqual(card["competition"]["name"], "Division One")
        self.assertTrue(card["card_number"].startswith("UOS-"))
        self.assertTrue(card["player"]["photo"].startswith("http"))

    def test_other_clubs_cannot_fetch_the_card(self):
        player = self.add_player()
        reg = self.register(player["id"], self.team_a).json()
        self.review(reg["id"], "approved")
        url = f"/api/clubs/{self.club_a.id}/registrations/{reg['id']}/card/"
        self.assertEqual(self.call("get", url, self.manager(self.club_b)).status_code, 404)


class ClubDetailShowsFormatTests(PlayerCase):
    def test_entries_say_which_format_they_are(self):
        body = self.call("get", f"/api/clubs/{self.club_a.id}/", self.manager()).json()
        self.assertEqual(body["entries"][0]["competition"]["format"], "league")
import io
import os

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image

from accounts.models import Membership

from .test_player_api import MEDIA, PlayerCase

Role = Membership.Role


def image(fmt="PNG", size=(300, 200), name=None, mode="RGB"):
    buffer = io.BytesIO()
    Image.new(mode, size, "green").save(buffer, fmt)
    return SimpleUploadedFile(name or f"crest.{fmt.lower()}", buffer.getvalue(), content_type=f"image/{fmt.lower()}")


@override_settings(MEDIA_ROOT=MEDIA)
class CrestTests(PlayerCase):
    def url(self, club=None):
        return f"/api/clubs/{(club or self.club_a).id}/crest/"

    def upload(self, file, user=None, club=None):
        return self.post(self.url(club), user or self.manager(club), {"crest": file})

    def test_manager_uploads_and_it_shows_in_the_club_summary(self):
        response = self.upload(image())
        self.assertEqual(response.status_code, 200, response.content)
        path = response.json()["crest"]
        self.assertTrue(path.startswith("/media/crests/"))
        summary = self.call("get", f"/api/clubs/{self.club_a.id}/", self.manager()).json()
        self.assertEqual(summary["crest"], path)

    def test_image_is_shrunk_and_re_saved_as_png(self):
        self.upload(image("JPEG", (1600, 1200)))
        self.club_a.refresh_from_db()
        saved = Image.open(self.club_a.crest.path)
        self.assertEqual(saved.format, "PNG")
        self.assertLessEqual(max(saved.size), 512)
        self.assertEqual(saved.size, (512, 384))  # proportions kept

    def test_replacing_removes_the_old_file(self):
        self.upload(image())
        self.club_a.refresh_from_db()
        first = self.club_a.crest.path
        self.upload(image(size=(100, 100)))
        self.club_a.refresh_from_db()
        self.assertNotEqual(first, self.club_a.crest.path)
        self.assertFalse(os.path.exists(first))
        self.assertTrue(os.path.exists(self.club_a.crest.path))

    def test_delete_removes_crest_and_file(self):
        self.upload(image())
        self.club_a.refresh_from_db()
        path = self.club_a.crest.path
        self.client.force_login(self.manager())
        self.assertEqual(self.client.delete(self.url()).status_code, 204)
        self.club_a.refresh_from_db()
        self.assertFalse(self.club_a.crest)
        self.assertFalse(os.path.exists(path))
        self.assertIsNone(self.call("get", f"/api/clubs/{self.club_a.id}/", self.manager()).json()["crest"])

    def test_bad_uploads_are_refused(self):
        self.assertEqual(self.post(self.url(), self.manager(), {}).status_code, 400)
        fake = SimpleUploadedFile("crest.png", b"<svg onload=alert(1)></svg>", content_type="image/png")
        self.assertEqual(self.upload(fake).status_code, 400)
        svg = SimpleUploadedFile("crest.svg", b"<svg xmlns='http://www.w3.org/2000/svg'/>", content_type="image/svg+xml")
        self.assertEqual(self.upload(svg).status_code, 400)
        self.assertEqual(self.upload(image(size=(20, 20))).status_code, 400)  # too small
        self.assertEqual(self.upload(image("GIF")).status_code, 400)  # not an allowed format
        big = SimpleUploadedFile("big.png", b"x" * (2 * 1024 * 1024 + 1), content_type="image/png")
        response = self.upload(big)
        self.assertEqual(response.status_code, 400)
        self.assertIn("2 MB", response.json()["detail"])
        self.club_a.refresh_from_db()
        self.assertFalse(self.club_a.crest)

    def test_only_the_clubs_own_manager_can_change_it(self):
        self.assertEqual(self.upload(image(), user=self.manager(self.club_b), club=self.club_a).status_code, 404)
        self.client.logout()
        self.assertIn(self.client.post(self.url(), {"crest": image()}).status_code, (401, 403))
        self.assertIn(self.client.delete(self.url()).status_code, (401, 403))
        self.club_a.refresh_from_db()
        self.assertFalse(self.club_a.crest)

    def approve(self):
        self.team_a.status = "approved"
        self.team_a.save()

    def test_crest_appears_on_public_pages(self):
        self.approve()
        self.upload(image())
        self.club_a.refresh_from_db()
        crest = self.club_a.crest_url
        results = self.client.get(f"/api/search/", {"q": self.club_a.name[:6]}).json()
        hit = next(t for t in results["teams"] if t["id"] == self.team_a.id)
        self.assertEqual(hit["crest"], crest)
        team = self.client.get(f"/api/teams/{self.team_a.id}/public/").json()
        self.assertEqual(team["crest"], crest)
        from matches.standings import compute_standings

        board = compute_standings(self.team_a.competition)
        row = next(r for r in board if r["team_id"] == self.team_a.id)
        self.assertEqual(row["crest"], crest)
        for name in ("recent-form", "fairplay"):
            body = self.client.get(f"/api/competitions/{self.team_a.competition_id}/{name}/").json()
            rows = body["rows"] if name == "recent-form" else body["teams"]
            self.assertEqual(next(r for r in rows if r["team_id"] == self.team_a.id)["crest"], crest)

    def test_clubs_without_a_crest_have_null(self):
        self.approve()
        team = self.client.get(f"/api/teams/{self.team_a.id}/public/").json()
        self.assertIsNone(team["crest"])

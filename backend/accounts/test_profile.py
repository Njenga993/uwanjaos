import io
import shutil
import tempfile

from django.test import TestCase, override_settings
from PIL import Image

from accounts.models import User

MEDIA = tempfile.mkdtemp()


def post_json(client, method, url, data):
    return getattr(client, method)(url, data, content_type="application/json")


def image_file(size=(300, 200), fmt="PNG", name="me.png", mode="RGB"):
    buf = io.BytesIO()
    Image.new(mode, size, (30, 120, 80) if mode == "RGB" else (30, 120, 80, 0)).save(buf, format=fmt)
    buf.seek(0)
    buf.name = name
    return buf


@override_settings(MEDIA_ROOT=MEDIA)
class ProfileTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.user = User.objects.create_user(email="p@example.com", password="a-long-test-password-1")
        self.client.force_login(self.user)

    def test_me_has_no_photo_at_first(self):
        self.assertIsNone(self.client.get("/api/me/").json()["photo"])

    def test_name_can_be_changed_and_tidied(self):
        r = post_json(self.client, "patch", "/api/me/profile/", {"first_name": "  Wanjiru ", "last_name": "Kamau   Njeri"})
        self.assertEqual(r.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual((self.user.first_name, self.user.last_name), ("Wanjiru", "Kamau Njeri"))
        self.assertEqual(r.json()["first_name"], "Wanjiru")

    def test_one_name_can_change_without_touching_the_other(self):
        self.user.first_name, self.user.last_name = "A", "B"
        self.user.save()
        post_json(self.client, "patch", "/api/me/profile/", {"first_name": "C"})
        self.user.refresh_from_db()
        self.assertEqual((self.user.first_name, self.user.last_name), ("C", "B"))

    def test_name_can_be_cleared(self):
        self.user.first_name = "A"
        self.user.save()
        post_json(self.client, "patch", "/api/me/profile/", {"first_name": ""})
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "")

    def test_bad_names_are_rejected(self):
        for body in ({"first_name": "x" * 151}, {"last_name": 5}):
            self.assertEqual(post_json(self.client, "patch", "/api/me/profile/", body).status_code, 400)

    def test_email_cannot_be_changed_here(self):
        post_json(self.client, "patch", "/api/me/profile/", {"email": "evil@example.com"})
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "p@example.com")

    def test_photo_is_saved_square_and_small(self):
        r = self.client.post("/api/me/photo/", {"photo": image_file((1200, 800))})
        self.assertEqual(r.status_code, 200, r.content)
        self.assertTrue(r.json()["photo"])
        self.user.refresh_from_db()
        with Image.open(self.user.photo.path) as saved:
            self.assertEqual(saved.size, (256, 256))
            self.assertEqual(saved.format, "JPEG")

    def test_transparent_png_is_accepted(self):
        r = self.client.post("/api/me/photo/", {"photo": image_file((200, 200), mode="RGBA")})
        self.assertEqual(r.status_code, 200, r.content)

    def test_replacing_a_photo_removes_the_old_file(self):
        self.client.post("/api/me/photo/", {"photo": image_file()})
        self.user.refresh_from_db()
        first = self.user.photo.path
        self.client.post("/api/me/photo/", {"photo": image_file(name="again.png")})
        self.user.refresh_from_db()
        import os
        self.assertFalse(os.path.exists(first))
        self.assertTrue(os.path.exists(self.user.photo.path))

    def test_bad_photos_are_rejected(self):
        not_image = io.BytesIO(b"<svg onload='x'></svg>")
        not_image.name = "x.png"
        cases = [
            {"photo": not_image},
            {"photo": image_file((40, 40))},
            {},
        ]
        for body in cases:
            self.assertEqual(self.client.post("/api/me/photo/", body).status_code, 400)
        self.user.refresh_from_db()
        self.assertFalse(self.user.photo)

    def test_photo_can_be_removed(self):
        self.client.post("/api/me/photo/", {"photo": image_file()})
        r = self.client.delete("/api/me/photo/")
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.json()["photo"])
        self.user.refresh_from_db()
        self.assertFalse(self.user.photo)

    def test_everything_needs_login(self):
        self.client.logout()
        self.assertIn(post_json(self.client, "patch", "/api/me/profile/", {"first_name": "x"}).status_code, (401, 403))
        self.assertIn(self.client.post("/api/me/photo/", {"photo": image_file()}).status_code, (401, 403))
        self.assertIn(self.client.delete("/api/me/photo/").status_code, (401, 403))

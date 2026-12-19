from datetime import timedelta

from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone

from .models import ContactMessage, NewsPost


class NewsTests(TestCase):
    def post(self, title="Cup draw", **over):
        data = {"title": title, "summary": "Short.", "body": "One.\n\nTwo.", "is_published": True}
        data.update(over)
        return NewsPost.objects.create(**data)

    def test_published_posts_are_listed_newest_first_without_the_body(self):
        old = self.post("Old", published_at=timezone.now() - timedelta(days=2))
        new = self.post("New", published_at=timezone.now() - timedelta(hours=1))
        body = self.client.get("/api/news/").json()
        self.assertEqual([p["slug"] for p in body["posts"]], [new.slug, old.slug])
        self.assertNotIn("body", body["posts"][0])

    def test_drafts_and_scheduled_posts_are_hidden(self):
        draft = self.post("Draft", is_published=False)
        later = self.post("Later", published_at=timezone.now() + timedelta(days=1))
        live = self.post("Live")
        slugs = [p["slug"] for p in self.client.get("/api/news/").json()["posts"]]
        self.assertEqual(slugs, [live.slug])
        self.assertEqual(self.client.get(f"/api/news/{draft.slug}/").status_code, 404)
        self.assertEqual(self.client.get(f"/api/news/{later.slug}/").status_code, 404)

    def test_detail_has_the_full_body(self):
        post = self.post()
        body = self.client.get(f"/api/news/{post.slug}/").json()
        self.assertEqual(body["body"], "One.\n\nTwo.")
        self.assertEqual(body["title"], "Cup draw")
        self.assertEqual(self.client.get("/api/news/nope/").status_code, 404)

    def test_publishing_sets_the_date_and_slugs_are_unique(self):
        a, b = self.post("Same title"), self.post("Same title")
        self.assertIsNotNone(a.published_at)
        self.assertEqual((a.slug, b.slug), ("same-title", "same-title-2"))
        draft = self.post("Not yet", is_published=False)
        self.assertIsNone(draft.published_at)

    def test_limit_is_respected_and_bad_values_fall_back(self):
        for i in range(5):
            self.post(f"Post {i}")
        self.assertEqual(len(self.client.get("/api/news/?limit=2").json()["posts"]), 2)
        self.assertEqual(len(self.client.get("/api/news/?limit=abc").json()["posts"]), 5)
        self.assertEqual(len(self.client.get("/api/news/?limit=0").json()["posts"]), 1)

    def test_news_is_read_only(self):
        self.assertEqual(self.client.post("/api/news/", {}).status_code, 405)


class ContactTests(TestCase):
    def setUp(self):
        cache.clear()

    def send(self, **over):
        data = {"name": "Mary Wanjiru", "email": "mary@example.com", "topic": "club",
                "message": "How do I register my club for the league?"}
        data.update(over)
        return self.client.post("/api/contact/", data, content_type="application/json")

    def test_a_message_is_stored(self):
        response = self.send()
        self.assertEqual(response.status_code, 201)
        saved = ContactMessage.objects.get()
        self.assertEqual((saved.name, saved.email, saved.topic, saved.handled), ("Mary Wanjiru", "mary@example.com", "club", False))

    def test_validation(self):
        for over in ({"name": "  "}, {"email": "nope"}, {"message": "short"}, {"topic": "spam"}, {"message": "x" * 2001}):
            self.assertEqual(self.send(**over).status_code, 400, over)
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_topic_defaults_to_general(self):
        response = self.client.post("/api/contact/", {"name": "A", "email": "a@example.com", "message": "A long enough message."},
                                    content_type="application/json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(ContactMessage.objects.get().topic, "general")

    def test_honeypot_looks_successful_but_stores_nothing(self):
        self.assertEqual(self.send(website="http://spam.test").status_code, 201)
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_throttled_after_five_messages_an_hour(self):
        for _ in range(5):
            self.assertEqual(self.send().status_code, 201)
        self.assertEqual(self.send().status_code, 429)
        self.assertEqual(ContactMessage.objects.count(), 5)

    def test_works_without_a_csrf_token_even_when_logged_in(self):
        from django.contrib.auth import get_user_model
        from django.test import Client

        user = get_user_model().objects.create_user(email="u@example.com", password="pw-for-tests-123")
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(user)
        response = strict.post("/api/contact/", {"name": "A", "email": "a@example.com", "message": "A long enough message."},
                               content_type="application/json")
        self.assertEqual(response.status_code, 201)

    @override_settings(CONTACT_EMAIL="")
    def test_no_email_when_no_inbox_is_set(self):
        self.send()
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(CONTACT_EMAIL="hello@uwanjaos.test")
    def test_email_is_sent_when_an_inbox_is_set(self):
        self.send()
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["hello@uwanjaos.test"])
        self.assertIn("mary@example.com", mail.outbox[0].body)

    def test_contact_is_post_only(self):
        self.assertEqual(self.client.get("/api/contact/").status_code, 405)

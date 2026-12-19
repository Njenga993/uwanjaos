from django.db import models
from django.utils import timezone
from django.utils.text import slugify


class NewsPost(models.Model):
    """A news item written in the Django admin and shown on /news."""

    title = models.CharField(max_length=140)
    slug = models.SlugField(max_length=160, unique=True, blank=True)
    summary = models.CharField(max_length=280, help_text="One or two sentences shown in the list.")
    body = models.TextField(help_text="Plain text. Leave a blank line between paragraphs.")
    is_published = models.BooleanField(default=False)
    published_at = models.DateTimeField(
        null=True, blank=True,
        help_text="Leave empty to publish now. A future date schedules the post.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-published_at", "-id"]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:150] or "post"
            slug, n = base, 2
            while NewsPost.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{n}"
                n += 1
            self.slug = slug
        if self.is_published and self.published_at is None:
            self.published_at = timezone.now()
        super().save(*args, **kwargs)

    @classmethod
    def live(cls):
        """Posts the public can see: published, and not scheduled for later."""
        return cls.objects.filter(is_published=True, published_at__lte=timezone.now())


class ContactMessage(models.Model):
    class Topic(models.TextChoices):
        GENERAL = "general", "General question"
        CLUB = "club", "Help for a club"
        ORGANISER = "organiser", "Running a competition"
        PROBLEM = "problem", "Report a problem"
        PARTNER = "partner", "Partnership or media"

    name = models.CharField(max_length=80)
    email = models.EmailField()
    topic = models.CharField(max_length=20, choices=Topic.choices, default=Topic.GENERAL)
    message = models.TextField()
    handled = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name}: {self.get_topic_display()}"

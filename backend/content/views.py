from django.conf import settings
from django.core.mail import send_mail
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from .models import ContactMessage, NewsPost

DEFAULT_LIMIT = 12
MAX_LIMIT = 50


def _card(post):
    return {
        "slug": post.slug,
        "title": post.title,
        "summary": post.summary,
        "published_at": post.published_at,
    }


class NewsListView(APIView):
    """Latest published posts, newest first. `?limit=` (default 12, max 50)."""

    permission_classes = [AllowAny]

    def get(self, request):
        try:
            limit = int(request.query_params.get("limit", DEFAULT_LIMIT))
        except ValueError:
            limit = DEFAULT_LIMIT
        limit = max(1, min(limit, MAX_LIMIT))
        return Response({"posts": [_card(p) for p in NewsPost.live()[:limit]]})


class NewsDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, slug):
        post = get_object_or_404(NewsPost.live(), slug=slug)
        return Response({**_card(post), "body": post.body})


class ContactInput(serializers.Serializer):
    name = serializers.CharField(max_length=80)
    email = serializers.EmailField()
    topic = serializers.ChoiceField(choices=ContactMessage.Topic.choices, default=ContactMessage.Topic.GENERAL)
    message = serializers.CharField(min_length=10, max_length=2000)
    website = serializers.CharField(required=False, allow_blank=True, default="")  # honeypot

    def validate_name(self, value):
        value = " ".join(value.split())
        if not value:
            raise serializers.ValidationError("Enter your name.")
        return value

    def validate_message(self, value):
        value = value.strip()
        if len(value) < 10:
            raise serializers.ValidationError("Please write a little more (at least 10 characters).")
        return value


class ContactThrottle(AnonRateThrottle):
    scope = "contact"
    rate = "5/hour"


class ContactView(APIView):
    """Public contact form. Messages are stored and read in the Django admin."""

    permission_classes = [AllowAny]
    authentication_classes = []  # a public form needs no session (and so no CSRF token)
    throttle_classes = [ContactThrottle]

    def post(self, request):
        serializer = ContactInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # Bots fill every field. Pretend it worked, store nothing.
        if data["website"]:
            return Response({"sent": True}, status=status.HTTP_201_CREATED)

        message = ContactMessage.objects.create(
            name=data["name"], email=data["email"], topic=data["topic"], message=data["message"]
        )

        inbox = getattr(settings, "CONTACT_EMAIL", "")
        if inbox:
            send_mail(
                subject=f"[UwanjaOS] {message.get_topic_display()} from {message.name}",
                message=f"From: {message.name} <{message.email}>\n\n{message.message}",
                from_email=None,
                recipient_list=[inbox],
                fail_silently=True,
            )
        return Response({"sent": True}, status=status.HTTP_201_CREATED)

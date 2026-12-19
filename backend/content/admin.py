from django.contrib import admin

from .models import ContactMessage, NewsPost


@admin.register(NewsPost)
class NewsPostAdmin(admin.ModelAdmin):
    list_display = ("title", "is_published", "published_at", "updated_at")
    list_filter = ("is_published",)
    search_fields = ("title", "summary", "body")
    prepopulated_fields = {"slug": ("title",)}
    actions = ["publish_now", "unpublish"]

    @admin.action(description="Publish selected posts now")
    def publish_now(self, request, queryset):
        from django.utils import timezone

        for post in queryset:
            post.is_published = True
            if post.published_at is None or post.published_at > timezone.now():
                post.published_at = timezone.now()
            post.save()

    @admin.action(description="Unpublish selected posts")
    def unpublish(self, request, queryset):
        queryset.update(is_published=False)


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("created_at", "name", "email", "topic", "handled")
    list_filter = ("handled", "topic")
    search_fields = ("name", "email", "message")
    readonly_fields = ("name", "email", "topic", "message", "created_at")
    actions = ["mark_handled"]

    def has_add_permission(self, request):
        return False

    @admin.action(description="Mark selected messages as handled")
    def mark_handled(self, request, queryset):
        queryset.update(handled=True)

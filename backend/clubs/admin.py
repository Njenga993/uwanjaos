from django.contrib import admin

from .models import Club, Team


@admin.register(Club)
class ClubAdmin(admin.ModelAdmin):
    list_display = ("name", "county", "home_venue", "is_verified")
    list_filter = ("is_verified", "county")
    search_fields = ("name",)
    actions = ["mark_verified"]

    @admin.action(description="Mark selected clubs as verified")
    def mark_verified(self, request, queryset):
        updated = queryset.update(is_verified=True)
        self.message_user(request, f"{updated} club(s) marked as verified.")


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ("club", "competition", "status")
    list_filter = ("competition", "status")
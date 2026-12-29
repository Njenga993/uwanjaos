from django.contrib import admin

from core.csv_export import ExportCsvMixin

from .models import Club, Player, PlayerRegistration, Team


@admin.register(Club)
class ClubAdmin(ExportCsvMixin, admin.ModelAdmin):
    list_display = ("name", "county", "home_venue", "is_verified")
    list_filter = ("is_verified", "county")
    search_fields = ("name",)
    csv_fields = ("name", "county", "home_venue", "is_verified")
    actions = ["mark_verified", "export_csv"]

    @admin.action(description="Mark selected clubs as verified")
    def mark_verified(self, request, queryset):
        updated = queryset.update(is_verified=True)
        self.message_user(request, f"{updated} club(s) marked as verified.")


@admin.register(Team)
class TeamAdmin(ExportCsvMixin, admin.ModelAdmin):
    list_display = ("club", "competition", "status")
    list_filter = ("competition", "status")
    csv_fields = ("club__name", "competition__name", "status")
    actions = ["export_csv"]


@admin.register(Player)
class PlayerAdmin(ExportCsvMixin, admin.ModelAdmin):
    """Players, for looking up and exporting. Registrations are handled in the club portal."""

    list_display = ("full_name", "club", "position", "date_of_birth")
    list_filter = ("position", "id_type", "club__county")
    search_fields = ("first_name", "last_name", "id_number", "club__name")
    raw_id_fields = ("club",)
    csv_fields = ("first_name", "last_name", "club__name", "position", "date_of_birth", "id_type", "id_number", "phone")
    actions = ["export_csv"]


@admin.register(PlayerRegistration)
class PlayerRegistrationAdmin(ExportCsvMixin, admin.ModelAdmin):
    list_display = ("player", "team", "status", "card_number", "reviewed_at")
    list_filter = ("status", "team__competition")
    search_fields = ("player__first_name", "player__last_name", "card_number")
    raw_id_fields = ("player", "team")
    csv_fields = ("player__first_name", "player__last_name", "team__club__name", "team__competition__name", "status", "card_number")
    actions = ["export_csv"]

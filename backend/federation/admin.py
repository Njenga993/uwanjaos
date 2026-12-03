from datetime import timedelta

from django.contrib import admin, messages

from matches.services import generate_fixtures

from .models import AdminUnit, Competition, League, Season


@admin.register(Competition)
class CompetitionAdmin(admin.ModelAdmin):
    list_display = ("name", "organisation", "format", "starts_on", "entry_fee_cents", "entries_open")
    list_filter = ("organisation", "format")
    actions = ["generate_fixtures_action"]

    @admin.action(description="Generate fixtures (double round-robin)")
    def generate_fixtures_action(self, request, queryset):
        for competition in queryset:
            start = competition.starts_on
            if start is None:
                self.message_user(
                    request,
                    f"{competition}: set a start date first.",
                    level=messages.ERROR,
                )
                continue
            # move forward to the next Saturday (weekday 5), or stay if already one
            first_saturday = start + timedelta(days=(5 - start.weekday()) % 7)
            try:
                count = generate_fixtures(competition, first_saturday)
            except ValueError as error:
                self.message_user(
                    request, f"{competition}: {error}", level=messages.ERROR
                )
            else:
                self.message_user(
                    request,
                    f"{competition}: created {count} fixtures.",
                    level=messages.SUCCESS,
                )


@admin.register(AdminUnit)
class AdminUnitAdmin(admin.ModelAdmin):
    list_display = ("name", "level", "parent", "organisation")
    list_filter = ("organisation", "level")


@admin.register(League)
class LeagueAdmin(admin.ModelAdmin):
    list_display = ("name", "organisation", "admin_unit")
    list_filter = ("organisation",)


admin.site.register(Season)
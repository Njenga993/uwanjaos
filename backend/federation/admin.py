from datetime import timedelta

from django.contrib import admin, messages

from matches.services import generate_fixtures

from .models import AdminUnit, Competition, League, Season


@admin.register(Competition)
class CompetitionAdmin(admin.ModelAdmin):
    list_display = ("name", "season")
    actions = ["generate_fixtures_action"]

    @admin.action(description="Generate fixtures (double round-robin)")
    def generate_fixtures_action(self, request, queryset):
        for competition in queryset:
            start = competition.season.start_date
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


admin.site.register(AdminUnit)
admin.site.register(League)
admin.site.register(Season)
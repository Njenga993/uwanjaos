from django.contrib import admin

from .models import Fixture


@admin.register(Fixture)
class FixtureAdmin(admin.ModelAdmin):
    list_display = (
        "round_number",
        "home_team",
        "home_goals",
        "away_goals",
        "away_team",
        "kickoff",
        "status",
    )
    list_editable = ("home_goals", "away_goals")
    list_filter = ("competition", "round_number", "status")
    ordering = ("round_number", "id")
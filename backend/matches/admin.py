from django.contrib import admin

from core.csv_export import ExportCsvMixin

from .models import Fixture


@admin.register(Fixture)
class FixtureAdmin(ExportCsvMixin, admin.ModelAdmin):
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
    csv_fields = (
        "competition__name", "round_number", "stage", "group", "home_team__club__name",
        "home_goals", "away_goals", "away_team__club__name", "kickoff", "venue", "status",
    )
    actions = ["export_csv"]
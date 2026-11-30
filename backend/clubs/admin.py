from django.contrib import admin

from .models import Club, Team


@admin.register(Club)
class ClubAdmin(admin.ModelAdmin):
    list_display = ("name", "county", "home_venue")
    search_fields = ("name",)


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ("club", "competition", "status")
    list_filter = ("competition", "status")
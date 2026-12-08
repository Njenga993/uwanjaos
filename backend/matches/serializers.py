from rest_framework import serializers

from .models import Fixture


class FixtureSerializer(serializers.ModelSerializer):
    home_team = serializers.CharField(source="home_team.club.name")
    away_team = serializers.CharField(source="away_team.club.name")

    class Meta:
        model = Fixture
        fields = [
            "id",
            "round_number",
            "home_team",
            "away_team",
            "kickoff",
            "venue",
            "status",
            "home_goals",
            "away_goals",
            "stage",
            "home_pens",
            "away_pens"
        ]
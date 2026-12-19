from rest_framework import serializers

from .models import Fixture


class FixtureSerializer(serializers.ModelSerializer):
    home_team = serializers.CharField(source="home_team.club.name")
    away_team = serializers.CharField(source="away_team.club.name")
    # Public: who is officiating (names and seats only) and whether the match
    # was abandoned. The abandonment reason stays with the organisers.
    home_team_id = serializers.IntegerField(read_only=True)
    away_team_id = serializers.IntegerField(read_only=True)
    competition_id = serializers.IntegerField(read_only=True)
    home_crest = serializers.SerializerMethodField()
    away_crest = serializers.SerializerMethodField()
    officials = serializers.SerializerMethodField()
    abandonment = serializers.SerializerMethodField()

    class Meta:
        model = Fixture
        fields = ["id","round_number","home_team","away_team","kickoff","venue","status","home_goals","away_goals","stage","group","home_pens","away_pens","walkover","officials","abandonment","home_team_id","away_team_id","competition_id","home_crest","away_crest"]

    def get_home_crest(self, fixture):
        return fixture.home_team.club.crest_url

    def get_away_crest(self, fixture):
        return fixture.away_team.club.crest_url

    def get_officials(self, fixture):
        from officials.services import officials_body

        return officials_body(fixture)

    def get_abandonment(self, fixture):
        from officials.services import abandonment_body

        return abandonment_body(fixture)

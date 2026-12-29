from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q

class Fixture(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        PLAYED = "played", "Played"
        POSTPONED = "postponed", "Postponed"
    competition = models.ForeignKey("federation.Competition", on_delete=models.CASCADE, related_name="fixtures")
    round_number = models.PositiveIntegerField()
    home_team = models.ForeignKey("clubs.Team", on_delete=models.PROTECT, related_name="home_fixtures")
    away_team = models.ForeignKey("clubs.Team", on_delete=models.PROTECT, related_name="away_fixtures")
    kickoff = models.DateTimeField(null=True, blank=True)
    venue = models.CharField(max_length=150, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SCHEDULED)
    home_goals = models.PositiveIntegerField(null=True, blank=True)
    away_goals = models.PositiveIntegerField(null=True, blank=True)
    # Knockout cups only: the round's name ("Final") and the shoot-out score
    # when the match finished level.
    stage = models.CharField(max_length=40, blank=True)
    # Groups-then-knockout only: which group a group-stage match belongs to
    # ("Group A"). Knockout matches have a stage and no group.
    group = models.CharField(max_length=20, blank=True)
    home_pens = models.PositiveIntegerField(null=True, blank=True)
    away_pens = models.PositiveIntegerField(null=True, blank=True)
    # Walkover: the other team did not show up. The team named here is awarded
    # a 2-0 win (so 3 points and 2 goals in the tables). Empty for normal matches.
    walkover = models.CharField(max_length=4, blank=True, choices=[("home", "Home"), ("away", "Away")])
    class Meta:
        ordering = ["round_number", "kickoff"]
        constraints = [
            models.CheckConstraint(condition=~Q(home_team=F("away_team")), name="home_and_away_teams_differ"),
            models.CheckConstraint(condition=(Q(status="played", home_goals__isnull=False, away_goals__isnull=False) | (~Q(status="played") & Q(home_goals__isnull=True, away_goals__isnull=True))), name="played_iff_score_recorded"),
            models.CheckConstraint(condition=(Q(home_pens__isnull=True, away_pens__isnull=True) | (Q(home_pens__isnull=False, away_pens__isnull=False, status="played", home_goals=F("away_goals")) & ~Q(home_pens=F("away_pens")))), name="shootout_only_after_a_level_match_with_a_winner"),
        ]
    def save(self, *args, **kwargs):
        if self.home_goals is not None and self.away_goals is not None:
            self.status = self.Status.PLAYED
        elif self.status == self.Status.PLAYED:
            self.status = self.Status.SCHEDULED
        # A shoot-out only exists for a level, played match.
        if self.home_goals is None or self.away_goals is None or self.home_goals != self.away_goals:
            self.home_pens = self.away_pens = None
        # A walkover only exists for a played match.
        if self.status != self.Status.PLAYED:
            self.walkover = ""
        super().save(*args, **kwargs)


class MatchEvent(models.Model):
    """One thing that happened in a match. Goals decide the score (see matches.events)."""

    class Kind(models.TextChoices):
        GOAL = "goal", "Goal"
        OWN_GOAL = "own_goal", "Own goal"
        YELLOW = "yellow", "Yellow card"
        RED = "red", "Red card"
        SUB = "sub", "Substitution"

    GOAL_KINDS = ("goal", "own_goal")  # these change the score

    fixture = models.ForeignKey(Fixture, on_delete=models.CASCADE, related_name="events")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    minute = models.PositiveSmallIntegerField()
    # The player concerned: scorer, booked player, or the player going OFF.
    member = models.ForeignKey("clubs.SquadMember", on_delete=models.PROTECT, related_name="events")
    # Goal: who assisted. Substitution: the player coming ON. Otherwise empty.
    related = models.ForeignKey(
        "clubs.SquadMember", null=True, blank=True, on_delete=models.PROTECT, related_name="related_events"
    )
    created_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    # Match-day mode: an id made on the recorder's phone. Sending the same event
    # twice (a retry after a weak signal) therefore never records it twice.
    client_id = models.CharField(max_length=40, blank=True, default="")

    class Meta:
        ordering = ["minute", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["fixture", "client_id"],
                condition=~Q(client_id=""),
                name="uniq_event_client_id_per_fixture",
            ),
            models.CheckConstraint(
                condition=Q(minute__gte=1, minute__lte=130), name="event_minute_between_1_and_130"
            ),
        ]


class Lineup(models.Model):
    """
    The team sheet one team hands in for one match: a formation, eleven
    starters placed on it, and the bench. A draft is only visible to the club;
    once published it shows on the public match page.
    """

    fixture = models.ForeignKey(Fixture, on_delete=models.CASCADE, related_name="lineups")
    team = models.ForeignKey("clubs.Team", on_delete=models.CASCADE, related_name="lineups")
    formation = models.CharField(max_length=10)
    published = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["fixture", "team"], name="one_lineup_per_team_per_match"),
        ]


class LineupEntry(models.Model):
    """A player in a lineup: a starter in pitch slot 0-10 (0 = goalkeeper), or on the bench."""

    lineup = models.ForeignKey(Lineup, on_delete=models.CASCADE, related_name="entries")
    member = models.ForeignKey("clubs.SquadMember", on_delete=models.CASCADE, related_name="lineup_entries")
    slot = models.PositiveSmallIntegerField(null=True, blank=True)  # None = substitute
    bench_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["slot", "bench_order", "id"]
        constraints = [
            models.UniqueConstraint(fields=["lineup", "member"], name="player_once_per_lineup"),
            models.UniqueConstraint(
                fields=["lineup", "slot"],
                condition=models.Q(slot__isnull=False),
                name="one_player_per_pitch_slot",
            ),
            models.CheckConstraint(
                condition=models.Q(slot__isnull=True) | models.Q(slot__lte=10),
                name="pitch_slot_0_to_10",
            ),
        ]

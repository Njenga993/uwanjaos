from datetime import date

from .models import Player, PlayerRegistration
from .squad_views import MAX_SQUAD
from .test_player_api import PlayerCase


class PlayerCapTests(PlayerCase):
    def fill(self, team, count, status="pending"):
        """Put `count` registered players straight into the database."""
        regs = []
        self.seq = getattr(self, "seq", 0)
        for _ in range(count):
            self.seq += 1
            i = self.seq
            player = Player.objects.create(
                club=team.club, first_name="P", last_name=f"Filler{team.id}-{i}", date_of_birth=date(2000, 1, 1),
                id_type="national_id", id_number=f"9{team.id:03d}{i:04d}", photo="x.png",
            )
            regs.append(PlayerRegistration.objects.create(
                player=player, team=team, status=status,
                card_number="C" if status == "approved" else "",
            ))
        return regs

    def test_the_31st_player_is_refused(self):
        self.fill(self.team_a, MAX_SQUAD)
        response = self.register(self.add_player()["id"], self.team_a)
        self.assertEqual(response.status_code, 400)
        self.assertIn(str(MAX_SQUAD), response.json()["detail"] if "detail" in response.json() else str(response.json()))
        self.assertEqual(PlayerRegistration.objects.filter(team=self.team_a).count(), MAX_SQUAD)

    def test_the_30th_player_is_accepted(self):
        self.fill(self.team_a, MAX_SQUAD - 1)
        self.assertEqual(self.register(self.add_player()["id"], self.team_a).status_code, 201)

    def test_approved_players_count_too(self):
        self.fill(self.team_a, MAX_SQUAD, status="approved")
        self.assertEqual(self.register(self.add_player()["id"], self.team_a).status_code, 400)

    def test_rejected_and_withdrawn_do_not_count(self):
        self.fill(self.team_a, MAX_SQUAD - 1)
        self.fill(self.team_a, 3, status="rejected")
        for i, reg in enumerate(self.fill(self.team_a, 2, status="pending")):
            reg.status = "withdrawn"
            reg.save()
        self.assertEqual(self.register(self.add_player()["id"], self.team_a).status_code, 201)

    def test_withdrawing_frees_a_place(self):
        regs = self.fill(self.team_a, MAX_SQUAD)
        player = self.add_player()
        self.assertEqual(self.register(player["id"], self.team_a).status_code, 400)
        regs[0].status = "withdrawn"
        regs[0].save()
        self.assertEqual(self.register(player["id"], self.team_a).status_code, 201)

    def test_retry_after_rejection_also_needs_a_free_place(self):
        player = self.add_player()
        reg = self.register(player["id"], self.team_a).json()
        self.review(reg["id"], "rejected", note="Blurry")
        self.fill(self.team_a, MAX_SQUAD)
        self.assertEqual(self.register(player["id"], self.team_a).status_code, 400)

    def test_already_registered_player_gets_the_duplicate_message_not_the_cap(self):
        player = self.add_player()
        self.register(player["id"], self.team_a)
        self.fill(self.team_a, MAX_SQUAD - 1)  # team now exactly full
        again = self.register(player["id"], self.team_a)
        self.assertEqual(again.status_code, 400)
        self.assertIn("already registered", str(again.json()))

    def test_the_cap_is_per_team(self):
        self.fill(self.team_a, MAX_SQUAD)
        player = self.add_player(club=self.club_b)
        self.assertEqual(self.register(player["id"], self.team_b, club=self.club_b).status_code, 201)

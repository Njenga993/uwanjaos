from datetime import timedelta
from unittest import mock

from django.utils import timezone

from accounts.models import Membership

from .models import Payment
from .services import balance_cents, fee_summary, is_overdue, min_deposit_cents, paid_cents
from .test_payments_api import PaymentCase, callback_body

Role = Membership.Role


class InstalmentCase(PaymentCase):
    """A KES 500 entry fee that can be paid in parts (50% deposit, balance due in a week)."""

    def setUp(self):
        super().setUp()
        self.competition.allow_instalments = True
        self.competition.min_deposit_percent = 50
        self.competition.balance_due_on = timezone.localdate() + timedelta(days=7)
        self.competition.save()

    def push(self, amount, phone="0712345678", checkout="ws_CO_1"):
        """Ask to pay `amount` KES (None = say nothing) with Safaricom mocked."""
        body = {"phone": phone}
        if amount is not None:
            body["amount_kes"] = amount
        with mock.patch("payments.daraja.stk_push", return_value=("mer", checkout)) as push:
            response = self.call("post", self.pay_url(), self.manager, body)
        return response, push

    def settle(self, checkout, amount):
        """Safaricom reports `amount` KES paid for this prompt."""
        self.callback(callback_body(checkout, amount=amount, receipt=f"R{checkout}"))

    def body(self):
        return self.call("get", self.pay_url(), self.manager).json()


class DepositTests(InstalmentCase):
    def test_the_smallest_deposit_is_the_percentage_of_the_fee(self):
        self.assertEqual(min_deposit_cents(self.competition), 25000)
        self.assertEqual(self.body()["min_payment_kes"], 250)

    def test_deposit_rounds_up_to_a_whole_shilling(self):
        self.competition.entry_fee_cents = 50100
        self.competition.min_deposit_percent = 50
        self.assertEqual(min_deposit_cents(self.competition), 25100)  # 250.5 -> 251

    def test_a_deposit_below_the_minimum_is_refused(self):
        response, push = self.push(100)
        self.assertEqual(response.status_code, 400)
        self.assertIn("smallest deposit is KES 250", response.json()["detail"])
        push.assert_not_called()
        self.assertFalse(Payment.objects.exists())

    def test_the_deposit_is_what_gets_asked_of_the_phone(self):
        response, push = self.push(250)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(push.call_args.args[:2], ("254712345678", 250))
        self.assertEqual(Payment.objects.get().amount_cents, 25000)

    def test_paying_more_than_is_owed_is_refused(self):
        response, push = self.push(501)
        self.assertEqual(response.status_code, 400)
        push.assert_not_called()

    def test_no_amount_means_pay_the_whole_balance(self):
        response, push = self.push(None)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(push.call_args.args[:2], ("254712345678", 500))

    def test_odd_amounts_are_refused(self):
        for bad in ("abc", 250.5, True, -5, 0):
            response, push = self.push(bad)
            self.assertEqual(response.status_code, 400, bad)
            push.assert_not_called()

    def test_a_number_sent_as_text_is_accepted(self):
        self.assertEqual(self.push("300")[0].status_code, 201)


class BalanceTests(InstalmentCase):
    def test_a_part_payment_leaves_a_balance(self):
        self.push(250)
        self.assertEqual(self.body()["payment_status"], "pending")
        self.settle("ws_CO_1", 250)
        body = self.body()
        self.assertEqual(body["payment_status"], "part_paid")
        self.assertEqual((body["fee_kes"], body["paid_kes"], body["balance_kes"]), (500, 250, 250))
        self.assertEqual(paid_cents(self.team), 25000)
        self.assertEqual(balance_cents(self.team), 25000)

    def test_after_the_deposit_top_ups_can_be_small_but_not_tiny(self):
        self.push(250)
        self.settle("ws_CO_1", 250)
        self.assertEqual(self.body()["min_payment_kes"], 50)
        response, _ = self.push(40, checkout="ws_CO_2")
        self.assertEqual(response.status_code, 400)
        self.assertIn("smallest payment is KES 50", response.json()["detail"])

    def test_the_last_bit_can_be_less_than_the_usual_minimum(self):
        self.push(460)
        self.settle("ws_CO_1", 460)
        self.assertEqual(self.body()["min_payment_kes"], 40)  # only KES 40 left
        Payment.objects.update(created_at=timezone.now() - timedelta(minutes=5))
        self.assertEqual(self.push(40, checkout="ws_CO_2")[0].status_code, 201)

    def test_cannot_pay_more_than_the_balance(self):
        self.push(250)
        self.settle("ws_CO_1", 250)
        Payment.objects.update(created_at=timezone.now() - timedelta(minutes=5))
        response, _ = self.push(300, checkout="ws_CO_2")
        self.assertEqual(response.status_code, 400)
        self.assertIn("balance of KES 250", response.json()["detail"])

    def test_two_payments_add_up_to_paid(self):
        self.push(250)
        self.settle("ws_CO_1", 250)
        Payment.objects.update(created_at=timezone.now() - timedelta(minutes=5))
        self.assertEqual(self.push(250, checkout="ws_CO_2")[0].status_code, 201)
        self.settle("ws_CO_2", 250)
        self.assertEqual(self.body()["payment_status"], "paid")
        self.assertEqual(balance_cents(self.team), 0)
        self.assertEqual(self.push(None, checkout="ws_CO_3")[0].status_code, 409)  # nothing left to pay

    def test_a_paying_the_full_fee_at_once_still_works(self):
        self.push(500)
        self.settle("ws_CO_1", 500)
        self.assertEqual(self.body()["payment_status"], "paid")

    def test_a_failed_attempt_is_not_money(self):
        self.push(250)
        self.callback(callback_body("ws_CO_1", code=1032))
        self.assertEqual(self.body()["payment_status"], "unpaid")
        self.assertEqual(paid_cents(self.team), 0)

    def test_an_amount_that_does_not_match_the_request_is_not_counted(self):
        self.push(250)
        self.settle("ws_CO_1", 100)
        self.assertEqual(Payment.objects.get().status, "failed")
        self.assertEqual(paid_cents(self.team), 0)

    def test_the_entry_list_shows_the_money(self):
        self.push(250)
        self.settle("ws_CO_1", 250)
        entries = self.call("get", f"/api/clubs/{self.team.club_id}/", self.manager).json()["entries"]
        entry = next(e for e in entries if e["id"] == self.team.id)
        self.assertEqual(entry["payment_status"], "part_paid")
        self.assertEqual(entry["fee"]["balance_cents"], 25000)
        self.assertFalse(entry["can_withdraw"])  # money has been paid

    def test_the_organiser_sees_who_owes_what(self):
        self.push(250)
        self.settle("ws_CO_1", 250)
        body = self.call("get", f"/api/manage/competitions/{self.competition.id}/", self.owner()).json()
        row = next(t for t in body["teams"] if t["id"] == self.team.id)
        self.assertEqual(row["payment_status"], "part_paid")
        self.assertEqual((row["fee"]["paid_cents"], row["fee"]["balance_cents"]), (25000, 25000))


class WithoutInstalmentsTests(PaymentCase):
    def test_a_competition_without_instalments_takes_the_whole_fee(self):
        with mock.patch("payments.daraja.stk_push", return_value=("m", "c")) as push:
            response = self.call("post", self.pay_url(), self.manager, {"phone": "0712345678", "amount_kes": 200})
        self.assertEqual(response.status_code, 400)
        push.assert_not_called()

    def test_saying_the_full_fee_is_fine(self):
        with mock.patch("payments.daraja.stk_push", return_value=("m", "c")) as push:
            response = self.call("post", self.pay_url(), self.manager, {"phone": "0712345678", "amount_kes": 500})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(push.call_args.args[:2], ("254712345678", 500))

    def test_never_overdue_without_instalments(self):
        self.assertFalse(is_overdue(self.team))


class OverdueTests(InstalmentCase):
    def set_due(self, days_from_today):
        self.competition.balance_due_on = timezone.localdate() + timedelta(days=days_from_today)
        self.competition.save()

    def test_not_overdue_before_the_date_or_on_it(self):
        self.push(250)
        self.settle("ws_CO_1", 250)
        self.assertFalse(self.body()["overdue"])
        self.set_due(0)
        self.assertFalse(self.body()["overdue"])

    def test_overdue_the_day_after(self):
        self.push(250)
        self.settle("ws_CO_1", 250)
        self.set_due(-1)
        body = self.body()
        self.assertTrue(body["overdue"])
        self.assertTrue(fee_summary(self.team)["overdue"])

    def test_an_entry_with_nothing_paid_is_overdue_too(self):
        self.set_due(-1)
        self.assertTrue(self.body()["overdue"])

    def test_not_overdue_once_everything_is_paid(self):
        self.push(500)
        self.settle("ws_CO_1", 500)
        self.set_due(-10)
        self.assertFalse(self.body()["overdue"])


class SettingsTests(InstalmentCase):
    def patch(self, **fields):
        return self.call("patch", f"/api/manage/competitions/{self.competition.id}/", self.owner(), fields)

    def test_the_settings_are_readable_and_changeable_even_after_clubs_entered(self):
        response = self.patch(min_deposit_percent=30, lock_lineups_when_overdue=True)
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual((body["min_deposit_percent"], body["lock_lineups_when_overdue"]), (30, True))
        self.assertTrue(body["allow_instalments"])
        self.assertEqual(min_deposit_cents(type(self.competition).objects.get(pk=self.competition.pk)), 15000)

    def test_instalments_need_a_due_date(self):
        self.assertEqual(self.patch(balance_due_on=None).status_code, 400)

    def test_the_deposit_must_be_between_1_and_99_percent(self):
        for bad in (0, 100, -5):
            self.assertEqual(self.patch(min_deposit_percent=bad).status_code, 400, bad)

    def create(self, **fields):
        body = {"name": "Instalment Cup", "season": self.gilgil_cup.season_id, "entry_fee_cents": 100000}
        body.update(fields)
        return self.call("post", "/api/organisations/fkf-kenya/competitions/", self.owner(), body)

    def test_a_new_competition_can_allow_instalments(self):
        response = self.create(allow_instalments=True, min_deposit_percent=40, balance_due_on="2027-03-20",
                               lock_lineups_when_overdue=True)
        self.assertEqual(response.status_code, 201, response.content)
        body = response.json()
        self.assertEqual((body["allow_instalments"], body["min_deposit_percent"], body["balance_due_on"]),
                         (True, 40, "2027-03-20"))
        self.assertTrue(body["lock_lineups_when_overdue"])

    def test_a_new_competition_has_no_instalments_by_default(self):
        body = self.create().json()
        self.assertEqual((body["allow_instalments"], body["min_deposit_percent"], body["balance_due_on"]),
                         (False, 50, None))

    def test_a_free_competition_cannot_have_instalments(self):
        response = self.create(entry_fee_cents=0, allow_instalments=True, balance_due_on="2027-03-20")
        self.assertEqual(response.status_code, 400)

    def test_creating_with_instalments_needs_a_due_date(self):
        self.assertEqual(self.create(allow_instalments=True).status_code, 400)

    def test_switching_instalments_off_needs_no_date(self):
        self.assertEqual(self.patch(allow_instalments=False, balance_due_on=None).status_code, 200)


class LineupLockTests(InstalmentCase):
    def setUp(self):
        super().setUp()
        self.coach = self.grant("coach@x.test", Role.COACH, club=self.team.club)

    def lineup_url(self):
        return f"/api/clubs/{self.team.club_id}/entries/{self.team.id}/lineups/{self.match.id}/"

    def save_lineup(self):
        return self.call("put", self.lineup_url(), self.coach, {})

    def make_overdue(self, lock=True):
        self.competition.lock_lineups_when_overdue = lock
        self.competition.balance_due_on = timezone.localdate() - timedelta(days=1)
        self.competition.save()

    def test_an_overdue_club_cannot_save_a_lineup_when_the_lock_is_on(self):
        self.make_overdue(lock=True)
        response = self.save_lineup()
        self.assertEqual(response.status_code, 409, response.content)
        self.assertIn("balance of KES 500", response.json()["detail"])

    def test_the_lock_is_off_by_default(self):
        self.make_overdue(lock=False)
        self.assertNotEqual(self.save_lineup().status_code, 409)

    def test_a_club_that_has_paid_is_not_locked(self):
        self.push(500)
        self.settle("ws_CO_1", 500)
        self.make_overdue(lock=True)
        self.assertNotEqual(self.save_lineup().status_code, 409)

    def test_the_lineups_list_says_when_locked(self):
        self.make_overdue(lock=True)
        url = f"/api/clubs/{self.team.club_id}/entries/{self.team.id}/lineups/"
        body = self.call("get", url, self.coach).json()
        self.assertTrue(body["lineups_locked_for_fee"])
        self.assertEqual(body["fee_balance_kes"], 500)

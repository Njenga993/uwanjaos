import os
from unittest import mock

from accounts.models import Membership
from clubs.models import Team
from federation.test_events_api import EventsCase

from . import daraja
from .models import Payment

Role = Membership.Role
ENV = {
    "MPESA_MODE": "sandbox", "MPESA_CONSUMER_KEY": "k", "MPESA_CONSUMER_SECRET": "s",
    "MPESA_SHORTCODE": "174379", "MPESA_PASSKEY": "pk",
    "MPESA_CALLBACK_BASE_URL": "https://example.test", "MPESA_CALLBACK_TOKEN": "tok123",
}


def callback_body(checkout_id, code=0, amount=500, receipt="QWE123"):
    body = {"MerchantRequestID": "m", "CheckoutRequestID": checkout_id, "ResultCode": code,
            "ResultDesc": "ok" if code == 0 else "Request cancelled by user"}
    if code == 0:
        body["CallbackMetadata"] = {"Item": [
            {"Name": "Amount", "Value": amount}, {"Name": "MpesaReceiptNumber", "Value": receipt},
            {"Name": "PhoneNumber", "Value": 254712345678}]}
    return {"Body": {"stkCallback": body}}


class PaymentCase(EventsCase):
    def setUp(self):
        super().setUp()
        patcher = mock.patch.dict(os.environ, ENV)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.competition.entry_fee_cents = 50000   # KES 500
        self.competition.save()
        self.team = self.match.home_team
        self.manager = self.grant("pay@x.test", Role.CLUB_ADMIN, club=self.team.club)

    def pay_url(self, team=None):
        team = team or self.team
        return f"/api/clubs/{team.club_id}/entries/{team.id}/payment/"

    def pay(self, phone="0712345678", user=None, team=None):
        return self.call("post", self.pay_url(team), user or self.manager, {"phone": phone})

    def start(self, checkout="ws_CO_1"):
        with mock.patch("payments.daraja.stk_push", return_value=("mer1", checkout)):
            response = self.pay()
        self.assertEqual(response.status_code, 201, response.content)
        return Payment.objects.get()

    def callback(self, body, token="tok123"):
        self.client.logout()
        return self.client.post(f"/api/mpesa/callback/{token}/", body, content_type="application/json")


class PhoneTests(PaymentCase):
    def test_normalise(self):
        for raw, want in [("0712345678", "254712345678"), ("+254 712 345 678", "254712345678"),
                          ("254112345678", "254112345678"), ("0112345678", "254112345678")]:
            self.assertEqual(daraja.normalise_phone(raw), want)
        for bad in ["", "123", "0812345678", "07123456789", None, "abcdefghij"]:
            self.assertIsNone(daraja.normalise_phone(bad))


class InitiateTests(PaymentCase):
    def test_push_creates_a_pending_payment(self):
        payment = self.start()
        self.assertEqual((payment.status, payment.phone, payment.amount_cents),
                         ("pending", "254712345678", 50000))
        self.assertEqual(payment.checkout_request_id, "ws_CO_1")
        body = self.call("get", self.pay_url(), self.manager).json()
        self.assertEqual(body["payment_status"], "pending")
        self.assertEqual(body["fee_kes"], 500)

    def test_push_sends_the_right_amount_and_phone(self):
        with mock.patch("payments.daraja.stk_push", return_value=("m", "c")) as push:
            self.pay("0712345678")
        self.assertEqual(push.call_args.args[:2], ("254712345678", 500))

    def test_bad_phone_is_refused(self):
        with mock.patch("payments.daraja.stk_push") as push:
            self.assertEqual(self.pay("12345").status_code, 400)
        push.assert_not_called()

    def test_free_competition_has_nothing_to_pay(self):
        self.competition.entry_fee_cents = 0
        self.competition.save()
        self.assertEqual(self.pay().status_code, 400)
        self.assertEqual(self.call("get", self.pay_url(), self.manager).json()["payment_status"], "free")

    def test_double_tap_is_blocked(self):
        self.start()
        with mock.patch("payments.daraja.stk_push", return_value=("m2", "c2")) as push:
            self.assertEqual(self.pay().status_code, 409)
        push.assert_not_called()

    def test_already_paid_cannot_pay_again(self):
        self.start()
        self.callback(callback_body("ws_CO_1"))
        self.assertEqual(self.pay().status_code, 409)

    def test_safaricom_failure_is_reported_and_nothing_saved(self):
        with mock.patch("payments.daraja.stk_push", side_effect=daraja.DarajaError("down")):
            response = self.pay()
        self.assertEqual(response.status_code, 502)
        self.assertFalse(Payment.objects.exists())

    def test_rejected_entry_cannot_pay(self):
        Team.objects.filter(pk=self.team.pk).update(status="rejected")
        self.assertEqual(self.pay().status_code, 400)

    def test_missing_settings_gives_503(self):
        with mock.patch.dict(os.environ, {"MPESA_CONSUMER_KEY": ""}):
            with mock.patch("payments.config._load_env_file", return_value={}):
                self.assertEqual(self.pay().status_code, 503)


class CallbackTests(PaymentCase):
    def test_success_marks_paid_with_receipt(self):
        payment = self.start()
        self.assertEqual(self.callback(callback_body("ws_CO_1")).status_code, 200)
        payment.refresh_from_db()
        self.assertEqual((payment.status, payment.mpesa_receipt), ("paid", "QWE123"))
        self.assertIsNotNone(payment.paid_at)

    def test_cancelled_and_failed(self):
        payment = self.start()
        self.callback(callback_body("ws_CO_1", code=1032))
        payment.refresh_from_db()
        self.assertEqual(payment.status, "cancelled")
        self.assertEqual(self.call("get", self.pay_url(), self.manager).json()["payment_status"], "unpaid")

    def test_wrong_amount_is_not_accepted_as_paid(self):
        payment = self.start()
        self.callback(callback_body("ws_CO_1", amount=5))
        payment.refresh_from_db()
        self.assertEqual(payment.status, "failed")

    def test_replayed_callback_changes_nothing(self):
        payment = self.start()
        self.callback(callback_body("ws_CO_1"))
        self.callback(callback_body("ws_CO_1", code=1032))
        payment.refresh_from_db()
        self.assertEqual(payment.status, "paid")

    def test_wrong_token_is_404_and_changes_nothing(self):
        payment = self.start()
        self.assertEqual(self.callback(callback_body("ws_CO_1"), token="nope").status_code, 404)
        payment.refresh_from_db()
        self.assertEqual(payment.status, "pending")

    def test_unknown_payment_and_bad_payload_are_harmless(self):
        self.assertEqual(self.callback(callback_body("ghost")).status_code, 200)
        self.assertEqual(self.callback({"nope": 1}).status_code, 400)


class StatusAndPermissionTests(PaymentCase):
    def test_entry_lists_show_payment_status(self):
        self.assertEqual(self.call("get", f"/api/clubs/{self.team.club_id}/", self.manager).json()
                         ["entries"][0]["payment_status"], "unpaid")
        self.start()
        self.callback(callback_body("ws_CO_1"))
        organiser = self.call("get", f"/api/manage/competitions/{self.competition.id}/", self.owner()).json()
        statuses = {t["club"]["id"]: t["payment_status"] for t in organiser["teams"]}
        self.assertEqual(statuses[self.team.club_id], "paid")
        self.assertIn("unpaid", statuses.values())

    def test_coach_cannot_pay_and_strangers_get_404(self):
        coach = self.grant("coach@x.test", Role.COACH, club=self.team.club)
        self.assertEqual(self.pay(user=coach).status_code, 403)
        other = self.fixtures[1].home_team
        self.assertEqual(self.pay(user=self.manager, team=other).status_code, 404)

    def test_simulation_is_off_by_default(self):
        payment = self.start()
        url = f"{self.pay_url()}{payment.id}/simulate/"
        self.assertEqual(self.call("post", url, self.manager, {"success": True}).status_code, 404)

    def test_simulate_mode_full_flow(self):
        with mock.patch.dict(os.environ, {"MPESA_MODE": "simulate"}):
            with mock.patch("payments.daraja.stk_push") as push:
                self.assertEqual(self.pay().status_code, 201)
            push.assert_not_called()
            payment = Payment.objects.get()
            url = f"{self.pay_url()}{payment.id}/simulate/"
            body = self.call("post", url, self.manager, {"success": True}).json()
        self.assertEqual(body["payment_status"], "paid")
        payment.refresh_from_db()
        self.assertTrue(payment.mpesa_receipt.startswith("SIM"))


class WithdrawTests(PaymentCase):
    def setUp(self):
        super().setUp()
        # A competition with no fixtures yet: only then may a club withdraw.
        open_comp = self.cup(4, "Open Cup")
        open_comp.entry_fee_cents = 50000
        open_comp.save()
        self.team = open_comp.teams.first()
        self.manager = self.grant("wd@x.test", Role.CLUB_ADMIN, club=self.team.club)

    def withdraw(self):
        return self.call("delete", f"/api/clubs/{self.team.club_id}/entries/{self.team.id}/", self.manager)

    def test_unpaid_entry_with_a_cancelled_attempt_can_be_withdrawn(self):
        self.start()
        self.callback(callback_body("ws_CO_1", code=1032))
        self.assertEqual(self.withdraw().status_code, 204)
        self.assertFalse(Team.objects.filter(pk=self.team.pk).exists())
        self.assertFalse(Payment.objects.exists())

    def test_paid_entry_cannot_be_withdrawn_and_keeps_its_record(self):
        self.start()
        self.callback(callback_body("ws_CO_1"))
        response = self.withdraw()
        self.assertEqual(response.status_code, 409)
        self.assertIn("paid", response.json()["detail"])
        self.assertTrue(Team.objects.filter(pk=self.team.pk).exists())
        self.assertEqual(Payment.objects.count(), 1)
        entry = self.call("get", f"/api/clubs/{self.team.club_id}/", self.manager).json()["entries"][0]
        self.assertFalse(entry["can_withdraw"])

    def test_cannot_withdraw_while_a_prompt_is_waiting(self):
        self.start()
        self.assertEqual(self.withdraw().status_code, 409)
        self.assertEqual(Payment.objects.count(), 1)

    def test_old_unanswered_prompt_does_not_block_withdrawal(self):
        from datetime import timedelta
        from django.utils import timezone

        payment = self.start()
        Payment.objects.filter(pk=payment.pk).update(created_at=timezone.now() - timedelta(minutes=30))
        self.assertEqual(self.withdraw().status_code, 204)


class CheckStatusTests(PaymentCase):
    def check_url(self, team=None):
        return self.pay_url(team) + "check/"

    def check(self, user=None, team=None):
        return self.call("post", self.check_url(team), user or self.manager, {})

    def test_a_missed_callback_is_settled_by_asking_safaricom(self):
        payment = self.start()
        done = {"success": True, "code": 0, "description": "The service request is processed successfully."}
        with mock.patch("payments.daraja.stk_query", return_value=done) as query:
            response = self.check()
        query.assert_called_once_with("ws_CO_1")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["payment_status"], "paid")
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.PAID)

    def test_a_declined_prompt_is_recorded_as_cancelled(self):
        payment = self.start()
        gone = {"success": False, "code": 1032, "description": "Request cancelled by user"}
        with mock.patch("payments.daraja.stk_query", return_value=gone):
            self.check()
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.CANCELLED)

    def test_still_waiting_for_the_pin_stays_pending(self):
        payment = self.start()
        with mock.patch("payments.daraja.stk_query", return_value=None):
            response = self.check()
        self.assertEqual(response.json()["payment_status"], "pending")
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.PENDING)

    def test_nothing_to_check_makes_no_call_to_safaricom(self):
        with mock.patch("payments.daraja.stk_query") as query:
            response = self.check()
        self.assertEqual(response.status_code, 200)
        query.assert_not_called()

    def test_safaricom_trouble_is_a_502_and_the_payment_waits(self):
        payment = self.start()
        with mock.patch("payments.daraja.stk_query", side_effect=daraja.DarajaError("Safaricom is not answering")):
            response = self.check()
        self.assertEqual(response.status_code, 502)
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.PENDING)

    def test_only_people_who_can_apply_for_the_club_may_check(self):
        self.start()
        coach = self.grant("coach2@x.test", Role.COACH, club=self.team.club)
        other = self.fixtures[1].home_team
        with mock.patch("payments.daraja.stk_query") as query:
            self.assertEqual(self.check(user=coach).status_code, 403)
            self.assertEqual(self.check(team=other).status_code, 404)
        query.assert_not_called()

    def test_missing_settings_gives_503(self):
        self.start()
        with mock.patch.dict(os.environ, {"MPESA_PASSKEY": ""}):
            with mock.patch("payments.config._load_env_file", return_value={}):
                self.assertEqual(self.check().status_code, 503)


class DarajaClientTests(PaymentCase):
    def test_the_query_understands_safaricoms_answers(self):
        with mock.patch("payments.daraja.access_token", return_value="t"):
            with mock.patch("payments.daraja._request", return_value={"ResultCode": "0", "ResultDesc": "ok"}):
                self.assertEqual(daraja.stk_query("c1"), {"success": True, "code": 0, "description": "ok"})
            with mock.patch("payments.daraja._request", return_value={"ResultCode": "1032", "ResultDesc": "cancelled"}):
                self.assertEqual(daraja.stk_query("c1")["code"], 1032)
            busy = daraja.DarajaError("Safaricom refused the request (500). The transaction is being processed")
            with mock.patch("payments.daraja._request", side_effect=busy):
                self.assertIsNone(daraja.stk_query("c1"))
            other = daraja.DarajaError("Safaricom refused the request (400). Bad request")
            with mock.patch("payments.daraja._request", side_effect=other):
                with self.assertRaises(daraja.DarajaError):
                    daraja.stk_query("c1")

    def test_calls_to_safaricom_give_up_before_the_web_server_does(self):
        self.assertLessEqual(daraja.REQUEST_TIMEOUT * 2, 25)
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = b"{}"
        with mock.patch("urllib.request.urlopen", return_value=response) as opened:
            daraja._request("https://example.test/x")
        self.assertEqual(opened.call_args.kwargs["timeout"], daraja.REQUEST_TIMEOUT)

    def test_a_slow_safaricom_gives_a_clear_message(self):
        with mock.patch("urllib.request.urlopen", side_effect=TimeoutError()):
            with self.assertRaises(daraja.DarajaError) as caught:
                daraja._request("https://example.test/x")
        self.assertIn("not answering", str(caught.exception))

    def test_the_token_is_reused_for_most_of_an_hour(self):
        daraja._token.update(key=None, value=None, expires=0.0)
        with mock.patch("payments.daraja._fetch_token", side_effect=["one", "two"]) as fetch:
            self.assertEqual(daraja.access_token(), "one")
            self.assertEqual(daraja.access_token(), "one")
            self.assertEqual(fetch.call_count, 1)
            with mock.patch.dict(os.environ, {"MPESA_CONSUMER_KEY": "other-key"}):
                self.assertEqual(daraja.access_token(), "two")  # new credentials, new token
        daraja._token.update(key=None, value=None, expires=0.0)

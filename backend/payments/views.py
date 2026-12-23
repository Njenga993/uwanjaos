import uuid
from datetime import timedelta

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import ENTRY_APPLY, Authority
from clubs.models import Team
from clubs.portal_views import error, load_club

from . import config, daraja
from .models import Payment
from .services import apply_result, payment_status

RETRY_AFTER = timedelta(seconds=60)


def payment_body(payment):
    return {
        "id": payment.id,
        "status": payment.status,
        "status_label": payment.get_status_display(),
        "phone": payment.phone,
        "amount_kes": payment.amount_cents // 100,
        "receipt": payment.mpesa_receipt,
        "message": payment.result_desc,
        "created_at": payment.created_at,
        "paid_at": payment.paid_at,
    }


def team_payment_body(team):
    return {
        "team_id": team.id,
        "fee_kes": team.competition.entry_fee_cents // 100,
        "payment_status": payment_status(team),
        "simulated": config.is_simulated(),
        "payments": [payment_body(p) for p in team.payments.all()[:10]],
    }


class EntryPaymentView(APIView):
    """GET: payment history/status of an entry. POST: send the M-Pesa prompt to a phone."""

    permission_classes = [IsAuthenticated]

    def _team(self, request, pk, team_id, action):
        club, _ = load_club(Authority(request.user), pk, action)
        return get_object_or_404(Team.objects.select_related("competition"), pk=team_id, club=club)

    def get(self, request, pk, team_id):
        return Response(team_payment_body(self._team(request, pk, team_id, None)))

    def post(self, request, pk, team_id):
        team = self._team(request, pk, team_id, ENTRY_APPLY)
        fee = team.competition.entry_fee_cents
        if fee == 0:
            return error("This competition has no entry fee.")
        if team.status == Team.Status.REJECTED:
            return error("This entry was rejected, so there is nothing to pay.")
        current = payment_status(team)
        if current == "paid":
            return error("The entry fee is already paid.", status.HTTP_409_CONFLICT)
        recent = team.payments.filter(status=Payment.Status.PENDING, created_at__gte=timezone.now() - RETRY_AFTER)
        if recent.exists():
            return error("A payment prompt was just sent. Check the phone, or wait a minute and try again.",
                         status.HTTP_409_CONFLICT)

        phone = daraja.normalise_phone(request.data.get("phone"))
        if phone is None:
            return error("Enter a valid Safaricom number, like 0712345678.")
        if fee % 100:
            return error("The entry fee must be a whole number of shillings to pay with M-Pesa.")

        missing = config.missing_settings()
        if missing:
            return error("M-Pesa is not set up on this server yet.", status.HTTP_503_SERVICE_UNAVAILABLE)

        if config.is_simulated():
            merchant_id, checkout_id = f"SIM-M-{uuid.uuid4().hex[:10]}", f"SIM-C-{uuid.uuid4().hex[:10]}"
        else:
            try:
                merchant_id, checkout_id = daraja.stk_push(
                    phone, fee // 100, f"UOS{team.id}", "Entry fee"
                )
            except daraja.DarajaError as exc:
                return error(str(exc), status.HTTP_502_BAD_GATEWAY)

        Payment.objects.create(
            team=team, phone=phone, amount_cents=fee, merchant_request_id=merchant_id,
            checkout_request_id=checkout_id, initiated_by=request.user,
        )
        return Response(team_payment_body(team), status=status.HTTP_201_CREATED)


class CheckPaymentView(APIView):
    """Ask Safaricom how the latest payment prompt ended.

    Safaricom reports a payment once, to the callback. If the server was asleep or
    restarting at that moment the report is lost, and this settles the payment."""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk, team_id):
        club, _ = load_club(Authority(request.user), pk, ENTRY_APPLY)
        team = get_object_or_404(Team.objects.select_related("competition"), pk=team_id, club=club)
        pending = team.payments.filter(status=Payment.Status.PENDING).first()
        if pending is None or config.is_simulated():
            return Response(team_payment_body(team))
        if config.missing_settings():
            return error("M-Pesa is not set up on this server yet.", status.HTTP_503_SERVICE_UNAVAILABLE)
        try:
            result = daraja.stk_query(pending.checkout_request_id)
        except daraja.DarajaError as exc:
            return error(str(exc), status.HTTP_502_BAD_GATEWAY)
        if result is not None:
            apply_result(
                pending.checkout_request_id, result["success"],
                description=result["description"], cancelled=result["code"] == 1032,
            )
        return Response(team_payment_body(team))


class SimulatePaymentView(APIView):
    """Demo only (MPESA_MODE=simulate): pretend the phone approved or declined."""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk, team_id, payment_id):
        if not config.is_simulated():
            return error("Simulation is only available in simulate mode.", status.HTTP_404_NOT_FOUND)
        club, _ = load_club(Authority(request.user), pk, ENTRY_APPLY)
        payment = get_object_or_404(Payment, pk=payment_id, team_id=team_id, team__club=club)
        success = bool(request.data.get("success", True))
        apply_result(
            payment.checkout_request_id, success,
            receipt=f"SIM{uuid.uuid4().hex[:7].upper()}" if success else "",
            description="Simulated payment" if success else "Simulated: request declined",
            cancelled=not success,
        )
        return Response(team_payment_body(payment.team))


class MpesaCallbackView(APIView):
    """Safaricom posts the outcome of an STK push here. No login: the URL carries a secret."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request, token):
        expected = config.get("MPESA_CALLBACK_TOKEN")
        if not expected or token != expected:
            return Response(status=status.HTTP_404_NOT_FOUND)
        try:
            callback = request.data["Body"]["stkCallback"]
            checkout_id = callback["CheckoutRequestID"]
            code = int(callback["ResultCode"])
        except (KeyError, TypeError, ValueError):
            return Response({"ResultCode": 1, "ResultDesc": "Bad payload"}, status=status.HTTP_400_BAD_REQUEST)

        items = {}
        for item in (callback.get("CallbackMetadata") or {}).get("Item", []):
            if isinstance(item, dict) and "Name" in item:
                items[item["Name"]] = item.get("Value")
        apply_result(
            checkout_id, code == 0,
            receipt=str(items.get("MpesaReceiptNumber") or ""),
            description=str(callback.get("ResultDesc") or ""),
            amount_kes=items.get("Amount") if code == 0 else None,
            cancelled=code == 1032,
        )
        return Response({"ResultCode": 0, "ResultDesc": "Accepted"})

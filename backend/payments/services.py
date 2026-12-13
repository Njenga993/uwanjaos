from django.db import transaction
from django.utils import timezone

from clubs.models import Team

from .models import Payment


def payment_status(team):
    """'free', 'paid', 'pending' (waiting for the phone) or 'unpaid' for an entry."""
    if team.competition.entry_fee_cents == 0:
        return "free"
    statuses = set(team.payments.values_list("status", flat=True))
    if Payment.Status.PAID in statuses:
        return "paid"
    if Payment.Status.PENDING in statuses:
        return "pending"
    return "unpaid"


def apply_result(checkout_request_id, success, receipt="", description="", amount_kes=None, cancelled=False):
    """Settle a payment from Safaricom's callback (or the demo simulator). Safe to call twice."""
    with transaction.atomic():
        payment = Payment.objects.select_for_update().filter(checkout_request_id=checkout_request_id).first()
        if payment is None or payment.status != Payment.Status.PENDING:
            return payment
        payment.result_desc = (description or "")[:255]
        if success:
            if amount_kes is not None and int(float(amount_kes)) * 100 != payment.amount_cents:
                payment.status = Payment.Status.FAILED
                payment.result_desc = "Amount paid did not match the entry fee."
            else:
                payment.status = Payment.Status.PAID
                payment.mpesa_receipt = receipt or ""
                payment.paid_at = timezone.now()
        else:
            payment.status = Payment.Status.CANCELLED if cancelled else Payment.Status.FAILED
        payment.save()
        return payment

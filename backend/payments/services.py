from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from .models import Payment

# After the first payment, the smallest top-up (unless less than this is left): KES 50.
MIN_TOP_UP_CENTS = 5000


def paid_cents(team):
    """Money received for this entry (settled payments only)."""
    return team.payments.filter(status=Payment.Status.PAID).aggregate(total=Sum("amount_cents"))["total"] or 0


def balance_cents(team):
    return max(team.competition.entry_fee_cents - paid_cents(team), 0)


def payment_status(team):
    """'free', 'paid', 'pending' (waiting for the phone), 'part_paid' or 'unpaid' for an entry."""
    fee = team.competition.entry_fee_cents
    if fee == 0:
        return "free"
    paid = paid_cents(team)
    if paid >= fee:
        return "paid"
    if team.payments.filter(status=Payment.Status.PENDING).exists():
        return "pending"
    return "part_paid" if paid > 0 else "unpaid"


def is_overdue(team, today=None):
    """Instalment competitions only: the balance is still owing after the due date."""
    competition = team.competition
    if not competition.allow_instalments or not competition.balance_due_on:
        return False
    today = today or timezone.localdate()
    return today > competition.balance_due_on and balance_cents(team) > 0


def min_deposit_cents(competition):
    """Smallest first payment: the percentage, rounded up to a whole shilling, never above the fee."""
    fee = competition.entry_fee_cents
    if not competition.allow_instalments:
        return fee
    percent = competition.min_deposit_percent or 100
    shillings = -(-(fee // 100) * percent // 100)  # ceil(fee in KES * percent / 100)
    return min(max(shillings * 100, 100), fee)


def min_payment_cents(team):
    """Smallest amount this entry may pay right now (the balance itself if that is less)."""
    competition = team.competition
    balance = balance_cents(team)
    if not competition.allow_instalments:
        return balance
    if paid_cents(team) == 0:
        return min(min_deposit_cents(competition), balance)
    return min(MIN_TOP_UP_CENTS, balance)


def fee_summary(team):
    """Everything about what an entry owes, in cents, for the screens."""
    competition = team.competition
    fee = competition.entry_fee_cents
    paid = paid_cents(team)
    return {
        "fee_cents": fee,
        "paid_cents": paid,
        "balance_cents": max(fee - paid, 0),
        "allow_instalments": competition.allow_instalments,
        "min_payment_cents": min_payment_cents(team),
        "balance_due_on": competition.balance_due_on,
        "overdue": is_overdue(team),
    }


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
                payment.result_desc = "Amount paid did not match the amount requested."
            else:
                payment.status = Payment.Status.PAID
                payment.mpesa_receipt = receipt or ""
                payment.paid_at = timezone.now()
        else:
            payment.status = Payment.Status.CANCELLED if cancelled else Payment.Status.FAILED
        payment.save()
        return payment

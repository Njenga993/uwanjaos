from django.conf import settings
from django.db import models


class Payment(models.Model):
    """One M-Pesa STK push asking a club to pay a competition's entry fee."""

    class Status(models.TextChoices):
        PENDING = "pending", "Waiting for the phone"
        PAID = "paid", "Paid"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"

    team = models.ForeignKey("clubs.Team", on_delete=models.PROTECT, related_name="payments")
    phone = models.CharField(max_length=12)  # 2547XXXXXXXX
    amount_cents = models.PositiveIntegerField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    merchant_request_id = models.CharField(max_length=60, blank=True)
    checkout_request_id = models.CharField(max_length=60, blank=True, db_index=True)
    mpesa_receipt = models.CharField(max_length=30, blank=True)
    result_desc = models.CharField(max_length=255, blank=True)
    initiated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["mpesa_receipt"],
                condition=~models.Q(mpesa_receipt=""),
                name="uniq_mpesa_receipt",
            )
        ]

    def __str__(self):
        return f"{self.team} {self.status} KES {self.amount_cents // 100}"

from django.contrib import admin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("team", "amount_cents", "phone", "status", "mpesa_receipt", "created_at")
    list_filter = ("status",)
    readonly_fields = ("created_at", "paid_at")

from django.contrib import admin

from core.csv_export import ExportCsvMixin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(ExportCsvMixin, admin.ModelAdmin):
    list_display = ("team", "amount_cents", "phone", "status", "mpesa_receipt", "created_at")
    list_filter = ("status",)
    readonly_fields = ("created_at", "paid_at")
    csv_fields = ("team__club__name", "team__competition__name", "amount_cents", "phone", "status", "mpesa_receipt", "created_at", "paid_at")
    actions = ["export_csv"]

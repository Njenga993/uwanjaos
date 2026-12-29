"""
"Download selected as CSV" for admin lists.

Add ExportCsvMixin to a ModelAdmin, list the columns in `csv_fields`, and put
"export_csv" in `actions`. A column is a field name, a method/property name, or
a "club__name" style path through relations. Opens cleanly in Excel and Google
Sheets (UTF-8 with a byte-order mark).
"""

import csv

from django.contrib import admin
from django.http import HttpResponse
from django.utils import timezone

# A cell starting with one of these could be run as a formula when the file is
# opened in a spreadsheet, so it gets a leading apostrophe.
FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if hasattr(value, "isoformat"):
        if hasattr(value, "tzinfo") and value.tzinfo is not None:
            value = timezone.localtime(value)
        return value.isoformat(sep=" ", timespec="minutes") if hasattr(value, "hour") else value.isoformat()
    text = str(value)
    return "'" + text if text.startswith(FORMULA_STARTS) else text


def lookup(obj, path):
    """Follow 'a__b' through relations; call methods; stop quietly on a missing link."""
    for part in path.split("__"):
        if obj is None:
            return None
        obj = getattr(obj, part)
        if callable(obj):
            obj = obj()
    return obj


class ExportCsvMixin:
    csv_fields = ()

    @admin.action(description="Download selected as CSV")
    def export_csv(self, request, queryset):
        meta = self.model._meta
        stamp = timezone.localdate().strftime("%Y%m%d")
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="{meta.model_name}-{stamp}.csv"'
        response.write("\ufeff")
        writer = csv.writer(response)
        writer.writerow([name.replace("__", " ").replace("_", " ") for name in self.csv_fields])
        for obj in queryset.iterator():
            writer.writerow([safe_cell(lookup(obj, name)) for name in self.csv_fields])
        return response

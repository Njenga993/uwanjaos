from django.contrib import admin

from .models import AdminUnit, Competition, League, Season

admin.site.register(AdminUnit)
admin.site.register(League)
admin.site.register(Season)
admin.site.register(Competition)
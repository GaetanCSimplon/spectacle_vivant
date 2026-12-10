from django.contrib import admin

from .models import Tenant


@admin.register(Tenant)
class TenantAdmin(admin.ModelAdmin):
    # The plan is changed here until payment is plugged in (feature "abonnements").
    list_display = ("name", "plan", "extra_artist_accesses")
    list_filter = ("plan",)
    search_fields = ("name",)

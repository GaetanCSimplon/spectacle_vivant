from django.contrib import admin

from .models import Tenant


@admin.register(Tenant)
class TenantAdmin(admin.ModelAdmin):
    # The plan of an offered structure is changed here; Stripe sets the others.
    list_display = ("name", "plan", "plan_offered", "subscription_status", "extra_artist_accesses")
    list_filter = ("plan", "plan_offered", "subscription_status")
    search_fields = ("name",)
    readonly_fields = (
        "stripe_customer_id",
        "stripe_subscription_id",
        "subscription_status",
        "trial_ends_on",
        "current_period_ends_on",
    )

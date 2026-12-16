import stripe
from django.contrib import admin, messages

from apps.accounts.models import Membership

from .billing import start_discovery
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
    actions = ("retry_discovery",)

    @admin.action(description="Créer l'essai Découverte chez Stripe")
    def retry_discovery(self, request, queryset):
        """For a sign-up made while Stripe was down. Offered and subscribed ones are skipped."""
        created = 0
        for tenant in queryset.filter(plan_offered=False, stripe_subscription_id=""):
            owner = tenant.memberships.filter(role=Membership.Role.OWNER).first()
            if owner is None:
                continue
            try:
                start_discovery(tenant, owner.user.email)
            except stripe.StripeError as error:
                self.message_user(request, f"{tenant} : {error}", messages.ERROR)
            else:
                created += 1
        self.message_user(request, f"{created} essai(s) créé(s) ou retrouvé(s).")

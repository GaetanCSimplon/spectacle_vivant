from .plans import PLANS, limits_reached
from .services import deletion_date


def pending_deletion(request):
    """The purge day of the current tenant, for the banner shown on every page."""
    tenant = getattr(request, "tenant", None)
    return {"pending_deletion_date": deletion_date(tenant) if tenant else None}


def plan(request):
    """`plan_features` (`{% if plan_features.radar %}`) and the name of the current plan."""
    tenant = getattr(request, "tenant", None)
    if tenant is None:
        return {}
    return {
        "plan_features": dict.fromkeys(PLANS[tenant.plan]["features"], True),
        "plan_name": tenant.get_plan_display(),
        "plan_full": limits_reached(tenant),  # `{% if "gigs" in plan_full %}`
    }

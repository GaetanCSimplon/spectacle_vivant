from django.conf import settings
from django.shortcuts import redirect, render

from apps.accounts.services import is_tenant_owner
from apps.tenants.billing import is_blocked


class NoStoreMiddleware:
    """Keep the pages and files of a logged-in user out of the browser cache.

    Without this, the Back button shows private pages again after logout.
    A view that sets its own Cache-Control keeps it.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Read before the view: the logout view turns the user anonymous.
        private = request.user.is_authenticated
        response = self.get_response(request)
        if private and not response.has_header("Cache-Control"):
            response["Cache-Control"] = "no-store"
        return response


class TenantMiddleware:
    """Attach the current tenant to the request as `request.tenant`.

    For now a user belongs to a single Tenant in practice, so we take
    the first Membership. A real tenant switcher can be added later
    if users start belonging to several tenants.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.tenant = None
        if request.user.is_authenticated:
            membership = request.user.memberships.select_related("tenant").order_by("id").first()
            if membership:
                request.tenant = membership.tenant

        return self.get_response(request)


class OnboardingRequiredMiddleware:
    """Send a logged-in user with no Tenant yet to the onboarding screen.

    Must run after TenantMiddleware, which sets `request.tenant`. Only acts
    on GET requests, so tenant-scoped views (TenantScopedMixin) keep
    rejecting POST/other writes with a 404, as before. Exempts admin,
    allauth (login, logout, e-mail confirmation...), the public roadmap link, the legal
    pages, static/media files, and the onboarding screen itself, to avoid redirect loops.
    """

    ONBOARDING_PATH = "/bienvenue/"
    EXEMPT_PREFIXES = (
        "/admin/",
        "/accounts/",
        "/infos/",  # legal pages: public
        "/aide/",  # help pages: public text
        "/feuille-de-route/",  # public roadmap link: it needs no account nor tenant
        "/invitation/",  # joining a structure: the person has none yet
        "/invitation-artiste/",
        "/mon-espace/",  # personal account of an artist: no structure of their own
        "/equipe/",  # secret link of a team member, even opened while signed in
        settings.STATIC_URL,
        settings.MEDIA_URL,
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (
            request.method == "GET"
            and request.user.is_authenticated
            and request.tenant is None
            and request.path != self.ONBOARDING_PATH
            and not request.path.startswith(self.EXEMPT_PREFIXES)
        ):
            return redirect(self.ONBOARDING_PATH)
        return self.get_response(request)


class BlockedTenantMiddleware:
    """A structure whose subscription ended only sees "Compte et offre" and its data exit.

    The data stays. The owner is sent to choose a formula; a manager gets an explanation.
    Must run after TenantMiddleware. Secret links are closed where they are looked up.
    """

    EXEMPT_PREFIXES = (
        "/structure/compte/",  # account page, Stripe portal and checkout, export, deletion
        "/admin/",
        "/accounts/",  # sign out
        "/infos/",
        "/aide/",
        "/stripe/",
        settings.STATIC_URL,
        settings.MEDIA_URL,
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        tenant = request.tenant
        exempt = request.path.startswith(self.EXEMPT_PREFIXES)
        if tenant is None or exempt or not is_blocked(tenant):
            return self.get_response(request)
        if is_tenant_owner(request.user, tenant):
            return redirect("tenants:account")
        return render(request, "tenants/blocked.html", status=403)

from django.conf import settings
from django.http import HttpResponsePermanentRedirect, HttpResponseRedirect
from django.shortcuts import redirect, render

from apps.accounts.services import is_tenant_owner
from apps.tenants.billing import is_blocked

from .hosts import SHARED_PREFIXES, VITRINE_PATHS, split_hosts


class HostMiddleware:
    """Send each address to its own pages once the site and the application are split.

    Bare domain -> www; on www only the presentation pages are served; on the application's
    address they are not. Any other host (the Scalingo one) keeps serving everything.
    Temporary redirects between www and app, so that a wrong setting is not remembered.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        hosts = split_hosts()
        if hosts is None:
            return self.get_response(request)
        vitrine, app = hosts
        host = request.get_host()
        path = request.path
        # Never the application's own host, even set to the bare domain: that would loop.
        if host != app and host == vitrine.removeprefix("www.") != vitrine:
            return HttpResponsePermanentRedirect(self.url(request, vitrine))
        shared = path.startswith((*SHARED_PREFIXES, "/" + settings.STATIC_URL.lstrip("/")))
        if host == vitrine and path not in VITRINE_PATHS and not shared:
            return HttpResponseRedirect(self.url(request, app))
        # "/" stays: it is the dashboard of a logged-in user (see views.home).
        if host == app and path in VITRINE_PATHS and path != "/":
            return HttpResponseRedirect(self.url(request, vitrine))
        return self.get_response(request)

    @staticmethod
    def url(request, host):
        return f"{request.scheme}://{host}{request.get_full_path()}"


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

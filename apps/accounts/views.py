from allauth.account.models import EmailAddress
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.forms import SetPasswordForm
from django.db import IntegrityError, transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import FormView

from apps.core.views import OwnerRequiredMixin, protect_secret_page
from apps.tenants.billing import is_blocked
from apps.tenants.plans import limit_reached

from . import services
from .forms import AccessInvitationForm
from .models import AccessInvitation, Membership, User


class AccessView(OwnerRequiredMixin, FormView):
    """ "Ma structure" › Accès: who can sign in to this structure (owner only)."""

    form_class = AccessInvitationForm
    template_name = "accounts/access.html"
    success_url = reverse_lazy("tenants:access")

    def get_context_data(self, **kwargs):
        tenant = self.request.tenant
        return super().get_context_data(
            memberships=Membership.objects.filter(tenant=tenant)
            .select_related("user")
            .order_by("id"),
            invitations=services.pending_invitations(tenant),
            **kwargs,
        )

    def form_valid(self, form):
        if limit_reached(self.request.tenant, "accesses"):
            messages.error(
                self.request,
                _("Votre formule ne permet pas d'inviter un accès de plus (« Compte et offre »)."),
            )
            return redirect("tenants:access")
        invitation = services.create_access_invitation(
            self.request.tenant, self.request.user, form.cleaned_data["email"]
        )
        if services.send_access_invitation(invitation, self.request):
            messages.success(
                self.request,
                _("L'invitation est envoyée à %(email)s.") % {"email": invitation.email},
            )
        else:
            messages.error(
                self.request,
                _("L'e-mail n'est pas parti. Réessayez l'invitation dans quelques minutes."),
            )
        return super().form_valid(form)


class InvitationRevokeView(OwnerRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request, pk):
        invitation = get_object_or_404(AccessInvitation, pk=pk, tenant=request.tenant)
        if invitation.is_usable:
            invitation.revoked_at = timezone.now()
            invitation.save(update_fields=["revoked_at"])
            messages.success(request, _("L'invitation est annulée."))
        return redirect("tenants:access")


class ManagerRemoveView(OwnerRequiredMixin, View):
    """GET asks for confirmation, POST removes. The owner is a 404: never removable."""

    def get_membership(self, pk):
        return get_object_or_404(
            Membership, pk=pk, tenant=self.request.tenant, role=Membership.Role.MEMBER
        )

    def get(self, request, pk):
        return render(
            request, "accounts/access_remove.html", {"membership": self.get_membership(pk)}
        )

    def post(self, request, pk):
        services.remove_manager(self.get_membership(pk))
        messages.success(request, _("L'accès est retiré."))
        return redirect("tenants:access")


class AccessInvitationView(View):
    """The page of the link received by e-mail. No account needed to open it.

    No account yet: choose a password. Account without a structure: sign in, then join.
    """

    # Hooks: the artist invitation (tenants.public_views) reuses this page.
    model = AccessInvitation
    artist = False

    def is_blocked(self, invitation):
        return services.has_structure(invitation.email)

    def accept(self, invitation, user):
        services.accept_invitation(invitation, user)

    def page(self, request, invitation, template="public/access_invitation.html", **context):
        context["artist"] = self.artist
        status = context.pop("status", 200)
        response = render(request, template, {"invitation": invitation, **context}, status=status)
        return protect_secret_page(response, referrer="same-origin")

    def handle(self, request, token):
        invitation = self.model.objects.select_related("tenant").filter(token=token).first()
        if invitation is None or is_blocked(invitation.tenant):
            raise Http404
        if not invitation.is_usable:
            return self.page(
                request, invitation, "public/access_invitation_closed.html", status=410
            )
        if self.is_blocked(invitation):
            return self.page(request, invitation, state="taken")
        account = services.account_for(invitation.email)
        if request.user.is_authenticated:
            if request.user != account:
                return self.page(request, invitation, state="other")
            return self.join(request, invitation)
        if account is not None:
            return self.page(request, invitation, state="login")
        return self.sign_up(request, invitation)

    get = post = handle

    def join(self, request, invitation):
        if request.method != "POST":
            return self.page(request, invitation, state="join")
        try:
            self.accept(invitation, request.user)
        except services.CannotJoin:
            return redirect(request.path)
        return self.welcome(request, invitation)

    def sign_up(self, request, invitation):
        user = User(email=invitation.email)
        form = SetPasswordForm(user, request.POST if request.method == "POST" else None)
        form.fields["new_password1"].label = _("Mot de passe")
        form.fields["new_password2"].label = _("Confirmez le mot de passe")
        if not form.is_valid():
            return self.page(request, invitation, state="signup", form=form)
        try:
            with transaction.atomic():
                self.accept(invitation, form.save(commit=False))
                EmailAddress.objects.create(
                    user=user, email=user.email, verified=True, primary=True
                )
        except (services.CannotJoin, IntegrityError):  # double click, or used meanwhile
            return redirect(request.path)
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        return self.welcome(request, invitation)

    def welcome(self, request, invitation):
        messages.success(
            request,
            _("Bienvenue ! Vous avez accès à %(name)s.") % {"name": invitation.tenant.name},
        )
        return redirect(reverse("home"))

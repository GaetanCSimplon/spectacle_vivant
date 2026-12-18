from urllib.parse import parse_qsl, urlencode

import stripe
from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, Max, ProtectedError, Q, Sum
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.decorators.cache import never_cache
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    FormView,
    ListView,
    TemplateView,
    UpdateView,
)

from apps.accounts.models import SignupInvitation
from apps.accounts.services import is_tenant_owner
from apps.addressbook import info_views
from apps.core.views import (
    OwnerRequiredMixin,
    PlanFeatureRequiredMixin,
    SearchListMixin,
    TenantScopedMixin,
    wants_fragment,
)
from apps.documents.invoicing import InvoicingError
from apps.documents.models import ContractClause, Invoice
from apps.documents.services import render_sample_contract_pdf
from apps.finance import bord
from apps.finance.models import Expense
from apps.finance.services import paratge_example
from apps.gigs import services as gig_services
from apps.gigs.models import Gig, GigMember

from . import billing, message_templates, social
from .data_export import build_export_zip
from .forms import (
    BordFilterForm,
    ContractClauseForm,
    DeleteTenantForm,
    DocumentNotesForm,
    MessageTemplateForm,
    OnboardingForm,
    ParatgeSettingsForm,
    PersonForm,
    TenantProfileForm,
)
from .models import MessageTemplate, Person, SocialMonthFollow
from .plans import PLANS, has_feature, limit_reached, plan_rows, plan_table
from .services import (
    CannotLeave,
    cancel_deletion,
    cancel_person_invitations,
    create_person_invitation,
    create_tenant_for_user,
    delete_orphan_accounts,
    deletion_date,
    disable_team_space,
    enable_team_space,
    invoice_gaps,
    leave_tenant,
    pending_person_invitations,
    request_deletion,
    send_person_invitation,
    unlink_person_account,
)


class OnboardingView(LoginRequiredMixin, FormView):
    """First screen for a brand-new user: creates their Tenant and makes them its owner.

    Redirects to the existing gig wizard afterwards instead of asking for a
    first show/gig here too.
    """

    form_class = OnboardingForm
    template_name = "tenants/onboarding.html"
    success_url = reverse_lazy("gigs:wizard-show")

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and request.tenant is not None:
            return redirect("home")
        # An artist account has no structure to create, unless it was also invited to sign up.
        if (
            request.user.is_authenticated
            and request.user.artist_cards.exists()
            and not SignupInvitation.objects.filter(email=request.user.email.lower()).exists()
        ):
            return redirect("my-spaces")
        if request.user.is_authenticated and request.user.access_removed:
            status = 200 if request.method == "GET" else 403
            return render(request, "tenants/no_access.html", status=status)
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        create_tenant_for_user(self.request.user, **form.cleaned_data)
        # STR-02: say where the legal information is completed, without changing the path.
        messages.info(
            self.request,
            format_html(
                '{} <a href="{}" class="underline">{}</a>',
                _("Vos informations légales (SIRET, adresse, représentant) servent aux contrats."),
                reverse("tenants:settings"),
                _("Les compléter maintenant"),
            ),
        )
        return super().form_valid(form)


class BordView(LoginRequiredMixin, TemplateView):
    """ "Bòrd": the administration page of the tenant, its figures and what needs attention.

    Every member sees it; only the owner gets the buttons that change something.
    """

    template_name = "tenants/bord.html"
    results_template_name = "tenants/_bord_results.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and request.tenant is None:
            raise Http404
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        tenant, today = self.request.tenant, timezone.localdate()
        data = self.request.GET.copy()
        data.setdefault("period", "annee")
        form = BordFilterForm(data, tenant=tenant)
        owner = is_tenant_owner(self.request.user, tenant)
        context.update(bord.summary(tenant, form.filters(today), today, with_fees=owner))
        context.update(
            form=form,
            now=timezone.localtime(),
            is_owner=owner,
            figure_label=bord.FIGURES[context["filters"].figure],
            views=bord.VIEWS,
            query_pairs=[(k, v) for k, v in self.request.GET.items()],
            figures=[
                (key, bord.FIGURES[key]) for key in bord.FIGURES_BY_VIEW[context["filters"].view]
            ],
            statuses=bord.STATUSES,
            query_string=self.request.GET.urlencode(),
        )
        return context

    def get_template_names(self):
        if wants_fragment(self.request):
            return [self.results_template_name]
        return super().get_template_names()


class TenantSettingsView(OwnerRequiredMixin, UpdateView):
    """ "Ma structure" › Fiche: the current tenant's own settings (owner only, others get a 403).

    The object is always `request.tenant` (never read from the URL or the form).
    """

    form_class = TenantProfileForm
    template_name = "tenants/settings.html"
    success_url = reverse_lazy("tenants:settings")

    def get_object(self, queryset=None):
        return self.request.tenant

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            is_owner=True, gaps=invoice_gaps(self.request.tenant), **kwargs
        )

    def form_valid(self, form):
        try:
            with transaction.atomic():  # all or nothing
                response = super().form_valid(form)
        except InvoicingError as error:  # an invoice was issued while the page was open
            form.add_error(None, error.args[0])
            return self.form_invalid(form)
        messages.success(self.request, _("Les informations de votre structure sont enregistrées."))
        return response


class AccountView(OwnerRequiredMixin, TemplateView):
    """ "Ma structure" › Compte et offre: plan and usage, exports, deletion (owner only)."""

    template_name = "tenants/account.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["plan_rows"] = plan_rows(self.request.tenant)
        context["plan_table"] = plan_table()
        context["plan_index"] = list(PLANS).index(self.request.tenant.plan)
        tenant = self.request.tenant
        context["billing_on"] = settings.SUBSCRIPTIONS_ENABLED
        context["can_choose"] = settings.SUBSCRIPTIONS_ENABLED and not billing.is_subscribed(tenant)
        context["has_portal"] = (
            settings.SUBSCRIPTIONS_ENABLED
            and bool(tenant.stripe_customer_id)
            and not tenant.plan_offered
        )
        if billing.is_blocked(tenant):
            context["account_state"] = "blocked"
        elif tenant.plan_offered:
            context["account_state"] = "offered"
        elif tenant.plan == tenant.Plan.DECOUVERTE:
            context["account_state"] = "discovery"
        else:
            context["account_state"] = "paid"
        context["prices"] = billing.PRICES
        context["max_extra"] = billing.MAX_EXTRA_ACCESSES
        return context


class _BillingRedirectView(OwnerRequiredMixin, View):
    """POST only: sends the owner to a Stripe page. Stripe down: back here, with a message."""

    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        if not settings.SUBSCRIPTIONS_ENABLED:
            raise Http404
        try:
            url = self.stripe_url(request)
        except stripe.StripeError:
            messages.error(
                request, _("Le paiement en ligne ne répond pas. Réessayez dans un instant.")
            )
            return redirect("tenants:account")
        return redirect(url)


class BillingPortalView(_BillingRedirectView):
    """The Stripe customer portal of the current structure (never another one)."""

    def stripe_url(self, request):
        if not request.tenant.stripe_customer_id or request.tenant.plan_offered:
            raise Http404
        return billing.portal_url(
            request.tenant, request.build_absolute_uri(reverse("tenants:account"))
        )


class CheckoutForm(forms.Form):
    plan = forms.ChoiceField(choices=[("pilotage", "Pilotage"), ("collectif", "Collectif")])
    period = forms.ChoiceField(choices=[("mensuel", "Mensuel"), ("annuel", "Annuel")])
    extra = forms.IntegerField(min_value=0, max_value=billing.MAX_EXTRA_ACCESSES, required=False)


class CheckoutView(_BillingRedirectView):
    def stripe_url(self, request):
        form = CheckoutForm(request.POST)
        if billing.is_subscribed(request.tenant) or not form.is_valid():
            raise Http404
        data = form.cleaned_data
        account = request.build_absolute_uri(reverse("tenants:account"))
        return billing.checkout_url(
            request.tenant,
            request.user.email,
            data["plan"],
            data["period"],
            data["extra"] or 0,
            account,
            account,
        )


class ParatgeView(PlanFeatureRequiredMixin, OwnerRequiredMixin, UpdateView):
    """ "Ma structure" › Paratge: the reference rates of the structure (owner only)."""

    required_feature = "paratge"
    form_class = ParatgeSettingsForm
    template_name = "tenants/paratge.html"
    success_url = reverse_lazy("tenants:paratge")

    def get_object(self, queryset=None):
        return self.request.tenant

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Computed from the saved rates; nothing typed in the form is stored by this.
        context["example"] = paratge_example(self.request.tenant)
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, _("Vos repères sont enregistrés."))
        return response


class DataExportView(TenantScopedMixin, TemplateView):
    """GET explains the export, POST downloads the ZIP of the current tenant's data.

    Open to every member of the tenant (they all see its data anyway).
    """

    template_name = "tenants/data_export.html"

    def post(self, request, *args, **kwargs):
        archive = build_export_zip(
            request.tenant, include_private=is_tenant_owner(request.user, request.tenant)
        )
        filename = f"export-{timezone.localdate()}.zip"
        return FileResponse(archive, as_attachment=True, filename=filename)


class BordStatusView(OwnerRequiredMixin, View):
    """Cancel or restore a date from the Bòrd table (owner only, POST only)."""

    http_method_names = ["post"]

    def post(self, request, pk):
        gig = get_object_or_404(Gig, pk=pk, tenant=request.tenant)
        try:
            if request.POST.get("action") == "reactivate":
                gig_services.reactivate_gig(gig)
                messages.success(request, _("La date est rétablie."))
            else:
                gig_services.change_status(gig, Gig.Status.CANCELLED)
                if (
                    Invoice.objects.filter(
                        tenant=request.tenant, gig=gig, status=Invoice.Status.ISSUED
                    )
                    .exclude(kind=Invoice.Kind.CREDIT_NOTE)
                    .exists()
                ):
                    messages.warning(
                        request,
                        _(
                            "La date est annulée, mais des factures émises restent à solder : "
                            "créez un avoir si elle n'aura pas lieu."
                        ),
                    )
                else:
                    messages.success(request, _("La date est annulée."))
        except gig_services.InvalidTransition as error:
            messages.error(request, error.args[0])
        # Back to the same filters: keep only well-formed key=value pairs of the query string.
        pairs = parse_qsl(request.POST.get("qs", ""), keep_blank_values=False)
        url = reverse("tenants:profile")
        return redirect(f"{url}?{urlencode(pairs)}" if pairs else url)


class DeleteTenantView(OwnerRequiredMixin, FormView):
    form_class = DeleteTenantForm
    template_name = "tenants/delete.html"
    success_url = reverse_lazy("tenants:settings")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        return {**kwargs, "user": self.request.user, "tenant": self.request.tenant}

    def form_valid(self, form):
        if not request_deletion(self.request.tenant):
            messages.warning(
                self.request,
                _("Votre abonnement n'a pas pu être arrêté. Contactez-nous avant son échéance."),
            )
        messages.success(
            self.request,
            _("La suppression est demandée. Vous pouvez l'annuler jusqu'au %(date)s.")
            % {"date": deletion_date(self.request.tenant).strftime("%d/%m/%Y")},
        )
        return super().form_valid(form)


class CancelDeletionView(OwnerRequiredMixin, View):
    def post(self, request):
        if not cancel_deletion(request.tenant):
            messages.warning(
                request,
                _("Votre abonnement n'a pas pu être réactivé. Contactez-nous avant son échéance."),
            )
        messages.success(request, _("La suppression est annulée."))
        return redirect("tenants:settings")


class LeaveTenantView(TenantScopedMixin, TemplateView):
    template_name = "tenants/leave.html"

    def post(self, request, *args, **kwargs):
        try:
            leave_tenant(request.user, request.tenant)
        except CannotLeave:
            messages.error(
                request,
                _("Vous êtes le seul propriétaire : supprimez la structure pour la quitter."),
            )
            return redirect("tenants:settings")
        messages.success(request, _("Vous avez quitté la structure."))
        return redirect("home")


class PersonListView(TenantScopedMixin, SearchListMixin, ListView):
    model = Person
    template_name = "tenants/person_list.html"
    results_template_name = "tenants/_person_results.html"
    search_fields = ["first_name", "last_name", "role", "status", "email"]

    def get_queryset(self):
        # How many live dates of this year each person is on (cancelled ones do not count).
        year = timezone.localdate().year
        counted = Q(participations__gig__date__year=year) & ~Q(
            participations__gig__status=Gig.Status.CANCELLED
        )
        return (
            super()
            .get_queryset()
            .annotate(year_gigs=Count("participations__gig", filter=counted, distinct=True))
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["year"] = timezone.localdate().year
        context["is_owner"] = is_tenant_owner(self.request.user, self.request.tenant)
        return context


class PersonDetailView(TenantScopedMixin, DetailView):
    model = Person
    template_name = "tenants/person_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["is_owner"] = is_tenant_owner(self.request.user, self.request.tenant)
        if context["is_owner"] and self.object.access_token:
            context["space_url"] = self.request.build_absolute_uri(
                reverse("team-space", args=[self.object.access_token])
            )
        gigs = list(
            Gig.objects.filter(tenant=self.request.tenant, members__person=self.object)
            .select_related("show", "venue", "promoter")
            .order_by("-date")
        )
        context["gigs"] = gigs
        expenses = Expense.objects.filter(tenant=self.request.tenant, person=self.object)
        context["expenses"] = expenses.select_related("gig__show").order_by("-date", "-id")
        context["owed"] = expenses.filter(reimbursed_on__isnull=True).aggregate(
            total=Sum("amount")
        )["total"]
        if context["is_owner"]:
            context.update(info_views.form_block(self.request, self.object))
            context["account_invitation"] = pending_person_invitations(self.object).first()
            # Cancelled dates have no row: their cachet columns stay empty.
            rows = social.social_rows(self.request.tenant, person=self.object)
            members = {row.gig.pk: row.member for row in rows}
            for gig in gigs:
                gig.member = members.get(gig.pk)
        return context


class PersonAccessView(TenantScopedMixin, View):
    """Owner only, POST only: create or revoke the personal link of a team member."""

    http_method_names = ["post"]
    action = ""  # "enable" or "revoke", set in urls.py

    def post(self, request, pk):
        if not is_tenant_owner(request.user, request.tenant):
            raise PermissionDenied
        person = get_object_or_404(Person, pk=pk, tenant=request.tenant)
        if self.action == "enable":
            enable_team_space(person)
            messages.success(request, _("Le lien personnel est créé : copiez-le ci-dessous."))
        else:
            disable_team_space(person)
            messages.success(request, _("Le lien est révoqué : il ne marche plus."))
        return redirect("tenants:person-detail", pk=person.pk)


class PersonAccountView(OwnerRequiredMixin, View):
    """Owner only: invite the person to their own account, cancel, or take it away."""

    action = ""  # "invite", "cancel" or "remove", set in urls.py

    def get_person(self):
        return get_object_or_404(Person, pk=self.kwargs["pk"], tenant=self.request.tenant)

    def get(self, request, pk):
        person = self.get_person()
        if self.action != "remove" or person.user is None:
            return redirect(person)
        return render(request, "tenants/person_account_remove.html", {"person": person})

    def post(self, request, pk):
        person = self.get_person()
        if self.action == "remove":
            unlink_person_account(person)
            messages.success(request, _("Le compte personnel est retiré."))
        elif self.action == "cancel":
            cancel_person_invitations(person)
            messages.success(request, _("L'invitation est annulée."))
        else:
            self.invite(person)
        return redirect(person)

    def invite(self, person):
        if not has_feature(self.request.tenant, "artist_space"):
            raise PermissionDenied
        # A resent invitation replaces the pending one: it takes no new place.
        resend = pending_person_invitations(person).exists()
        if not resend and limit_reached(self.request.tenant, "accesses", artist=True):
            messages.error(
                self.request,
                _("Votre formule ne permet pas d'inviter un accès de plus (« Compte et offre »)."),
            )
            return
        if person.user_id or not person.email:
            messages.error(
                self.request,
                _("Il faut une adresse e-mail sur la fiche, et pas encore de compte."),
            )
            return
        invitation = create_person_invitation(person, self.request.user)
        if send_person_invitation(invitation, self.request):
            messages.success(
                self.request,
                _("L'invitation est envoyée à %(email)s.") % {"email": invitation.email},
            )
        else:
            messages.error(
                self.request,
                _("L'e-mail n'est pas parti. Réessayez l'invitation dans quelques minutes."),
            )


class PersonFormMixin:
    """Proposes the roles and statuses this structure already uses."""

    model = Person
    form_class = PersonForm
    template_name = "tenants/person_form.html"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["tenant"] = self.request.tenant
        kwargs["is_owner"] = is_tenant_owner(self.request.user, self.request.tenant)
        return kwargs

    def get_success_url(self):
        return reverse("tenants:person-detail", args=[self.object.pk])


class PersonCreateView(PersonFormMixin, OwnerRequiredMixin, CreateView):
    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, _("La personne a été ajoutée à votre équipe."))
        return response


class PersonUpdateView(PersonFormMixin, OwnerRequiredMixin, UpdateView):
    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, _("La fiche a été modifiée."))
        return response


class PersonDeleteView(OwnerRequiredMixin, DeleteView):
    model = Person
    template_name = "tenants/person_confirm_delete.html"
    success_url = reverse_lazy("tenants:person-list")

    def form_valid(self, form):
        user_id = self.object.user_id
        try:
            response = super().form_valid(form)
        except ProtectedError:
            # Their expenses must keep saying who advanced the money.
            messages.error(
                self.request,
                _("Impossible de supprimer : des dépenses sont enregistrées à son nom."),
            )
            return redirect("tenants:person-detail", pk=self.object.pk)
        delete_orphan_accounts([user_id])
        messages.success(self.request, _("La fiche est supprimée."))
        return response


@method_decorator(never_cache, name="dispatch")
class SocialView(OwnerRequiredMixin, PlanFeatureRequiredMixin, TemplateView):
    """The "Social" tab (owner only): the people of the team on the dates of a month, with their
    cachets, ready to be handed to whoever does the payroll (F-93)."""

    required_feature = "social"

    template_name = "tenants/social.html"

    def dispatch(self, request, *args, **kwargs):
        # A member sees the entry, with an explanation instead of the data (NAV-D5).
        if request.user.is_authenticated and request.tenant is not None:
            if not is_tenant_owner(request.user, request.tenant):
                return render(request, "tenants/social_owner_only.html")
        return super().dispatch(request, *args, **kwargs)

    def get_template_names(self):
        return (
            ["tenants/_social_month.html"] if wants_fragment(self.request) else [self.template_name]
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        first = social.parse_month(self.request.GET.get("mois"), timezone.localdate())
        tenant = self.request.tenant
        month_data = social.build_social_month(tenant, first.year, first.month)
        follow = SocialMonthFollow.objects.filter(tenant=tenant, month=first).first()
        incomplete = [
            line.row.member.pk
            for block in month_data.shows
            for line in block.lines
            if not line.complete
        ]
        context.update(
            incomplete_lines=len(incomplete),
            first_incomplete=incomplete[0] if incomplete else None,
            is_owner=True,
            follow=follow,
            modified_since_export=social.modified_since_export(follow, month_data),
            month=first,
            previous_month=social.shift_month(first, -1),
            next_month=social.shift_month(first, 1),
            social_month=month_data,
            employer_missing=social.employer_missing(tenant),
        )
        return context


class SocialCostsView(OwnerRequiredMixin, PlanFeatureRequiredMixin, View):
    """The actual employer costs of a month, typed from the payslips (owner only, POST only),
    saved all or nothing."""

    required_feature = "social"

    http_method_names = ["post"]

    def post(self, request):
        first = social.parse_month(request.POST.get("mois"), timezone.localdate())
        back = redirect(f"{reverse('tenants:social')}?mois={first:%Y-%m}")
        field = forms.DecimalField(
            required=False, min_value=0, max_digits=10, decimal_places=2, localize=True
        )
        rows = social.social_rows(request.tenant, *social.month_bounds(first))
        members = [r.member for r in rows if f"cost-{r.member.pk}" in request.POST]
        try:
            for member in members:
                member.actual_employer_cost = field.clean(request.POST[f"cost-{member.pk}"])
        except ValidationError:
            messages.error(request, _("Aucun coût n'a été enregistré : saisissez des montants."))
            return back
        GigMember.objects.bulk_update(members, ["actual_employer_cost"])
        messages.success(request, _("Les coûts réels sont enregistrés."))
        return back


class SocialFollowView(OwnerRequiredMixin, PlanFeatureRequiredMixin, View):
    """Tick "Transmis à mon prestataire" / "Paie faite" for a month (owner only, POST only)."""

    required_feature = "social"

    http_method_names = ["post"]

    def post(self, request):
        first = social.parse_month(request.POST.get("mois"), timezone.localdate())
        social.set_follow(
            request.tenant, first, "transmitted" in request.POST, "paid" in request.POST
        )
        return redirect(f"{reverse('tenants:social')}?mois={first:%Y-%m}")


class SocialHistoryView(OwnerRequiredMixin, PlanFeatureRequiredMixin, ListView):
    """The months already followed, newest first (owner only)."""

    required_feature = "social"

    template_name = "tenants/social_history.html"
    context_object_name = "follows"

    def get_queryset(self):
        return SocialMonthFollow.objects.filter(tenant=self.request.tenant)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["is_owner"] = True
        return context


@method_decorator(never_cache, name="dispatch")
class SocialExportView(OwnerRequiredMixin, PlanFeatureRequiredMixin, View):
    """The same month as a CSV file (owner only)."""

    required_feature = "social"

    def get(self, request):
        first = social.parse_month(request.GET.get("mois"), timezone.localdate())
        return social.csv_response(request.tenant, first.year, first.month)


@method_decorator(never_cache, name="dispatch")
class SocialPdfView(OwnerRequiredMixin, PlanFeatureRequiredMixin, View):
    """The month as the "Navette sociale" PDF (owner only); social security numbers on request."""

    required_feature = "social"

    def get(self, request):
        first = social.parse_month(request.GET.get("mois"), timezone.localdate())
        return social.pdf_response(
            request.tenant, first.year, first.month, include_ssn=request.GET.get("secu") == "1"
        )


class MessageTemplatesView(OwnerRequiredMixin, TemplateView):
    """The e-mails the user sends to organisers and contacts (owner only).

    One form per message, all posted here with the message kind; "reset" goes back to the
    default text. The structure is always `request.tenant`.
    """

    template_name = "tenants/message_templates.html"

    def get_context_data(self, bound=None, notes=None, **kwargs):
        context = super().get_context_data(**kwargs)
        sections = message_templates.sections(self.request.tenant)
        for section in sections:
            form = bound if bound is not None and bound.kind == section["kind"] else None
            section["form"] = form or MessageTemplateForm(
                initial=section["texts"], kind=section["kind"]
            )
            subject, body = message_templates.preview(
                section["form"]["subject"].value() or "", section["form"]["body"].value() or ""
            )
            section["preview"] = {"subject": subject, "body": body}
        context.update(
            sections=sections,
            is_owner=True,
            notes_form=notes or DocumentNotesForm(instance=self.request.tenant),
        )
        return context

    def post(self, request, *args, **kwargs):
        kind = request.POST.get("kind")
        if kind == "notes":
            form = DocumentNotesForm(request.POST, instance=request.tenant)
            if not form.is_valid():
                return self.render_to_response(self.get_context_data(notes=form))
            form.save()
            messages.success(request, _("Vos mentions sont enregistrées."))
            return redirect("tenants:message-templates")
        if kind not in MessageTemplate.Kind.values:
            raise Http404
        tenant = request.tenant
        if request.POST.get("action") == "reset":
            MessageTemplate.objects.filter(tenant=tenant, kind=kind).delete()
            messages.success(request, _("Le texte d'origine est rétabli."))
            return redirect("tenants:message-templates")
        form = MessageTemplateForm(request.POST, kind=kind)
        if not form.is_valid():
            return self.render_to_response(self.get_context_data(bound=form))
        MessageTemplate.objects.update_or_create(
            tenant=tenant,
            kind=kind,
            defaults={"subject": form.cleaned_data["subject"], "body": form.cleaned_data["body"]},
        )
        messages.success(request, _("Votre texte est enregistré."))
        return redirect("tenants:message-templates")


class ContractSamplePreviewView(OwnerRequiredMixin, View):
    """The contract template with the structure's data and clauses, around a made-up date."""

    def get(self, request):
        return HttpResponse(
            render_sample_contract_pdf(request.tenant), content_type="application/pdf"
        )


class ContractClausesView(OwnerRequiredMixin, PlanFeatureRequiredMixin, TemplateView):
    """The free clauses added to every contract (owner only): one small form per clause.

    Everything is read and written through `tenant=request.tenant`; a clause of another
    structure is a 404. Position = order of creation.
    """

    required_feature = "contract_clauses"

    template_name = "tenants/contract_clauses.html"

    @staticmethod
    def _form(*args, instance=None, **kwargs):
        # One page, several forms: field ids must differ.
        key = instance.pk if instance is not None and instance.pk else "new"
        return ContractClauseForm(*args, instance=instance, auto_id=f"id_clause{key}_%s", **kwargs)

    def get_context_data(self, bound=None, **kwargs):
        context = super().get_context_data(**kwargs)
        clauses = list(ContractClause.objects.filter(tenant=self.request.tenant))
        for clause in clauses:
            is_bound = bound is not None and bound.instance.pk == clause.pk
            clause.form = bound if is_bound else self._form(instance=clause)
        is_new_bound = bound is not None and bound.instance.pk is None
        context.update(
            clauses=clauses,
            new_form=bound if is_new_bound else self._form(),
            can_add=len(clauses) < ContractClause.MAX_PER_TENANT,
            max_clauses=ContractClause.MAX_PER_TENANT,
        )
        return context

    def post(self, request, *args, **kwargs):
        tenant = request.tenant
        clauses = ContractClause.objects.filter(tenant=tenant)
        clause_id = request.POST.get("clause")
        if clause_id:
            clause = get_object_or_404(clauses, pk=clause_id if clause_id.isdigit() else 0)
            if request.POST.get("action") == "delete":
                clause.delete()
                messages.success(request, _("La clause est supprimée."))
                return redirect("tenants:contract-clauses")
            form = self._form(request.POST, instance=clause)
        else:
            if clauses.count() >= ContractClause.MAX_PER_TENANT:
                messages.error(
                    request,
                    _("Vous avez déjà %(n)s clauses : supprimez-en une pour en ajouter.")
                    % {"n": ContractClause.MAX_PER_TENANT},
                )
                return redirect("tenants:contract-clauses")
            position = (clauses.aggregate(last=Max("position"))["last"] or 0) + 1
            form = self._form(
                request.POST, instance=ContractClause(tenant=tenant, position=position)
            )
        if not form.is_valid():
            return self.render_to_response(self.get_context_data(bound=form))
        form.save()
        messages.success(request, _("La clause est enregistrée."))
        return redirect("tenants:contract-clauses")

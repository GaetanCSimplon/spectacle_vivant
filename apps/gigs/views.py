import datetime

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Value
from django.db.models.functions import Coalesce
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import DetailView, ListView, TemplateView

from apps.accounts.services import is_tenant_owner
from apps.addressbook import services as addressbook_services
from apps.addressbook.models import Promoter
from apps.catalog.models import Show
from apps.core.views import (
    OwnerRequiredMixin,
    PlanFeatureRequiredMixin,
    PlanLimitMixin,
    TenantScopedMixin,
    wants_fragment,
)
from apps.documents.models import Invoice
from apps.finance import bord
from apps.finance import services as finance_services
from apps.radar import rules as radar_rules
from apps.roadmaps import services as roadmap_services
from apps.roadmaps import tour_requests as roadmap_tour_requests
from apps.roadmaps.models import RoadmapSlot
from apps.tenants.models import Person
from apps.tenants.plans import has_feature, limit_reached
from apps.tenants.social import missing_items

from . import checklist, ical, mail, services, todo
from .forms import (
    GigCostsForm,
    GigDetailsStepForm,
    GigFilterForm,
    GigPromoterStepForm,
    GigShowStepForm,
    GigSimulationForm,
    GigVenueStepForm,
    MemberCachetForm,
    PriceForm,
    PromoterQuickCreateForm,
    ShowQuickCreateForm,
    TermsForm,
    VenueQuickCreateForm,
)
from .models import Gig

WIZARD_SESSION_KEY = "gig_wizard"
OFFER_FORM_SESSION_KEY = "offer_promoter_form"

WIZARD_STEP_LABELS = [
    _("Spectacle"),
    _("Organisateur"),
    _("Lieu"),
    _("Détails"),
    _("Récapitulatif"),
]


# URL name of each step, in order: "Précédent" on step N goes to step N-1.
WIZARD_STEP_URLS = [
    "gigs:wizard-show",
    "gigs:wizard-promoter",
    "gigs:wizard-venue",
    "gigs:wizard-details",
    "gigs:wizard-recap",
]


class GigWizardMixin(PlanLimitMixin):
    """Shared session handling for the gig creation wizard steps.

    The limit is checked on every step, so the last one cannot go over it either."""

    limit_key = "gigs"

    def get_wizard_data(self):
        return self.request.session.get(WIZARD_SESSION_KEY, {})

    def update_wizard_data(self, **kwargs):
        data = self.get_wizard_data()
        data.update(kwargs)
        self.request.session[WIZARD_SESSION_KEY] = data

    def require_wizard_data(self, *keys):
        """Redirect to step 1 if a prerequisite step hasn't been completed yet."""
        data = self.get_wizard_data()
        for key in keys:
            if key not in data:
                return redirect("gigs:wizard-show")
        return None

    def wizard_context(self, step, **extra):
        previous_url = reverse(WIZARD_STEP_URLS[step - 2]) if step > 1 else None
        return {
            "step": step,
            "wizard_steps": WIZARD_STEP_LABELS,
            "previous_url": previous_url,
            **extra,
        }


class GigWizardShowStepView(GigWizardMixin, View):
    template_name = "gigs/wizard/step_show.html"

    def get(self, request):
        data = self.get_wizard_data()
        choice_form = GigShowStepForm(tenant=request.tenant, initial={"show": data.get("show_id")})
        create_form = ShowQuickCreateForm()
        return render(request, self.template_name, self._context(choice_form, create_form))

    def post(self, request):
        if request.POST.get("mode") == "new" and limit_reached(request.tenant, "shows"):
            raise PermissionDenied(_("Limite de votre formule atteinte."))
        if request.POST.get("mode") == "new":
            create_form = ShowQuickCreateForm(request.POST)
            choice_form = GigShowStepForm(tenant=request.tenant)
            if create_form.is_valid():
                show = create_form.save(commit=False)
                show.tenant = request.tenant
                show.save()
                self.update_wizard_data(show_id=show.pk)
                return redirect("gigs:wizard-promoter")
        else:
            choice_form = GigShowStepForm(request.POST, tenant=request.tenant)
            create_form = ShowQuickCreateForm()
            if choice_form.is_valid():
                self.update_wizard_data(show_id=choice_form.cleaned_data["show"].pk)
                return redirect("gigs:wizard-promoter")

        return render(request, self.template_name, self._context(choice_form, create_form))

    def _context(self, choice_form, create_form):
        has_choices = choice_form.fields["show"].queryset.exists()
        return self.wizard_context(
            1, choice_form=choice_form, create_form=create_form, has_choices=has_choices
        )


class GigWizardPromoterStepView(GigWizardMixin, View):
    template_name = "gigs/wizard/step_promoter.html"

    def get(self, request):
        redirect_response = self.require_wizard_data("show_id")
        if redirect_response:
            return redirect_response
        data = self.get_wizard_data()
        choice_form = GigPromoterStepForm(
            tenant=request.tenant, initial={"promoter": data.get("promoter_id")}
        )
        create_form = PromoterQuickCreateForm()
        return render(request, self.template_name, self._context(choice_form, create_form))

    def post(self, request):
        redirect_response = self.require_wizard_data("show_id")
        if redirect_response:
            return redirect_response

        if request.POST.get("mode") == "new":
            create_form = PromoterQuickCreateForm(request.POST)
            choice_form = GigPromoterStepForm(tenant=request.tenant)
            if create_form.is_valid():
                promoter = create_form.save(commit=False)
                promoter.tenant = request.tenant
                promoter.save()
                self.update_wizard_data(promoter_id=promoter.pk)
                return redirect("gigs:wizard-venue")
        else:
            choice_form = GigPromoterStepForm(request.POST, tenant=request.tenant)
            create_form = PromoterQuickCreateForm()
            if choice_form.is_valid():
                self.update_wizard_data(promoter_id=choice_form.cleaned_data["promoter"].pk)
                return redirect("gigs:wizard-venue")

        return render(request, self.template_name, self._context(choice_form, create_form))

    def _context(self, choice_form, create_form):
        has_choices = choice_form.fields["promoter"].queryset.exists()
        return self.wizard_context(
            2, choice_form=choice_form, create_form=create_form, has_choices=has_choices
        )


class GigWizardVenueStepView(GigWizardMixin, View):
    template_name = "gigs/wizard/step_venue.html"

    def chosen_promoter(self, data):
        """The organiser picked at the previous step (this structure's own, or None)."""
        return Promoter.objects.filter(
            tenant=self.request.tenant, pk=data.get("promoter_id")
        ).first()

    def get(self, request):
        redirect_response = self.require_wizard_data("show_id", "promoter_id")
        if redirect_response:
            return redirect_response
        data = self.get_wizard_data()
        choice_form = GigVenueStepForm(
            tenant=request.tenant,
            promoter=self.chosen_promoter(data),
        )
        # A venue already chosen is kept; else the usual one, when there is no doubt (ORG-07).
        only_usual = next(iter(choice_form.usual)) if len(choice_form.usual) == 1 else None
        choice_form.initial["venue"] = data.get("venue_id") or only_usual
        create_form = VenueQuickCreateForm()
        return render(request, self.template_name, self._context(choice_form, create_form))

    def post(self, request):
        redirect_response = self.require_wizard_data("show_id", "promoter_id")
        if redirect_response:
            return redirect_response

        if request.POST.get("mode") == "new":
            create_form = VenueQuickCreateForm(request.POST)
            choice_form = GigVenueStepForm(
                tenant=request.tenant, promoter=self.chosen_promoter(self.get_wizard_data())
            )
            if create_form.is_valid():
                venue = create_form.save(commit=False)
                venue.tenant = request.tenant
                venue.save()
                promoter = self.chosen_promoter(self.get_wizard_data())
                if promoter is not None:  # a new venue is linked to the organiser of this date
                    venue.promoters.add(promoter)
                self.update_wizard_data(venue_id=venue.pk)
                return redirect("gigs:wizard-details")
        else:
            choice_form = GigVenueStepForm(
                request.POST,
                tenant=request.tenant,
                promoter=self.chosen_promoter(self.get_wizard_data()),
            )
            create_form = VenueQuickCreateForm()
            if choice_form.is_valid():
                self.update_wizard_data(venue_id=choice_form.cleaned_data["venue"].pk)
                return redirect("gigs:wizard-details")

        return render(request, self.template_name, self._context(choice_form, create_form))

    def _context(self, choice_form, create_form):
        has_choices = choice_form.fields["venue"].queryset.exists()
        return self.wizard_context(
            3, choice_form=choice_form, create_form=create_form, has_choices=has_choices
        )


class GigWizardDetailsStepView(GigWizardMixin, View):
    template_name = "gigs/wizard/step_details.html"

    def get(self, request):
        redirect_response = self.require_wizard_data("show_id", "promoter_id", "venue_id")
        if redirect_response:
            return redirect_response
        data = self.get_wizard_data()
        form = GigDetailsStepForm(
            initial={
                "date": data.get("date"),
                "option_expires_on": data.get("option_expires_on"),
                "price": data.get("price"),
                "event_name": data.get("event_name", ""),
            }
        )
        return self.render_step(form)

    def post(self, request):
        redirect_response = self.require_wizard_data("show_id", "promoter_id", "venue_id")
        if redirect_response:
            return redirect_response

        form = GigDetailsStepForm(request.POST)
        if form.is_valid():
            expires_on = form.cleaned_data["option_expires_on"]
            self.update_wizard_data(
                date=form.cleaned_data["date"].isoformat(),
                option_expires_on=expires_on.isoformat() if expires_on else "",
                price=str(form.cleaned_data["price"]),
                event_name=form.cleaned_data["event_name"],
            )
            return redirect("gigs:wizard-recap")

        return self.render_step(form)

    def render_step(self, form):
        extra = {}
        if is_tenant_owner(self.request.user, self.request.tenant):
            # The wizard is boosted: its target and selection must not apply to this request.
            form.fields["price"].widget.attrs.update(
                {
                    "hx-get": reverse("gigs:wizard-estimate"),
                    "hx-trigger": "input changed delay:500ms",
                    "hx-target": "#price-estimate",
                    "hx-swap": "innerHTML",
                    "hx-select": "unset",
                    "hx-sync": "this:replace",
                }
            )
            extra = estimate_context(
                self.request.tenant, self.get_wizard_data(), form["price"].value()
            )
        return render(self.request, self.template_name, self.wizard_context(4, form=form, **extra))


def estimate_context(tenant, data, raw_price):
    """Paratge of the date being created, at the price being typed. Nothing is saved.

    The show is the one of the session, never of the URL; an unusable price gives no figure.
    """
    show = get_object_or_404(Show, pk=data["show_id"], tenant=tenant)
    locked = not has_feature(tenant, "paratge")
    try:
        price = services.clean_price(raw_price)
    except services.CannotChangePrice:
        return {"estimate_show": show, "paratge_locked": locked}
    result, missing = finance_services.show_paratge(show, price=price)
    return {"estimate_show": show, "paratge_locked": locked, "estimate": result, "missing": missing}


class GigWizardEstimateView(GigWizardMixin, View):
    """The Paratge panel of the price step, recomputed by HTMX (GET only, owner only).
    Outside the Paratge offer, only the traffic light."""

    http_method_names = ["get"]

    def get(self, request):
        if not is_tenant_owner(request.user, request.tenant):
            raise PermissionDenied
        redirect_response = self.require_wizard_data("show_id")
        if redirect_response:
            return redirect_response
        data = self.get_wizard_data()
        context = estimate_context(request.tenant, data, request.GET.get("price"))
        return render(request, "gigs/wizard/_estimate.html", context)


class GigWizardRecapView(GigWizardMixin, View):
    template_name = "gigs/wizard/recap.html"

    def get(self, request):
        redirect_response = self.require_wizard_data(
            "show_id", "promoter_id", "venue_id", "date", "price"
        )
        if redirect_response:
            return redirect_response

        data = self.get_wizard_data()
        show, promoter, venue = services.get_wizard_related_objects(request.tenant, data)
        context = self.wizard_context(
            5,
            show=show,
            promoter=promoter,
            venue=venue,
            date=datetime.date.fromisoformat(data["date"]),
            option_expires_on=(
                datetime.date.fromisoformat(data["option_expires_on"])
                if data.get("option_expires_on")
                else None
            ),
            price=data["price"],
            event_name=data.get("event_name", ""),
        )
        return render(request, self.template_name, context)

    def post(self, request):
        redirect_response = self.require_wizard_data(
            "show_id", "promoter_id", "venue_id", "date", "price"
        )
        if redirect_response:
            return redirect_response

        data = self.get_wizard_data()
        gig = services.create_gig_from_wizard_data(request.tenant, data, user=request.user)
        del request.session[WIZARD_SESSION_KEY]
        # The date page then offers to send the organiser's form, once (DAT-03).
        request.session[OFFER_FORM_SESSION_KEY] = gig.pk
        messages.success(request, _("La date a bien été créée."))
        return redirect("gigs:detail", pk=gig.pk)


class GigListView(TenantScopedMixin, ListView):
    """ "Mes dates": upcoming gigs first (soonest on top), then past ones, then cancelled ones."""

    model = Gig
    template_name = "gigs/gig_list.html"
    results_template_name = "gigs/_gig_results.html"

    def get_filter_form(self):
        if not hasattr(self, "_filter_form"):
            self._filter_form = GigFilterForm(self.request.GET, tenant=self.request.tenant)
        return self._filter_form

    def get_queryset(self):
        """The dates shown. Also keeps what the filter chips count: the same dates before the
        status chip is applied."""
        form = self.get_filter_form()
        self.base = form.apply(super().get_queryset(), with_status=False)
        self.upcoming = radar_rules.attach_findings(
            self.base.exclude(status=Gig.Status.CANCELLED)
            .filter(date__gte=timezone.localdate())
            .select_related("show", "promoter", "venue", "tenant", "contract")
            .prefetch_related("confirmations")
            .order_by("date"),
            owner=is_tenant_owner(self.request.user, self.request.tenant),
        )
        self.attention_ids = {gig.pk for gig in self.upcoming if gig.radar}
        self.status = form.cleaned_data.get("status", "")
        if self.status == form.ATTENTION:
            queryset = self.base.filter(pk__in=self.attention_ids)
        else:
            queryset = form.apply(self.base)
        return queryset.select_related("show", "venue", "promoter")

    def get_template_names(self):
        if wants_fragment(self.request):
            return [self.results_template_name]
        return super().get_template_names()

    def _status_chips(self):
        totals = dict(self.base.values_list("status").annotate(total=Count("pk")).order_by())
        chips = [
            ("", _("Toutes"), sum(totals.values())),
            (GigFilterForm.ATTENTION, _("À regarder"), len(self.attention_ids)),
            (Gig.Status.OPTION, _("Options"), totals.get(Gig.Status.OPTION, 0)),
            (Gig.Status.CONFIRMED, _("Confirmées"), totals.get(Gig.Status.CONFIRMED, 0)),
            (Gig.Status.SIGNED, _("Signées"), totals.get(Gig.Status.SIGNED, 0)),
        ]
        cancelled = totals.get(Gig.Status.CANCELLED, 0)
        if cancelled or self.status == Gig.Status.CANCELLED:
            chips.append((Gig.Status.CANCELLED, _("Annulées"), cancelled))
        return [
            {"value": value, "label": label, "count": count, "active": value == self.status}
            for value, label, count in chips
        ]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = timezone.localdate()
        gigs = context["object_list"]
        shown = {gig.pk for gig in gigs}
        context["upcoming_gigs"] = services.attach_progress(
            [gig for gig in self.upcoming if gig.pk in shown]
        )
        context["past_gigs"] = services.attach_progress(
            gigs.exclude(status=Gig.Status.CANCELLED).filter(date__lt=today).order_by("-date")
        )
        context["cancelled_gigs"] = gigs.filter(status=Gig.Status.CANCELLED).order_by("-date")
        if is_tenant_owner(self.request.user, self.request.tenant):
            finance_services.attach_lights(context["upcoming_gigs"] + context["past_gigs"])
        context["filter_form"] = self.get_filter_form()
        context["status_chips"] = self._status_chips()
        context["figures"] = bord.figures_for_gigs(
            self.request.tenant,
            gigs,
            with_fees=is_tenant_owner(self.request.user, self.request.tenant),
        )
        context["has_any_gig"] = Gig.objects.filter(tenant=self.request.tenant).exists()
        context["gig_count"] = (
            len(context["upcoming_gigs"])
            + len(context["past_gigs"])
            + len(context["cancelled_gigs"])
        )
        return context


class GigCalendarView(TenantScopedMixin, TemplateView):
    """Monthly calendar of "Mes dates": a grid of the month plus the list of its gigs."""

    template_name = "gigs/gig_calendar.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        month_start = services.parse_month(self.request.GET.get("mois"))
        gigs = (
            Gig.objects.filter(
                tenant=self.request.tenant,
                date__year=month_start.year,
                date__month=month_start.month,
            )
            .select_related("show", "venue", "promoter")
            .order_by("date", "pk")
        )
        figures = bord.figures_for_gigs(
            self.request.tenant,
            gigs,
            with_fees=is_tenant_owner(self.request.user, self.request.tenant),
        )
        # What the cards need: locks, roadmap sharing, progress.
        gigs = services.attach_progress(services.with_roadmap_sharing(services.with_locks(gigs)))
        if is_tenant_owner(self.request.user, self.request.tenant):
            finance_services.attach_lights(gigs)
        previous_month = (month_start - datetime.timedelta(days=1)).replace(day=1)
        next_month = (month_start + datetime.timedelta(days=32)).replace(day=1)
        monday = datetime.date(2024, 1, 1)  # a Monday: gives the localized weekday names
        context.update(
            month_start=month_start,
            weeks=services.build_month_grid(month_start, gigs),
            gigs=gigs,
            figures=figures,
            weekdays=[date_format(monday + datetime.timedelta(days=i), "D") for i in range(7)],
            previous_month=previous_month
            if previous_month.year in services.CALENDAR_YEARS
            else None,
            next_month=next_month if next_month.year in services.CALENDAR_YEARS else None,
            is_current_month=month_start == timezone.localdate().replace(day=1),
        )
        return context


class GigCalendarExportView(PlanFeatureRequiredMixin, View):
    """The upcoming dates of the structure as an .ics file (cancelled ones are left out)."""

    required_feature = "agenda"

    def get(self, request):
        gigs = (
            Gig.objects.filter(tenant=request.tenant, date__gte=timezone.localdate())
            .select_related("show", "venue", "promoter")
            .order_by("date", "pk")
        )
        content = ical.build(
            gigs, lambda gig: request.build_absolute_uri(reverse("gigs:detail", args=[gig.pk]))
        )
        return ical.response(content, "mes-dates.ics")


class GigIcalView(PlanFeatureRequiredMixin, View):
    """One date as an .ics file."""

    required_feature = "agenda"

    def get(self, request, pk):
        gig = get_object_or_404(
            Gig.objects.select_related("show", "venue", "promoter"), pk=pk, tenant=request.tenant
        )
        content = ical.build(
            [gig], lambda g: request.build_absolute_uri(reverse("gigs:detail", args=[g.pk]))
        )
        return ical.response(content, f"date-{gig.date:%Y-%m-%d}.ics")


def cachet_form(member, data=None):
    return MemberCachetForm(data, instance=member, prefix=f"m{member.pk}")


def paratge_context(gig, form=None, query=None):
    """The Paratge card of a date: owner only, never for a cancelled date.

    `query` holds the levers of "Et si…" once the artist asked for a simulation.
    """
    estimate = finance_services.gig_paratge(gig)
    context = {
        "gig": gig,
        "paratge": estimate,
        "costs_form": form or GigCostsForm(instance=gig),
    }
    if not estimate.result:  # no lever fills in missing data
        return context
    members = []
    if estimate.from_team:
        members = [
            m
            for m in gig.members.all()
            if m.tenant_id == gig.tenant_id
            and finance_services.member_cost(m, gig.tenant.employer_cost_rate)
        ]
    sim_form = GigSimulationForm(
        query,
        members=members,
        costs=finance_services.date_costs(gig),
        pending=finance_services.show_funding(gig.show)["pending"],
    )
    context["sim_form"] = sim_form
    if sim_form.is_bound and sim_form.is_valid():
        context["simulation"] = finance_services.gig_paratge(gig, **sim_form.levers())
    if gig.status == Gig.Status.OPTION:
        context["counter_price"] = _counter_price(gig, sim_form, estimate.result)
    return context


def _counter_price(gig, sim_form, result):
    """The price of the counter-offer: the one typed in "Et si…", else the advised one when it
    is above the price of the date, else the price of the date (None when that is zero)."""
    typed = sim_form.cleaned_data.get("price") if sim_form.is_bound else None
    return typed or max(result.advised_price or gig.price, gig.price) or None


class GigDetailView(TenantScopedMixin, DetailView):
    model = Gig
    template_name = "gigs/gig_detail.html"

    def get_queryset(self):
        return super().get_queryset().select_related("show", "promoter", "venue")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        owner = is_tenant_owner(self.request.user, self.request.tenant)
        context["balance"] = finance_services.gig_balance(self.object, with_fees=owner)
        context["progress"] = services.date_progress(self.object)
        context["overall_percent"] = services.overall_progress(context["progress"])
        context["tasks"] = todo.gig_todo(self.object, context["progress"], owner=owner)
        boxes = {
            item["key"]: item
            for section in checklist.checklist_sections(self.object)
            for item in section["items"]
        }
        for volet in context["progress"]:
            volet["boxes"] = [boxes[key] for key in checklist.VOLET_ITEMS.get(volet["key"], [])]
        context["closing_boxes"] = [boxes[key] for key in checklist.VOLET_ITEMS["cloture"]]
        context["program"] = RoadmapSlot.objects.filter(
            tenant=self.request.tenant, roadmap__gig=self.object
        ).order_by(Coalesce("day", Value(self.object.date)), "time", "id")
        timeline = services.gig_timeline(self.object)
        context["timeline"] = timeline
        # "Suivi" shows the furthest milestone reached and the first one after it.
        reached = max((i for i, step in enumerate(timeline) if step["day"]), default=-1)
        context["last_step"] = timeline[reached] if reached >= 0 else None
        context["coming_step"] = next((s for s in timeline[reached + 1 :] if not s["day"]), None)
        context["contacts"] = services.gig_contacts(self.object)
        context["documents"] = services.gig_documents(self.object)
        invitation = addressbook_services.latest_invitation(self.object.promoter)
        context["invitation"] = invitation
        context["tour_request"] = roadmap_tour_requests.latest_request(self.object)
        if invitation and invitation.status == invitation.Status.ACTIVE:
            context["invitation_url"] = self.request.build_absolute_uri(
                addressbook_services.invitation_path(invitation.token)
            )
            context["mail"] = mail.form_mail(self.object, context["invitation_url"])
        # Offered once, right after the date is created, and only if the organiser has not
        # already answered.
        offered = self.request.session.pop(OFFER_FORM_SESSION_KEY, None)
        context["offer_form"] = offered == self.object.pk and (
            invitation is None or invitation.status != invitation.Status.ANSWERED
        )
        context["price_changes"] = list(self.object.price_changes.all())
        context["crew"] = list(self.object.members.select_related("person", "gig__show"))
        context["team_total"] = Person.objects.filter(tenant=self.request.tenant).count()
        context["team_on_gig"] = sum(1 for member in context["crew"] if member.person_id)
        # "Équipe de la date" (F-88): the cachets are private (owner only).
        context["is_owner"] = owner
        if context["is_owner"]:
            locked = not has_feature(self.request.tenant, "paratge")
            context["paratge_locked"] = locked
            context["light"] = finance_services.gig_light(self.object)
            if locked:
                context["paratge"] = context["light"]
            elif self.object.status != Gig.Status.CANCELLED:
                context |= paratge_context(
                    self.object, kwargs.get("costs_form"), kwargs.get("sim_query")
                )
            # Bound forms are passed back by GigCachetsView when a value is refused.
            bound = kwargs.get("cachet_forms", {})
            context["crew_rows"] = [
                (
                    member,
                    bound.get(member.pk) or cachet_form(member),
                    missing_items(member, member.person) if member.person else [],
                )
                for member in context["crew"]
            ]
        context["cast_missing"] = roadmap_services.cast_not_on_gig(self.object)
        context["team_choices"] = roadmap_services.available_team(self.object)
        return context


class GigTransitionView(TenantScopedMixin, View):
    """Base for the POST-only buttons that change a gig's status."""

    http_method_names = ["post"]
    success_message = ""

    def apply(self, gig):
        raise NotImplementedError

    def get_success_message(self, gig):
        return self.success_message

    def post(self, request, pk):
        gig = get_object_or_404(Gig, pk=pk, tenant=request.tenant)
        try:
            self.apply(gig)
        except services.InvalidTransition as error:
            messages.error(request, error.args[0])
        else:
            messages.success(request, self.get_success_message(gig))
        return redirect("gigs:detail", pk=gig.pk)


class GigConfirmView(GigTransitionView):
    success_message = _("La date est confirmée.")

    def apply(self, gig):
        services.change_status(gig, Gig.Status.CONFIRMED)


class GigReactivateView(GigTransitionView):
    def apply(self, gig):
        # A coming date that comes back counts again in the limit of the plan.
        if gig.date >= timezone.localdate() and limit_reached(gig.tenant, "gigs"):
            raise services.InvalidTransition(_("Limite de votre formule atteinte."))
        services.reactivate_gig(gig)

    def get_success_message(self, gig):
        if gig.status == Gig.Status.SIGNED:
            return _("La date est réactivée : son contrat signé reste valable.")
        return _("La date est réactivée : elle repasse en option.")


class GigDeleteView(OwnerRequiredMixin, View):
    """Permanent deletion, only for a gig with no legal or financial trace."""

    def _gig(self, request, pk):
        return get_object_or_404(Gig, pk=pk, tenant=request.tenant)

    def get(self, request, pk):
        gig = self._gig(request, pk)
        blockers = services.deletion_blockers(gig)
        return render(request, "gigs/gig_confirm_delete.html", {"gig": gig, "blockers": blockers})

    def post(self, request, pk):
        gig = self._gig(request, pk)
        try:
            services.delete_blank_gig(gig)
        except services.CannotDelete as error:
            messages.error(request, error.args[0])
            return redirect("gigs:detail", pk=gig.pk)
        messages.success(request, _("La date est supprimée."))
        return redirect("gigs:list")


class GigCancelView(GigTransitionView):
    """Cancelling asks for a confirmation first; the gig is kept, never deleted (F-36)."""

    http_method_names = ["get", "post"]
    success_message = _("La date est annulée. Elle reste consultable dans votre historique.")

    def get(self, request, pk):
        gig = get_object_or_404(Gig, pk=pk, tenant=request.tenant)
        open_invoices = (
            Invoice.objects.filter(tenant=request.tenant, gig=gig, status=Invoice.Status.ISSUED)
            .exclude(kind=Invoice.Kind.CREDIT_NOTE)
            .order_by("number")
        )
        paid_invoices = (
            Invoice.objects.filter(
                tenant=request.tenant,
                gig=gig,
                status__in=(Invoice.Status.ISSUED, Invoice.Status.PAID),
                payments__isnull=False,
            )
            .exclude(kind=Invoice.Kind.CREDIT_NOTE)
            .order_by("number")
            .distinct()
        )
        return render(
            request,
            "gigs/gig_confirm_cancel.html",
            {"gig": gig, "open_invoices": open_invoices, "paid_invoices": paid_invoices},
        )

    def apply(self, gig):
        services.change_status(gig, Gig.Status.CANCELLED)


class GigPriceView(TenantScopedMixin, View):
    """Quick edit of the price of a gig, from its card on the calendar.

    HTMX swaps the price block of the card; without JavaScript the same view serves a page.
    `?vue=affichage` gives back the plain display (the "Annuler" button).
    """

    def _gig(self, request, pk):
        queryset = services.with_locks(Gig.objects.filter(tenant=request.tenant))
        return get_object_or_404(queryset, pk=pk)

    def _block(self, request, gig, form=None, saved=False):
        context = {"gig": gig, "form": form, "saved": saved}
        return render(request, "gigs/_price.html", context)

    def _page(self, request, gig, form):
        context = {
            "gig": gig,
            "form": form,
            "blockers": services.price_blockers(gig),
            "price_changes": list(gig.price_changes.all()),
        }
        return render(request, "gigs/gig_price.html", context)

    def get(self, request, pk):
        gig = self._gig(request, pk)
        form = None if gig.price_locked else PriceForm(initial={"price": gig.price})
        if wants_fragment(request):
            if request.GET.get("vue") == "affichage":
                form = None
            return self._block(request, gig, form)
        return self._page(request, gig, form)

    def post(self, request, pk):
        gig = self._gig(request, pk)
        form = PriceForm(request.POST)
        if form.is_valid():
            try:
                services.change_price(
                    gig, form.cleaned_data["price"], request.user, form.cleaned_data["note"]
                )
            except services.CannotChangePrice as error:
                form.add_error("price", error.args[0])
            else:
                if wants_fragment(request):
                    return self._block(request, self._gig(request, pk), saved=True)
                messages.success(request, _("Le prix est enregistré."))
                return redirect("gigs:detail", pk=gig.pk)
        if wants_fragment(request):
            return self._block(request, gig, form)
        return self._page(request, gig, form)


class GigTermsView(TenantScopedMixin, View):
    """Quick edit of the payment terms of the contract (instalment dates, payment method).

    Same mechanics as `GigPriceView`: HTMX swaps the block of the card, a page serves the
    no-JavaScript case, `?vue=affichage` is the "Annuler" button.
    """

    def _gig(self, request, pk):
        queryset = services.with_locks(Gig.objects.filter(tenant=request.tenant))
        return get_object_or_404(queryset, pk=pk)

    def _block(self, request, gig, form=None, saved=False):
        context = {"gig": gig, "form": form, "saved": saved}
        return render(request, "gigs/_terms.html", context)

    def _page(self, request, gig, form):
        return render(request, "gigs/gig_terms.html", {"gig": gig, "form": form})

    def get(self, request, pk):
        gig = self._gig(request, pk)
        form = None if gig.terms_locked else TermsForm(instance=gig)
        if wants_fragment(request):
            if request.GET.get("vue") == "affichage":
                form = None
            return self._block(request, gig, form)
        return self._page(request, gig, form)

    def post(self, request, pk):
        gig = self._gig(request, pk)
        # A copy, not the gig itself: the rules need its date and its current terms.
        probe = Gig(
            pk=gig.pk,
            tenant=gig.tenant,
            date=gig.date,
            deposit_term=gig.deposit_term,
            balance_term=gig.balance_term,
        )
        form = TermsForm(request.POST, instance=probe)
        if form.is_valid():
            try:
                services.update_terms(gig, **form.cleaned_data)
            except services.CannotChangeTerms as error:
                form.add_error(None, error.args[0])
            else:
                if wants_fragment(request):
                    return self._block(request, self._gig(request, pk), saved=True)
                messages.success(request, _("Les échéances sont enregistrées."))
                return redirect("gigs:detail", pk=gig.pk)
        if wants_fragment(request):
            return self._block(request, gig, form)
        return self._page(request, gig, form)


class GigChecklistView(TenantScopedMixin, View):
    """The former checklist page (F-83): its boxes are now on the date page."""

    def get(self, request, pk):
        gig = get_object_or_404(Gig, pk=pk, tenant=request.tenant)
        return redirect("gigs:detail", pk=gig.pk)


class GigChecklistItemView(TenantScopedMixin, View):
    """Tick or untick one box; the others are never touched. Any member of the tenant may."""

    http_method_names = ["post"]

    def post(self, request, pk):
        gig = get_object_or_404(Gig, pk=pk, tenant=request.tenant)
        key = request.POST.get("item", "")
        try:
            checklist.set_item(gig, key, request.POST.get("value") == "true", request.user)
        except checklist.InvalidChecklistItem:
            return HttpResponseBadRequest()
        if not wants_fragment(request):
            return redirect(reverse("gigs:detail", args=[gig.pk]) + f"#checklist-{key}")
        if key in checklist.STEP_KEYS:
            # A step moves the counters and the to-do list: reload the whole page.
            return HttpResponse(headers={"HX-Refresh": "true"})
        item = next(
            i
            for section in checklist.checklist_sections(gig)
            for i in section["items"]
            if i["key"] == key
        )
        return render(request, "gigs/_checklist_item.html", {"gig": gig, "item": item})


class GigTeamAddView(TenantScopedMixin, View):
    """POST only: put people of the structure's team on this date (F-88).

    `person` adds one person; `cast=1` adds the people of the show's cast who are not there yet.
    The details copied to the date are the same as from the roadmap editor.
    """

    http_method_names = ["post"]

    def post(self, request, pk):
        gig = get_object_or_404(Gig.objects.select_related("show"), pk=pk, tenant=request.tenant)
        if request.POST.get("cast"):
            people = list(roadmap_services.cast_not_on_gig(gig))
        else:
            person_id = request.POST.get("person", "")
            people = (
                list(Person.objects.filter(pk=person_id, tenant=request.tenant))
                if person_id.isdigit()
                else []
            )
            if not people:
                messages.error(request, _("Choisissez une personne de votre équipe."))
        for person in people:
            try:
                roadmap_services.add_team_member(gig, person)
            except roadmap_services.AlreadyOnTheGig as error:
                messages.error(request, error.args[0])
        if people:
            roadmap_services.bump_version(roadmap_services.get_or_create_roadmap(gig))
            messages.success(request, _("L'équipe de la date est à jour."))
        return redirect(f"{reverse('gigs:detail', args=[gig.pk])}#equipe")


class GigCachetsView(TenantScopedMixin, View):
    """POST only, owner only: the cachets of the whole team of a date, saved all or nothing."""

    http_method_names = ["post"]

    def post(self, request, pk):
        if not is_tenant_owner(request.user, request.tenant):
            raise PermissionDenied
        gig = get_object_or_404(Gig, pk=pk, tenant=request.tenant)
        members = gig.members.filter(tenant=request.tenant, person__isnull=False)
        # A person added since the page was shown is not in the POST: their cachet is kept.
        forms = {
            member.pk: cachet_form(member, request.POST)
            for member in members.select_related("person")
            if any(f"m{member.pk}-{name}" in request.POST for name in MemberCachetForm.base_fields)
        }
        # A list, not a generator: every row must show its own errors.
        if not all([form.is_valid() for form in forms.values()]):
            messages.error(
                request, _("Aucun cachet n'a été enregistré : corrigez les valeurs signalées.")
            )
            page = GigDetailView(object=gig)
            page.setup(request, pk=pk)
            return page.render_to_response(page.get_context_data(cachet_forms=forms))
        with transaction.atomic():
            for form in forms.values():
                form.save()
        messages.success(request, _("Les cachets sont enregistrés."))
        return redirect(f"{reverse('gigs:detail', args=[gig.pk])}#equipe")


class GigCostsView(TenantScopedMixin, View):
    """POST only, owner only: the costs of a date, from its Paratge card."""

    http_method_names = ["post"]

    def post(self, request, pk):
        if not is_tenant_owner(request.user, request.tenant) or not has_feature(
            request.tenant, "paratge"
        ):
            raise PermissionDenied
        gigs = Gig.objects.filter(tenant=request.tenant).exclude(status=Gig.Status.CANCELLED)
        gig = get_object_or_404(gigs, pk=pk)
        form = GigCostsForm(request.POST, instance=gig)
        saved = form.is_valid()
        if saved:
            gig.save(update_fields=Gig.COST_FIELDS)
        else:
            gig.refresh_from_db()  # the form wrote its valid values on the instance
        if wants_fragment(request):
            context = paratge_context(gig, None if saved else form) | {
                "saved": saved,
                # The light of the header is refreshed out of band.
                "light": finance_services.gig_light(gig),
                "oob": True,
            }
            return render(request, "gigs/_paratge_card.html", context)
        if saved:
            messages.success(request, _("Les frais de la date sont enregistrés."))
            return redirect(f"{reverse('gigs:detail', args=[gig.pk])}#paratge")
        page = GigDetailView(object=gig)
        page.setup(request, pk=pk)
        return page.render_to_response(page.get_context_data(costs_form=form))


class GigSimulationView(TenantScopedMixin, View):
    """ "Et si…" (owner only): GET only, it computes and writes nothing."""

    http_method_names = ["get"]

    def get(self, request, pk):
        if not is_tenant_owner(request.user, request.tenant) or not has_feature(
            request.tenant, "paratge"
        ):
            raise PermissionDenied
        gigs = Gig.objects.filter(tenant=request.tenant).exclude(status=Gig.Status.CANCELLED)
        gig = get_object_or_404(gigs.select_related("show", "promoter", "venue"), pk=pk)
        if wants_fragment(request):
            context = paratge_context(gig, query=request.GET)
            return render(request, "gigs/_paratge_simulation.html", context)
        page = GigDetailView(object=gig)
        page.setup(request, pk=pk)
        return page.render_to_response(page.get_context_data(sim_query=request.GET))

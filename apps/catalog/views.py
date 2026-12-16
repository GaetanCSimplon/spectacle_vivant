from copy import copy

from django.contrib import messages
from django.db.models import ProtectedError
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from apps.accounts.services import is_tenant_owner
from apps.core.views import (
    OwnerRequiredMixin,
    PlanFeatureRequiredMixin,
    PlanLimitMixin,
    SearchListMixin,
    TenantScopedMixin,
    wants_fragment,
)
from apps.finance.services import show_funding, show_paratge, show_totals
from apps.tenants.plans import has_feature

from .forms import ShowForm, ShowFundingForm, SurplusForm
from .models import Show, ShowFunding


class ShowListView(TenantScopedMixin, SearchListMixin, ListView):
    model = Show
    template_name = "catalog/show_list.html"
    results_template_name = "catalog/_show_results.html"
    search_fields = ["title", "group_name"]

    def get_queryset(self):
        queryset = super().get_queryset().order_by("title")
        artist = self.request.GET.get("artiste", "")
        return queryset.filter(group_name=artist) if artist else queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        tenant = self.request.tenant
        context["artist"] = self.request.GET.get("artiste", "")
        context["artists"] = (
            Show.objects.filter(tenant=tenant)
            .exclude(group_name="")
            .values_list("group_name", flat=True)
            .distinct()
            .order_by("group_name")
        )
        shows = list(context["object_list"])
        if shows and is_tenant_owner(self.request.user, tenant):
            rows, context["totals"] = show_totals(tenant, [show.pk for show in shows])
            context["figures"] = [(show, rows[show.pk]) for show in shows]
        return context


def _funding_form(show, funding=None, data=None):
    # Several forms on one card: field ids must differ.
    key = funding.pk if funding else "new"
    instance = funding or ShowFunding(tenant=show.tenant, show=show)
    return ShowFundingForm(data, instance=instance, auto_id=f"id_funding{key}_%s")


def model_card_context(show, bound=None):
    """What the "Mon modèle" card shows (owner only). `bound` is a refused form."""
    totals = show_funding(show)
    typical, missing = show_paratge(show, totals)
    fundings = list(show.fundings.filter(tenant=show.tenant))
    new_form = _funding_form(show)
    for funding in fundings:
        # A copy: validating a refused form must not change the line that is displayed.
        funding.form = _funding_form(show, copy(funding))
        if bound is not None and bound.instance.pk == funding.pk:
            funding.form = bound
    if bound is not None and bound.instance.pk is None:
        new_form = bound
    return {
        "show": show,
        "is_owner": True,
        "typical": typical,
        "missing": missing,
        "totals": totals,
        "fundings": fundings,
        "new_form": new_form,
        "surplus_form": SurplusForm(instance=show),
    }


def show_detail_context(show):
    return {
        "show": show,
        "cast": show.cast.all(),
        "gigs": show.gigs.select_related("show", "promoter", "venue").order_by("-date"),
    }


class ShowDetailView(TenantScopedMixin, DetailView):
    model = Show
    template_name = "catalog/show_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context |= show_detail_context(self.object)
        if is_tenant_owner(self.request.user, self.request.tenant) and has_feature(
            self.request.tenant, "paratge"
        ):
            context |= model_card_context(self.object)
        return context


class ShowFundingView(PlanFeatureRequiredMixin, OwnerRequiredMixin, View):
    """Add, change or delete a funding, or choose what to do with the surplus (owner only).

    HTMX swaps the whole "Mon modèle" card, so the figures follow; without JavaScript the
    same POST comes back to the show page. A show or a funding of another tenant is a 404.
    """

    required_feature = "paratge"

    def post(self, request, pk):
        show = get_object_or_404(Show.objects.filter(tenant=request.tenant), pk=pk)
        action = request.POST.get("action")
        funding = None
        funding_id = request.POST.get("funding")
        if funding_id:
            if not funding_id.isdecimal():
                raise Http404
            funding = get_object_or_404(
                ShowFunding, pk=funding_id, show=show, tenant=request.tenant
            )

        if action == "delete" and funding:
            funding.delete()
            return self._done(request, show, _("Le financement est supprimé."))
        if action == "surplus":
            form = SurplusForm(request.POST, instance=show)
        else:
            form = _funding_form(show, funding, request.POST)
        if form.is_valid():
            form.save()
            return self._done(request, show, _("Enregistré."))

        if action == "surplus":  # only a forged value gets here: show what is stored
            show.refresh_from_db()
            form = None
        if wants_fragment(request):
            return render(request, "catalog/_model_card.html", model_card_context(show, form))
        context = show_detail_context(show) | model_card_context(show, form)
        return render(request, "catalog/show_detail.html", context)

    def _done(self, request, show, message):
        if wants_fragment(request):
            context = model_card_context(show) | {"saved": message}
            return render(request, "catalog/_model_card.html", context)
        messages.success(request, message)
        return redirect("catalog:show-detail", pk=show.pk)


class ShowFormMixin:
    """The form needs the tenant: it limits the team to choose from and receives new members."""

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["tenant"] = self.request.tenant
        kwargs["is_owner"] = is_tenant_owner(self.request.user, self.request.tenant)
        return kwargs


class ShowCreateView(ShowFormMixin, PlanLimitMixin, CreateView):
    limit_key = "shows"

    model = Show
    form_class = ShowForm
    template_name = "catalog/show_form.html"

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, _("Le spectacle a été créé."))
        return response


class ShowUpdateView(ShowFormMixin, TenantScopedMixin, UpdateView):
    model = Show
    form_class = ShowForm
    template_name = "catalog/show_form.html"

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, _("Le spectacle a été modifié."))
        return response


class ShowDeleteView(OwnerRequiredMixin, DeleteView):
    """RG: a show used by at least one gig cannot be deleted (Gig.show is PROTECT)."""

    model = Show
    template_name = "catalog/show_confirm_delete.html"
    success_url = reverse_lazy("catalog:show-list")

    def post(self, request, *args, **kwargs):
        try:
            response = super().post(request, *args, **kwargs)
        except ProtectedError:
            messages.error(
                request,
                _("Impossible de supprimer : ce spectacle est utilisé par au moins une date."),
            )
            return redirect("catalog:show-detail", pk=self.object.pk)
        messages.success(request, _("Le spectacle est supprimé."))
        return response


class ShowFileView(TenantScopedMixin, DetailView):
    """Download an uploaded file of a show, only for the tenant that owns it.

    Files are never linked by their /media/ URL. They are sent as attachments
    so an uploaded HTML file can never be displayed (and run) in the browser.
    """

    model = Show
    files = {"fiche-technique": "tech_sheet_file", "rider": "rider_file"}

    def get(self, request, *args, **kwargs):
        show = self.get_object()
        field = self.files.get(kwargs["kind"])
        file = getattr(show, field) if field else None
        if not file:
            raise Http404
        return FileResponse(file.open("rb"), as_attachment=True)

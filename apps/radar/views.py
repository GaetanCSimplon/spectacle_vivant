from django.shortcuts import get_object_or_404
from django.views.generic import TemplateView

from apps.accounts.services import is_tenant_owner
from apps.core.views import PlanFeatureRequiredMixin
from apps.gigs.models import Gig

from . import rules


def group_findings(findings):
    """[(gig or None, findings)]: the structure first, then one group per date, nearest first.
    The most serious alert comes first inside a group (`findings` is already sorted by that)."""
    groups = {}
    for finding in findings:
        groups.setdefault(finding.gig, []).append(finding)
    dated = sorted((g for g in groups if g), key=lambda g: (g.date, g.pk))
    return [(g, groups[g]) for g in [None, *dated] if g in groups]


class RadarView(PlanFeatureRequiredMixin, TemplateView):
    """« Ce qui coince » : everything Radar sees for the structure, most serious first."""

    template_name = "radar/radar.html"
    required_feature = "radar"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        owner = is_tenant_owner(self.request.user, self.request.tenant)
        findings = rules.all_findings(self.request.tenant, owner=owner)
        context["findings"] = findings
        context["groups"] = groups = group_findings(findings)
        context["dates_count"] = sum(1 for gig, _found in groups if gig)
        # The only coral button of the page: the first important alert, in display order.
        context["primary"] = next(
            (f for _gig, found in groups for f in found if f.severity == rules.IMPORTANT), None
        )
        context["counts"] = {
            key: sum(1 for f in findings if f.severity == key) for key in rules.SEVERITIES
        }
        return context


class RadarFragmentMixin(PlanFeatureRequiredMixin):
    """What the Radar button and its modal show: the alerts of the date being looked at (given
    as ?gig=), plus those of the structure; anywhere else, everything Radar sees."""

    required_feature = "radar"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        gig_id = self.request.GET.get("gig", "")
        owner = is_tenant_owner(self.request.user, self.request.tenant)
        if gig_id.isdigit():
            gig = get_object_or_404(Gig, pk=gig_id, tenant=self.request.tenant)
            findings = sorted(
                rules.tenant_findings(self.request.tenant) + rules.for_gig(gig, owner=owner),
                key=lambda f: rules.ORDER[f.severity],
            )
            context["gig"] = gig
        else:
            findings = rules.all_findings(self.request.tenant, owner=owner)
        context["findings"] = findings
        context["counts"] = {
            key: sum(1 for f in findings if f.severity == key) for key in rules.SEVERITIES
        }
        return context


class RadarButtonView(RadarFragmentMixin, TemplateView):
    """The round Radar button with its notification (reloaded after every action)."""

    template_name = "radar/_button.html"


class RadarPanelView(RadarFragmentMixin, TemplateView):
    """The content of the Radar modal, read when the button is clicked."""

    template_name = "radar/_panel.html"

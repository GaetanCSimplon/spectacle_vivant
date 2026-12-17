"""The plans (Découverte, Pilotage, Collectif): what each one gives, and what it is used for.

The only place that knows the rules: views and templates ask `has_feature` and `limit_reached`,
nobody copies the table. Over a limit, a structure keeps reading and editing what exists; only
creating is refused. `None` as a limit means "no limit".
"""

from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .models import Tenant

Plan = Tenant.Plan

# Features of Pilotage, then the ones that only Collectif has.
_PILOTAGE = {
    "radar",
    "roadmaps",
    "tour_documents",
    "social",
    "accounting_exports",
    "agenda",
    "budget_detail",
    "contract_clauses",
}
_COLLECTIF = _PILOTAGE | {"paratge", "artist_space", "e_signature"}

PLANS = {
    Plan.DECOUVERTE: {
        "features": frozenset(),
        "limits": {"gigs": 10, "contacts": 30, "shows": 1, "accesses": 1},
    },
    Plan.PILOTAGE: {
        "features": frozenset(_PILOTAGE),
        "limits": {"gigs": None, "contacts": None, "shows": None, "accesses": 1},
    },
    Plan.COLLECTIF: {
        "features": frozenset(_COLLECTIF),
        "limits": {"gigs": None, "contacts": None, "shows": None, "accesses": 5},
    },
}

LIMIT_LABELS = {
    "gigs": _("Dates à venir"),
    "contacts": _("Contacts"),
    "shows": _("Spectacles"),
    "accesses": _("Accès (vous compris)"),
}

FEATURE_LABELS = {
    "radar": _("Radar « Ce qui coince »"),
    "roadmaps": _("Feuilles de route"),
    "tour_documents": _("Documents de tournée"),
    "social": _("Gestion sociale et navette"),
    "accounting_exports": _("Exports comptables"),
    "agenda": _("Agenda (.ics)"),
    "budget_detail": _("Prévu / réel et bilan détaillé"),
    "contract_clauses": _("Clauses libres du contrat"),
    "paratge": _("Paratge"),
    "artist_space": _("Bòrd Artiste"),
    "e_signature": _("Signature électronique du contrat"),
}


def has_feature(tenant, feature):
    return feature in PLANS[tenant.plan]["features"]


def usage(tenant):
    """What the tenant uses, for each limit. Only counts this tenant's own objects."""
    from apps.accounts.models import AccessInvitation, Membership
    from apps.addressbook.models import Contact
    from apps.catalog.models import Show
    from apps.gigs.models import Gig

    from .models import Person

    invitations = [i for i in AccessInvitation.objects.filter(tenant=tenant) if i.is_usable]
    return {
        # Only active dates: not cancelled and not past yet.
        "gigs": Gig.objects.filter(tenant=tenant, date__gte=timezone.localdate())
        .exclude(status=Gig.Status.CANCELLED)
        .count(),
        "contacts": Contact.objects.filter(tenant=tenant).count(),
        "shows": Show.objects.filter(tenant=tenant).count(),
        # Owner and managers, pending invitations, and artists with a personal account.
        "accesses": Membership.objects.filter(tenant=tenant).count()
        + len(invitations)
        + Person.objects.filter(tenant=tenant, user__isnull=False).count(),
    }


def maximum_of(tenant, limit, artist=False):
    """The limit of the plan; extra artist accesses (set in the admin) only raise an artist's."""
    maximum = PLANS[tenant.plan]["limits"][limit]
    if maximum is not None and limit == "accesses" and artist:
        maximum += tenant.extra_artist_accesses
    return maximum


def room_left(tenant, limit, artist=False):
    """How many more can be created: None when there is no limit, never below 0."""
    maximum = maximum_of(tenant, limit, artist)
    if maximum is None:
        return None
    return max(maximum - usage(tenant)[limit], 0)


def limit_reached(tenant, limit, artist=False):
    return room_left(tenant, limit, artist) == 0


def limits_reached(tenant):
    """The limits already reached, for the "create" buttons (nothing is counted without a limit)."""
    limits = PLANS[tenant.plan]["limits"]
    if all(maximum is None for maximum in limits.values()):
        return frozenset()
    used = usage(tenant)
    return frozenset(k for k, m in limits.items() if m is not None and used[k] >= m)


def plan_rows(tenant):
    """Usage lines for the account page: (label, used, maximum or None)."""
    used = usage(tenant)
    return [
        (LIMIT_LABELS[key], used[key], maximum_of(tenant, key, artist=True)) for key in LIMIT_LABELS
    ]


def plan_table():
    """The comparison table: header and rows of (label, one cell per plan)."""
    plans = list(PLANS)
    rows = [
        (LIMIT_LABELS[key], [PLANS[p]["limits"][key] or _("Sans limite") for p in plans])
        for key in LIMIT_LABELS
    ]
    rows += [
        (label, [key in PLANS[p]["features"] for p in plans])
        for key, label in FEATURE_LABELS.items()
    ]
    return {"plans": [Plan(p).label for p in plans], "rows": rows}

"""The banners of the artist's space (ART-04): who is told what, and when."""

from contextlib import contextmanager

from django.utils import timezone

from apps.gigs.models import Gig
from apps.roadmaps.models import Lodging, RoadmapSlot

from .models import ArtistNotice

Kind = ArtistNotice.Kind


def _unread(gig):
    return ArtistNotice.objects.filter(tenant=gig.tenant, gig=gig, read_at=None)


def _notify(gig, kind):
    if gig.date < timezone.localdate():
        return
    people = gig.members.exclude(person=None).values_list("person_id", flat=True)
    for person_id in set(people):
        ArtistNotice.objects.get_or_create(
            gig=gig,
            person_id=person_id,
            kind=kind,
            read_at=None,
            defaults={"tenant": gig.tenant},
        )


def gig_cancelled(gig):
    _unread(gig).delete()  # what changed before no longer matters
    _notify(gig, Kind.CANCELLED)


def gig_reactivated(gig):
    _unread(gig).filter(kind=Kind.CANCELLED).delete()


def _facts(gig):
    scope = {"roadmap__gig": gig, "tenant": gig.tenant}
    slots = RoadmapSlot.objects.filter(**scope).order_by("pk")
    lodgings = Lodging.objects.filter(**scope).order_by("pk")
    return {
        Kind.SCHEDULE: list(slots.values_list("pk", "kind", "day", "time")),
        Kind.LODGING: list(
            lodgings.values_list(
                "pk", "name", "address", "postal_code", "city", "day", "arrival_time"
            )
        ),
    }


@contextmanager
def watching(gig):
    """Wrap a change of the roadmap: tell the team only if times or lodgings really differ."""
    before = _facts(gig)
    yield
    if gig.status == Gig.Status.CANCELLED:
        return
    for kind, facts in _facts(gig).items():
        if facts != before[kind]:
            _notify(gig, kind)

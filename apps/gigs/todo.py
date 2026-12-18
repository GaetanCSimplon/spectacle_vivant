"""« À faire pour cette date »: one ordered list across the four volets.

Nothing is decided or stored here: the steps come from `services.date_progress`, the alerts from
Radar. Like Radar, the list never changes anything and never blocks.
"""

from dataclasses import dataclass

from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.radar import rules

from . import services
from .models import Gig

LETTERS = "BCSR"
VOLET_OF_RULE = {
    "RAD-10": "C",
    "RAD-11": "C",
    "RAD-35": "C",
    "RAD-29": "B",
    "RAD-30": "B",
    "RAD-31": "B",
    "RAD-33": "B",
    "RAD-40": "B",
    "RAD-42": "B",
    "RAD-20": "R",
    "RAD-22": "R",
    "RAD-26": "R",
}


@dataclass(frozen=True)
class Task:
    letter: str  # C, B, S or R; "" for the date itself
    title: str
    url: str
    detail: str = ""
    severity: str = ""  # a Radar severity, empty for a plain step
    post: bool = False  # the url takes a POST (a button), not a link
    action_label: str = ""  # of a Radar alert, for its button

    @property
    def severity_label(self):
        return rules.SEVERITIES.get(self.severity, "")


def gig_todo(gig, progress=None, today=None, owner=False):
    """What is left to do on `gig`, in the order to do it.

    The date's confirmation first, then what is important (the blocking contract), then volet by
    volet. One step per volet: the next one. A past date drops Régie and the Radar alerts; a
    free date drops Budget; an option only has its confirmation and its alerts.
    """
    today = today or timezone.localdate()
    if gig.status == Gig.Status.CANCELLED:
        return []
    past = gig.date < today
    findings = [] if past else rules.for_gig(gig, today, owner)
    gaps = next((f for f in findings if f.code == "RAD-10"), None)

    steps = []
    if gig.status != Gig.Status.OPTION:
        for volet in progress or services.date_progress(gig):
            letter = volet["letter"]
            if (past and letter == "R") or (gig.is_free and letter == "B"):
                continue
            step = next((s for s in volet["steps"] if not s["done"]), None)
            if not step:
                continue
            if letter == "C" and gaps:
                # The gaps are the detail of the contract step, not a second line.
                findings = [f for f in findings if f is not gaps]
                task = Task(letter, step["todo"], step["url"], gaps.short_message, gaps.severity)
            else:
                task = Task(letter, step["todo"], step["url"])
            steps.append(task)

    alerts = [
        Task(
            VOLET_OF_RULE[f.code],
            f.short_message,
            f.fix_url,
            severity=f.severity,
            action_label=f.action_label,
        )
        for f in findings
    ]
    # sorted() is stable: inside one volet, the alerts stay before the step.
    tasks = sorted(
        alerts + steps,
        key=lambda t: (t.severity != rules.IMPORTANT, LETTERS.index(t.letter)),
    )
    if gig.status == Gig.Status.OPTION:
        detail = (
            _("L'option a expiré : confirmez la date ou annulez-la.")
            if gig.option_expiry and gig.option_expiry.state == "expired"
            else ""
        )
        confirm = Task(
            "",
            _("Confirmer la date"),
            reverse("gigs:confirm", args=[gig.pk]),
            detail,
            post=True,
        )
        tasks.insert(0, confirm)
    return tasks

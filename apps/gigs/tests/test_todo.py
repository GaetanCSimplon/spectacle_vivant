"""« À faire pour cette date »: order, special cases and tenant isolation."""

import datetime
import inspect
import re

import pytest
from django.utils import timezone

from apps.addressbook.factories import VenueFactory
from apps.documents.services import generate_contract_pdf, mark_contract_signed
from apps.gigs.factories import GigFactory, GigMemberFactory
from apps.gigs.models import Gig
from apps.gigs.todo import VOLET_OF_RULE, gig_todo
from apps.radar import rules
from apps.tenants.factories import PersonFactory

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def _day(offset):
    return timezone.localdate() + datetime.timedelta(days=offset)


def _gig(**kwargs):
    kwargs.setdefault("status", Gig.Status.CONFIRMED)
    gig = GigFactory(**kwargs)
    gig.refresh_from_db()  # the factory keeps the price as text until read back
    return gig


def _titles(tasks):
    return [str(task.title) for task in tasks]


def _steps(tasks):
    """The volet steps only (an alert has a severity, a step has none or is the contract)."""
    return [str(t.title) for t in tasks if not t.severity or t.letter == "C"]


def test_every_rule_of_a_date_has_its_volet():
    names = re.findall(r"rad_(\d+)_", inspect.getsource(rules.gig_findings))

    paratge = {"RAD-30", "RAD-31", "RAD-33"}  # one function, `paratge_findings`
    assert {f"RAD-{n}" for n in names} | paratge == set(VOLET_OF_RULE)


def test_an_empty_confirmed_date_offers_one_step_per_volet_the_blocking_contract_first():
    tasks = gig_todo(_gig())

    assert _steps(tasks) == [
        "Générer le contrat",
        "Émettre le devis",
        "Ajouter l'équipe",
        "Remplir la feuille de route",
    ]
    assert tasks[0].letter == "C"
    assert tasks[0].severity == rules.IMPORTANT


def test_the_contract_gaps_are_the_detail_of_the_contract_step_not_a_second_line():
    gig = _gig()
    gap = rules.rad_10_contract_gaps(gig)

    tasks = gig_todo(gig)

    assert tasks[0].detail == gap.short_message
    assert gap.message not in _titles(tasks)
    assert not tasks[0].detail.startswith(gap.message.split(" : ")[0])
    assert [t.letter for t in tasks].count("C") == 1


def test_alerts_join_their_volet_before_its_step():
    venue = VenueFactory(address="", city="")
    gig = _gig(tenant=venue.tenant, venue=venue, date=_day(3))

    tasks = gig_todo(gig)
    letters = [t.letter for t in tasks]

    assert letters[0] == "C"  # the blocking contract stays on top
    assert letters[1:] == sorted(letters[1:], key="BCSR".index)
    regie = [t for t in tasks if t.letter == "R"]
    assert [bool(t.severity) for t in regie] == [True, True, False]  # RAD-20, RAD-26, step


def test_an_important_alert_of_another_volet_comes_before_the_ordinary_steps(monkeypatch):
    gig = _gig(status=Gig.Status.SIGNED)
    late = rules.Finding("RAD-40", rules.IMPORTANT, "SIRET manquant", "/x/", gig)
    monkeypatch.setattr(rules, "for_gig", lambda *args: [late])

    assert gig_todo(gig)[0].title == "SIRET manquant"


def test_only_the_next_step_of_a_volet_is_offered():
    gig = _gig()
    generate_contract_pdf(gig)

    titles = _titles(gig_todo(gig))

    assert "Marquer le contrat comme envoyé" in titles
    assert "Générer le contrat" not in titles
    assert "Faire signer le contrat" not in titles


def test_a_finished_contract_volet_leaves_no_step():
    gig = _gig()
    generate_contract_pdf(gig)
    mark_contract_signed(gig)
    gig.refresh_from_db()

    assert not [t for t in gig_todo(gig) if t.letter == "C" and not t.severity]


def test_a_cancelled_date_has_nothing_to_do():
    assert gig_todo(_gig(status=Gig.Status.CANCELLED)) == []


def test_an_option_asks_for_its_confirmation_then_shows_the_alerts_only():
    gig = _gig(status=Gig.Status.OPTION, date=_day(3), option_expires_on=_day(-1))

    tasks = gig_todo(gig)

    assert tasks[0].title == "Confirmer la date"
    assert tasks[0].post
    assert "expiré" in str(tasks[0].detail)
    assert len(tasks) > 1
    assert all(t.severity for t in tasks[1:])


def test_a_past_date_drops_regie_and_the_alerts():
    tasks = gig_todo(_gig(date=_day(-2)))

    assert [t.letter for t in tasks] == ["B", "C", "S"]
    assert not any(t.severity for t in tasks)


def test_a_free_date_has_no_budget_step():
    tasks = gig_todo(_gig(price="0", is_free=True))

    # A Radar alert may still carry B: only the steps go.
    assert "Émettre le devis" not in _titles(tasks)


def test_another_tenant_never_changes_the_list():
    gig = _gig()
    before = gig_todo(gig)
    other = _gig(date=gig.date)
    GigMemberFactory(gig=other, person=PersonFactory(tenant=other.tenant))
    generate_contract_pdf(other)

    assert gig_todo(gig) == before


def test_no_cachet_amount_ever_appears_so_a_member_can_read_the_list():
    gig = _gig()
    GigMemberFactory(gig=gig, person=PersonFactory(tenant=gig.tenant), cachet_amount="987.65")

    text = " ".join(f"{t.title} {t.detail} {t.url}" for t in gig_todo(gig))

    assert "Compléter les infos de paie" in text
    assert "987" not in text


def test_a_radar_task_title_has_no_organiser_and_date_prefix():
    venue = VenueFactory(address="", city="")
    gig = _gig(tenant=venue.tenant, venue=venue, date=_day(3))
    finding = next(f for f in rules.for_gig(gig, _day(0), False) if f.gig)
    prefix = str(finding.message).split(" : ")[0]

    titles = _titles(gig_todo(gig))

    assert str(finding.short_message) in titles + [str(t.detail) for t in gig_todo(gig)]
    assert not any(t.startswith(prefix + " :") for t in titles)

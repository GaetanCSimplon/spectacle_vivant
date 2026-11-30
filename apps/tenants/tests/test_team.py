"""The team directory (F-06): people who work with the structure. Tracking only."""

import csv
import io
import zipfile

import pytest
from django.urls import reverse

from apps.core.tests.isolation_registry import mark_isolation_tested
from apps.gigs.factories import GigMemberFactory

from ..data_export import build_export_zip
from ..factories import MembershipFactory, PersonFactory, TenantFactory
from ..models import Person

mark_isolation_tested(Person)

pytestmark = pytest.mark.django_db

LIST = "tenants:person-list"


def _login(client, role="owner"):
    membership = MembershipFactory(role=role)
    client.force_login(membership.user)
    return membership.tenant


def _payload(**overrides):
    data = {"last_name": "Durand", "first_name": "Léa", "role": "Chanteuse"}
    data.update(overrides)
    return data


# --- CRUD ----------------------------------------------------------------------------


def test_a_member_reads_the_team_but_cannot_change_it(client):
    tenant = _login(client, role="member")
    person = PersonFactory(tenant=tenant)

    assert client.get(reverse(LIST)).status_code == 200
    assert client.get(reverse("tenants:person-detail", args=[person.pk])).status_code == 200
    assert client.post(reverse("tenants:person-create"), _payload()).status_code == 403
    assert client.get(reverse("tenants:person-update", args=[person.pk])).status_code == 403
    assert client.post(reverse("tenants:person-delete", args=[person.pk])).status_code == 403
    assert Person.objects.filter(tenant=tenant).count() == 1


def test_only_names_are_required(client):
    tenant = _login(client)

    client.post(reverse("tenants:person-create"), {"last_name": "Seul", "first_name": "Un"})
    response = client.post(reverse("tenants:person-create"), {"last_name": "SansPrenom"})

    assert Person.objects.filter(tenant=tenant).count() == 1
    assert response.status_code == 200


@pytest.mark.parametrize("fee", ["-5", "abc"])
def test_an_invalid_fee_is_refused(client, fee):
    tenant = _login(client)

    response = client.post(reverse("tenants:person-create"), _payload(average_fee=fee))

    assert response.status_code == 200
    assert not Person.objects.filter(tenant=tenant).exists()


def test_a_person_can_be_edited_and_deleted(client):
    tenant = _login(client)
    person = PersonFactory(tenant=tenant, last_name="Ancien")

    client.post(reverse("tenants:person-update", args=[person.pk]), _payload())
    person.refresh_from_db()
    assert person.last_name == "Durand"

    page = client.get(reverse("tenants:person-delete", args=[person.pk]))
    assert page.status_code == 200
    client.post(reverse("tenants:person-delete", args=[person.pk]))
    assert not Person.objects.filter(pk=person.pk).exists()


def test_the_tenant_cannot_be_chosen_from_the_form(client):
    tenant = _login(client)
    other = TenantFactory()

    client.post(reverse("tenants:person-create"), _payload(tenant=other.pk))

    assert Person.objects.get().tenant == tenant


def test_list_and_search(client):
    tenant = _login(client)
    PersonFactory(tenant=tenant, first_name="Léa", last_name="Durand", role="Chanteuse")
    PersonFactory(tenant=tenant, first_name="Marc", last_name="Petit", status="Intermittent")

    everyone = client.get(reverse(LIST))
    assert [p.last_name for p in everyone.context["object_list"]] == ["Durand", "Petit"]
    by_role = client.get(reverse(LIST), {"q": "chanteuse"})
    assert [p.last_name for p in by_role.context["object_list"]] == ["Durand"]
    assert (
        "Aucune personne ne correspond" in client.get(reverse(LIST), {"q": "zzz"}).content.decode()
    )


def test_the_page_shows_the_two_tabs_and_the_fee_only_on_the_card(client):
    tenant = _login(client)
    person = PersonFactory(tenant=tenant, average_fee="300.00")

    listing = client.get(reverse(LIST)).content.decode()
    detail = client.get(reverse("tenants:person-detail", args=[person.pk])).content.decode()

    assert "Fiche" in listing and "Équipe" in listing
    assert "300.00" not in listing
    assert "Cachet de référence" in detail


def test_the_form_proposes_the_structures_own_roles(client):
    tenant = _login(client)
    PersonFactory(tenant=tenant, role="Accordéoniste")
    PersonFactory(role="Rôle secret d'un autre")

    content = client.get(reverse("tenants:person-create")).content.decode()

    assert "Accordéoniste" in content and "Chanteur" in content
    assert "secret d" not in content


# --- login and isolation ---------------------------------------------------------------


def test_team_pages_need_a_login(client):
    person = PersonFactory()
    for name, args in (
        (LIST, []),
        ("tenants:person-create", []),
        ("tenants:person-detail", [person.pk]),
        ("tenants:person-update", [person.pk]),
        ("tenants:person-delete", [person.pk]),
    ):
        response = client.get(reverse(name, args=args))
        assert response.url.startswith(reverse("account_login")), name


def test_another_tenant_gets_404_and_sees_nobody(client):
    _login(client)
    other = PersonFactory(last_name="Cachée")

    for name in ("tenants:person-detail", "tenants:person-update", "tenants:person-delete"):
        assert client.get(reverse(name, args=[other.pk])).status_code == 404
    assert client.post(reverse("tenants:person-delete", args=[other.pk])).status_code == 404
    assert (
        client.post(reverse("tenants:person-update", args=[other.pk]), _payload()).status_code
        == 404
    )
    assert "Cachée" not in client.get(reverse(LIST)).content.decode()
    assert Person.objects.filter(pk=other.pk, last_name="Cachée").exists()


# --- export ----------------------------------------------------------------------------


def test_the_data_export_holds_only_the_teams_own_people():
    tenant = TenantFactory()
    PersonFactory(tenant=tenant, last_name="Durand", first_name="Léa", average_fee="250.00")
    PersonFactory(tenant=tenant, last_name="Sans", first_name="Cachet")
    PersonFactory(last_name="Etranger")

    archive = zipfile.ZipFile(build_export_zip(tenant))
    rows = list(
        csv.reader(io.StringIO(archive.read("equipe.csv").decode("utf-8-sig")), delimiter=";")
    )

    assert rows[0][:3] == ["Nom", "Prénom", "Fonction"]
    assert [r[0] for r in rows[1:]] == ["Durand", "Sans"]
    column = rows[0].index("Cachet moyen")
    assert rows[1][column] == "250,00" and rows[2][column] == ""


def test_a_member_never_sees_the_reference_fee(client):
    tenant = _login(client, role="member")
    person = PersonFactory(tenant=tenant, average_fee="300.00")

    detail = client.get(reverse("tenants:person-detail", args=[person.pk])).content.decode()

    assert "300" not in detail and "Cachet de référence" not in detail


# --- sheet and list layout (UI redesign, PR 13) -----------------------------------------


@pytest.mark.parametrize("role", ["owner", "member"])
def test_the_sheet_shows_the_cachet_columns_to_the_owner_only(client, role):
    tenant = _login(client, role=role)
    person = PersonFactory(tenant=tenant, social_security_number="185057800608491")
    GigMemberFactory(gig__tenant=tenant, person=person, cachet_count=2, cachet_amount="137.50")

    page = client.get(reverse("tenants:person-detail", args=[person.pk])).content.decode()

    for text in ("Ses dates et ses cachets", ">Brut</th>", "137,50", "Informations sociales"):
        assert (text in page) == (role == "owner"), text
    assert ("Ses dates</h2>" in page) == (role == "member")


def test_the_sheet_folds_the_dates_after_the_fifth_and_ignores_other_structures(client):
    tenant = _login(client)
    person = PersonFactory(tenant=tenant)
    gigs = [GigMemberFactory(gig__tenant=tenant, person=person).gig for _ in range(7)]
    foreign = GigMemberFactory().gig

    page = client.get(reverse("tenants:person-detail", args=[person.pk])).content.decode()

    assert all(f'id="gig-{gig.pk}"' in page for gig in gigs)
    assert page.count('x-show="all" x-cloak') == 2
    assert "Voir les 2 autres dates" in page
    assert f'id="gig-{foreign.pk}"' not in page


@pytest.mark.parametrize("role", ["owner", "member"])
def test_the_team_page_title_holds_no_markup_and_the_tabs_follow_the_role(client, role):
    _login(client, role=role)

    page = client.get(reverse(LIST)).content.decode()

    title = page.split("<title>")[1].split("</title>")[0]
    assert "<" not in title
    nav = page.split('aria-label="Ma structure" class="segmented"')[1].split("</nav>")[0]
    assert ("Compte et offre" in nav) == (role == "owner")
    assert "Spectacles" in nav

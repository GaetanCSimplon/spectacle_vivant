"""Free clauses of the contract (F-95): CRUD, limit, owner only, isolation, data export."""

import pytest
from django.urls import reverse

from apps.accounts.models import Membership
from apps.core.tests.isolation_registry import mark_isolation_tested
from apps.documents.factories import ContractClauseFactory
from apps.documents.models import ContractClause
from apps.tenants.data_export import contract_clauses_rows
from apps.tenants.factories import MembershipFactory

mark_isolation_tested(ContractClause)

pytestmark = pytest.mark.django_db

URL = reverse("tenants:contract-clauses")


def _login(client, role=Membership.Role.OWNER):
    membership = MembershipFactory(role=role)
    client.force_login(membership.user)
    return membership.tenant


def _add(client, title="Pénalités", text="Un retard coûte 50 €."):
    return client.post(URL, {"title": title, "text": text})


def test_add_edit_and_delete_a_clause(client):
    tenant = _login(client)

    assert _add(client).status_code == 302
    clause = ContractClause.objects.get(tenant=tenant)
    assert (clause.title, clause.position) == ("Pénalités", 1)

    client.post(URL, {"clause": clause.pk, "action": "save", "title": "Retard", "text": "Texte."})
    clause.refresh_from_db()
    assert (clause.title, clause.text) == ("Retard", "Texte.")

    client.post(URL, {"clause": clause.pk, "action": "delete"})
    assert not ContractClause.objects.exists()


def test_clauses_keep_the_order_of_creation(client):
    tenant = _login(client)
    _add(client, title="Première")
    _add(client, title="Seconde")

    titles = [c.title for c in ContractClause.objects.filter(tenant=tenant)]
    assert titles == ["Première", "Seconde"]


@pytest.mark.parametrize("data", [{"title": "", "text": "x"}, {"title": "x", "text": ""}])
def test_empty_title_or_text_is_refused(client, data):
    _login(client)

    response = client.post(URL, data)

    assert response.status_code == 200
    assert not ContractClause.objects.exists()


def test_the_eleventh_clause_is_refused(client):
    tenant = _login(client)
    for _ in range(10):
        ContractClauseFactory(tenant=tenant)

    response = _add(client)

    assert response.status_code == 302
    assert ContractClause.objects.filter(tenant=tenant).count() == 10
    assert "Ajouter une clause" not in client.get(URL).content.decode()


def test_a_member_cannot_open_or_change_the_clauses(client):
    _login(client, role=Membership.Role.MEMBER)

    assert client.get(URL).status_code == 403
    assert _add(client).status_code == 403
    assert not ContractClause.objects.exists()


def test_the_tab_is_shown_to_the_owner(client):
    _login(client)

    assert URL in client.get(reverse("tenants:settings")).content.decode()


def test_clauses_do_not_mix_between_tenants(client):
    tenant_a = _login(client)
    mine = ContractClauseFactory(tenant=tenant_a, title="Clause de A")
    other = ContractClauseFactory(title="Clause de B")  # another tenant

    page = client.get(URL).content.decode()
    assert mine.title in page
    assert other.title not in page

    for action in ("save", "delete"):
        response = client.post(
            URL, {"clause": other.pk, "action": action, "title": "Piratée", "text": "x"}
        )
        assert response.status_code == 404
    other.refresh_from_db()
    assert other.title == "Clause de B"
    assert ContractClause.objects.filter(pk=other.pk).exists()


def test_the_clauses_are_in_the_data_export():
    clause = ContractClauseFactory()
    ContractClauseFactory()  # another tenant

    _, rows = contract_clauses_rows(clause.tenant)

    assert rows == [[clause.title, clause.text]]

import pytest
from django.urls import reverse

from apps.accounts.factories import UserFactory
from apps.accounts.models import Membership
from apps.addressbook import imports, services
from apps.addressbook.factories import ContactFactory, PromoterFactory
from apps.addressbook.models import Contact
from apps.catalog.factories import ShowFactory
from apps.catalog.models import Show
from apps.gigs.factories import GigFactory
from apps.gigs.models import Gig
from apps.tenants.factories import TenantFactory
from apps.tenants.models import Tenant
from apps.tenants.plans import room_left

pytestmark = pytest.mark.django_db
Plan = Tenant.Plan


def _login(client, tenant):
    user = UserFactory()
    Membership.objects.create(user=user, tenant=tenant, role=Membership.Role.OWNER)
    client.force_login(user)


def _fill_gigs(tenant, n=10):
    show = ShowFactory(tenant=tenant)
    for _ in range(n):
        GigFactory(tenant=tenant, show=show)


def test_the_11th_date_is_refused_on_every_step_and_nothing_is_created(client):
    tenant = TenantFactory(plan=Plan.DECOUVERTE)
    _fill_gigs(tenant)
    _login(client, tenant)
    for name in ("gigs:wizard-show", "gigs:wizard-recap"):
        assert client.get(reverse(name)).status_code == 403
        assert client.post(reverse(name)).status_code == 403
    assert Gig.objects.filter(tenant=tenant).count() == 10


def test_deleting_a_date_frees_a_place_and_other_structures_do_not_count(client):
    tenant = TenantFactory(plan=Plan.DECOUVERTE)
    _fill_gigs(tenant)
    _fill_gigs(TenantFactory(), 5)
    _login(client, tenant)
    assert client.get(reverse("gigs:wizard-show")).status_code == 403
    Gig.objects.filter(tenant=tenant).first().delete()
    assert client.get(reverse("gigs:wizard-show")).status_code == 200


def test_the_2nd_show_is_refused_including_the_quick_creation_of_the_wizard(client):
    tenant = TenantFactory(plan=Plan.DECOUVERTE)
    ShowFactory(tenant=tenant)
    _login(client, tenant)
    assert client.get(reverse("catalog:show-create")).status_code == 403
    assert client.post(reverse("catalog:show-create"), {"title": "Autre"}).status_code == 403
    response = client.post(reverse("gigs:wizard-show"), {"mode": "new", "title": "Autre"})
    assert response.status_code == 403
    assert Show.objects.filter(tenant=tenant).count() == 1


def test_the_31st_contact_is_refused_and_a_contact_can_still_be_edited(client):
    tenant = TenantFactory(plan=Plan.DECOUVERTE)
    contacts = [ContactFactory(tenant=tenant) for _ in range(30)]
    _login(client, tenant)
    assert client.get(reverse("addressbook:contact-create")).status_code == 403
    assert (
        client.post(reverse("addressbook:contact-create"), {"name": "Un de trop"}).status_code
        == 403
    )
    assert Contact.objects.filter(tenant=tenant).count() == 30
    assert (
        client.get(reverse("addressbook:contact-update", args=[contacts[0].pk])).status_code == 200
    )


def test_the_import_creates_only_what_fits():
    tenant = TenantFactory(plan=Plan.DECOUVERTE)
    for _ in range(28):
        ContactFactory(tenant=tenant)
    rows = [(i + 2, {"name": f"Nouveau {i}"}) for i in range(5)]
    counts = imports.apply(tenant, "contacts", rows)
    assert counts["created"] == 2 and counts["ignored"] == 3
    assert room_left(tenant, "contacts") == 0


def test_an_organiser_answer_with_a_new_contact_is_refused_whole():
    tenant = TenantFactory(plan=Plan.DECOUVERTE)
    for _ in range(30):
        ContactFactory(tenant=tenant)
    with pytest.raises(services.ContactLimitReached):
        services._add_contact(tenant, PromoterFactory(tenant=tenant), {"name": "Nouvelle"})


def test_pilotage_and_collectif_have_no_limit_and_the_buttons_come_back(client):
    for plan in (Plan.PILOTAGE, Plan.COLLECTIF):
        tenant = TenantFactory(plan=plan)
        _fill_gigs(tenant)
        assert room_left(tenant, "gigs") is None
        _login(client, tenant)
        assert client.get(reverse("gigs:wizard-show")).status_code == 200


def test_the_create_button_is_replaced_by_a_message_when_the_limit_is_reached(client):
    tenant = TenantFactory(plan=Plan.DECOUVERTE)
    _fill_gigs(tenant)
    _login(client, tenant)
    page = client.get(reverse("gigs:list")).content.decode()
    assert "Limite atteinte" in page
    assert reverse("gigs:wizard-show") not in page


def test_a_decouverte_owner_cannot_invite_an_access(client):
    tenant = TenantFactory(plan=Plan.DECOUVERTE)
    _login(client, tenant)
    client.post(reverse("tenants:access"), {"email": "gestionnaire@example.com"})
    from apps.accounts.models import AccessInvitation

    assert not AccessInvitation.objects.filter(tenant=tenant).exists()


def test_a_cancelled_date_cannot_come_back_over_the_limit(client):
    tenant = TenantFactory(plan=Plan.DECOUVERTE)
    cancelled = GigFactory(tenant=tenant, status=Gig.Status.CANCELLED)
    _fill_gigs(tenant)
    _login(client, tenant)
    client.post(reverse("gigs:reactivate", args=[cancelled.pk]))
    cancelled.refresh_from_db()
    assert cancelled.status == Gig.Status.CANCELLED

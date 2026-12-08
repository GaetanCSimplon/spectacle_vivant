import pytest
from django.urls import reverse

from apps.accounts import services
from apps.accounts.models import AccessInvitation, Membership
from apps.core.tests import isolation_registry
from apps.tenants.factories import MembershipFactory

pytestmark = pytest.mark.django_db

isolation_registry.mark_isolation_tested(AccessInvitation)


def test_tenant_b_neither_sees_nor_touches_the_accesses_of_a(client):
    owner_a = MembershipFactory()
    manager_a = MembershipFactory(tenant=owner_a.tenant, role=Membership.Role.MEMBER)
    invitation = services.create_access_invitation(
        owner_a.tenant, owner_a.user, "invite@example.com"
    )
    client.force_login(MembershipFactory().user)

    page = client.get(reverse("tenants:access")).content.decode()
    assert "invite@example.com" not in page
    assert manager_a.user.email not in page
    assert client.post(reverse("tenants:access-revoke", args=[invitation.pk])).status_code == 404
    for method in (client.get, client.post):
        url = reverse("tenants:access-remove", args=[manager_a.pk])
        assert method(url).status_code == 404
    invitation.refresh_from_db()
    assert invitation.is_usable
    assert Membership.objects.filter(pk=manager_a.pk).exists()

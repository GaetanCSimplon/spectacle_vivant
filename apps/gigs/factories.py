import datetime

import factory

from apps.addressbook.factories import PromoterFactory, VenueFactory
from apps.catalog.factories import ShowFactory
from apps.tenants.factories import TenantFactory

from .models import Gig, GigMember


def _in_a_month():
    """A month ahead, but never past this year: many screens show the current year only."""
    today = datetime.date.today()
    return min(today + datetime.timedelta(days=30), today.replace(month=12, day=31))


class GigFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Gig

    tenant = factory.SubFactory(TenantFactory)
    show = factory.SubFactory(ShowFactory, tenant=factory.SelfAttribute("..tenant"))
    promoter = factory.SubFactory(PromoterFactory, tenant=factory.SelfAttribute("..tenant"))
    venue = factory.SubFactory(VenueFactory, tenant=factory.SelfAttribute("..tenant"))
    date = factory.LazyFunction(_in_a_month)
    price = "500.00"
    # The model starts at 0 (no universal deposit); most tests want a deposit to work with.
    deposit_percent = 30


class GigMemberFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = GigMember

    gig = factory.SubFactory(GigFactory)
    tenant = factory.SelfAttribute("gig.tenant")
    name = factory.Faker("name", locale="fr_FR")

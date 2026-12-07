import factory

from apps.tenants.factories import TenantFactory

from .models import Show, ShowFunding


class ShowFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Show

    tenant = factory.SubFactory(TenantFactory)
    title = factory.Sequence(lambda n: f"Spectacle {n}")
    duration_minutes = 60
    default_price = "500.00"


class ShowFundingFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = ShowFunding

    show = factory.SubFactory(ShowFactory)
    tenant = factory.SelfAttribute("show.tenant")
    kind = ShowFunding.Kind.CREATION_AID
    amount = "1000.00"
    status = ShowFunding.Status.ACQUIRED
    allocation = ShowFunding.Allocation.CREATION

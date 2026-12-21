"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
from django.views.generic import RedirectView
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.contrib import admin
from django.contrib.sitemaps.views import sitemap as sitemap_view
from django.urls import include, path
from django.views.generic import RedirectView

from apps.accounts import views as account_views
from apps.addressbook import info_public_views
from apps.addressbook import public_views as addressbook_public_views
from apps.core.lookup_views import CommuneSearchView, CompanySearchView
from apps.core.sitemaps import HelpSitemap, SitePagesSitemap
from apps.core.views import (
    ContactThanksView,
    ContactView,
    FaqView,
    FeaturesView,
    HelpView,
    PrefixRedirectView,
    PricingView,
    apple_touch_icon,
    favicon,
    home,
    robots_txt,
)
from apps.documents import public_views as documents_public_views
from apps.documents.views import DocumentLibraryView
from apps.finance import team_views as finance_team_views
from apps.finance import views as finance_views
from apps.roadmaps import public_views as roadmap_public_views
from apps.roadmaps import views as roadmap_views
from apps.tenants import public_views as tenants_public_views
from apps.tenants.views import OnboardingView
from apps.tenants.webhooks import stripe_webhook


def team_space_urls(space, base):
    """The screens of a team member's space, by secret link ("team") or by account ("my")."""
    public, money = tenants_public_views, finance_team_views
    screens = [
        ("", public.TeamSpaceView, "space"),
        ("dates/<int:gig_id>/", public.TeamSpaceGigView, "space-gig"),
        ("dates/<int:gig_id>/agenda.ics", public.TeamSpaceCalendarView, "space-ics"),
        ("dates/<int:gig_id>/pdf/", public.TeamSpacePdfView, "space-pdf"),
        (
            "dates/<int:gig_id>/contrat/",
            public.TeamSpaceContractView,
            "space-contract",
        ),
        (
            "dates/<int:gig_id>/documents/<int:pk>/",
            public.TeamSpaceDocumentView,
            "space-document",
        ),
        ("changements/<int:pk>/lu/", public.TeamSpaceNoticeView, "space-notice"),
        ("depenses/", money.TeamExpensesView, "expenses"),
        ("depenses/<int:pk>/modifier/", money.TeamExpenseEditView, "expense-edit"),
        (
            "depenses/<int:pk>/supprimer/",
            money.TeamExpenseDeleteView,
            "expense-delete",
        ),
        (
            "depenses/<int:pk>/justificatif/",
            money.TeamExpenseReceiptView,
            "expense-receipt",
        ),
    ]
    return [
        path(base + route, view.as_view(space=space), name=f"{space}-{name}")
        for route, view, name in screens
    ]


urlpatterns = [
    path("", home, name="home"),
    path("fonctionnalites/", FeaturesView.as_view(), name="site-features"),
    path("tarifs/", PricingView.as_view(), name="site-pricing"),
    path("faq/", FaqView.as_view(), name="site-faq"),
    path("contact/", ContactView.as_view(), name="site-contact"),
    path("contact/merci/", ContactThanksView.as_view(), name="site-contact-thanks"),
    path("aide/", HelpView.as_view(), name="help-index"),
    path("aide/<slug:slug>/", HelpView.as_view(), name="help-page"),
    path("robots.txt", robots_txt, name="robots"),
    path(
        "sitemap.xml",
        sitemap_view,
        {"sitemaps": {"site": SitePagesSitemap, "help": HelpSitemap}},
        name="sitemap",
    ),
    path("favicon.ico", favicon, name="favicon"),
    path("apple-touch-icon.png", apple_touch_icon, name="apple-touch-icon"),
    path("stripe/webhook/", stripe_webhook, name="stripe-webhook"),
    path("bienvenue/", OnboardingView.as_view(), name="tenants-onboarding"),
    path(
        "invitation/<str:token>/",
        account_views.AccessInvitationView.as_view(),
        name="access-invitation",
    ),
    path("infos/", include("apps.core.urls")),
    path("recherche/entreprises/", CompanySearchView.as_view(), name="lookup-companies"),
    path("recherche/communes/", CommuneSearchView.as_view(), name="lookup-communes"),
    path("", include("apps.tenants.urls")),
    path("bord/documents/", DocumentLibraryView.as_view(), name="document-library"),
    path("bord/depenses/", finance_views.ExpenseListView.as_view(), name="bord-expenses"),
    path(
        "documents/",
        RedirectView.as_view(pattern_name="document-library", permanent=True, query_string=True),
    ),
    path("", include("apps.addressbook.urls")),
    path("radar/", include("apps.radar.urls")),
    path("structure/spectacles/", include("apps.catalog.urls")),
    path("spectacles/", PrefixRedirectView.as_view(new_prefix="/structure/spectacles/")),
    path(
        "spectacles/<path:rest>",
        PrefixRedirectView.as_view(new_prefix="/structure/spectacles/"),
    ),
    path("dates/", include("apps.gigs.urls")),
    path("dates/<int:gig_id>/feuille-de-route/", include("apps.roadmaps.urls")),
    path("dates/<int:gig_id>/finances/", include("apps.finance.urls")),
    path("dates/<int:gig_id>/", include("apps.documents.urls")),
    path(
        "feuille-de-route/<str:token>/",
        roadmap_views.PublicRoadmapView.as_view(),
        name="roadmap-public",
    ),
    path(
        "feuille-de-route/<str:token>/pdf/",
        roadmap_views.PublicRoadmapPdfView.as_view(),
        name="roadmap-public-pdf",
    ),
    *team_space_urls("team", "equipe/<str:key>/"),
    path("mon-espace/", tenants_public_views.MySpacesView.as_view(), name="my-spaces"),
    *team_space_urls("my", "mon-espace/<int:key>/"),
    # Amounts: by account only, so there is no "team" (secret link) route.
    path(
        "mon-espace/<int:key>/cachets/",
        tenants_public_views.MyFeesView.as_view(),
        name="my-fees",
    ),
    path(
        "invitation-artiste/<str:token>/",
        tenants_public_views.ArtistInvitationView.as_view(),
        name="artist-invitation",
    ),
    path(
        "formulaire-organisateur/merci/",
        addressbook_public_views.PublicPromoterFormThanksView.as_view(),
        name="promoter-form-thanks",
    ),
    path(
        "formulaire-organisateur/<str:token>/",
        addressbook_public_views.PublicPromoterFormView.as_view(),
        name="promoter-form-public",
    ),
    path(
        "mes-informations/<str:token>/",
        info_public_views.PublicInfoFormView.as_view(),
        name="info-form-public",
    ),
    path(
        "contrat-partage/<str:token>/",
        documents_public_views.PublicContractDownloadView.as_view(),
        name="contract-share-public",
    ),
    path(
        "signer/<str:token>/",
        documents_public_views.PublicSignatureView.as_view(),
        name="signature-public",
    ),
    path(
        "signer/<str:token>/document.pdf",
        documents_public_views.PublicSignaturePdfView.as_view(),
        name="signature-pdf",
    ),
    path(
        "signer/<str:token>/certificat.pdf",
        documents_public_views.PublicSignatureCertificateView.as_view(),
        name="signature-certificate",
    ),
    path(
        "signer/<str:token>/code/",
        documents_public_views.PublicSignatureCodeView.as_view(),
        name="signature-code",
    ),
    path(
        "signer/<str:token>/valider/",
        documents_public_views.PublicSignatureSignView.as_view(),
        name="signature-sign",
    ),
    path(
        "regie-de-tournee/merci/",
        roadmap_public_views.PublicTourFormThanksView.as_view(),
        name="tour-form-thanks",
    ),
    path(
        "regie-de-tournee/<str:token>/",
        roadmap_public_views.PublicTourFormView.as_view(),
        name="tour-form-public",
    ),
    path("exports/", finance_views.ExportView.as_view(), name="export"),
    path("exports/<str:kind>.csv", finance_views.ExportCsvView.as_view(), name="export-csv"),
    path("admin/", admin.site.urls),
    path("accounts/", include("allauth.urls")),
]

# No /media/ route, even in dev: uploaded and generated files (contracts, tech sheets...)
# are only sent by views that check the tenant.

from django.urls import path

from . import views

app_name = "gigs"

urlpatterns = [
    path("", views.GigListView.as_view(), name="list"),
    path("nouvelle/spectacle/", views.GigWizardShowStepView.as_view(), name="wizard-show"),
    path(
        "nouvelle/organisateur/",
        views.GigWizardPromoterStepView.as_view(),
        name="wizard-promoter",
    ),
    path("nouvelle/lieu/", views.GigWizardVenueStepView.as_view(), name="wizard-venue"),
    path("nouvelle/details/", views.GigWizardDetailsStepView.as_view(), name="wizard-details"),
    path("nouvelle/estimation/", views.GigWizardEstimateView.as_view(), name="wizard-estimate"),
    path("nouvelle/recapitulatif/", views.GigWizardRecapView.as_view(), name="wizard-recap"),
    path("calendrier/", views.GigCalendarView.as_view(), name="calendar"),
    path("calendrier/export/", views.GigCalendarExportView.as_view(), name="calendar-export"),
    path("<int:pk>/", views.GigDetailView.as_view(), name="detail"),
    path("<int:pk>/agenda/", views.GigIcalView.as_view(), name="ical"),
    path("<int:pk>/checklist/", views.GigChecklistView.as_view(), name="checklist"),
    path("<int:pk>/checklist/case/", views.GigChecklistItemView.as_view(), name="checklist-item"),
    path("<int:pk>/equipe/ajouter/", views.GigTeamAddView.as_view(), name="team-add"),
    path(
        "<int:pk>/equipe/cachets/",
        views.GigCachetsView.as_view(),
        name="cachets",
    ),
    path("<int:pk>/frais/", views.GigCostsView.as_view(), name="costs"),
    path("<int:pk>/et-si/", views.GigSimulationView.as_view(), name="simulation"),
    path("<int:pk>/prix/", views.GigPriceView.as_view(), name="price"),
    path("<int:pk>/echeances/", views.GigTermsView.as_view(), name="terms"),
    path("<int:pk>/confirmer/", views.GigConfirmView.as_view(), name="confirm"),
    path("<int:pk>/annuler/", views.GigCancelView.as_view(), name="cancel"),
    path("<int:pk>/supprimer/", views.GigDeleteView.as_view(), name="delete"),
    path("<int:pk>/reactiver/", views.GigReactivateView.as_view(), name="reactivate"),
]

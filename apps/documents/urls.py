from django.urls import path, register_converter

from . import billing_views, views

app_name = "documents"


class DocTypeConverter:
    """`factures` or `devis` in a URL."""

    regex = "factures|devis"

    def to_python(self, value):
        return value

    def to_url(self, value):
        return value


class SentActionConverter:
    """`envoye` (mark as sent) or `non-envoye` (take it back) in a URL."""

    regex = "envoye|non-envoye"

    def to_python(self, value):
        return value

    def to_url(self, value):
        return value


register_converter(DocTypeConverter, "doctype")
register_converter(SentActionConverter, "sentaction")

urlpatterns = [
    path("contrat/completer/", views.ContractCompleteView.as_view(), name="contract-complete"),
    path("contrat/apercu/", views.ContractPreviewView.as_view(), name="contract-preview"),
    path("contrat/versions/", views.ContractHistoryView.as_view(), name="contract-history"),
    path("contrat/signer/", views.ContractSignView.as_view(), name="contract-sign"),
    path(
        "contrat/signature/envoyer/",
        views.SendForSignatureView.as_view(),
        name="signature-send",
    ),
    path(
        "contrat/signature/relancer/",
        views.SignatureReminderView.as_view(),
        name="signature-remind",
    ),
    path(
        "contrat/signature/annuler/",
        views.SignatureCancelView.as_view(),
        name="signature-cancel",
    ),
    path(
        "contrat/signature/certificat/",
        views.SignatureCertificateView.as_view(),
        name="signature-certificate",
    ),
    path("contrat/pdf-signe/", views.ContractSignedPdfView.as_view(), name="contract-signed-pdf"),
    path(
        "contrat/<sentaction:action>/",
        views.ContractSentView.as_view(),
        name="contract-sent",
    ),
    path("contrat/partager/", views.ContractShareView.as_view(), name="contract-share"),
    path("contrat/confirmer/", views.ContractConfirmView.as_view(), name="contract-confirm"),
    path("contrat/generer/", views.ContractGenerateView.as_view(), name="contract-generate"),
    path("contrat/telecharger/", views.ContractDownloadView.as_view(), name="contract-download"),
    path(
        "contrat/versions/<int:number>/",
        views.ContractDownloadView.as_view(),
        name="contract-version-download",
    ),
    path("facturation/", billing_views.BillingView.as_view(), name="billing"),
    path(
        "devis/contre-proposition/",
        billing_views.CounterOfferView.as_view(),
        name="counter-offer",
    ),
    path("devis/nouveau/", billing_views.CreateDocumentView.as_view(), name="quote-create"),
    path(
        "factures/nouvelle/<str:kind>/",
        billing_views.CreateDocumentView.as_view(),
        name="invoice-create",
    ),
    path(
        "<doctype:doc_type>/<int:pk>/",
        billing_views.DocumentDetailView.as_view(),
        name="document-detail",
    ),
    path(
        "<doctype:doc_type>/<int:pk>/lignes/ajouter/",
        billing_views.LineAddView.as_view(),
        name="line-add",
    ),
    path(
        "<doctype:doc_type>/<int:pk>/lignes/<int:line_pk>/modifier/",
        billing_views.LineEditView.as_view(),
        name="line-edit",
    ),
    path(
        "<doctype:doc_type>/<int:pk>/lignes/<int:line_pk>/supprimer/",
        billing_views.LineRemoveView.as_view(),
        name="line-remove",
    ),
    path(
        "<doctype:doc_type>/<int:pk>/nom/",
        billing_views.DocumentTitleView.as_view(),
        name="document-title",
    ),
    path(
        "<doctype:doc_type>/<int:pk>/pdf/",
        billing_views.DocumentPdfView.as_view(),
        name="document-pdf",
    ),
    path(
        "<doctype:doc_type>/<int:pk>/emettre/",
        billing_views.DocumentIssueView.as_view(),
        name="document-issue",
    ),
    path(
        "<doctype:doc_type>/<int:pk>/supprimer/",
        billing_views.DocumentDeleteView.as_view(),
        name="document-delete",
    ),
    path(
        "devis/<int:pk>/accepter/",
        billing_views.QuoteAcceptView.as_view(),
        name="quote-accept",
    ),
    path(
        "devis/<int:pk>/prix-de-la-date/",
        billing_views.QuotePriceView.as_view(),
        name="quote-price",
    ),
    path(
        "devis/<int:pk>/devis-signe/",
        billing_views.QuoteScanView.as_view(),
        name="quote-scan",
    ),
    path(
        "factures/<int:pk>/details/",
        billing_views.InvoiceDetailsView.as_view(),
        name="invoice-details",
    ),
    path(
        "factures/<int:pk>/avoir/",
        billing_views.CreditNoteView.as_view(),
        name="credit-note-create",
    ),
]

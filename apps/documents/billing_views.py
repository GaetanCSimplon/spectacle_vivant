"""Screens for the quotes and invoices of a gig (the money rules are in invoicing.py)."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.views import View

from apps.accounts.services import is_tenant_owner
from apps.core.views import TenantScopedMixin, wants_fragment
from apps.finance import services as finance_services
from apps.gigs import services as gig_services
from apps.gigs.models import Gig
from apps.radar import rules as radar_rules
from apps.tenants.models import Tenant
from apps.tenants.plans import has_feature

from . import invoicing
from .forms import (
    CounterOfferForm,
    DocumentLineForm,
    InvoiceDetailsForm,
    QuoteAcceptForm,
    SignedPdfForm,
)
from .models import DocumentLine, Invoice, LineKind, Quote

DOC_TYPES = {"factures": Invoice, "devis": Quote}
INVOICE_KINDS = {
    "acompte": Invoice.Kind.DEPOSIT,
    "solde": Invoice.Kind.BALANCE,
    "totale": Invoice.Kind.FULL,
}


class BillingView(TenantScopedMixin, View):
    """The "Devis et factures" page of a gig."""

    def get(self, request, gig_id):
        gig = get_object_or_404(Gig, pk=gig_id, tenant=request.tenant)
        invoiced = invoicing.invoiced_excl_tax(gig)
        invoices = Invoice.objects.filter(gig=gig, tenant=request.tenant)
        quotes = Quote.objects.filter(gig=gig, tenant=request.tenant)
        context = {
            "gig": gig,
            "invoices": invoices,
            "quotes": quotes,
            "next_step": invoicing.next_step(gig, invoices, quotes),
            "invoiced": invoiced,
            "remaining": max(gig.planned_excl_tax - invoiced, 0),
        }
        return render(request, "documents/billing.html", context)


class CreateDocumentView(TenantScopedMixin, View):
    """POST only: start a draft invoice (of the given kind) or a draft quote."""

    http_method_names = ["post"]

    def post(self, request, gig_id, kind=None):
        gig = get_object_or_404(
            Gig.objects.select_related("show"), pk=gig_id, tenant=request.tenant
        )
        if kind is None:
            document, doc_type = invoicing.create_quote(gig), "devis"
        else:
            if kind not in INVOICE_KINDS:
                raise Http404
            document = invoicing.create_invoice(gig, INVOICE_KINDS[kind])
            doc_type = "factures"
        messages.success(request, _("Le brouillon est créé."))
        return redirect(
            "documents:document-detail", gig_id=gig.pk, doc_type=doc_type, pk=document.pk
        )


class CounterOfferView(TenantScopedMixin, View):
    """POST only (PAR-03): a draft quote at another price, for a date still an option.

    Owner and Paratge plan only, like "Et si…". The price of the date does not change.
    """

    http_method_names = ["post"]

    def post(self, request, gig_id):
        if not is_tenant_owner(request.user, request.tenant) or not has_feature(
            request.tenant, "paratge"
        ):
            raise PermissionDenied
        gig = get_object_or_404(
            Gig.objects.select_related("show"),
            pk=gig_id,
            tenant=request.tenant,
            status=Gig.Status.OPTION,
        )
        form = CounterOfferForm(request.POST)
        if not form.is_valid():
            messages.error(request, _first_error(form))
            return redirect("gigs:detail", pk=gig.pk)
        quote = invoicing.create_quote(gig, price=form.cleaned_data["price"])
        messages.success(request, _("Le brouillon est créé."))
        return redirect("documents:document-detail", gig.pk, "devis", quote.pk)


class DocumentMixin(TenantScopedMixin):
    """Load the gig and the document of the URL, always inside the current tenant."""

    def load(self, gig_id, doc_type, pk):
        self.doc_type = doc_type
        self.gig = get_object_or_404(
            Gig.objects.select_related("show", "promoter"), pk=gig_id, tenant=self.request.tenant
        )
        self.document = get_object_or_404(
            DOC_TYPES[doc_type], pk=pk, gig=self.gig, tenant=self.request.tenant
        )

    def get_line(self, line_pk):
        parent = "invoice" if self.doc_type == "factures" else "quote"
        return get_object_or_404(
            DocumentLine, pk=line_pk, tenant=self.request.tenant, **{parent: self.document}
        )

    def vat_regime(self):
        """The regime a document follows: the frozen one once issued, the live one for a draft."""
        if self.document.is_draft:
            return self.request.tenant.vat_regime
        return self.document.issuer_snapshot.get("vat_regime", self.request.tenant.vat_regime)

    def show_vat(self):
        return self.vat_regime() == Tenant.VatRegime.TAXABLE

    def context(self, **extra):
        document = self.document
        is_invoice = isinstance(document, Invoice)
        context = {
            "gig": self.gig,
            "document": document,
            "doc_type": self.doc_type,
            "is_invoice": is_invoice,
            "is_credit_note": is_invoice and document.kind == Invoice.Kind.CREDIT_NOTE,
            "rows": [
                {"line": line, "total": invoicing.line_total(line)} for line in document.lines.all()
            ],
            "show_vat": self.show_vat(),
            "vat_mentions": invoicing.vat_mentions(self.vat_regime()),
            "history": invoicing.history_for_display(getattr(document, "history_snapshot", None)),
            "line_form": DocumentLineForm(show_vat=self.show_vat(), document=document),
            "editing": None,
        }
        if document.is_draft:
            context["issuer"] = invoicing.build_issuer_snapshot(document.tenant)
            context["customer"] = invoicing.build_customer_snapshot(self.gig.promoter)
            context["missing"] = invoicing.missing_issue_requirements(document)
        else:
            context["issuer"] = document.issuer_snapshot
            context["customer"] = document.customer_snapshot
        if not is_invoice:
            context["floor_price"] = self.floor_price_above_quote()
        context["free_note"] = invoicing.document_note(context["issuer"], is_invoice)
        if not is_invoice and not document.is_draft:
            context["accept_form"] = QuoteAcceptForm(initial={"accepted_on": timezone.localdate()})
            context["scan_form"] = SignedPdfForm()
        if is_invoice and document.is_draft and not context["is_credit_note"]:
            context["details_form"] = InvoiceDetailsForm(
                initial={
                    "purchase_order_number": document.purchase_order_number,
                    "due_date": document.due_date,
                }
            )
        if is_invoice:
            context["credit_notes"] = document.credit_notes.all()
            context["can_credit"] = invoicing.creditable_amount(document) > 0
        context.update(extra)
        return context

    def floor_price_above_quote(self):
        """PAR-04: the floor price of the date when this quote is under it (a reminder only).

        A detailed Paratge figure: owner and plan only, never a cancelled or free date.
        """
        if not is_tenant_owner(self.request.user, self.request.tenant) or not has_feature(
            self.request.tenant, "paratge"
        ):
            return None
        estimate = finance_services.gig_light(self.gig)
        floor = estimate and estimate.result and estimate.result.floor_price
        if floor and self.document.total_excl_tax < floor:
            return floor
        return None

    def render_page(self, **extra):
        return render(self.request, "documents/document_detail.html", self.context(**extra))

    def render_lines_or_redirect(self, **extra):
        """After an edit: the refreshed lines block for HTMX, the whole page otherwise."""
        if wants_fragment(self.request):
            return render(self.request, "documents/_document_lines.html", self.context(**extra))
        if extra.get("error"):
            messages.error(self.request, extra["error"])  # the page reloads: keep the reason
        return redirect(
            "documents:document-detail",
            gig_id=self.gig.pk,
            doc_type=self.doc_type,
            pk=self.document.pk,
        )

    def refuse(self, error):
        messages.error(self.request, error)
        if self.request.htmx and self.request.method == "GET":  # the modal must not get a page
            url = reverse(
                "documents:document-detail", args=[self.gig.pk, self.doc_type, self.document.pk]
            )
            return HttpResponse(headers={"HX-Redirect": url})
        return redirect(
            "documents:document-detail",
            gig_id=self.gig.pk,
            doc_type=self.doc_type,
            pk=self.document.pk,
        )


class DocumentDetailView(DocumentMixin, View):
    def get(self, request, gig_id, doc_type, pk):
        self.load(gig_id, doc_type, pk)
        return self.render_page()


def _line_values(form):
    data = form.cleaned_data
    price = data["unit_price_excl_tax"]
    if data["kind"] == LineKind.DISCOUNT:
        price = -abs(price)  # entered as the amount to take off
    return {
        "kind": data["kind"],
        "label": data["label"],
        "quantity": data["quantity"],
        "unit": data["unit"],
        "unit_price_excl_tax": price,
        "vat_rate": data.get("vat_rate"),
    }


class LineAddView(DocumentMixin, View):
    http_method_names = ["post"]

    def post(self, request, gig_id, doc_type, pk):
        self.load(gig_id, doc_type, pk)
        form = DocumentLineForm(request.POST, show_vat=self.show_vat(), document=self.document)
        if not form.is_valid():
            if wants_fragment(request):
                return self.render_lines_or_redirect(line_form=form)
            return self.render_page(line_form=form)
        try:
            invoicing.add_line(self.document, **_line_values(form))
        except invoicing.InvoicingError as error:
            return self.render_lines_or_redirect(error=error.args[0])
        messages.success(request, _("La ligne est ajoutée."))
        return self.render_lines_or_redirect()


class LineEditView(DocumentMixin, View):
    """GET shows one line as a form, POST saves it."""

    def get(self, request, gig_id, doc_type, pk, line_pk):
        self.load(gig_id, doc_type, pk)
        line = self.get_line(line_pk)
        form = DocumentLineForm.from_line(line, show_vat=self.show_vat())
        extra = {"editing": line.pk, "edit_form": form}
        if wants_fragment(request):
            return render(request, "documents/_document_lines.html", self.context(**extra))
        return self.render_page(**extra)

    def post(self, request, gig_id, doc_type, pk, line_pk):
        self.load(gig_id, doc_type, pk)
        line = self.get_line(line_pk)
        form = DocumentLineForm.from_line(line, request.POST, show_vat=self.show_vat())
        if not form.is_valid():
            extra = {"editing": line.pk, "edit_form": form}
            if wants_fragment(request):
                return render(request, "documents/_document_lines.html", self.context(**extra))
            return self.render_page(**extra)
        try:
            invoicing.update_line(line, **_line_values(form))
        except invoicing.InvoicingError as error:
            return self.render_lines_or_redirect(error=error.args[0])
        messages.success(request, _("La ligne est modifiée."))
        return self.render_lines_or_redirect()


class LineRemoveView(DocumentMixin, View):
    http_method_names = ["post"]

    def post(self, request, gig_id, doc_type, pk, line_pk):
        self.load(gig_id, doc_type, pk)
        line = self.get_line(line_pk)
        try:
            invoicing.remove_line(line)
        except invoicing.InvoicingError as error:
            return self.render_lines_or_redirect(error=error.args[0])
        messages.success(request, _("La ligne est supprimée."))
        return self.render_lines_or_redirect()


OPTION_INVOICE_WARNING = _(
    "Cette date est encore une option : confirmez-la pour qu'elle compte dans votre prévisionnel."
)


class DocumentIssueView(DocumentMixin, View):
    """Issuing is final: a confirmation page first, then POST. Invoices: owner only."""

    def dispatch(self, request, *args, **kwargs):
        if kwargs["doc_type"] == "factures" and request.user.is_authenticated:
            if request.tenant is not None and not is_tenant_owner(request.user, request.tenant):
                raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, gig_id, doc_type, pk):
        self.load(gig_id, doc_type, pk)
        if not self.document.is_draft:
            return self.refuse(_("Ce document est déjà émis."))
        context = self.context(invoice_on_option=self._invoice_on_option())
        if context["missing"] or not context["rows"]:
            return self.refuse(_("Ce document n'est pas prêt à être émis."))
        action = "invoice_issue" if doc_type == "factures" else "quote_issue"
        context["alerts"] = radar_rules.for_action(action, self.gig, document=self.document)
        template = (
            "documents/_document_issue_dialog.html"
            if request.htmx
            else "documents/document_issue.html"
        )
        return render(request, template, context)

    def _invoice_on_option(self):
        """An invoice on a date still an option: it will not count in the planned revenue."""
        return self.doc_type == "factures" and self.gig.status == Gig.Status.OPTION

    def post(self, request, gig_id, doc_type, pk):
        self.load(gig_id, doc_type, pk)
        issue = invoicing.issue_invoice if doc_type == "factures" else invoicing.issue_quote
        try:
            issue(self.document)
        except invoicing.InvoicingError as error:
            return self.refuse(error.args[0])
        messages.success(
            request,
            _("Le document est émis : il porte le numéro %(number)s.")
            % {"number": self.document.number},
        )
        if self._invoice_on_option():
            messages.warning(request, OPTION_INVOICE_WARNING)
        if doc_type == "devis":
            # CTR-04: nothing more to do on an issued quote here, go back to the date.
            return redirect("gigs:detail", pk=self.gig.pk)
        return redirect(
            "documents:document-detail", gig_id=self.gig.pk, doc_type=doc_type, pk=self.document.pk
        )


def _first_error(form):
    return " ".join(message for errors in form.errors.values() for message in errors)


class QuoteAcceptView(DocumentMixin, View):
    """ "Devis signé reçu": the quote is accepted, with its scan when there is one."""

    def post(self, request, gig_id, pk):
        self.load(gig_id, "devis", pk)
        form = QuoteAcceptForm(request.POST, request.FILES)
        if not form.is_valid():
            return self.refuse(_first_error(form))
        try:
            invoicing.accept_quote(
                self.document, form.cleaned_data["accepted_on"], form.cleaned_data["signed_pdf"]
            )
        except invoicing.InvoicingError as error:
            return self.refuse(error.args[0])
        messages.success(request, _("Le devis est marqué comme accepté."))
        if gig_services.quote_price_update(self.gig, self.document):
            reasons = gig_services.price_blockers(self.gig)
            if not reasons:
                return redirect("documents:quote-price", self.gig.pk, self.document.pk)
            messages.info(
                request,
                _("Le prix de la date reste inchangé : %(reasons)s")
                % {"reasons": " ".join(str(reason) for reason in reasons)},
            )
        return redirect("documents:document-detail", self.gig.pk, "devis", self.document.pk)


class QuotePriceView(DocumentMixin, View):
    """ "Mettre à jour le prix de la date ?" after a quote is accepted (CTR-11)."""

    def get(self, request, gig_id, pk):
        self.load(gig_id, "devis", pk)
        update = gig_services.quote_price_update(self.gig, self.document)
        if not self.document.accepted_on or update is None or gig_services.price_blockers(self.gig):
            return redirect("documents:document-detail", self.gig.pk, "devis", self.document.pk)
        context = {
            "gig": self.gig,
            "document": self.document,
            "update": update,
            "old_fees": self.gig.extra_fees_amount or 0,
            "new_total": update["price"] + update["fees"],
        }
        return render(request, "documents/quote_price.html", context)

    def post(self, request, gig_id, pk):
        self.load(gig_id, "devis", pk)
        if not self.document.accepted_on:
            raise Http404
        try:
            gig_services.apply_quote_price(self.gig, self.document, request.user)
        except gig_services.CannotChangePrice as error:
            return self.refuse(error.args[0])
        messages.success(request, _("Le prix de la date est mis à jour."))
        return redirect("gigs:detail", pk=self.gig.pk)


class QuoteScanView(DocumentMixin, View):
    """The scan of the signed quote: download it (GET) or add it afterwards (POST)."""

    def get(self, request, gig_id, pk):
        self.load(gig_id, "devis", pk)
        if not self.document.signed_file:
            raise Http404
        return FileResponse(
            self.document.signed_file.open("rb"),
            content_type="application/pdf",
            as_attachment=True,
            filename=f"{self.document.number}-signe.pdf",
        )

    def post(self, request, gig_id, pk):
        self.load(gig_id, "devis", pk)
        form = SignedPdfForm(request.POST, request.FILES)
        if not form.is_valid():
            return self.refuse(_first_error(form))
        if not form.cleaned_data["signed_pdf"]:
            return self.refuse(_("Choisissez le PDF du devis signé."))
        try:
            invoicing.attach_quote_scan(self.document, form.cleaned_data["signed_pdf"])
        except invoicing.InvoicingError as error:
            return self.refuse(error.args[0])
        messages.success(request, _("Le devis signé est enregistré."))
        return redirect("documents:document-detail", self.gig.pk, "devis", self.document.pk)


class InvoiceDetailsView(DocumentMixin, View):
    """The purchase order number and the due date of a draft invoice."""

    def post(self, request, gig_id, pk):
        self.load(gig_id, "factures", pk)
        form = InvoiceDetailsForm(request.POST)
        if not form.is_valid():
            return self.refuse(_first_error(form))
        try:
            invoicing.set_invoice_details(
                self.document,
                form.cleaned_data["purchase_order_number"],
                form.cleaned_data["due_date"],
            )
        except invoicing.InvoicingError as error:
            return self.refuse(error.args[0])
        messages.success(request, _("Les détails de la facture sont enregistrés."))
        return redirect("documents:document-detail", self.gig.pk, "factures", self.document.pk)


class DocumentTitleView(DocumentMixin, View):
    """Rename a document, even an issued one: the title is internal, never on the PDF."""

    http_method_names = ["post"]

    def post(self, request, gig_id, doc_type, pk):
        self.load(gig_id, doc_type, pk)
        try:
            invoicing.set_title(self.document, request.POST.get("title", ""))
        except invoicing.InvoicingError as error:
            return self.refuse(error.args[0])
        messages.success(request, _("Le nom est enregistré."))
        return redirect(
            "documents:document-detail", gig_id=self.gig.pk, doc_type=doc_type, pk=self.document.pk
        )


class DocumentDeleteView(DocumentMixin, View):
    """Throw a draft away (an issued document can never be deleted)."""

    http_method_names = ["post"]

    def post(self, request, gig_id, doc_type, pk):
        self.load(gig_id, doc_type, pk)
        if not self.document.is_draft:
            return self.refuse(_("Un document émis ne peut pas être supprimé."))
        self.document.delete()
        messages.success(request, _("Le brouillon est supprimé."))
        return redirect("documents:billing", gig_id=self.gig.pk)


class CreditNoteView(DocumentMixin, View):
    """POST only: start a draft credit note from an issued invoice."""

    http_method_names = ["post"]

    def post(self, request, gig_id, pk):
        self.load(gig_id, "factures", pk)
        try:
            note = invoicing.create_credit_note(self.document)
        except invoicing.InvoicingError as error:
            return self.refuse(error.args[0])
        messages.success(request, _("Le brouillon d'avoir est créé."))
        return redirect(
            "documents:document-detail", gig_id=self.gig.pk, doc_type="factures", pk=note.pk
        )


class DocumentPdfView(DocumentMixin, View):
    """A draft shows a preview that is stored nowhere; an issued document sends its stored PDF."""

    def get(self, request, gig_id, doc_type, pk):
        self.load(gig_id, doc_type, pk)
        document = self.document
        if document.is_draft:
            return HttpResponse(
                invoicing.render_billing_pdf(document), content_type="application/pdf"
            )
        invoicing.ensure_pdf(document)
        return FileResponse(
            document.pdf_file.open("rb"),
            content_type="application/pdf",
            as_attachment=True,
            filename=f"{document.number}.pdf",
        )

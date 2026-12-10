"""Payments and expenses of a gig: one page, edited in place (HTMX, no-JavaScript fallback)."""

import datetime
import os

from django.contrib import messages
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views import View

from apps.accounts.services import is_tenant_owner
from apps.core.views import (
    OwnerRequiredMixin,
    PlanFeatureRequiredMixin,
    TenantScopedMixin,
    wants_fragment,
)
from apps.documents.models import Invoice
from apps.gigs.models import Gig

from . import exports, services
from .forms import ExpenseForm, PaymentForm, PeriodForm, RefundForm
from .models import Expense, ExpenseClaim, Payment


class FinanceMixin(TenantScopedMixin):
    """Load the gig of the URL (inside the current tenant); every object hangs from it."""

    def load(self, gig_id):
        self.gig = get_object_or_404(
            Gig.objects.select_related("show"), pk=gig_id, tenant=self.request.tenant
        )

    def get_invoice(self, pk):
        return get_object_or_404(Invoice, pk=pk, gig=self.gig, tenant=self.request.tenant)

    def get_payment(self, pk):
        return get_object_or_404(
            Payment.objects.select_related("invoice"),
            pk=pk,
            invoice__gig=self.gig,
            tenant=self.request.tenant,
        )

    def get_claim(self, pk):
        return get_object_or_404(ExpenseClaim, pk=pk, gig=self.gig, tenant=self.request.tenant)

    def get_expense(self, pk):
        return get_object_or_404(Expense, pk=pk, gig=self.gig, tenant=self.request.tenant)

    def refunds(self, forms):
        """One row per credit note that has, or can still get, a refund."""
        notes = Invoice.objects.filter(
            gig=self.gig,
            tenant=self.request.tenant,
            kind=Invoice.Kind.CREDIT_NOTE,
            status__in=services.PAYABLE,
        ).select_related("credit_note_of")
        rows = []
        for note in notes.order_by("number"):
            payments = note.payments.filter(tenant=self.request.tenant)
            remaining = services.refundable_amount(note)
            if not remaining and not payments:
                continue
            form = forms.get(note.pk)
            if form is None and remaining:
                form = RefundForm(
                    initial=_payment_initial(remaining), auto_id=f"id_refund{note.pk}_%s"
                )
            rows.append(
                {
                    "note": note,
                    "payments": [(p, -p.amount) for p in payments],
                    "remaining": remaining,
                    "form": form,
                }
            )
        return rows

    def context(
        self,
        payment_forms=None,
        expense_form=None,
        editing=None,
        edit_form=None,
        refund_forms=None,
    ):
        """Bound forms go back to the page after an error; `editing` = ("payment"|"expense", pk)."""
        tenant = self.request.tenant
        payment_forms = payment_forms or {}
        expenses = Expense.objects.filter(gig=self.gig, tenant=tenant).select_related("person")
        invoices = Invoice.objects.filter(
            gig=self.gig, tenant=tenant, status__in=services.PAYABLE
        ).exclude(kind=Invoice.Kind.CREDIT_NOTE)
        rows = []
        for invoice in invoices.order_by("number"):
            remaining = services.remaining_to_pay(invoice)
            rows.append(
                {
                    "invoice": invoice,
                    "payments": invoice.payments.filter(tenant=tenant),
                    "paid": services.paid_amount(invoice),
                    "remaining": remaining,
                    "form": payment_forms.get(invoice.pk)
                    or (PaymentForm(initial=_payment_initial(remaining)) if remaining else None),
                }
            )
        owner = is_tenant_owner(self.request.user, tenant)
        return {
            "gig": self.gig,
            "is_owner": owner,
            "balance": services.gig_balance(self.gig, with_fees=owner),
            "rows": rows,
            "refunds": self.refunds(refund_forms or {}),
            "claims": ExpenseClaim.objects.filter(
                gig=self.gig, tenant=tenant, status=ExpenseClaim.Status.PENDING
            ).select_related("person"),
            "expenses": expenses,
            "expense_split": services.expense_split(expenses),
            "expense_form": expense_form or ExpenseForm(tenant=tenant),
            "editing": editing,
            "edit_form": edit_form,
        }

    def render_page(self, **kwargs):
        return render(self.request, "finance/finance.html", self.context(**kwargs))

    def render_body_or_page(self, **kwargs):
        if wants_fragment(self.request):
            return render(self.request, "finance/_body.html", self.context(**kwargs))
        return self.render_page(**kwargs)

    def done(self, message=None):
        if message:
            messages.success(self.request, message)
        if wants_fragment(self.request):
            return render(self.request, "finance/_body.html", self.context())
        return redirect("finance:page", gig_id=self.gig.pk)


def _payment_initial(remaining):
    return {"amount": remaining, "date": datetime.date.today(), "method": Payment.Method.TRANSFER}


class FinanceView(FinanceMixin, View):
    def get(self, request, gig_id):
        self.load(gig_id)
        return self.render_page()


# --- payments ----------------------------------------------------------------


class PaymentAddView(FinanceMixin, View):
    http_method_names = ["post"]

    def post(self, request, gig_id, invoice_pk):
        self.load(gig_id)
        invoice = self.get_invoice(invoice_pk)
        form = PaymentForm(request.POST)
        if form.is_valid():
            try:
                services.record_payment(invoice, **form.cleaned_data)
            except services.PaymentError as error:
                form.add_error(None, error.args[0])
            else:
                return self.done(_("Le paiement est enregistré."))
        return self.render_body_or_page(payment_forms={invoice.pk: form})


class RefundAddView(FinanceMixin, View):
    http_method_names = ["post"]

    def post(self, request, gig_id, invoice_pk):
        self.load(gig_id)
        note = self.get_invoice(invoice_pk)
        form = RefundForm(request.POST, auto_id=f"id_refund{note.pk}_%s")
        if form.is_valid():
            try:
                services.record_refund(note, **form.cleaned_data)
            except services.PaymentError as error:
                form.add_error(None, error.args[0])
            else:
                return self.done(_("Le remboursement est enregistré."))
        return self.render_body_or_page(refund_forms={note.pk: form})


class PaymentEditView(OwnerRequiredMixin, FinanceMixin, View):
    """GET shows one payment as a form, POST saves it."""

    def get(self, request, gig_id, pk):
        self.load(gig_id)
        payment = self.get_payment(pk)
        form = PaymentForm(instance=payment)
        return self.render_body_or_page(editing=("payment", payment.pk), edit_form=form)

    def post(self, request, gig_id, pk):
        self.load(gig_id)
        payment = self.get_payment(pk)
        form = PaymentForm(request.POST)
        if form.is_valid():
            try:
                services.update_payment(payment, **form.cleaned_data)
            except services.PaymentError as error:
                form.add_error(None, error.args[0])
            else:
                return self.done(_("Le paiement est modifié."))
        return self.render_body_or_page(editing=("payment", payment.pk), edit_form=form)


class PaymentDeleteView(OwnerRequiredMixin, FinanceMixin, View):
    http_method_names = ["post"]

    def post(self, request, gig_id, pk):
        self.load(gig_id)
        payment = self.get_payment(pk)
        is_refund = payment.amount < 0
        try:
            services.delete_payment(payment)
        except services.PaymentError as error:
            messages.error(request, error.args[0])
            return self.done()
        return self.done(
            _("Le remboursement est supprimé.") if is_refund else _("Le paiement est supprimé.")
        )


# --- expenses ----------------------------------------------------------------


class ExpenseAddView(FinanceMixin, View):
    http_method_names = ["post"]

    def post(self, request, gig_id):
        self.load(gig_id)
        form = ExpenseForm(request.POST, request.FILES, tenant=request.tenant)
        if not form.is_valid():
            return self.render_body_or_page(expense_form=form)
        expense = form.save(commit=False)
        expense.tenant = request.tenant
        expense.gig = self.gig
        services.save_expense(expense)
        return self.done(_("La dépense est enregistrée."))


class ExpenseEditView(FinanceMixin, View):
    """GET shows one expense as a form, POST saves it."""

    def get(self, request, gig_id, pk):
        self.load(gig_id)
        expense = self.get_expense(pk)
        form = ExpenseForm(instance=expense, tenant=request.tenant)
        return self.render_body_or_page(editing=("expense", expense.pk), edit_form=form)

    def post(self, request, gig_id, pk):
        self.load(gig_id)
        expense = self.get_expense(pk)
        previous = expense.receipt_file.name
        form = ExpenseForm(request.POST, request.FILES, instance=expense, tenant=request.tenant)
        if not form.is_valid():
            return self.render_body_or_page(editing=("expense", expense.pk), edit_form=form)
        services.save_expense(form.save(commit=False), previous_receipt=previous)
        return self.done(_("La dépense est modifiée."))


class ExpenseReimburseView(FinanceMixin, View):
    """Mark a member's expense as paid back (`state=done`) or take the mark off (`state=undo`)."""

    http_method_names = ["post"]

    def post(self, request, gig_id, pk):
        self.load(gig_id)
        expense = self.get_expense(pk)
        if expense.person_id is not None:
            undo = request.POST.get("state") == "undo"
            services.set_reimbursed(expense, not undo)
            return self.done(
                _("Le remboursement est annulé.")
                if undo
                else _("La dépense est marquée remboursée.")
            )
        return self.done()


class ClaimDecideView(FinanceMixin, View):
    """The owner accepts (it becomes an expense of the member) or refuses a proposal."""

    http_method_names = ["post"]
    action = ""  # "accept" or "refuse", set in urls.py

    def post(self, request, gig_id, pk):
        self.load(gig_id)
        claim = self.get_claim(pk)
        try:
            if self.action == "accept":
                services.accept_claim(claim)
                message = _("La proposition est acceptée : elle devient une dépense.")
            else:
                services.refuse_claim(claim)
                message = _("La proposition est refusée.")
        except services.ClaimError as error:
            messages.error(request, error.args[0])
            return self.done()
        return self.done(message)


class ClaimReceiptView(FinanceMixin, View):
    """The receipt of a pending claim, for the owner only (checks the tenant, no /media/ route)."""

    def get(self, request, gig_id, pk):
        self.load(gig_id)
        claim = self.get_claim(pk)
        if not claim.receipt_file:
            raise Http404
        return FileResponse(
            claim.receipt_file.open("rb"),
            as_attachment=True,
            filename=os.path.basename(claim.receipt_file.name),
        )


class ExpenseDeleteView(FinanceMixin, View):
    http_method_names = ["post"]

    def post(self, request, gig_id, pk):
        self.load(gig_id)
        services.delete_expense(self.get_expense(pk))
        return self.done(_("La dépense est supprimée."))


class ExpenseReceiptView(FinanceMixin, View):
    """The receipt is only ever sent by this view, which checks the tenant (no /media/ route)."""

    def get(self, request, gig_id, pk):
        self.load(gig_id)
        expense = self.get_expense(pk)
        if not expense.receipt_file:
            raise Http404
        return FileResponse(
            expense.receipt_file.open("rb"),
            as_attachment=True,
            filename=os.path.basename(expense.receipt_file.name),
        )


class ExpenseListView(TenantScopedMixin, View):
    """Bòrd › Dépenses: every expense of the structure, all dates together (read only)."""

    def get(self, request):
        expenses = Expense.objects.filter(tenant=request.tenant).select_related(
            "gig__show", "person"
        )
        return render(request, "finance/expense_list.html", {"expenses": expenses})


# --- exports -----------------------------------------------------------------


class ExportView(PlanFeatureRequiredMixin, View):
    """The "Exporter" page: pick a period, then download one of the CSV files."""

    required_feature = "accounting_exports"

    def get(self, request):
        today = datetime.date.today()
        initial = {
            "start": datetime.date(today.year, 1, 1),
            "end": datetime.date(today.year, 12, 31),
        }
        return render(request, "finance/export.html", {"form": PeriodForm(initial=initial)})


class ExportCsvView(PlanFeatureRequiredMixin, View):
    required_feature = "accounting_exports"

    def get(self, request, kind):
        if kind not in exports.EXPORTS:
            raise Http404
        form = PeriodForm(request.GET)
        if not form.is_valid():
            return render(request, "finance/export.html", {"form": form})
        return exports.csv_response(
            kind, request.tenant, form.cleaned_data["start"], form.cleaned_data["end"]
        )

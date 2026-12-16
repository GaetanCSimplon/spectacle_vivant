"""Quotes, invoices and credit notes: amounts, numbering, issuing.

All the money rules live here (CLAUDE.md §6.2): `Decimal` only, cents exact, numbers
without gaps, an issued document never changes, legal data copied at issue time.
"""

import datetime
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal

from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.core.services import render_pdf
from apps.gigs.models import Gig
from apps.tenants import logo as logo_files
from apps.tenants.models import Tenant

from .models import KIND_UNITS, DocumentLine, DocumentSequence, Invoice, LineKind, LineUnit, Quote

CENT = Decimal("0.01")
ZERO = Decimal("0.00")
# Shown on every issued PDF until a professional has reviewed the wording (see the roadmap).
PDF_PROVISIONAL = True
TITLE_MAX_LENGTH = 100
# An invoice must be paid within 60 days of its issue (Code de commerce, L441-10).
MAX_DUE_DAYS = 60
# An invoice that is already fully paid can still be credited.
CREDITABLE = (Invoice.Status.ISSUED, Invoice.Status.PAID)


class InvoicingError(Exception):
    """A quote or invoice action is refused; the first argument is a message for the user."""


def money(value):
    """Round to the cent, half up (away from zero, so a credit note mirrors its invoice)."""
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


# --- amounts ---------------------------------------------------------------


def line_total(line):
    return money(Decimal(line.quantity) * Decimal(line.unit_price_excl_tax))


def vat_groups(lines):
    """VAT per rate: a list of (rate, excl. tax base, VAT amount), lowest rate first.

    VAT is computed once per rate on the sum of the lines at that rate, then rounded,
    which is how an invoice is normally checked by hand.
    """
    bases = defaultdict(lambda: ZERO)
    for line in lines:
        bases[Decimal(line.vat_rate)] += line_total(line)
    return [(rate, bases[rate], money(bases[rate] * rate / 100)) for rate in sorted(bases)]


def compute_totals(lines):
    """(total excl. tax, total VAT, total incl. tax) of lines."""
    groups = vat_groups(lines)
    total_excl_tax = sum((base for _rate, base, _vat in groups), ZERO)
    total_vat = sum((vat for _rate, _base, vat in groups), ZERO)
    return total_excl_tax, total_vat, total_excl_tax + total_vat


def refresh_totals(document):
    """Recompute and store the totals of a draft from its lines."""
    lines = list(document.lines.all())
    document.total_excl_tax, document.total_vat, document.total_incl_tax = compute_totals(lines)
    document.save(update_fields=["total_excl_tax", "total_vat", "total_incl_tax"])


def vat_rate_for(tenant, requested=None):
    """A tenant that does not charge VAT never has a line with VAT."""
    if tenant.vat_regime != Tenant.VatRegime.TAXABLE:
        return ZERO
    if requested is not None:
        return Decimal(requested)
    return Decimal(tenant.vat_rate) if tenant.vat_rate is not None else ZERO


# --- lines of a draft ------------------------------------------------------


def _require_draft(document):
    if not document.is_draft:
        raise InvoicingError(_("Seul un brouillon peut être modifié."))


def default_unit(kind):
    return KIND_UNITS[LineKind(kind)][0]


def _check_unit(kind, unit):
    if unit not in KIND_UNITS[LineKind(kind)]:
        raise InvoicingError(
            _("L'unité « %(unit)s » n'existe pas pour une ligne « %(kind)s ».")
            % {"unit": LineUnit(unit).label, "kind": LineKind(kind).label}
        )


def _is_cession_of_quote(line):
    return isinstance(line.parent, Quote) and line.kind == LineKind.CESSION


def add_line(
    document,
    label,
    unit_price_excl_tax,
    quantity=1,
    vat_rate=None,
    kind=LineKind.OTHER,
    unit=None,
):
    _require_draft(document)
    unit = unit or default_unit(kind)
    _check_unit(kind, unit)
    if isinstance(document, Quote) and kind == LineKind.CESSION and document.lines.exists():
        raise InvoicingError(_("Un devis ne porte qu'une seule ligne de cession, en première."))
    with transaction.atomic():
        position = document.lines.count()
        line = DocumentLine(
            tenant=document.tenant,
            position=position,
            kind=kind,
            unit=unit,
            label=label,
            quantity=Decimal(quantity),
            unit_price_excl_tax=money(unit_price_excl_tax),
            vat_rate=vat_rate_for(document.tenant, vat_rate),
        )
        setattr(line, "invoice" if isinstance(document, Invoice) else "quote", document)
        line.save()
        refresh_totals(document)
    return line


def update_line(line, label, unit_price_excl_tax, quantity=1, vat_rate=None, kind=None, unit=None):
    document = line.parent
    _require_draft(document)
    kind = kind or line.kind
    unit = unit or (line.unit if kind == line.kind else default_unit(kind))
    _check_unit(kind, unit)
    if isinstance(document, Quote) and (kind == LineKind.CESSION) != (
        line.kind == LineKind.CESSION
    ):
        raise InvoicingError(_("La ligne de cession reste la première ligne du devis."))
    with transaction.atomic():
        line.label = label
        line.kind = kind
        line.unit = unit
        line.quantity = Decimal(quantity)
        line.unit_price_excl_tax = money(unit_price_excl_tax)
        line.vat_rate = vat_rate_for(document.tenant, vat_rate)
        line.save()
        refresh_totals(document)
    return line


def remove_line(line):
    document = line.parent
    _require_draft(document)
    if _is_cession_of_quote(line):
        raise InvoicingError(_("La ligne de cession d'un devis ne peut pas être supprimée."))
    with transaction.atomic():
        line.delete()
        refresh_totals(document)


# --- creating drafts -------------------------------------------------------


def invoiced_excl_tax(gig):
    """Excl. tax total already invoiced for a gig (credit notes count as negative)."""
    issued = Invoice.objects.filter(
        gig=gig, tenant=gig.tenant, status__in=[*CREDITABLE, Invoice.Status.CANCELLED]
    )
    return sum((invoice.total_excl_tax for invoice in issued), ZERO)


def deposits_invoiced(gig):
    """The issued deposit invoices of a gig (credited ones no longer count)."""
    return list(
        Invoice.objects.filter(
            gig=gig, tenant=gig.tenant, kind=Invoice.Kind.DEPOSIT, status__in=CREDITABLE
        ).order_by("issue_date", "id")
    )


def suggest_lines(gig, kind):
    """Lines proposed for a new invoice.

    A deposit bills a share of the cession; a total invoice bills the whole cession and the extra
    fees; a balance shows both, then takes off the deposits already invoiced (spec 04 §4).
    Only a suggestion: every line stays editable in the draft.
    """
    price = money(gig.price)
    percent = Decimal(str(gig.deposit_percent))
    title = f"« {gig.show.title} » — {gig.date:%d/%m/%Y}"
    if kind == Invoice.Kind.DEPOSIT:
        remaining = max(price - invoiced_excl_tax(gig), ZERO)
        amount = min(money(price * percent / 100), remaining)
        label = _("Acompte de %(percent)s %% — cession du spectacle %(title)s") % {
            "percent": f"{percent:.2f}".rstrip("0").rstrip("."),
            "title": title,
        }
        return [{"label": str(label), "unit_price_excl_tax": amount, "kind": LineKind.CESSION}]
    lines = [
        {
            "label": str(_("Cession du spectacle %(title)s") % {"title": title}),
            "unit_price_excl_tax": price,
            "kind": LineKind.CESSION,
        }
    ]
    if gig.extra_fees_amount:
        lines.append(
            {
                "label": str(_("Frais annexes")),
                "unit_price_excl_tax": gig.extra_fees_amount,
                "kind": LineKind.OTHER,
            }
        )
    deposits = deposits_invoiced(gig) if kind == Invoice.Kind.BALANCE else []
    if deposits:
        label = _("Acompte déjà facturé (%(numbers)s)") % {
            "numbers": ", ".join(d.number for d in deposits)
        }
        deducted = sum((d.total_excl_tax for d in deposits), ZERO)
        lines.append(
            {
                "label": str(label),
                "unit_price_excl_tax": -deducted,
                "kind": LineKind.DEPOSIT_DEDUCTED,
            }
        )
    return lines


def _create_with_lines(model, gig, lines, **fields):
    with transaction.atomic():
        document = model.objects.create(gig=gig, tenant=gig.tenant, **fields)
        for line in lines:
            add_line(document, **line)
    return document


def create_invoice(gig, kind, lines=None):
    """A draft invoice for a gig; without `lines`, the suggested ones are used."""
    if kind == Invoice.Kind.CREDIT_NOTE:
        raise InvoicingError(_("Un avoir se crée depuis la facture à corriger."))
    return _create_with_lines(
        Invoice, gig, suggest_lines(gig, kind) if lines is None else lines, kind=kind
    )


def create_quote(gig, lines=None, price=None):
    """A draft quote; without `lines`, the cession at the price of the date, or at `price`."""
    if lines is None:
        lines = [
            {
                "label": _("Cession du spectacle « %(title)s » — %(date)s")
                % {"title": gig.show.title, "date": f"{gig.date:%d/%m/%Y}"},
                "unit_price_excl_tax": gig.price if price is None else price,
                "kind": LineKind.CESSION,
            }
        ]
    return _create_with_lines(Quote, gig, lines)


def create_credit_note(invoice):
    """A draft credit note copying the lines of an issued invoice, with negative prices.

    It can be edited before issuing, for example to credit only part of the invoice.
    """
    if invoice.kind == Invoice.Kind.CREDIT_NOTE or invoice.status not in CREDITABLE:
        raise InvoicingError(_("Seule une facture émise peut recevoir un avoir."))
    lines = [
        {
            "label": line.label,
            "quantity": line.quantity,
            "unit_price_excl_tax": -line.unit_price_excl_tax,
            "vat_rate": line.vat_rate,
            "kind": line.kind,
            "unit": line.unit,
        }
        for line in invoice.lines.all()
    ]
    return _create_with_lines(
        Invoice, invoice.gig, lines, kind=Invoice.Kind.CREDIT_NOTE, credit_note_of=invoice
    )


def next_step(gig, invoices, quotes):
    """The document to create next on a date: "quote", a key of invoice kinds, or None."""
    if gig.status == Gig.Status.CANCELLED:
        return None
    if not quotes:
        return "quote"
    kinds = {i.kind for i in invoices if i.status != Invoice.Status.CANCELLED}
    if kinds & {Invoice.Kind.FULL, Invoice.Kind.BALANCE}:
        return None
    if Invoice.Kind.DEPOSIT in kinds:
        return Invoice.Kind.BALANCE
    return Invoice.Kind.DEPOSIT if gig.deposit_percent else Invoice.Kind.FULL


# --- issuing ---------------------------------------------------------------


def next_document_number(tenant, kind):
    """Next number of the year, e.g. F-2026-0007 (invoices and credit notes) or D-2026-0003.

    Must run in the transaction that issues the document: the sequence row is locked,
    and a rollback gives the number back, so there is never a gap (RG-05).
    """
    year = timezone.localdate().year
    DocumentSequence.objects.get_or_create(tenant=tenant, kind=kind, year=year)
    sequence = DocumentSequence.objects.select_for_update().get(tenant=tenant, kind=kind, year=year)
    sequence.last_number += 1
    sequence.save(update_fields=["last_number"])
    prefix = "F" if kind == DocumentSequence.Kind.INVOICE else "D"
    return f"{prefix}-{year}-{sequence.last_number:04d}"


def invoice_numbering_started(tenant):
    """Whether an invoice (or credit note) of this year already has its number."""
    prefix = f"F-{timezone.localdate().year}-"
    return Invoice.objects.filter(tenant=tenant, number__startswith=prefix).exists()


def first_invoice_number(tenant):
    """The number the first invoice of this year will get (while none is issued)."""
    sequence = DocumentSequence.objects.filter(
        tenant=tenant, kind=DocumentSequence.Kind.INVOICE, year=timezone.localdate().year
    ).first()
    return sequence.last_number + 1 if sequence else 1


@transaction.atomic
def set_first_invoice_number(tenant, number):
    """Start this year's invoices at `number`, only before the first one is issued.

    Same row lock as the issue: no number can be handed out while we check, so no gap.
    """
    key = {
        "tenant": tenant,
        "kind": DocumentSequence.Kind.INVOICE,
        "year": timezone.localdate().year,
    }
    DocumentSequence.objects.get_or_create(**key)
    sequence = DocumentSequence.objects.select_for_update().get(**key)
    if invoice_numbering_started(tenant):
        raise InvoicingError(
            _("Une facture est déjà émise cette année : la numérotation ne se règle plus.")
        )
    sequence.last_number = number - 1
    sequence.save(update_fields=["last_number"])


def _iso(value):
    return value.isoformat() if value else None


def _paid_on(invoice):
    """The day the invoice was settled, or None while payments do not cover it."""
    payments = list(invoice.payments.all())
    if not payments or sum((p.amount for p in payments), ZERO) < invoice.total_incl_tax:
        return None
    return max(p.date for p in payments)


def build_history_snapshot(invoice):
    """What an invoice recalls of the order, to be frozen when it is issued (CTR-10).

    The quote (the latest issued one of the date), the contract (price, and the signature day if
    it was marked signed), the deposit and the contractual balance. Amounts are strings and dates
    ISO strings so that the JSON column keeps them exactly; `history_for_display` reads them back.
    """
    from .services import payment_schedule

    if invoice.kind == Invoice.Kind.CREDIT_NOTE:
        return {}
    gig = invoice.gig
    schedule = payment_schedule(gig)
    issued_quotes = Quote.objects.filter(tenant=invoice.tenant, gig=gig, status=Quote.Status.ISSUED)
    # The accepted quote is the one the order follows; else the latest one issued.
    quote = (
        issued_quotes.filter(accepted_on__isnull=False).order_by("-accepted_on", "-pk").first()
        or issued_quotes.order_by("-issue_date", "-pk").first()
    )
    contract = getattr(gig, "contract", None)
    signed = contract is not None and contract.status == contract.Status.SIGNED
    history = {
        "quote": quote
        and {
            "number": quote.number,
            "issue_date": _iso(quote.issue_date),
            "accepted_on": _iso(quote.accepted_on),
        },
        "contract": {
            "total_excl_tax": str(schedule["total_ht"]),
            "total_incl_tax": None if schedule["total_ttc"] is None else str(schedule["total_ttc"]),
            "signed_on": _iso(contract.signed_at.date()) if signed and contract.signed_at else None,
        },
    }
    if invoice.kind == Invoice.Kind.FULL:
        return history
    if invoice.kind == Invoice.Kind.DEPOSIT:
        deposit = {"amount_incl_tax": str(invoice.total_incl_tax), "this_invoice": True}
    else:
        earlier = (
            Invoice.objects.filter(
                tenant=invoice.tenant,
                gig=gig,
                kind=Invoice.Kind.DEPOSIT,
                status__in=(Invoice.Status.ISSUED, Invoice.Status.PAID),
            )
            .order_by("-issue_date", "-pk")
            .first()
        )
        if earlier is not None:
            deposit = {
                "amount_incl_tax": str(earlier.total_incl_tax),
                "number": earlier.number,
                "issue_date": _iso(earlier.issue_date),
                "paid_on": _iso(_paid_on(earlier)),
            }
        elif schedule["deposit_ttc"] is not None:
            deposit = {"amount_incl_tax": str(schedule["deposit_ttc"]), "planned": True}
        else:
            deposit = None
    history["deposit"] = deposit
    total, paid = schedule["total_ttc"], deposit and deposit["amount_incl_tax"]
    if total is not None and paid is not None:
        history["balance_incl_tax"] = str(total - Decimal(paid))
    return history


def history_for_display(snapshot):
    """The frozen recall with real dates and amounts, or None when the invoice has none."""
    if not snapshot:
        return None

    def day(value):
        return datetime.date.fromisoformat(value) if value else None

    def amount(value):
        return None if value is None else Decimal(value)

    quote = snapshot.get("quote")
    contract = snapshot["contract"]
    deposit = snapshot.get("deposit")
    return {
        "quote": quote
        and {
            "number": quote["number"],
            "issue_date": day(quote["issue_date"]),
            "accepted_on": day(quote.get("accepted_on")),
        },
        "contract": {
            "total_excl_tax": amount(contract["total_excl_tax"]),
            "total_incl_tax": amount(contract["total_incl_tax"]),
            "signed_on": day(contract["signed_on"]),
        },
        "has_deposit_lines": "deposit" in snapshot,
        "deposit": deposit
        and {
            **deposit,
            "amount_incl_tax": amount(deposit["amount_incl_tax"]),
            "issue_date": day(deposit.get("issue_date")),
            "paid_on": day(deposit.get("paid_on")),
        },
        "balance_incl_tax": amount(snapshot.get("balance_incl_tax")),
    }


def missing_issue_requirements(document):
    """What the user still has to fill in before the document can be issued."""
    tenant, promoter = document.tenant, document.gig.promoter
    missing = []
    if not tenant.full_address:
        missing.append(_("l'adresse de votre structure"))
    if not tenant.siret:
        missing.append(_("le SIRET de votre structure"))
    if tenant.vat_regime == Tenant.VatRegime.TAXABLE:
        if not tenant.vat_number:
            missing.append(_("votre numéro de TVA"))
        if tenant.vat_rate is None:
            missing.append(_("votre taux de TVA"))
    if not promoter.full_address:
        missing.append(_("l'adresse de facturation de l'organisateur"))
    return missing


def build_issuer_snapshot(tenant):
    return {
        "name": tenant.name,
        "legal_form": tenant.legal_form,
        "address": tenant.full_address,
        "siret": tenant.siret,
        "code_ape": tenant.code_ape,
        "vat_regime": tenant.vat_regime,
        "vat_number": tenant.vat_number,
        "iban": tenant.iban,
        "bic": tenant.bic,
        "licence_number": tenant.licence_number,
        "licence_exempt": tenant.licence_exempt,
        "share_capital": tenant.share_capital,
        "rcs": tenant.rcs,
        "vat_on_debits": tenant.vat_on_debits,
        "mediator": tenant.mediator,
        "quote_note": tenant.quote_note,
        "invoice_note": tenant.invoice_note,
        "representative_name": tenant.representative_name,
        "representative_role": tenant.representative_role,
        # The stored file of the logo: the live one for a draft, a private copy once issued.
        "logo": tenant.logo.name,
    }


def build_customer_snapshot(promoter, payment_method=""):
    return {
        "name": promoter.name,
        "billing_address": promoter.full_address,
        "siret": promoter.siret,
        "vat_number": promoter.vat_number,
        "is_private": promoter.is_private,
        "email": promoter.email,
        # How the customer pays, frozen with them: the PDF may be rebuilt from the snapshot.
        "payment_method": payment_method,
    }


def _lock(document):
    return type(document).objects.select_for_update().get(pk=document.pk, tenant=document.tenant)


def _issue(document):
    """Common part of issuing, to run inside a transaction on the locked document."""
    if not document.is_draft:
        raise InvoicingError(_("Ce document est déjà émis."))
    if not document.lines.exists():
        raise InvoicingError(_("Ajoutez au moins une ligne avant d'émettre."))
    missing = missing_issue_requirements(document)
    if missing:
        raise InvoicingError(
            _("Complétez d'abord : %(items)s.") % {"items": ", ".join(str(m) for m in missing)}
        )
    refresh_totals(document)
    document.issuer_snapshot = build_issuer_snapshot(document.tenant)
    # The issued document keeps the logo it was issued with, even if the structure changes it.
    document.issuer_snapshot["logo"] = logo_files.snapshot_copy(document.issuer_snapshot["logo"])
    document.customer_snapshot = build_customer_snapshot(
        document.gig.promoter, document.gig.get_payment_method_display()
    )
    document.issue_date = timezone.localdate()


def issue_invoice(invoice):
    """Give the invoice (or credit note) its number, freeze its data and issue it."""
    with transaction.atomic():
        locked = _lock(invoice)
        original = None
        if locked.kind == Invoice.Kind.CREDIT_NOTE:
            original = _lock(locked.credit_note_of)
        _issue(locked)
        locked.history_snapshot = build_history_snapshot(locked)
        if original is not None:
            _check_credit_note(locked, original)
        else:
            if locked.due_date:
                _check_due_date(locked)
            else:
                locked.due_date = locked.issue_date + datetime.timedelta(
                    days=locked.tenant.payment_term_days
                )
        locked.number = next_document_number(locked.tenant, DocumentSequence.Kind.INVOICE)
        locked.status = Invoice.Status.ISSUED
        _attach_pdf(locked)
        locked.save()
        if original is not None and original.total_incl_tax + _credited(original) == ZERO:
            original.status = Invoice.Status.CANCELLED
            original.save(update_fields=["status"])
    _copy_state(invoice, locked)
    return invoice


def _check_due_date(invoice):
    if invoice.due_date < invoice.issue_date:
        raise InvoicingError(_("L'échéance ne peut pas être avant la date d'émission."))
    if invoice.due_date > invoice.issue_date + datetime.timedelta(days=MAX_DUE_DAYS):
        raise InvoicingError(
            _("L'échéance ne peut pas dépasser %(n)s jours après l'émission.") % {"n": MAX_DUE_DAYS}
        )


def set_invoice_details(invoice, purchase_order_number="", due_date=None):
    """The optional details of a draft invoice (not of a credit note)."""
    _require_draft(invoice)
    if invoice.kind == Invoice.Kind.CREDIT_NOTE:
        raise InvoicingError(_("Un avoir n'a ni échéance ni bon de commande."))
    invoice.purchase_order_number = (purchase_order_number or "").strip()
    invoice.due_date = due_date
    invoice.save(update_fields=["purchase_order_number", "due_date"])
    return invoice


def accept_quote(quote, accepted_on, signed_file=None):
    """ "Devis signé reçu": the quote is accepted once, on a day between its issue and today."""
    with transaction.atomic():
        locked = _lock(quote)
        if locked.is_draft:
            raise InvoicingError(_("Seul un devis émis peut être accepté."))
        if locked.accepted_on:
            raise InvoicingError(_("Ce devis est déjà accepté."))
        if accepted_on > timezone.localdate():
            raise InvoicingError(_("La date de réception ne peut pas être dans le futur."))
        if accepted_on < locked.issue_date:
            raise InvoicingError(_("Le devis ne peut pas être accepté avant son émission."))
        locked.accepted_on = accepted_on
        fields = ["accepted_on"]
        if signed_file:
            locked.signed_file = signed_file
            fields.append("signed_file")
        locked.save(update_fields=fields)
    _copy_state(quote, locked)
    return quote


def attach_quote_scan(quote, signed_file):
    """The scan of an accepted quote, added afterwards. Added once, never replaced."""
    with transaction.atomic():
        locked = _lock(quote)
        if not locked.accepted_on:
            raise InvoicingError(_("Le devis n'est pas encore accepté."))
        if locked.signed_file:
            raise InvoicingError(_("Le devis signé est déjà enregistré."))
        locked.signed_file = signed_file
        locked.save(update_fields=["signed_file"])
    _copy_state(quote, locked)
    return quote


def _credited(original):
    """Sum (negative) of the issued credit notes of an invoice."""
    notes = original.credit_notes.filter(status=Invoice.Status.ISSUED)
    return sum((note.total_incl_tax for note in notes), ZERO)


def creditable_amount(invoice):
    """What a new credit note could still give back (incl. tax), zero if nothing."""
    if invoice.kind == Invoice.Kind.CREDIT_NOTE or invoice.status not in CREDITABLE:
        return ZERO
    return invoice.total_incl_tax + _credited(invoice)


def _check_credit_note(note, original):
    if original.status not in CREDITABLE:
        raise InvoicingError(_("La facture d'origine n'est plus créditable."))
    if note.total_incl_tax >= ZERO:
        raise InvoicingError(_("Le montant d'un avoir doit être négatif."))
    if original.total_incl_tax + _credited(original) + note.total_incl_tax < ZERO:
        raise InvoicingError(_("Cet avoir dépasse le montant de la facture d'origine."))


def issue_quote(quote):
    with transaction.atomic():
        locked = _lock(quote)
        first = locked.lines.first()
        if first is not None and first.kind != LineKind.CESSION:
            raise InvoicingError(_("Un devis commence par une ligne « Cession du spectacle »."))
        _issue(locked)
        locked.valid_until = locked.valid_until or locked.issue_date + datetime.timedelta(
            days=locked.tenant.quote_validity_days
        )
        locked.number = next_document_number(locked.tenant, DocumentSequence.Kind.QUOTE)
        locked.status = Quote.Status.ISSUED
        _attach_pdf(locked)
        locked.save()
    _copy_state(quote, locked)
    return quote


def _copy_state(target, source):
    """Bring the caller's object up to date with what was saved on the locked copy."""
    target.__dict__.update({k: v for k, v in source.__dict__.items() if k != "_state"})


# --- PDF -------------------------------------------------------------------

VAT_ON_DEBITS_MENTION = "Option pour le paiement de la TVA d'après les débits."
# Wording to be checked by the lawyer (spec 04, § 9, task bp14).
MEDIATOR_MENTION = (
    "En cas de litige, vous pouvez recourir gratuitement au médiateur de la consommation : %s"
)
PAYMENT_MENTION = (
    "En cas de retard de paiement, des pénalités égales à trois fois le taux d'intérêt légal "
    "sont exigibles, ainsi qu'une indemnité forfaitaire pour frais de recouvrement de 40 €. "
    "Aucun escompte n'est accordé pour paiement anticipé."
)


VAT_MENTION_FRANCHISE = "TVA non applicable, article 293 B du CGI."
# Wording of the not-taxable association to be checked by the lawyer (spec 04, § 9, task bp14).
VAT_MENTION_NOT_TAXABLE = "TVA non applicable, article 261-7-1° b du CGI."


def vat_mentions(vat_regime):
    """The sentences that say why a document has no VAT, for one regime (CTR-02).

    The single source for the screen, the PDF of quotes, invoices and credit notes, and the
    contracts that print them. A taxable structure prints none.
    """
    if vat_regime == Tenant.VatRegime.FRANCHISE:
        return [VAT_MENTION_FRANCHISE]
    if vat_regime == Tenant.VatRegime.NOT_TAXABLE:
        return [VAT_MENTION_NOT_TAXABLE]
    return []


def legal_mentions(issuer, is_invoice, is_credit_note, customer=None):
    """The legal sentences printed at the bottom of a document.

    Provisional wording, to be checked by an accountant (F-56, Q13): all the texts
    live here so that they can be corrected in one place. A snapshot made before a key existed
    reads as "no": professional customer, no mediator, no VAT on debits.
    """
    is_private = bool((customer or {}).get("is_private"))
    mentions = vat_mentions(issuer["vat_regime"])
    if is_invoice and issuer["vat_regime"] == Tenant.VatRegime.TAXABLE:
        if issuer.get("vat_on_debits"):
            mentions.append(VAT_ON_DEBITS_MENTION)
    if is_invoice and not is_credit_note and not is_private:
        mentions.append(PAYMENT_MENTION)
    if is_private and issuer.get("mediator"):
        mentions.append(MEDIATOR_MENTION % issuer["mediator"])
    return mentions


def document_note(issuer, is_invoice):
    """The free note of the structure for this kind of document (old snapshots have none)."""
    return issuer.get("invoice_note" if is_invoice else "quote_note", "")


def build_pdf_context(document):
    """What the PDF template shows: the frozen data of an issued document, live data of a draft."""
    is_invoice = isinstance(document, Invoice)
    is_credit_note = is_invoice and document.kind == Invoice.Kind.CREDIT_NOTE
    is_draft = document.is_draft
    lines = list(document.lines.all())
    if is_draft:
        issuer = build_issuer_snapshot(document.tenant)
        customer = build_customer_snapshot(
            document.gig.promoter, document.gig.get_payment_method_display()
        )
        total_excl_tax, total_vat, total_incl_tax = compute_totals(lines)
    else:
        issuer, customer = document.issuer_snapshot, document.customer_snapshot
        total_excl_tax = document.total_excl_tax
        total_vat = document.total_vat
        total_incl_tax = document.total_incl_tax
    return {
        "document": document,
        "gig": document.gig,
        "is_invoice": is_invoice,
        "is_credit_note": is_credit_note,
        "is_draft": is_draft,
        "provisional": PDF_PROVISIONAL and not is_draft,
        "issuer": issuer,
        "logo_uri": logo_files.data_uri(issuer.get("logo", "")),
        "customer": customer,
        "show_vat": issuer["vat_regime"] == Tenant.VatRegime.TAXABLE,
        "rows": [{"line": line, "total": line_total(line)} for line in lines],
        "vat_groups": [
            {"rate": rate, "base": base, "vat": vat} for rate, base, vat in vat_groups(lines)
        ],
        "total_excl_tax": total_excl_tax,
        "total_vat": total_vat,
        "total_incl_tax": total_incl_tax,
        "mentions": legal_mentions(issuer, is_invoice, is_credit_note, customer),
        "free_note": document_note(issuer, is_invoice),
        "history": history_for_display(getattr(document, "history_snapshot", None)),
    }


def render_billing_pdf(document):
    """PDF bytes of a quote, invoice or credit note, without storing anything."""
    return render_pdf("documents/billing_pdf.html", build_pdf_context(document))


def _attach_pdf(document):
    document.pdf_file.save(
        f"{document.number}.pdf", ContentFile(render_billing_pdf(document)), save=False
    )


def ensure_pdf(document):
    """The stored PDF of an issued document; made once from its frozen data if missing."""
    if document.is_draft:
        raise InvoicingError(_("Seul un document émis a un PDF enregistré."))
    if document.pdf_file:
        return document
    with transaction.atomic():
        locked = _lock(document)
        if not locked.pdf_file:
            _attach_pdf(locked)
            locked.save(update_fields=["pdf_file"])
    document.pdf_file = locked.pdf_file
    return document


def set_title(document, title):
    """Rename a quote or an invoice, drafts and issued ones alike (the title is internal)."""
    title = " ".join((title or "").split())
    if len(title) > TITLE_MAX_LENGTH:
        raise InvoicingError(
            _("Le nom ne peut pas dépasser %(n)s caractères.") % {"n": TITLE_MAX_LENGTH}
        )
    document.title = title
    document.save(update_fields=["title"])
    return document

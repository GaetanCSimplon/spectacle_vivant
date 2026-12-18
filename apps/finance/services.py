"""Payments, expenses and the balance of a gig (CLAUDE.md §6.2: Decimal only, cents exact).

Expected, invoiced and received amounts are three different figures and stay separate (F-57).
"""

from dataclasses import dataclass
from decimal import Decimal
from math import ceil

from django.db import models, transaction
from django.db.models import Count, Q, Sum, prefetch_related_objects
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.catalog.models import Show, ShowFunding
from apps.documents import invoicing
from apps.documents.models import Invoice
from apps.gigs.models import PLANNED_EXCL_TAX, Gig, GigMember

from .models import Expense, ExpenseClaim, Payment

ZERO = invoicing.ZERO
PAYABLE = (Invoice.Status.ISSUED, Invoice.Status.PAID)
# What counts as invoiced: everything issued, credit notes included (they are negative).
INVOICED = (Invoice.Status.ISSUED, Invoice.Status.PAID, Invoice.Status.CANCELLED)


class PaymentError(Exception):
    """A payment action is refused; the first argument is a message for the user."""


def _total(queryset):
    return queryset.aggregate(total=Sum("amount"))["total"] or ZERO


def paid_amount(invoice):
    return _total(Payment.objects.filter(invoice=invoice, tenant=invoice.tenant))


def remaining_to_pay(invoice):
    """What is still due on an invoice (incl. tax); zero when settled or not payable."""
    if invoice.kind == Invoice.Kind.CREDIT_NOTE or invoice.status not in PAYABLE:
        return ZERO
    return max(invoice.total_incl_tax - paid_amount(invoice), ZERO)


# --- payments --------------------------------------------------------------


def _lock(invoice):
    return Invoice.objects.select_for_update().get(pk=invoice.pk, tenant=invoice.tenant)


def _require_payable(invoice):
    if invoice.kind == Invoice.Kind.CREDIT_NOTE:
        raise PaymentError(_("On n'enregistre pas de paiement sur un avoir."))
    if invoice.status not in PAYABLE:
        raise PaymentError(_("Seule une facture émise peut recevoir un paiement."))


def _check_amount(invoice, amount, other_payments_total):
    amount = invoicing.money(amount)
    if amount <= ZERO:
        raise PaymentError(_("Le montant doit être supérieur à zéro."))
    if amount > invoice.total_incl_tax - other_payments_total:
        raise PaymentError(_("Le paiement dépasse le reste à payer de la facture."))
    return amount


def _sync_status(invoice):
    """RG-09: `paid` exactly when the payments reach the total, back to `issued` otherwise."""
    if invoice.kind == Invoice.Kind.CREDIT_NOTE or invoice.status not in PAYABLE:
        return
    settled = paid_amount(invoice) >= invoice.total_incl_tax
    status = Invoice.Status.PAID if settled else Invoice.Status.ISSUED
    if status != invoice.status:
        invoice.status = status
        invoice.save(update_fields=["status"])


def record_payment(invoice, amount, date, method):
    with transaction.atomic():
        locked = _lock(invoice)
        _require_payable(locked)
        amount = _check_amount(locked, amount, paid_amount(locked))
        payment = Payment.objects.create(
            tenant=locked.tenant, invoice=locked, amount=amount, date=date, method=method
        )
        _sync_status(locked)
    invoice.refresh_from_db(fields=["status"])
    return payment


def update_payment(payment, amount, date, method):
    with transaction.atomic():
        locked = _lock(payment.invoice)
        _require_payable(locked)
        others = paid_amount(locked) - payment.amount
        payment.amount = _check_amount(locked, amount, others)
        _require_covers_refunds(locked, others + payment.amount)
        payment.date = date
        payment.method = method
        payment.save()
        _sync_status(locked)
    payment.invoice.refresh_from_db(fields=["status"])
    return payment


def delete_payment(payment):
    with transaction.atomic():
        locked = _lock(payment.invoice)
        if locked.kind != Invoice.Kind.CREDIT_NOTE:  # deleting a refund is always possible
            _require_covers_refunds(locked, paid_amount(locked) - payment.amount)
        payment.delete()
        _sync_status(locked)
    payment.invoice.refresh_from_db(fields=["status"])


# --- refunds to the organiser ----------------------------------------------


def _refunded(original):
    """What was given back on all the credit notes of an invoice, as a positive amount."""
    return -_total(Payment.objects.filter(invoice__credit_note_of=original, tenant=original.tenant))


def _require_covers_refunds(invoice, paid_after):
    if paid_after < _refunded(invoice):
        raise PaymentError(
            _("Cet argent a déjà été remboursé : supprimez d'abord le remboursement.")
        )


def refundable_amount(note):
    """What can still be given back on an issued credit note: never more than the credit note,
    nor than the money really received on its invoice and not given back yet."""
    if note.kind != Invoice.Kind.CREDIT_NOTE or note.status not in PAYABLE:
        return ZERO
    original = note.credit_note_of
    left_on_note = paid_amount(note) - note.total_incl_tax  # both are negative
    kept = paid_amount(original) - _refunded(original)
    return max(min(left_on_note, kept), ZERO)


def record_refund(note, amount, date, method):
    with transaction.atomic():
        # The lock is on the original invoice: its payments and all its credit notes share it.
        if note.kind != Invoice.Kind.CREDIT_NOTE or note.status not in PAYABLE:
            raise PaymentError(_("Un remboursement se saisit sur un avoir émis."))
        _lock(note.credit_note_of)
        amount = invoicing.money(amount)
        if amount <= ZERO:
            raise PaymentError(_("Le montant doit être supérieur à zéro."))
        if amount > refundable_amount(note):
            raise PaymentError(
                _("Le remboursement dépasse l'avoir ou l'argent encaissé sur la facture.")
            )
        return Payment.objects.create(
            tenant=note.tenant, invoice=note, amount=-amount, date=date, method=method
        )


# --- balance of a gig ------------------------------------------------------


def remaining_planned(planned_excl_tax, spent):
    """ "Reste prévu": the price (excl. tax) minus the expenses. The only place this is computed."""
    return planned_excl_tax - spent


def remaining_real(received, spent):
    """ "Reste réel": what was received minus what was spent. The only place this is computed."""
    return received - spent


@dataclass(frozen=True)
class GigBalance:
    """All amounts incl. tax so they can be compared (F-57); `planned_excl_tax`: with the fees."""

    planned_excl_tax: Decimal
    planned_incl_tax: Decimal
    invoiced: Decimal
    received: Decimal
    entered: Decimal  # expenses typed in for the date
    fees: Decimal  # employer cost of the team of the date (not an expense row)
    fees_estimated: bool = False  # at least one of them has no actual cost typed in
    cancelled: bool = False  # nothing is expected any more

    @property
    def spent(self):
        return self.entered + self.fees

    @property
    def outstanding(self):
        return ZERO if self.cancelled else self.invoiced - self.received

    @property
    def remaining_planned(self):
        return remaining_planned(self.planned_excl_tax, self.spent)

    @property
    def result(self):
        return remaining_real(self.received, self.spent)


def member_cost(member, rate):
    """What a person costs the structure on a date: the cost typed in from the payslip, else
    the estimation on the gross pay; None if neither is known. The only place this is chosen."""
    if member.actual_employer_cost is not None:
        return member.actual_employer_cost
    return estimated_employer_cost(member.cachet_amount, rate)


def team_fees_by_gig(tenant, gig_ids):
    """Cost of the team per gig id, cancelled gigs left out (owner only: private)."""
    members = GigMember.objects.filter(tenant=tenant, gig_id__in=gig_ids).exclude(
        gig__status=Gig.Status.CANCELLED
    )
    totals = {}
    for member in members:
        cost = member_cost(member, tenant.employer_cost_rate)
        if cost:
            totals[member.gig_id] = totals.get(member.gig_id, ZERO) + cost
    return totals


def gig_balance(gig, with_fees=True):
    """`with_fees=False` for a plain member: the pay of the team is private (owner only)."""
    rate = invoicing.vat_rate_for(gig.tenant)
    invoices = Invoice.objects.filter(gig=gig, tenant=gig.tenant, status__in=INVOICED)
    expenses = Expense.objects.filter(gig=gig, tenant=gig.tenant)
    cancelled = gig.status == Gig.Status.CANCELLED
    price = ZERO if cancelled else gig.planned_excl_tax
    fees, estimated = ZERO, False
    if with_fees and not cancelled:
        for member in GigMember.objects.filter(gig=gig, tenant=gig.tenant):
            cost = member_cost(member, gig.tenant.employer_cost_rate)
            fees += cost or ZERO
            estimated |= bool(cost) and member.actual_employer_cost is None
    return GigBalance(
        planned_excl_tax=price,
        planned_incl_tax=invoicing.money(price * (100 + rate) / 100),
        invoiced=sum((i.total_incl_tax for i in invoices), ZERO),
        received=_total(Payment.objects.filter(invoice__gig=gig, tenant=gig.tenant)),
        entered=_total(expenses),
        fees=fees,
        fees_estimated=estimated,
        cancelled=cancelled,
    )


def estimated_employer_cost(gross, rate):
    """Gross pay + reference rate, to the cent ("estimation" in the UI); None if no gross."""
    if gross is None:
        return None
    return invoicing.money(Decimal(gross) * (1 + Decimal(rate)))


# --- figures per show -------------------------------------------------------

SHOW_FIGURES = ("dates", "planned", "received", "gross", "employer_cost", "spent", "result")


def show_totals(tenant, show_ids):
    """The money of each show over all its dates (owner only: team pay is private), in a fixed
    number of queries: `(rows by show id, total row)`.

    Planned (excl. tax): confirmed and signed dates. A cancelled date is not counted and costs
    no team, but keeps the money received and the expenses, as in `gig_balance`.
    """
    rows = {
        pk: dict.fromkeys(SHOW_FIGURES, ZERO) | {"dates": 0, "estimated": False} for pk in show_ids
    }
    gigs = Gig.objects.filter(tenant=tenant, show_id__in=rows)
    for row in (
        gigs.order_by()
        .values("show_id")
        .annotate(
            dates=Count("pk", filter=~Q(status=Gig.Status.CANCELLED)),
            planned=Sum(
                PLANNED_EXCL_TAX,
                filter=Q(status__in=(Gig.Status.CONFIRMED, Gig.Status.SIGNED)),
            ),
        )
    ):
        rows[row["show_id"]].update(dates=row["dates"], planned=row["planned"] or ZERO)
    for model, path, key in (
        (Payment, "invoice__gig", "received"),
        (Expense, "gig", "spent"),
    ):
        totals = (
            model.objects.filter(tenant=tenant, **{f"{path}__in": gigs})
            .order_by()
            .values(f"{path}__show_id")
            .annotate(total=Sum("amount"))
        )
        for row in totals:
            rows[row[f"{path}__show_id"]][key] = row["total"]
    members = (
        GigMember.objects.filter(tenant=tenant, gig__in=gigs)
        .exclude(gig__status=Gig.Status.CANCELLED)
        .select_related("gig")
    )
    for member in members:
        row = rows[member.gig.show_id]
        cost = member_cost(member, tenant.employer_cost_rate)
        row["gross"] += member.cachet_amount or ZERO
        row["employer_cost"] += cost or ZERO
        row["estimated"] |= bool(cost) and member.actual_employer_cost is None
    for row in rows.values():
        row["result"] = remaining_real(row["received"], row["spent"] + row["employer_cost"])
    total = {key: sum(row[key] for row in rows.values()) for key in SHOW_FIGURES}
    total["estimated"] = any(row["estimated"] for row in rows.values())
    return rows, total


# --- what is left to invoice and to collect ---------------------------------


def open_money(tenant, gigs, confirmed):
    """The two lines of figures of a set of dates, each in one tax base, with the dates behind
    what is left (BRD-05, BRD-06). Excl. tax: planned, invoiced, left to invoice. Incl. tax:
    invoiced, received, left to collect. Only the `confirmed` statuses are planned; a cancelled
    date expects nothing but keeps the money already invoiced and received.
    """
    gigs = list(gigs.select_related("show", "tenant"))
    ids = [gig.pk for gig in gigs]
    invoiced = {
        row["gig_id"]: (row["excl"], row["incl"])
        for row in Invoice.objects.filter(tenant=tenant, gig_id__in=ids, status__in=INVOICED)
        .values("gig_id")
        .annotate(excl=Sum("total_excl_tax"), incl=Sum("total_incl_tax"))
    }
    received = {
        row["invoice__gig_id"]: row["total"]
        for row in Payment.objects.filter(tenant=tenant, invoice__gig_id__in=ids)
        .values("invoice__gig_id")
        .annotate(total=Sum("amount"))
    }
    planned, to_invoice, to_collect = ZERO, [], []
    for gig in sorted(gigs, key=lambda gig: (gig.date, gig.pk)):
        excl, incl = invoiced.get(gig.pk, (ZERO, ZERO))
        if gig.status in confirmed:
            planned += gig.planned_excl_tax
            if gig.planned_excl_tax > excl:
                to_invoice.append({"gig": gig, "amount": gig.planned_excl_tax - excl})
        left = incl - received.get(gig.pk, ZERO)
        if gig.status != Gig.Status.CANCELLED and left > 0:
            to_collect.append({"gig": gig, "amount": left})
    return {
        "planned": planned,
        "invoiced_excl_tax": sum((excl for excl, _incl in invoiced.values()), ZERO),
        "to_invoice": sum((row["amount"] for row in to_invoice), ZERO),
        "to_invoice_rows": to_invoice,
        "invoiced_incl_tax": sum((incl for _excl, incl in invoiced.values()), ZERO),
        "received": sum(received.values(), ZERO),
        "to_collect": sum((row["amount"] for row in to_collect), ZERO),
        "to_collect_rows": to_collect,
    }


# --- Paratge: what a gig is worth -------------------------------------------


class Verdict(models.TextChoices):
    HEALTHY = "healthy", _("Saine")
    TIGHT = "tight", _("Juste")
    LOSS = "loss", _("Perte")


@dataclass(frozen=True)
class ParatgeResult:
    """Every amount is an estimation, to the cent. None reads "—" on screen."""

    amortisation: Decimal  # share of the creation cost carried by this date
    support: Decimal  # share of the acquired funding that helps this date
    surplus: Decimal  # creation funding beyond the creation cost
    balance: Decimal  # "solde prévisionnel"
    floor_price: Decimal | None
    advised_price: Decimal | None
    max_fee: Decimal | None  # gross pay per artist
    dates_to_amortise: int | None  # None: never at this price
    verdict: Verdict


def paratge(
    *,
    price,
    artists,
    fee,
    charge_rate,
    technical,
    travel,
    admin,
    other,
    creation,
    creation_funding,
    touring_funding,
    carry_surplus,
    planned_dates,
    contingency_rate,
    safety_rate,
    commission_rate=ZERO,
    stage_cost=None,
):
    """The only formulas of Paratge (spec 03 §4.2): every screen reads them, none copies them.

    Amounts are Decimal, rates are fractions (0.45 = 45 %), the funding is the acquired one only.
    Nothing is rounded before the end.
    """
    expenses = technical + travel + admin + other
    if stage_cost is None:  # no team known: the model, charges estimated
        stage_cost = artists * fee * (1 + charge_rate)
    costs = stage_cost + expenses
    to_amortise = max(ZERO, creation - creation_funding)
    surplus = max(ZERO, creation_funding - creation)
    dates = max(1, planned_dates)
    amortisation = to_amortise / dates
    support = (touring_funding + (surplus if carry_surplus else ZERO)) / dates
    direct = max(ZERO, costs + amortisation - support)
    kept = 1 - commission_rate - contingency_rate  # share of the price left to pay the costs
    before_creation = price * kept - costs
    balance = invoicing.money(before_creation - amortisation + support)
    floor_price = invoicing.money(direct / kept) if kept > 0 else None
    advised = kept - safety_rate
    advised_price = invoicing.money(direct / advised) if advised > 0 else None
    max_fee = None
    if artists:
        left = price * kept - expenses - amortisation + support
        max_fee = invoicing.money(max(ZERO, left / (artists * (1 + charge_rate))))
    if not to_amortise:
        dates_to_amortise = 0
    else:
        dates_to_amortise = ceil(to_amortise / before_creation) if before_creation > 0 else None
    # The verdict compares the rounded amounts: the ones the artist reads.
    if balance < 0:
        verdict = Verdict.LOSS
    elif advised_price is None or price < advised_price:
        verdict = Verdict.TIGHT
    else:
        verdict = Verdict.HEALTHY
    return ParatgeResult(
        amortisation=invoicing.money(amortisation),
        support=invoicing.money(support),
        surplus=invoicing.money(surplus),
        balance=balance,
        floor_price=floor_price,
        advised_price=advised_price,
        max_fee=max_fee,
        dates_to_amortise=dates_to_amortise,
        verdict=verdict,
    )


def paratge_example(tenant, fee=Decimal("200")):
    """Floor and advised price of one artist paid `fee` gross, no other cost (settings screen)."""
    return paratge(
        price=ZERO,
        artists=1,
        fee=fee,
        charge_rate=tenant.employer_cost_rate,
        technical=ZERO,
        travel=ZERO,
        admin=ZERO,
        other=ZERO,
        creation=ZERO,
        creation_funding=ZERO,
        touring_funding=ZERO,
        carry_surplus=False,
        planned_dates=1,
        contingency_rate=tenant.contingency_rate,
        safety_rate=tenant.safety_rate,
    )


def show_funding(show):
    """The funding of a show: what is acquired (by use), what is still waiting, the surplus."""
    totals = {"creation": ZERO, "touring": ZERO, "pending_creation": ZERO, "pending_touring": ZERO}
    # Summed here, not in the database: a list of dates prefetches the fundings once.
    for funding in show.fundings.all():
        if funding.tenant_id != show.tenant_id:
            continue
        use = "creation" if funding.allocation == ShowFunding.Allocation.CREATION else "touring"
        if funding.status != ShowFunding.Status.ACQUIRED:
            use = f"pending_{use}"
        totals[use] += funding.amount
    totals["pending"] = totals["pending_creation"] + totals["pending_touring"]
    totals["acquired"] = totals["creation"] + totals["touring"]
    totals["surplus"] = _surplus(show, totals["creation"])
    return totals


def _surplus(show, creation_funding):
    return max(ZERO, creation_funding - (show.creation_cost or ZERO))


def show_paratge(show, funding=None, *, price=None):
    """The "date type" of a show, at its indicative price or at `price`: `(result, missing)`.

    `result` is None while `missing` (field labels) is not empty: no figure on unknown data.
    An empty cost counts for nothing.
    """
    return _model_paratge(
        show,
        funding or show_funding(show),
        price=show.default_price if price is None else price,
        artists=show.artists_count,
        fee=show.artist_fee,
        costs={name: getattr(show, name) for name in Gig.COST_FIELDS},
    )


@dataclass(frozen=True)
class GigParatge:
    result: ParatgeResult | None
    missing: list
    from_team: bool  # the stage cost comes from the cachets of the team of the date
    team_incomplete: bool  # some cachets only: a partial sum would look too good, not used


def gig_paratge(gig, *, price=None, without=(), free_costs=(), pending_obtained=False):
    """What a date is worth (owner only; the caller leaves cancelled dates out).

    The cachets of the team count only when all are filled in, else the model of the show.
    A cost left empty on the date is the one of the show.

    The keyword arguments are the levers of "Et si…" (spec 03 §5), nothing is saved:
    another price, members left out (ids), costs paid by the organiser, pending funding obtained.
    """
    # Someone typed by hand has no cachet field: they would block the team for ever.
    # `members.all()`: a list of dates prefetches them once.
    team = [
        member
        for member in gig.members.all()
        if member.tenant_id == gig.tenant_id
        and (
            member.person_id is not None
            or member.cachet_amount is not None
            or member.actual_employer_cost is not None
        )
    ]
    show = gig.show
    costs_of = {m.pk: member_cost(m, show.tenant.employer_cost_rate) for m in team}
    amounts = list(costs_of.values())
    from_team = bool(amounts) and None not in amounts
    stage_cost = None
    if from_team:
        # Decided on the whole team: leaving everyone out does not bring the model back.
        paid = [cost for pk, cost in costs_of.items() if cost and pk not in without]
        artists, stage_cost = len(paid), sum(paid, ZERO)
        fee = None
    else:
        artists, fee = show.artists_count, show.artist_fee
    funding = show_funding(show)
    if pending_obtained:
        for use in ("creation", "touring"):
            funding[use] += funding[f"pending_{use}"]
        funding["surplus"] = _surplus(show, funding["creation"])
    result, missing = _model_paratge(
        show,
        funding,
        price=gig.price if price is None else price,
        artists=artists,
        fee=fee,
        costs={n: ZERO if n in free_costs else v for n, v in date_costs(gig).items()},
        from_team=from_team,
        stage_cost=stage_cost,
    )
    incomplete = not from_team and any(amount is not None for amount in amounts)
    return GigParatge(result, missing, from_team, incomplete)


# What `gig_paratge` reads, to prefetch for a whole list of dates.
PARATGE_READS = ("members", "show__fundings", "show__tenant")


def gig_light(gig):
    """The traffic light of a date (owner only): its Paratge, or None for a cancelled, free or
    unpriced date."""
    if gig.status == Gig.Status.CANCELLED or gig.is_free or gig.price <= 0:
        return None
    return gig_paratge(gig)


def attach_lights(gigs):
    """Set `gig.light` on every date of a list, in a fixed number of queries."""
    gigs = list(gigs)
    prefetch_related_objects(gigs, *PARATGE_READS)
    for gig in gigs:
        gig.light = gig_light(gig)
    return gigs


def date_costs(gig):
    """The costs of a date: its own, else the ones of the show; None when neither is filled."""
    return {
        name: getattr(gig.show if getattr(gig, name) is None else gig, name)
        for name in Gig.COST_FIELDS
    }


def _model_paratge(show, funding, *, price, artists, fee, costs, from_team=False, stage_cost=None):
    """`paratge()` on the model of a show and the rates of its structure."""
    carry = show.surplus_choice == Show.SurplusChoice.CARRY
    needed = [] if from_team else ["artist_fee", "artists_count"]
    # Without the planned dates, a whole creation cost or funding would land on one date.
    if show.creation_cost or funding["touring"] or (carry and funding["surplus"]):
        needed.append("planned_dates")
    # 0 is a real fee, but a show without a paid artist or a planned date is not filled in.
    missing = [
        show._meta.get_field(name).verbose_name
        for name in needed
        if getattr(show, name) is None or (name != "artist_fee" and not getattr(show, name))
    ]
    if missing:
        return None, missing
    tenant = show.tenant
    result = paratge(
        price=price,
        artists=artists,
        fee=fee,
        charge_rate=tenant.employer_cost_rate,
        technical=costs["technical_cost"] or ZERO,
        travel=costs["travel_cost"] or ZERO,
        admin=costs["admin_cost"] or ZERO,
        other=costs["other_cost"] or ZERO,
        creation=show.creation_cost or ZERO,
        creation_funding=funding["creation"],
        touring_funding=funding["touring"],
        carry_surplus=carry,
        planned_dates=show.planned_dates or 0,
        contingency_rate=show.effective_contingency_rate,
        safety_rate=show.effective_safety_rate,
        stage_cost=stage_cost,
    )
    return result, []


# --- expenses --------------------------------------------------------------


def expense_split(expenses):
    """What the structure paid itself, what members advanced, and what it still owes them."""
    totals = expenses.aggregate(
        structure=Sum("amount", filter=Q(person__isnull=True)),
        members=Sum("amount", filter=Q(person__isnull=False)),
        to_reimburse=Sum("amount", filter=Q(person__isnull=False, reimbursed_on__isnull=True)),
    )
    return {key: value or ZERO for key, value in totals.items()}


def set_reimbursed(expense, done):
    """Mark a member's expense as paid back today, or take the mark off (a slip of the finger)."""
    if expense.person_id is None:
        raise ValueError("Only an expense made by a member can be reimbursed.")
    expense.reimbursed_on = timezone.localdate() if done else None
    expense.save(update_fields=["reimbursed_on"])


MAX_PENDING_CLAIMS = 20


class ClaimError(Exception):
    """A claim action is refused; the first argument is a message for the user."""


def submit_claim(claim):
    """Save a new claim of a team member, unless they already have too many waiting."""
    waiting = ExpenseClaim.objects.filter(
        tenant=claim.tenant, person=claim.person, status=ExpenseClaim.Status.PENDING
    ).count()
    if waiting >= MAX_PENDING_CLAIMS:
        raise ClaimError(
            _("Vous avez déjà %(n)s dépenses en attente : attendez qu'elles soient validées.")
            % {"n": MAX_PENDING_CLAIMS}
        )
    claim.save()
    return claim


def save_claim(claim, previous_receipt=""):
    """Save an edited pending claim; a receipt it no longer uses is removed from the storage."""
    claim.save()
    if previous_receipt and previous_receipt != claim.receipt_file.name:
        _delete_file(previous_receipt)


def withdraw_claim(claim):
    """The member takes a pending proposal back."""
    name = claim.receipt_file.name
    claim.delete()
    _delete_file(name)


@transaction.atomic
def accept_claim(claim):
    """The owner accepts: the proposal becomes an expense made by this member (to reimburse)."""
    claim = ExpenseClaim.objects.select_for_update().get(pk=claim.pk, tenant=claim.tenant)
    if not claim.is_pending:
        raise ClaimError(_("Cette proposition a déjà été traitée."))
    expense = Expense(
        tenant=claim.tenant,
        gig=claim.gig,
        category=claim.category,
        label=claim.label,
        amount=claim.amount,
        date=claim.date,
        person=claim.person,
    )
    if claim.receipt_file:
        expense.receipt_file = claim.receipt_file.name  # the file moves, it is not copied
    expense.save()
    claim.status = ExpenseClaim.Status.ACCEPTED
    claim.decided_at = timezone.now()
    claim.expense = expense
    claim.receipt_file = ""
    claim.save()
    return expense


@transaction.atomic
def refuse_claim(claim):
    claim = ExpenseClaim.objects.select_for_update().get(pk=claim.pk, tenant=claim.tenant)
    if not claim.is_pending:
        raise ClaimError(_("Cette proposition a déjà été traitée."))
    name = claim.receipt_file.name
    claim.status = ExpenseClaim.Status.REFUSED
    claim.decided_at = timezone.now()
    claim.receipt_file = ""  # nothing to keep once it is refused
    claim.save()
    transaction.on_commit(lambda: _delete_file(name))


def _delete_file(name):
    if name:
        Expense._meta.get_field("receipt_file").storage.delete(name)


def save_expense(expense, previous_receipt=""):
    """Save an expense; a receipt it no longer uses is removed from the storage."""
    expense.save()
    if previous_receipt and previous_receipt != expense.receipt_file.name:
        _delete_file(previous_receipt)


def delete_expense(expense):
    name = expense.receipt_file.name
    expense.delete()
    _delete_file(name)

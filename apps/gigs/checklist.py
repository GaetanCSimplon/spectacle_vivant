"""The contracting checklist of a gig (F-83): which steps are done, nothing else.

A box is done or not done. There is no alert and no block. The list below is the single source
of the boxes: adding one here needs no migration. The boxes the app can know (quote, contract,
invoices, payments, roadmap) are computed from the data; any box or volet step that is not about
money can also be ticked by hand, which records a memo and changes nothing else.
"""

from django.db import transaction
from django.utils.translation import gettext_lazy as _

from apps.documents.models import Contract, Invoice, Quote
from apps.roadmaps.models import Roadmap

from .models import GigChecklist

# (section title, [(key, label), ...]), in the order shown to the user.
SECTIONS = [
    (
        _("Avant confirmation de la date"),
        [
            ("quote_sent", _("Devis envoyé")),
            ("quote_accepted", _("Devis accepté / accord du lieu")),
        ],
    ),
    (
        _("Contrat"),
        [
            ("contract_sent", _("Contrat envoyé")),
            ("contract_signed", _("Contrat signé / retourné")),
        ],
    ),
    (
        _("Documents techniques"),
        [
            ("tech_sheet_sent", _("Fiche technique envoyée")),
            ("rider_sent", _("Rider envoyé")),
            ("roadmap_sent", _("Feuille de route envoyée")),
        ],
    ),
    (
        _("Facturation"),
        [
            ("deposit_invoice_sent", _("Acompte envoyé")),
            ("deposit_received", _("Acompte reçu")),
            ("balance_invoice_sent", _("Facture de solde envoyée")),
            ("balance_received", _("Solde reçu")),
        ],
    ),
    (
        _("Intervenants / intermittents"),
        [
            ("crew_contracts_signed", _("Contrats intermittents envoyés / signés")),
            ("dpae_sent", _("DPAE envoyée")),
            ("dpae_receipt_received", _("Accusé DPAE reçu")),
        ],
    ),
    (
        _("Clôture"),
        [
            ("documents_archived", _("Tous les documents archivés")),
            ("closed", _("Date clôturée")),
        ],
    ),
]

# Where each box is shown on the date page: its volet, or "La date" for the closing ones.
# The boxes shown as lines of their own: the steps of the volets say all the others.
VOLET_ITEMS = {
    "contrats": [
        "tech_sheet_sent",
        "rider_sent",
    ],
    "social": ["crew_contracts_signed", "dpae_sent", "dpae_receipt_received"],
    "cloture": ["documents_archived", "closed"],
}

ITEM_KEYS = {key for _title, items in SECTIONS for key, _label in items}

# Volet steps that are not one of the 16 boxes, with the title of their column in the export.
STEP_ONLY = {
    "contract_generated": _("Contrat généré (à la main)"),
    "team_added": _("Équipe ajoutée (à la main)"),
    "payroll_complete": _("Infos de paie complètes (à la main)"),
    "roadmap_filled": _("Feuille de route remplie (à la main)"),
}

# Invoices and payments: only the data says them.
MONEY_KEYS = {
    "invoice_issued",
    "invoice_paid",
    "deposit_invoice_sent",
    "deposit_received",
    "balance_invoice_sent",
    "balance_received",
}


def automatic_items(gig):
    """The keys of the boxes that are done according to the data of the gig."""
    scope = {"gig": gig, "tenant": gig.tenant}
    sent = (Invoice.Status.ISSUED, Invoice.Status.PAID)
    invoices = Invoice.objects.filter(**scope)
    deposits = invoices.filter(kind=Invoice.Kind.DEPOSIT)
    balances = invoices.filter(kind__in=(Invoice.Kind.BALANCE, Invoice.Kind.FULL))
    quotes = Quote.objects.filter(**scope)
    contract = Contract.objects.filter(**scope).first()
    done = {
        "quote_sent": quotes.exclude(status=Quote.Status.DRAFT).exists(),
        "quote_accepted": quotes.filter(accepted_on__isnull=False).exists(),
        "contract_sent": bool(contract and contract.sent_at),
        "contract_signed": bool(contract and contract.status == Contract.Status.SIGNED),
        "roadmap_sent": Roadmap.objects.filter(**scope, is_published=True).exists(),
        "deposit_invoice_sent": deposits.filter(status__in=sent).exists(),
        "deposit_received": deposits.filter(status=Invoice.Status.PAID).exists(),
        "balance_invoice_sent": balances.filter(status__in=sent).exists(),
        "balance_received": balances.filter(status=Invoice.Status.PAID).exists(),
    }
    return {key for key, value in done.items() if value}


AUTOMATIC_KEYS = {
    "quote_sent",
    "quote_accepted",
    "contract_sent",
    "contract_signed",
    "roadmap_sent",
    "deposit_invoice_sent",
    "deposit_received",
    "balance_invoice_sent",
    "balance_received",
}


# What a user may tick, and among them the volet steps (their counters change with them).
HAND_KEYS = (ITEM_KEYS | STEP_ONLY.keys()) - MONEY_KEYS
STEP_KEYS = (AUTOMATIC_KEYS | STEP_ONLY.keys()) - MONEY_KEYS


def hand_ticks(gigs_scope):
    """{gig id: set of the keys ticked by hand}, money keys never included."""
    return {
        gig_id: {key for key, value in items.items() if value is True and key in HAND_KEYS}
        for gig_id, items in GigChecklist.objects.filter(**gigs_scope).values_list(
            "gig_id", "items"
        )
    }


class InvalidChecklistItem(Exception):
    """The box does not exist, or the value is not a plain true / false."""


def checklist_sections(gig):
    """The sections with every box and whether it is done. Reading creates nothing."""
    done = hand_ticks({"gig": gig, "tenant": gig.tenant}).get(gig.pk, set())
    automatic = automatic_items(gig)
    return [
        {
            "title": title,
            "items": [
                {
                    "key": key,
                    "label": label,
                    # Locked: the data already says it, or it is about money.
                    "auto": key in automatic or key in MONEY_KEYS,
                    "done": key in automatic or key in done,
                    "by_hand": key in AUTOMATIC_KEYS and key not in automatic and key in done,
                }
                for key, label in items
            ],
        }
        for title, items in SECTIONS
    ]


def set_item(gig, key, value, user):
    """Tick or untick one box, leaving every other box as it is."""
    if key not in HAND_KEYS or not isinstance(value, bool):
        raise InvalidChecklistItem(key)
    with transaction.atomic():
        # Locked, so two quick clicks on two boxes both survive.
        checklist, _created = GigChecklist.objects.select_for_update().get_or_create(
            gig=gig, tenant=gig.tenant
        )
        if checklist.items.get(key, False) is value:
            return checklist
        checklist.items = {**checklist.items, key: value}
        checklist.updated_by = user
        checklist.save(update_fields=["items", "updated_by", "updated_at"])
    return checklist

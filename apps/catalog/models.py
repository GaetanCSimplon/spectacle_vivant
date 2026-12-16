from decimal import Decimal

from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from apps.core.models import TenantOwnedModel

from . import colors


def cost_field(label, **kwargs):
    return models.DecimalField(
        label,
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
        **kwargs,
    )


def rate_field(label):
    """A fraction (0.05 = 5 %) that replaces the rate of the structure; empty = keep it."""
    return models.DecimalField(
        label,
        max_digits=3,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(1)],
    )


class Show(TenantOwnedModel):
    """A show (Spectacle) the artist sells."""

    class SurplusChoice(models.TextChoices):
        CARRY = "carry", _("Reporter sur les dates")
        KEEP = "keep", _("Garder de côté")
        LATER = "later", _("Décider plus tard")

    title = models.CharField(_("titre"), max_length=255)
    # A key of `colors.PALETTE` ("" = no colour): tells the shows apart in the lists.
    color = models.CharField(_("couleur"), max_length=20, blank=True, choices=colors.CHOICES)
    group_name = models.CharField(_("nom du groupe / de l'artiste"), max_length=255, blank=True)
    # Free text typed before the distribution became a choice among the team: kept, read only,
    # and shown until at least one member is chosen.
    performers = models.TextField(_("ancienne distribution (texte)"), blank=True)
    cast = models.ManyToManyField(
        "tenants.Person", blank=True, related_name="shows", verbose_name=_("distribution")
    )
    duration_minutes = models.PositiveIntegerField(_("durée (minutes)"))
    default_price = models.DecimalField(_("prix indicatif"), max_digits=8, decimal_places=2)
    sacem_number = models.CharField(_("n° de programme type SACEM"), max_length=50, blank=True)
    sacem_object_number = models.CharField(_("n° d'objet"), max_length=50, blank=True)
    rider_file = models.FileField(_("fiche d'exigences (rider)"), upload_to="riders/", blank=True)
    crew_size = models.PositiveIntegerField(
        _("effectif (personnes en tournée)"), null=True, blank=True
    )
    artists_count = models.PositiveIntegerField(_("nombre d'artistes"), null=True, blank=True)
    technicians_count = models.PositiveIntegerField(
        _("nombre de techniciens"), null=True, blank=True
    )
    soundcheck_minutes = models.PositiveIntegerField(
        _("durée minimale des balances (minutes)"), null=True, blank=True
    )
    soundcheck_to_set_minutes = models.PositiveIntegerField(
        _("temps minimum entre la fin des balances et le set (minutes)"), null=True, blank=True
    )
    analytic_code = models.CharField(
        _("code analytique"),
        max_length=30,
        blank=True,
        help_text=_("Pour le suivi et les exports (colonne ajoutée aux fichiers CSV)."),
    )
    tech_sheet_text = models.TextField(_("fiche technique"), blank=True)
    tech_sheet_file = models.FileField(
        _("fiche technique (PDF)"),
        upload_to="tech_sheets/",
        blank=True,
        validators=[FileExtensionValidator(["pdf"])],
    )
    epk_url = models.URLField(_("lien du dossier de presse (EPK)"), blank=True)
    # "Mon modèle" (Paratge, owner only). The paid artists are `artists_count`.
    artist_fee = cost_field(_("cachet brut par artiste"))
    technical_cost = cost_field(_("frais techniques par date"))
    travel_cost = cost_field(_("frais de route par date"))
    admin_cost = cost_field(_("administratif / paie par date"))
    other_cost = cost_field(_("autres frais par date"))
    creation_cost = cost_field(_("coût de création"))
    planned_dates = models.PositiveSmallIntegerField(
        _("dates prévues sur la saison"), null=True, blank=True
    )
    # What to do with creation funding beyond the creation cost: counts only when carried.
    surplus_choice = models.CharField(
        _("que faire du surplus ?"),
        max_length=10,
        choices=SurplusChoice.choices,
        default=SurplusChoice.LATER,
    )

    contingency_rate = rate_field(_("provision pour imprévus"))
    safety_rate = rate_field(_("marge de sécurité"))

    def __str__(self):
        return self.title

    @property
    def effective_contingency_rate(self):
        rate = self.contingency_rate
        return self.tenant.contingency_rate if rate is None else rate

    @property
    def effective_safety_rate(self):
        return self.tenant.safety_rate if self.safety_rate is None else self.safety_rate

    @property
    def distribution_text(self):
        """Names of the chosen members (a technician only is not a performer), else the old text."""
        people = [p for p in self.cast.all() if p.is_artist or not p.is_technician]
        if people:
            return ", ".join(p.full_name for p in people)
        return self.performers

    @property
    def color_hex(self):
        return colors.hex_of(self.color)

    @property
    def color_name(self):
        return colors.name_of(self.color)

    def get_absolute_url(self):
        return reverse("catalog:show-detail", args=[self.pk])


class ShowFunding(TenantOwnedModel):
    """One funding of a show (Paratge, owner only). Only the acquired ones are counted."""

    class Kind(models.TextChoices):
        CREATION_AID = "creation_aid", _("Aide à la création")
        TOURING_AID = "touring_aid", _("Aide à la tournée / diffusion")
        PATRONAGE = "patronage", _("Mécénat")
        COPRODUCTION = "coproduction", _("Apport en coproduction")
        OWN_FUNDS = "own_funds", _("Fonds propres de la structure")
        OTHER = "other", _("Autre")

    class Status(models.TextChoices):
        PLANNED = "planned", _("Envisagé")
        REQUESTED = "requested", _("Demandé")
        ACQUIRED = "acquired", _("Acquis (notifié par écrit)")

    class Allocation(models.TextChoices):
        CREATION = "creation", _("La création")
        TOURING = "touring", _("La diffusion")

    show = models.ForeignKey(Show, on_delete=models.CASCADE, related_name="fundings")
    kind = models.CharField(_("type"), max_length=20, choices=Kind.choices)
    amount = models.DecimalField(
        _("montant (€)"),
        max_digits=9,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    status = models.CharField(
        _("état"), max_length=10, choices=Status.choices, default=Status.PLANNED
    )
    allocation = models.CharField(_("pour financer"), max_length=10, choices=Allocation.choices)

    class Meta:
        ordering = ["pk"]

    def __str__(self):
        return f"{self.get_kind_display()} — {self.amount} €"

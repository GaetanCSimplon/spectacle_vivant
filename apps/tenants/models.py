import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.core.models import AddressMixin, TenantOwnedModel

from .validators import (
    format_social_security_number,
    validate_bic,
    validate_iban,
    validate_social_security_number,
)


def logo_upload_to(instance, filename):
    # An unguessable folder per file, and the uploader's own file name is not kept.
    extension = "png" if filename.lower().endswith("png") else "jpg"
    return f"logos/{uuid.uuid4().hex}/logo.{extension}"


class Tenant(AddressMixin, models.Model):
    """The tenant: the artist, association or company using the app."""

    class Plan(models.TextChoices):
        DECOUVERTE = "decouverte", _("Découverte")
        PILOTAGE = "pilotage", _("Pilotage")
        COLLECTIF = "collectif", _("Collectif")

    class VatRegime(models.TextChoices):
        TAXABLE = "taxable", _("Assujetti")
        FRANCHISE = "franchise", _("Franchise en base")
        NOT_TAXABLE = "not_taxable", _("Non assujetti")

    name = models.CharField(_("nom"), max_length=255)
    legal_form = models.CharField(_("forme juridique"), max_length=255, blank=True)
    plan = models.CharField(_("offre"), max_length=50, choices=Plan.choices, default=Plan.COLLECTIF)
    # Copied from Stripe for a subscriber; set by hand in the admin for an offered plan.
    extra_artist_accesses = models.PositiveSmallIntegerField(
        _("accès artistes supplémentaires"), default=0
    )
    # An offered plan is set in the admin and Stripe never changes it (see billing.py).
    plan_offered = models.BooleanField(_("formule offerte"), default=True)
    stripe_customer_id = models.CharField(_("client Stripe"), max_length=255, blank=True)
    stripe_subscription_id = models.CharField(_("abonnement Stripe"), max_length=255, blank=True)
    subscription_status = models.CharField(_("état de l'abonnement"), max_length=30, blank=True)
    trial_ends_on = models.DateField(_("fin de l'essai"), null=True, blank=True)
    current_period_ends_on = models.DateField(_("prochaine échéance"), null=True, blank=True)
    address = models.TextField(_("adresse"), blank=True)
    siret = models.CharField(_("SIRET"), max_length=14, blank=True)
    code_ape = models.CharField(_("Code APE"), max_length=5, blank=True)
    vat_regime = models.CharField(
        _("régime de TVA"),
        max_length=20,
        choices=VatRegime.choices,
        default=VatRegime.FRANCHISE,
    )
    vat_rate = models.DecimalField(
        _("taux de TVA (%)"),
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text=_(
            "Le spectacle vivant a souvent un taux réduit, différent du taux standard : "
            "vérifiez le taux qui s'applique à vos dates. Laissez vide pour l'indiquer "
            "à la main sur le contrat."
        ),
    )
    logo = models.FileField(_("logo"), upload_to=logo_upload_to, blank=True)
    vat_exemption_note = models.CharField(
        _("mention d'absence de TVA"),
        max_length=255,
        blank=True,
        help_text=_(
            "Fondement légal affiché sur le contrat sans TVA. Exemple : art. 293 B du CGI."
        ),
    )
    vat_confirmed_on = models.DateField(_("régime de TVA confirmé le"), null=True, blank=True)
    vat_number = models.CharField(
        _("n° de TVA intracommunautaire"),
        max_length=20,
        blank=True,
        help_text=_("Seulement si vous êtes assujetti à la TVA. Exemple : FR12345678901."),
    )
    iban = models.CharField(
        _("IBAN"),
        max_length=34,
        blank=True,
        validators=[validate_iban],
        help_text=_("Affiché sur vos factures pour être payé par virement."),
    )
    bic = models.CharField(
        _("BIC"),
        max_length=11,
        blank=True,
        validators=[validate_bic],
        help_text=_("Affiché avec l'IBAN sur vos contrats et vos factures."),
    )
    phone = models.CharField(_("téléphone"), max_length=30, blank=True)
    email = models.EmailField(_("e-mail"), blank=True)
    licence_number = models.CharField(_("n° de licence"), max_length=50, blank=True)
    licence_exempt = models.BooleanField(
        _("moins de 7 représentations par an (pas de licence)"), default=False
    )
    licence_categories = models.CharField(_("catégories de licence"), max_length=50, blank=True)
    licence_valid_until = models.DateField(_("licence valable jusqu'au"), null=True, blank=True)
    licence_exemption_reason = models.CharField(
        _("motif de dispense de licence"), max_length=255, blank=True
    )
    contact_name = models.CharField(_("personne à contacter"), max_length=255, blank=True)
    share_capital = models.CharField(_("capital social"), max_length=50, blank=True)
    rcs = models.CharField(_("immatriculation RCS"), max_length=100, blank=True)
    vat_on_debits = models.BooleanField(_("TVA payée d'après les débits"), default=False)
    employer_cost_rate = models.DecimalField(
        _("taux de repère du coût employeur"),
        max_digits=3,
        decimal_places=2,
        default=Decimal("0.45"),
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("1"))],
        help_text=_(
            "Sert à afficher un coût employeur « estimation » (brut + ce taux). "
            "Ordre de grandeur, pas un calcul de charges. 0,45 = 45 %."
        ),
    )
    contingency_rate = models.DecimalField(
        _("provision pour imprévus"),
        max_digits=3,
        decimal_places=2,
        default=Decimal("0.05"),
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("1"))],
    )
    safety_rate = models.DecimalField(
        _("marge de sécurité"),
        max_digits=3,
        decimal_places=2,
        default=Decimal("0.10"),
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("1"))],
    )
    quote_validity_days = models.PositiveSmallIntegerField(
        _("durée de validité d'un devis (jours)"),
        default=30,
        validators=[MinValueValidator(1), MaxValueValidator(365)],
    )
    payment_term_days = models.PositiveSmallIntegerField(
        _("délai de paiement d'une facture (jours)"),
        default=30,
        validators=[MinValueValidator(1), MaxValueValidator(60)],
    )
    quote_note = models.TextField(_("mention des devis"), max_length=500, blank=True)
    invoice_note = models.TextField(_("mention des factures"), max_length=500, blank=True)
    mediator = models.CharField(
        _("médiateur de la consommation"),
        max_length=255,
        blank=True,
        help_text=_(
            "Nom et site du médiateur. Obligatoire si vous facturez des particuliers : "
            "il est imprimé sur leurs factures."
        ),
    )
    # The documents print `representative_name`. The form asks for the first and the last name
    # apart and writes "First Last" back into it, so no document changes (STR-05).
    representative_name = models.CharField(_("représentant légal"), max_length=255, blank=True)
    representative_first_name = models.CharField(
        _("prénom du représentant"), max_length=100, blank=True
    )
    representative_last_name = models.CharField(
        _("nom du représentant"), max_length=150, blank=True
    )
    representative_role = models.CharField(_("qualité du représentant"), max_length=255, blank=True)
    jurisdiction_city = models.CharField(
        _("ville du tribunal compétent"), max_length=255, blank=True
    )

    # Set when the owner asks to delete the structure; the data is purged after a grace period.
    deletion_requested_at = models.DateTimeField(
        _("suppression demandée le"), null=True, blank=True
    )

    def __str__(self):
        return self.name


class Person(AddressMixin, TenantOwnedModel):
    """A member of the structure's team (artist, musician, technician...). Tracking only:
    nothing here is used to compute pay or social contributions (F-06).

    The address, the GUSO number, the birth date and the social security number are private:
    only the owner sees them (they are there for the person in charge of the accounts and
    the paperwork), and they are never copied to a roadmap.
    """

    first_name = models.CharField(_("prénom"), max_length=100)
    last_name = models.CharField(_("nom"), max_length=100)
    role = models.CharField(_("fonction"), max_length=100, blank=True)
    status = models.CharField(_("statut"), max_length=100, blank=True)
    phone = models.CharField(_("téléphone"), max_length=30, blank=True)
    email = models.EmailField(_("e-mail"), blank=True)
    address = models.TextField(_("adresse"), blank=True)
    guso_number = models.CharField(_("n° GUSO"), max_length=50, blank=True)
    birth_date = models.DateField(_("date de naissance"), null=True, blank=True)
    social_security_number = models.CharField(
        _("n° de sécurité sociale"),
        max_length=15,
        blank=True,
        validators=[validate_social_security_number],
    )
    is_artist = models.BooleanField(_("artiste"), default=False)
    is_technician = models.BooleanField(_("technicien"), default=False)
    average_fee = models.DecimalField(
        _("cachet moyen (€)"), max_digits=10, decimal_places=2, null=True, blank=True
    )
    notes = models.TextField(_("notes"), blank=True)
    # Secret of the personal space (a link, no account): empty = no access. Whoever has it sees
    # this person's dates, so it is never in an export, a log or a list (see services).
    access_token = models.CharField(max_length=64, blank=True, editable=False)
    # Personal account of the artist. Never a Membership: it gives no access to the management.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("compte personnel"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        editable=False,
        related_name="artist_cards",
    )

    class Meta:
        ordering = ["last_name", "first_name"]
        verbose_name = _("personne")
        verbose_name_plural = _("personnes")
        constraints = [
            models.UniqueConstraint(
                fields=["access_token"],
                condition=~models.Q(access_token=""),
                name="unique_person_access_token",
            ),
            models.UniqueConstraint(
                fields=["tenant", "user"],
                condition=models.Q(user__isnull=False),
                name="unique_person_account_per_tenant",
            ),
        ]

    def __str__(self):
        return self.full_name

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def formatted_social_security_number(self):
        return format_social_security_number(self.social_security_number)

    def age(self, today=None):
        """Full years at `today`; None when there is no birth date."""
        if self.birth_date is None:
            return None
        today = today or timezone.localdate()
        before_birthday = (today.month, today.day) < (self.birth_date.month, self.birth_date.day)
        return today.year - self.birth_date.year - before_birthday

    def get_absolute_url(self):
        return reverse("tenants:person-detail", args=[self.pk])


class PersonInvitation(TenantOwnedModel):
    """A secret link, sent by e-mail, that links an account to a team member's card.

    Valid for a week, used once, cancellable. Kept apart from `accounts.AccessInvitation` so
    that an artist's link can never give access to the management.
    """

    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="invitations")
    email = models.EmailField(_("adresse e-mail"))
    token = models.CharField(max_length=64, unique=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    accepted_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Invitation — {self.person}"

    @property
    def is_usable(self):
        return not self.accepted_at and not self.revoked_at and self.expires_at > timezone.now()


class MessageTemplate(TenantOwnedModel):
    """The subject and text a structure wrote for one of its e-mails, in place of the default.

    The `[Variables]` allowed are listed in `message_templates`; no row means the default text.
    """

    class Kind(models.TextChoices):
        FORM = "form", _("Formulaire de l'organisateur")
        CONTRACT = "contract", _("Envoi du contrat")
        REMINDER = "reminder", _("Relance d'un contrat non signé")
        INFO = "info", _("Formulaire d'un contact ou d'un membre")

    kind = models.CharField(_("message"), max_length=20, choices=Kind.choices)
    subject = models.CharField(_("objet"), max_length=200)
    body = models.TextField(_("texte"), max_length=2000)

    class Meta:
        verbose_name = _("modèle de message")
        verbose_name_plural = _("modèles de messages")
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "kind"], name="one_message_template_per_kind"
            ),
        ]

    def __str__(self):
        return self.get_kind_display()


class SocialMonthFollow(TenantOwnedModel):
    """Where the monthly social check stands for one month: handed to the payroll provider,
    payroll done, and what the figures were at the last export (to say "modified since").

    Nothing is frozen: an exported month can always be generated again (Navette sociale).
    """

    month = models.DateField(_("mois"), help_text=_("Premier jour du mois."))
    transmitted_at = models.DateTimeField(_("transmis au prestataire"), null=True, blank=True)
    paid_at = models.DateTimeField(_("paie faite"), null=True, blank=True)
    exported_at = models.DateTimeField(_("dernier export"), null=True, blank=True)
    exported_fingerprint = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering = ["-month"]
        verbose_name = _("suivi social du mois")
        verbose_name_plural = _("suivis sociaux des mois")
        constraints = [
            models.UniqueConstraint(fields=["tenant", "month"], name="one_social_follow_per_month"),
        ]

    def __str__(self):
        return f"{self.month:%Y-%m}"


class ArtistNotice(TenantOwnedModel):
    """A change on a date, shown in the artist's space until they close it (ART-04)."""

    class Kind(models.TextChoices):
        CANCELLED = "cancelled", _("Date annulée")
        SCHEDULE = "schedule", _("Horaires modifiés")
        LODGING = "lodging", _("Hébergement modifié")

    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="notices")
    gig = models.ForeignKey("gigs.Gig", on_delete=models.CASCADE, related_name="artist_notices")
    kind = models.CharField(_("type"), max_length=20, choices=Kind.choices)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["gig__date", "id"]
        constraints = [
            # One open banner per date and kind: repeated changes do not pile up.
            models.UniqueConstraint(
                fields=["person", "gig", "kind"],
                condition=models.Q(read_at=None),
                name="unique_unread_artist_notice",
            ),
        ]

    def __str__(self):
        return f"{self.get_kind_display()} — {self.person}"

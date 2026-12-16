from decimal import Decimal

from django import forms
from django.utils.translation import gettext_lazy as _

from apps.core.forms import MultiSelectDropdown, SectionedFormMixin
from apps.tenants.models import Person

from .models import Show, ShowFunding
from .validators import ObjectNumberMixin

# "Mon modèle": the money of the show, for the owner only.
MODEL_FIELDS = [
    "artist_fee",
    "technical_cost",
    "travel_cost",
    "admin_cost",
    "other_cost",
    "creation_cost",
    "planned_dates",
]
# Rates of this show, typed in percent and stored as fractions on the model.
RATE_FIELDS = {"contingency_percent": "contingency_rate", "safety_percent": "safety_rate"}


def _rate_field(label):
    return forms.IntegerField(
        label=label,
        required=False,
        min_value=0,
        max_value=100,
        help_text=_("Vide = le repère de « Ma structure »."),
    )


class ShowForm(ObjectNumberMixin, SectionedFormMixin, forms.ModelForm):
    layout = [
        (
            _("Le spectacle"),
            ["title", "color", "group_name", "cast", "duration_minutes", "default_price"],
        ),
        (
            _("En tournée"),
            [
                "crew_size",
                "artists_count",
                "technicians_count",
                "soundcheck_minutes",
                "soundcheck_to_set_minutes",
            ],
        ),
        (_("Mon modèle"), [*MODEL_FIELDS, *RATE_FIELDS]),
        (_("Documents"), ["tech_sheet_text", "tech_sheet_file", "rider_file", "epk_url"]),
        (_("Droits et suivi"), ["sacem_number", "sacem_object_number", "analytic_code"]),
    ]

    # A link typed without a scheme ("exemple.fr/epk") is completed with https://. Said here,
    # on the field, because the global setting that did it is going away with Django 6.
    epk_url = forms.URLField(
        label=Show._meta.get_field("epk_url").verbose_name, required=False, assume_scheme="https"
    )

    contingency_percent = _rate_field(_("provision pour imprévus (%)"))
    safety_percent = _rate_field(_("marge de sécurité (%)"))

    # Someone who is not in the team yet: created and added to the team when the form is saved.
    new_first_name = forms.CharField(label=_("Prénom"), max_length=100, required=False)
    new_last_name = forms.CharField(label=_("Nom"), max_length=100, required=False)
    new_role = forms.CharField(label=_("Fonction"), max_length=100, required=False)
    new_phone = forms.CharField(label=_("Téléphone"), max_length=30, required=False)
    new_email = forms.EmailField(label=_("E-mail"), required=False)
    new_is_artist = forms.BooleanField(label=_("Artiste"), required=False)
    new_is_technician = forms.BooleanField(label=_("Technicien"), required=False)

    NEW_MEMBER_FIELDS = [
        "new_first_name",
        "new_last_name",
        "new_role",
        "new_phone",
        "new_email",
        "new_is_artist",
        "new_is_technician",
    ]

    class Meta:
        model = Show
        fields = [
            "title",
            "color",
            "group_name",
            "cast",
            "duration_minutes",
            "default_price",
            "crew_size",
            "artists_count",
            "technicians_count",
            "soundcheck_minutes",
            "soundcheck_to_set_minutes",
            "analytic_code",
            "tech_sheet_text",
            "tech_sheet_file",
            "rider_file",
            "epk_url",
            "sacem_number",
            "sacem_object_number",
            *MODEL_FIELDS,
        ]
        widgets = {
            "cast": MultiSelectDropdown,
            "tech_sheet_text": forms.Textarea(attrs={"rows": 5}),
        }
        help_texts = {
            "color": _(
                "Facultatif : une pastille de cette couleur repère le spectacle dans les listes."
            ),
            "cast": _("Les membres de votre équipe. Il manque quelqu'un ? Ajoutez-le plus bas."),
            "artists_count": _("Calculé d'après la distribution dès qu'un membre est choisi."),
            "technicians_count": _("Calculé d'après la distribution dès qu'un membre est choisi."),
            "artist_fee": _("En euros. Les artistes payés sont le « nombre d'artistes »."),
            "admin_cost": _("Paies, contrats, prestataire ou logiciel. 0 si fait en interne."),
            "creation_cost": _("Dépensé avant la première date, réparti sur les dates prévues."),
        }

    def __init__(self, *args, tenant=None, is_owner=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.tenant = tenant
        for name, attribute in RATE_FIELDS.items():
            rate = getattr(self.instance, attribute)
            self.initial[name] = None if rate is None else int(rate * 100)
        if not is_owner:
            # Removed, not hidden: nothing posted by a member can reach these fields.
            for name in [*MODEL_FIELDS, *RATE_FIELDS]:
                del self.fields[name]
        # Only the people of this structure can be chosen.
        self.fields["cast"].queryset = Person.objects.filter(tenant=tenant)

    @property
    def sections(self):
        """The titled blocks of the show; the new-member fields have their own card."""
        blocks = super().sections
        return [
            block
            for block in blocks
            if not any(field.name in self.NEW_MEMBER_FIELDS for field in block["fields"])
        ]

    @property
    def new_member_fields(self):
        return [self[name] for name in self.NEW_MEMBER_FIELDS]

    def clean(self):
        cleaned = super().clean()
        first = " ".join((cleaned.get("new_first_name") or "").split())
        last = " ".join((cleaned.get("new_last_name") or "").split())
        cleaned["new_first_name"], cleaned["new_last_name"] = first, last
        cleaned["new_role"] = " ".join((cleaned.get("new_role") or "").split())
        cleaned["new_phone"] = (cleaned.get("new_phone") or "").strip()
        if bool(first) != bool(last):
            missing = "new_last_name" if first else "new_first_name"
            self.add_error(missing, _("Indiquez le prénom et le nom du nouveau membre."))
        for name, attribute in RATE_FIELDS.items():
            if name in cleaned:  # absent for a member, and for a refused value
                percent = cleaned[name]
                rate = None if percent is None else Decimal(percent) / 100
                setattr(self.instance, attribute, rate)
        return cleaned

    def save(self, commit=True):
        show = super().save(commit=commit)
        if not commit:
            return show
        cast = list(self.cleaned_data["cast"])
        if self.cleaned_data.get("new_first_name"):
            member = Person.objects.create(
                tenant=self.tenant,
                first_name=self.cleaned_data["new_first_name"],
                last_name=self.cleaned_data["new_last_name"],
                role=self.cleaned_data["new_role"],
                phone=self.cleaned_data["new_phone"],
                email=self.cleaned_data["new_email"],
                is_artist=self.cleaned_data["new_is_artist"],
                is_technician=self.cleaned_data["new_is_technician"],
            )
            show.cast.add(member)
            cast.append(member)
        if cast:
            # The counts follow the chosen members instead of being typed twice.
            show.artists_count = sum(1 for person in cast if person.is_artist)
            show.technicians_count = sum(1 for person in cast if person.is_technician)
            show.save(update_fields=["artists_count", "technicians_count"])
        return show


class ShowFundingForm(forms.ModelForm):
    class Meta:
        model = ShowFunding
        fields = ["kind", "amount", "status", "allocation"]


class SurplusForm(forms.ModelForm):
    class Meta:
        model = Show
        fields = ["surplus_choice"]

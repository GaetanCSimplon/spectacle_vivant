"""The personal space of a team member, reached by a secret link or by a personal account.

Same screens both ways, only the identification changes: `/equipe/<token>/` ("team" routes) or
`/mon-espace/<person id>/` ("my" routes). No TenantScopedMixin: these views only ever show what
belongs to that person, and anything else is a 404.
"""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views import View

from apps.accounts.views import AccessInvitationView
from apps.core.views import protect_secret_page
from apps.gigs.models import Gig
from apps.roadmaps import documents as roadmap_documents
from apps.roadmaps import services as roadmap_services
from apps.roadmaps.models import Roadmap
from apps.roadmaps.views import document_response, file_response, pdf_response

from . import calendar_file, services, social
from .billing import is_blocked
from .models import ArtistNotice, Person, PersonInvitation
from .plans import has_feature


class TeamSpaceMixin:
    """`key` is the secret token ("team" routes) or the person's id ("my" routes)."""

    space = "team"

    def dispatch(self, request, *args, **kwargs):
        if self.space == "my" and not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        return super().dispatch(request, *args, **kwargs)

    def person(self, key):
        if self.space == "my":
            cards = Person.objects.select_related("tenant")
            person = get_object_or_404(cards, pk=key, user=self.request.user)
            # Bòrd Artiste is Collectif's: the account stays, the space is closed meanwhile.
            if is_blocked(person.tenant):
                raise Http404
            if not has_feature(person.tenant, "artist_space"):
                raise PermissionDenied
            return person
        person = services.person_for_token(key)
        if person is None:
            raise Http404
        return person

    def url(self, name, key, *args):
        return reverse(f"{self.space}-{name}", args=[key, *args])

    def gig(self, person, gig_id):
        # Only a date of this person: the id of someone else's date is a 404, not a refusal.
        return get_object_or_404(services.team_space_gigs(person), pk=gig_id)


class TeamSpaceView(TeamSpaceMixin, View):
    def get(self, request, key):
        person = self.person(key)
        coming, recent = services.team_space_dates(person, timezone.localdate())
        gig, rendezvous = next_date(coming)
        notices = ArtistNotice.objects.filter(
            tenant=person.tenant,
            person=person,
            read_at=None,
            gig__date__gte=timezone.localdate(),
            gig__members__person=person,  # taken off the date: nothing more to tell
        )
        response = render(
            request,
            "tenants/team_space.html",
            {
                "person": person,
                "notices": notices.select_related("gig__show", "gig__venue").distinct(),
                "coming": coming,
                "recent": recent,
                "key": key,
                "space": self.space,
                "several_cards": self.space == "my" and request.user.artist_cards.count() > 1,
                "next_gig": gig,
                "rendezvous": rendezvous,
                "can_declare": has_feature(person.tenant, "artist_space"),
            },
        )
        return protect_secret_page(response)


class TeamSpaceNoticeView(TeamSpaceMixin, View):
    """ "J'ai lu": close one of my banners."""

    def post(self, request, key, pk):
        person = self.person(key)
        notice = get_object_or_404(ArtistNotice, pk=pk, person=person, tenant=person.tenant)
        notice.read_at = notice.read_at or timezone.now()
        notice.save(update_fields=["read_at"])
        return redirect(self.url("space", key))


class MyFeesView(TeamSpaceMixin, View):
    """ "Mes cachets / Mes heures": amounts, so by account only (no secret-link route)."""

    space = "my"

    def get(self, request, key):
        person = self.person(key)
        today = timezone.localdate()
        done, coming = social.own_year(person, today)
        if person.is_artist and not person.is_technician:
            title = _("Mes cachets")
        elif person.is_technician and not person.is_artist:
            title = _("Mes heures")
        else:
            title = _("Mes cachets et heures")
        show_cachets = title != _("Mes heures") or any(
            block["cachets"] is not None for block in (done, coming)
        )
        response = render(
            request,
            "tenants/my_fees.html",
            {
                "person": person,
                "space": self.space,
                "title": title,
                "year": today.year,
                "blocks": [(_("Faits"), done), (_("À venir"), coming)],
                "show_cachets": show_cachets,
                "back_url": self.url("space", key),
            },
        )
        return protect_secret_page(response)


def next_date(coming):
    """The first coming date that is not cancelled, with its first time of the day (or None)."""
    gig = next((g for g in coming if g.status != Gig.Status.CANCELLED), None)
    if gig is None:
        return None, None
    roadmap = Roadmap.objects.filter(gig=gig, tenant=gig.tenant).first()
    program = roadmap_services.build_program(roadmap) if roadmap else []
    return gig, program[0] if program else None


class TeamSpaceGigView(TeamSpaceMixin, View):
    """The roadmap of one of the person's dates, even if the general share link is off."""

    def get(self, request, key, gig_id):
        person = self.person(key)
        gig = self.gig(person, gig_id)
        back_url = self.url("space", key)
        roadmap = Roadmap.objects.filter(gig=gig, tenant=person.tenant).first()
        if roadmap is None:  # the owner has not prepared it yet: nothing is created from here
            response = render(
                request,
                "tenants/team_space_no_roadmap.html",
                {
                    "person": person,
                    "gig": gig,
                    "back_url": back_url,
                    "key": key,
                    "space": self.space,
                },
            )
            return protect_secret_page(response)

        def file_link(document):
            return {
                "title": document.title,
                "kind": document.get_content_type_display(),
                "url": self.url("space-document", key, gig.pk, document.pk),
            }

        # The files of a slot are listed under it (personal space only, never the shared link).
        context = roadmap_services.public_context(roadmap, file_link=file_link, person=person)
        context["back_url"] = back_url
        # Personal space only: the status of a date never goes to the shared link.
        context["gig"] = gig
        context["key"] = key
        context["space"] = self.space
        context["pdf_url"] = self.url("space-pdf", key, gig.pk)
        # Documents are only ever added here, never to the shared public context.
        shared = []
        if roadmap_documents.shared_contract_file(roadmap):
            shared.append(
                {
                    "title": _("Contrat de cession signé"),
                    "kind": "PDF",
                    "url": self.url("space-contract", key, gig.pk),
                }
            )
        context["documents"] = shared + [
            {
                "title": document.title,
                "kind": document.get_content_type_display(),
                "url": self.url("space-document", key, gig.pk, document.pk),
            }
            for document in roadmap_documents.visible_to(roadmap, person).filter(slot=None)
        ]
        return protect_secret_page(render(request, "roadmaps/public.html", context))


class TeamSpacePdfView(TeamSpaceMixin, View):
    def get(self, request, key, gig_id):
        person = self.person(key)
        gig = self.gig(person, gig_id)
        roadmap = get_object_or_404(Roadmap, gig=gig, tenant=person.tenant)
        return protect_secret_page(pdf_response(roadmap))


class TeamSpaceCalendarView(TeamSpaceMixin, View):
    """One of my dates as an .ics file, to add to my own calendar."""

    def get(self, request, key, gig_id):
        gig = self.gig(self.person(key), gig_id)
        response = HttpResponse(calendar_file.ics(gig), content_type="text/calendar; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="date-{gig.date:%Y-%m-%d}.ics"'
        return protect_secret_page(response)


class TeamSpaceDocumentView(TeamSpaceMixin, View):
    """A document of one of my dates, meant for me or for the whole team (F-91)."""

    def get(self, request, key, gig_id, pk):
        person = self.person(key)
        gig = self.gig(person, gig_id)
        roadmap = get_object_or_404(Roadmap, gig=gig, tenant=person.tenant)
        document = get_object_or_404(roadmap_documents.visible_to(roadmap, person), pk=pk)
        return protect_secret_page(document_response(document))


class TeamSpaceContractView(TeamSpaceMixin, View):
    """The signed contract of one of my dates, only if the owner chose to show it (F-91)."""

    def get(self, request, key, gig_id):
        person = self.person(key)
        gig = self.gig(person, gig_id)
        roadmap = get_object_or_404(Roadmap, gig=gig, tenant=person.tenant)
        file = roadmap_documents.shared_contract_file(roadmap)
        if not file:
            raise Http404
        return protect_secret_page(
            file_response(file, "application/pdf", _("Contrat de cession signé"), "pdf")
        )


class MySpacesView(LoginRequiredMixin, View):
    """`/mon-espace/`: one card per structure; with a single one, straight into it."""

    def get(self, request):
        cards = request.user.artist_cards.select_related("tenant").order_by("tenant__name")
        cards = [
            c for c in cards if has_feature(c.tenant, "artist_space") and not is_blocked(c.tenant)
        ]
        if len(cards) == 1:
            return redirect("my-space", cards[0].pk)
        return render(request, "tenants/my_spaces.html", {"cards": cards, "space": "my"})


class ArtistInvitationView(AccessInvitationView):
    """The page of the artist's link: same steps as a manager's, but no Membership."""

    model = PersonInvitation
    artist = True

    def is_blocked(self, invitation):
        return services.person_invitation_is_blocked(invitation) or not has_feature(
            invitation.tenant, "artist_space"
        )

    def accept(self, invitation, user):
        services.accept_person_invitation(invitation, user)

    def welcome(self, request, invitation):
        messages.success(request, _("Bienvenue ! Voici votre espace personnel."))
        return redirect("my-space", invitation.person_id)

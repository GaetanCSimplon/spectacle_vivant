"""Cleaning of what is sent to Sentry: the secret links (roadmap, organiser form) never leave."""

import re

# /feuille-de-route/<token>/ (and /pdf/), /formulaire-organisateur/<token>/,
# /regie-de-tournee/<token>/, /invitation/<token>/, /invitation-artiste/<token>/,
# /signer/<token>/ (signature), /contrat-partage/<token>/, /mes-informations/<token>/
# and the personal space of a team member
# /equipe/<token>/ (and everything under it), also inside a full URL: the token is the whole
# access right.
# `/bord/equipe/<id>/` is the owner's own team list: an id there is not a secret.
ROADMAP_TOKEN = re.compile(
    r"((?:/(?:feuille-de-route|formulaire-organisateur|regie-de-tournee|invitation|invitation-artiste|signer|contrat-partage|mes-informations)|(?<!/bord)/equipe)/)"
    r"[^/?#\s\"']+"
)
MASK = "[masque]"


def _scrub(value):
    if isinstance(value, str):
        return ROADMAP_TOKEN.sub(rf"\1{MASK}", value)
    if isinstance(value, dict):
        return {key: _scrub(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_scrub(item) for item in value]
    return value


def scrub_event(event, hint=None):
    """`before_send` / `before_breadcrumb` hook: hide the roadmap token everywhere."""
    request = event.get("request", {})
    # A Stripe message holds the subscriber's name and e-mail.
    if "/stripe/webhook/" in request.get("url", ""):
        request.pop("data", None)
    return _scrub(event)

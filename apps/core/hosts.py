"""The two public addresses: the presentation site and the application."""

from django.conf import settings

# Served by the presentation site only.
VITRINE_PATHS = frozenset(
    {
        "/",
        "/fonctionnalites/",
        "/tarifs/",
        "/faq/",
        "/contact/",
        "/contact/merci/",
        "/sitemap.xml",
    }
)
# Served on both addresses.
SHARED_PREFIXES = ("/aide/", "/infos/", "/robots.txt", "/favicon.ico", "/apple-touch-icon.png")
# Public text that names its canonical address (no secret link may ever be in this list).
CANONICAL_PREFIXES = ("/aide/", "/infos/")


def split_hosts():
    """(site host, application host), or None while both are served at the same address."""
    vitrine, app = settings.VITRINE_HOST, settings.SITE_DOMAIN
    if vitrine and app and vitrine != app:
        return vitrine, app
    return None

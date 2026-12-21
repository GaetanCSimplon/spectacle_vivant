from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from .help import SLUGS, sheet_url
from .hosts import split_hosts


class SiteDomainMixin:
    """Once split, list the site's address, not the application's (the Site domain)."""

    def get_domain(self, site=None):
        hosts = split_hosts()
        return hosts[0] if hosts else super().get_domain(site)


class SitePagesSitemap(SiteDomainMixin, Sitemap):
    """The pages of the presentation site (the app itself is never listed)."""

    changefreq = "monthly"
    protocol = "https"

    def items(self):
        return ["home", "site-features", "site-pricing", "site-faq", "site-contact"]

    def location(self, item):
        return reverse(item)


class HelpSitemap(SiteDomainMixin, Sitemap):
    """The help sheets: public text, listed with the presentation pages."""

    changefreq = "monthly"
    protocol = "https"

    def items(self):
        return SLUGS

    def location(self, item):
        return sheet_url(item)

from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from .help import SLUGS, sheet_url


class SitePagesSitemap(Sitemap):
    """The pages of the presentation site (the app itself is never listed)."""

    changefreq = "monthly"
    protocol = "https"

    def items(self):
        return ["home", "site-features", "site-pricing", "site-faq", "site-contact"]

    def location(self, item):
        return reverse(item)


class HelpSitemap(Sitemap):
    """The help sheets: public text, listed with the presentation pages."""

    changefreq = "monthly"
    protocol = "https"

    def items(self):
        return SLUGS

    def location(self, item):
        return sheet_url(item)

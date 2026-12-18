"""The help pages (« Encyclopédie du Bòrd »): Markdown sheets in apps/core/aide/, rendered here.

The Markdown files are the source: fixing a text never touches the code. A visitor never names a
file: the slug must be in SHEETS, so no path can be reached that is not listed here.
"""

import re
import unicodedata
from functools import cache
from pathlib import Path
from urllib.parse import unquote

from django.urls import reverse
from markdown_it import MarkdownIt

AIDE_DIR = Path(__file__).parent / "aide"

# (number used by the links between sheets, slug, file). The first sheet is the summary: /aide/.
SHEETS = [
    ("00", "sommaire", "sommaire.md"),
    ("01", "bien-demarrer", "bien-demarrer.md"),
    ("02", "spectacles-et-equipe", "spectacles-et-equipe.md"),
    ("03", "carnet-d-adresses", "carnet-d-adresses.md"),
    ("04", "les-dates", "les-dates.md"),
    ("05", "devis-et-contrat", "devis-et-contrat.md"),
    ("06", "factures-paiements-depenses", "factures-paiements-depenses.md"),
    ("07", "feuille-de-route-et-espace-artiste", "feuille-de-route-et-espace-artiste.md"),
    ("08", "paie-et-social", "paie-et-social.md"),
    ("09", "piloter-son-activite", "piloter-son-activite.md"),
    ("10", "glossaire", "glossaire.md"),
]
SLUGS = [slug for _, slug, _ in SHEETS]
_BY_NUMBER = {number: slug for number, slug, _ in SHEETS}


def sheet_url(slug):
    return reverse("help-index") if slug == "sommaire" else reverse("help-page", args=[slug])


def heading_id(text):
    """« Comment j'envoie le devis ? » -> « comment-j-envoie-le-devis »."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")


def _internal_href(href):
    """`05%20-%20Devis%20et%20contrat.md#x` -> the help URL, or None for any other link."""
    path, _, fragment = unquote(href).partition("#")
    match = re.fullmatch(r"(\d\d) - .+\.md", path)
    if not match or match.group(1) not in _BY_NUMBER:
        return None
    return sheet_url(_BY_NUMBER[match.group(1)]) + (f"#{fragment}" if fragment else "")


def _markdown():
    # "commonmark" + html=False: raw HTML in a text is shown as text, never run.
    md = MarkdownIt("commonmark", {"html": False}).enable("table")

    def wrap_table(self, tokens, idx, options, env):
        if tokens[idx].meta.get("cards"):  # the summary's feature table, shown as tiles
            return '<div class="help-cards">\n<table>\n'
        return '<div class="help-table" tabindex="0">\n<table>\n'

    def unwrap_table(self, tokens, idx, options, env):
        return "</table>\n</div>\n"

    md.add_render_rule("table_open", wrap_table)
    md.add_render_rule("table_close", unwrap_table)
    return md


CALLOUTS = {"Piège": "trap", "Astuce": "tip"}
_PLAN_PILL = re.compile(r"\((Pilotage|Collectif)\)")


def _prepare(tokens):
    """Give titles an anchor, point links between sheets to the help pages, mark the callouts
    (a quote starting with **Piège** or **Astuce**) and the summary's feature table. Return the
    level-2 titles as (id, text) for the table of contents."""
    seen = {}
    toc = []
    for i, token in enumerate(tokens):
        if token.type == "heading_open":
            base = heading_id(tokens[i + 1].content) or "section"
            seen[base] = seen.get(base, 0) + 1
            token.attrSet("id", base if seen[base] == 1 else f"{base}-{seen[base]}")
            if token.tag == "h2":
                toc.append((token.attrGet("id"), tokens[i + 1].content))
        elif token.type == "blockquote_open":
            kids = [c for c in tokens[i + 2].children or [] if c.content or c.type != "text"]
            label = kids[1].content if kids[:1] and kids[0].type == "strong_open" else ""
            if label in CALLOUTS:
                token.attrSet("class", f"help-callout help-callout-{CALLOUTS[label]}")
        elif token.type == "table_open" and tokens[i + 4].content == "Fonctionnalité":
            token.meta["cards"] = True
        for child in token.children or []:
            if child.type == "link_open" and (url := _internal_href(child.attrGet("href"))):
                child.attrSet("href", url)
    return toc


@cache
def _build(slug):
    sheet = next((s for s in SHEETS if s[1] == slug), None)
    if sheet is None:
        return None
    md = _markdown()
    tokens = md.parse((AIDE_DIR / sheet[2]).read_text(encoding="utf-8"))
    toc = _prepare(tokens)
    title = tokens[1].content  # the first token pair is the single level-1 heading
    html = md.renderer.render(tokens[3:], md.options, {})  # the page shows the h1 in its own banner
    html = _PLAN_PILL.sub(r'<span class="help-pill">\1</span>', html)
    return title, html, toc


def render_sheet(slug):
    """Return (title, html) of a sheet, or None when the slug is not a listed sheet."""
    built = _build(slug)
    return built and built[:2]


def toc(slug):
    """The level-2 titles of a sheet as (anchor, text)."""
    return _build(slug)[2]


def sheet_list():
    """Every sheet as (number, slug, name, url) for the side menu; the name has no « 04. »."""
    return [
        (number, slug, re.sub(r"^\d+\.\s*", "", render_sheet(slug)[0]), sheet_url(slug))
        for number, slug, _ in SHEETS
    ]


def neighbours(slug):
    """The (previous, next) sheets as (title, url), None at the ends."""
    i = SLUGS.index(slug)
    pair = [SLUGS[i - 1] if i > 0 else None, SLUGS[i + 1] if i + 1 < len(SLUGS) else None]
    return [(render_sheet(s)[0], sheet_url(s)) if s else None for s in pair]

# Fonctionnalité : Encyclopédie du Bòrd (aide intégrée)

## Objectif
Rendre le mode d'emploi de Bòrd Pro (fiches 00 à 10 écrites en Markdown) lisible dans l'application, publiquement, sous `/aide/`. Ajouter des bulles d'aide contextuelles « ? » sur six écrans clés, qui renvoient vers la bonne section d'une fiche. Le Markdown reste la source : le développeur corrige le texte sans toucher au code.

## Documents de référence
- docs/produit/sources-associees/Encyclopedie.du.Bord/Encyclopedie du Bord/ (fiches 00 à 10 ; la fiche 11 et les « Notes pour Jeff et le développeur » sont exclues)
- docs/produit/sources-associees/Encyclopedie.du.Bord/Notes pour Jeff et le developpeur.md (choix de rédaction ; le tableau P1 à P3 est hors chantier)
- docs/produit/cahier-des-charges.md §7 (« Tooltips contextuels ; textes d'aide courts »)
- DESIGN.md, docs/marque/charte-graphique.md
- docs/technique/verification-visuelle.md
- templates/components/_format_help.html (modèle de la bulle « ? »)
- docs/fonctionnalites/formules.md, signature-electronique.md, abonnements.md (pour la PR 3)

## Découpage en PR
- [x] PR 1 — Pages d'aide publiques
  - Objectif : `/aide/` (sommaire) et `/aide/<fiche>/` affichent les fiches 00 à 10 rendues depuis le Markdown (`markdown-it-py`, HTML brut désactivé, tableaux activés), avec des ancres sur les titres et les liens `.md` réécrits vers les pages d'aide. Mise en page de l'application si la personne est connectée, celle des pages légales sinon. Lien « Aide » en pied de la barre latérale et dans le pied du site public ; pages ajoutées au `sitemap.xml`.
  - Fichiers : `requirements/base.txt` (`markdown-it-py`, déjà présent dans `constraints.txt` en 4.2.0) ; `apps/core/aide/*.md` (fiches copiées, noms simples comme `bien-demarrer.md`) ; `apps/core/help.py` (liste fermée des fiches, lecture, rendu) ; `apps/core/views.py`, `apps/core/urls.py` ; `templates/help/index.html`, `templates/help/page.html` ; `apps/core/middleware.py` (`/aide/` dans les exceptions de l'onboarding et de la structure bloquée) ; `apps/core/sitemaps.py` ; `templates/components/_sidebar.html` ; `templates/site/base_site.html` ; CSS des pages rendues. Documentation : une ligne dans `docs/produit/cahier-des-charges.md` §7 et l'exception « aide publique » dans CLAUDE.md §6.3 (à signaler à l'utilisateur au moment de la modification).
  - Tests : sommaire et fiche en 200 sans connexion ; fiche inconnue et chemin avec `../` en 404 ; HTML brut du Markdown échappé ; liens `.md` réécrits et ancres présentes ; une personne connectée sans structure n'est pas renvoyée vers l'onboarding ; une structure bloquée lit l'aide ; le sitemap contient les pages d'aide.
  - Documents à relire : DESIGN.md, docs/marque/charte-graphique.md, docs/technique/verification-visuelle.md
  - Risques : sécurité (chemin de fichier : liste fermée de fiches, jamais un chemin reçu tel quel ; HTML injecté : rendu sans HTML brut) ; accessibilité (un seul titre de niveau 1, tableaux lisibles à 375 px) ; pas de modèle, donc pas d'isolation des tenants à tester.
- [x] PR 2 — Bulles d'aide contextuelles
  - Objectif : un bouton « ? » près du titre de six écrans (nouvelle date, contrat, facture, Ma structure, Mon modèle, Social), qui ouvre une ou deux phrases et un lien « Lire la fiche » vers la bonne section (ex. `/aide/devis-et-contrat/#comment-je-fais-un-contrat-de-cession`).
  - Fichiers : `templates/components/_page_help.html` (sur le modèle de `_format_help.html`) ; les six gabarits concernés.
  - Tests : chaque écran contient le bon lien ; chaque ancre visée existe vraiment dans la fiche (un titre renommé fait échouer le test).
  - Documents à relire : DESIGN.md (bleu réservé à l'aide, jamais de corail)
  - Risques : accessibilité (`aria-expanded`, Échap, focus, pas de débordement à 375 px) ; les textes courts sont dans les gabarits et doivent rester cohérents avec les fiches.
- [x] PR 3 — Fiches alignées sur `main`
  - Objectif : mettre à jour le sommaire (signature en ligne F-46, « Deux pièges »), les fiches 01, 04, 07, 08 et 09 (formules) et la fiche 05 (signature). Claude rédige les corrections à partir du code ; l'utilisateur valide le texte avant le commit.
  - Fichiers : `apps/core/aide/*.md` uniquement.
  - Tests : le test des ancres de la PR 2 reste vert.
  - Documents à relire : docs/fonctionnalites/formules.md, docs/fonctionnalites/signature-electronique.md, docs/fonctionnalites/abonnements.md
  - Risques : promettre ce qui n'existe pas (« aucune promesse sur ce qui n'existe pas »).

## Décisions prises
- 2026-12-18 — Markdown reste la source, rendu côté serveur avec `markdown-it-py` : le texte se corrige sans toucher au code.
- 2026-12-18 — Fiches copiées dans le dépôt (`apps/core/aide/`) ; le développeur maintient les textes.
- 2026-12-18 — Aide publique, sans connexion, à l'adresse `/aide/` (exceptions ajoutées aux deux middlewares) ; entrée au cahier des charges et exception dans CLAUDE.md §6.3.
- 2026-12-18 — Mise en page de l'application si connecté, des pages légales sinon ; lien en pied de barre latérale et du site public ; pages dans le sitemap.
- 2026-12-18 — Bulles d'aide contextuelles « ? » (reprise de `_format_help.html`) sur six écrans, avec lien vers la section de la fiche.
- 2026-12-18 — Les fiches décrivent `main` ; livraison avec les abonnements.
- 2026-12-18 — La fiche 11 (testeurs) et les notes pour Jeff ne sont pas publiées ; le tableau P1 à P3 des notes fait l'objet de tickets séparés.
- 2026-12-18 — Les pages d'aide entrent au `sitemap.xml` (classe `HelpSitemap`) et `robots.txt` autorise `/aide/` quand le site est indexable (option A).
- 2026-12-18 — Routes `/aide/` dans `config/urls.py` (`apps/core/urls.py` est monté sous `/infos/`) ; un seul gabarit `templates/help/page.html`.
- 2026-12-18 — Exception « pages d'aide publiques » ajoutée à CLAUDE.md §6.3 avec l'accord de l'utilisateur.
- 2026-12-18 — Bulle « Mon modèle » dans la carte du spectacle (pas de page propre) ; une seule bulle pour tout le wizard « Nouvelle date ».

- 2026-12-18 — PR 3 : les « Deux pièges » du sommaire sont gardés (bugs P1 non corrigés) ; la fiche 06 n'est pas modifiée. Les fiches indiquent « Pilotage » ou « Collectif » à côté des fonctions réservées ; le sommaire a un tableau « Les formules » tiré de `plans.py`.

## Points en suspens
- Le tableau « Les formules » et les mentions de formule sont écrits à la main : à remettre à jour si `apps/tenants/plans.py` change.
- Parcours de signature en ligne (fiche 05) écrit d'après les gabarits, pas essayé dans un navigateur ; textes du certificat et de l'e-mail à valider par le juriste (bp14).
- Si les bugs P1 (facture d'acompte à 0 €, report d'une date) sont corrigés avant la livraison, retirer ou réécrire les « Deux pièges » du sommaire et les fiches 04 et 06.
- Bulles : vérifier dans un navigateur (ouverture, Échap, 375 px) ; le « ? » est dans le `<h1>`, donc dans son nom accessible : à sortir du titre si cela gêne.
- Relecture des fiches en cliquant dans l'application, sur ordinateur et sur téléphone, avant livraison.
- `apps/core/tests/test_tenant_coverage.py` échoue déjà sur `main` (13 modèles sans test d'isolation) : à traiter à part.

## Journal
- 2026-12-18 — Plan validé.
- 2026-12-18 — PR 1 implémentée sur `feature/encyclopedie-du-bord-pages` (routes dans `config/urls.py`, `HelpSitemap` séparé, `Allow: /aide/` dans robots.txt ; ligne « fiche 11 » retirée du sommaire).
- 2026-12-18 — PR 1 terminée : tests de `apps/core` verts (hors `test_tenant_coverage`, déjà en échec sur `main`), rendu vérifié dans Chromium à 1440 et 375 px.
- 2026-12-18 — PR 2 implémentée sur `feature/encyclopedie-du-bord-bulles` : composant `_page_help.html`, six bulles (« Mon modèle » dans `catalog/_model_card.html`, une seule bulle dans `wizard_base.html`), test `test_page_help.py` (ancres vérifiées sur les fiches rendues).
- 2026-12-18 — PR 2 terminée : `ruff` propre, tests des applications touchées verts ; suite complète au push.
- 2026-12-18 — PR 3 terminée sur `feature/encyclopedie-du-bord-fiches` : sommaire, fiches 01, 04, 05, 07, 08, 09 alignées ; `ruff` propre, tests de `apps/core` verts (hors `test_tenant_coverage`, déjà en échec sur `main`).

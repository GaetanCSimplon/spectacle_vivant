# Fonctionnalité : Refonte du site vitrine et adresse www.bordpro.fr

## Objectif
Remplacer l'habillage du site de présentation (F-84) par celui des maquettes de l'associé, reproduites à l'identique, avec des textes corrigés quand ils ne correspondent pas à l'application, et ajouter la page Tarifs. Servir ensuite ce site sur `www.bordpro.fr`, l'application restant sur `app.bordpro.fr`, dans le même Django. Le site sort en même temps que les abonnements.

## Documents de référence
- docs/produit/sources-associees/site-vitrine/ (maquettes `index.html`, `fonctionnalites.html`, `tarifs.html`, avec `css/`, `img/`, `js/` : font foi pour le visuel)
- docs/marque/charte-graphique.md (nom, slogan, couleurs, accessibilité, logos)
- docs/produit/cahier-des-charges.md (F-84)
- docs/fonctionnalites/formules.md, abonnements.md, paratge.md, signature-electronique.md (ce qui existe, et dans quelle formule)
- docs/technique/guide-mise-en-ligne.md, services-production.md, livraison.md, mise-en-place-stripe.md, verification-visuelle.md
- CLAUDE.md (§6.3 pages sans connexion, §10 hors périmètre)

## Découpage en PR
- [x] PR 1 — Base commune et accueil
  - Objectif : nouvel en-tête (avec « Se connecter ») et nouveau pied de page (Contact, aide, pages légales, phrase juridique) ; accueil identique à la maquette, avec le slogan de la charte et les textes corrigés. Bouton principal selon `SIGNUP_REQUIRES_INVITATION` : « Demander une invitation » vers le contact, ou « Commencer gratuitement » vers l'inscription. L'ancien habillage reste sur les pages pas encore refaites. Pas de lien vers Tarifs avant la PR 3.
  - Fichiers : `static/site/` (CSS, JS, images ; polices de `static/fonts/`, logos de `static/brand/`), nouveau gabarit de base et `home.html` dans `templates/site/`, `apps/core/tests/test_public_site.py`, `docs/produit/cahier-des-charges.md` (F-84), `docs/produit/feuille-de-route.md`.
  - Tests : slogan de la charte ; un seul `h1` ; « Bòrd Pro » jamais en capitales ; bouton correct dans les deux réglages d'invitation ; aucun appel à Google Fonts ; liens légaux présents ; utilisateur connecté toujours envoyé sur son tableau de bord. Les tests qui interdisent « Tarifs », « Pilotage » ou « Découverte » sont réécrits, pas simplement supprimés.
  - Documents à relire : maquette `index.html`, charte graphique, verification-visuelle.md.
  - Risques : contrastes ; menu mobile à 375 px ; contenu lisible sans JavaScript et avec les animations réduites ; deux habillages en même temps jusqu'à la PR 3.
- [x] PR 2 — Page Fonctionnalités
  - Objectif : page identique à la maquette, avec les devis et factures ajoutés et « À venir » seulement sur ce qui manque.
  - Fichiers : `templates/site/features.html`, `apps/core/tests/test_public_site.py`.
  - Tests : vue multi-dates, itinéraire et bilan de fin de tournée toujours marqués « À venir » ; Radar et Paratge jamais ; ni application native ni synchronisation d'agenda annoncées ; toutes les ancres du sous-menu existent.
  - Documents à relire : maquette `fonctionnalites.html`, formules.md, paratge.md, signature-electronique.md.
  - Risques : promettre une fonction absente ou l'attribuer à la mauvaise formule (vérifier chaque ligne dans le code).
- [x] PR FAQ — Questions fréquentes (ajoutée le 2026-12-21)
  - Objectif : page `/faq/` à partir du texte de l'associé (`docs/produit/sources-associees/site-vitrine/FAQ-Bord-Pro.md`), réponses vérifiées dans le code, sans les points non tranchés.
  - Fichiers : `templates/site/faq.html`, `apps/core/views.py`, `config/urls.py`, `apps/core/sitemaps.py`, `static/site/site.css`, tests.
- [x] PR 3 — Tarifs et Contact
  - Objectif : page `/tarifs/` (bascule mensuel / annuel, comparatif, questions fréquentes) ; Contact et page de remerciement au nouveau style ; lien Tarifs dans le menu ; suppression de l'ancien habillage.
  - Fichiers : `templates/site/` (`tarifs.html`, `contact.html`, `contact_thanks.html`, ancien gabarit de base), `config/urls.py`, `apps/core/views.py` (dont `robots_txt`), `apps/core/sitemaps.py`, `static/css/vitrine.css` (supprimé), tests.
  - Tests : prix égaux à ceux de `apps/tenants/billing.py` ; limites et fonctions égales à celles de `apps/tenants/plans.py` ; formulaire de contact inchangé (piège à robots, limite d'envois, panne d'e-mail) ; page ouverte sans connexion, présente dans le sitemap et `robots.txt`.
  - Documents à relire : maquette `tarifs.html`, abonnements.md, formules.md.
  - Risques : prix affiché différent du prix facturé ; tableau comparatif lisible sur téléphone et au lecteur d'écran.
- [x] PR 4 — L'adresse www.bordpro.fr
  - Objectif : `www.bordpro.fr` sert la vitrine, `bordpro.fr` y redirige, `app.bordpro.fr` montre la page de connexion à un visiteur (avec un lien vers le site). Sur `www`, les adresses de l'application renvoient vers `app` ; sur `app`, les pages de la vitrine renvoient vers `www`. Aide et pages légales accessibles des deux côtés. Inactif tant que le réglage n'est pas rempli. Procédure de mise en ligne pas à pas.
  - Fichiers : `config/settings/base.py`, `.env.example`, `apps/core/middleware.py`, `apps/core/views.py`, `apps/core/sitemaps.py`, `templates/site/`, page de connexion, `templates/legal/mentions.html`, guide-mise-en-ligne.md, services-production.md, livraison.md, CLAUDE.md (à signaler).
  - Tests : sans le réglage, rien ne change ; chaque adresse sert les bonnes pages ; aucune boucle de redirection ; liens secrets et webhook Stripe intacts sur `app` ; formulaire de contact accepté sur `www` ; sitemap et adresses canoniques en `www`.
  - Documents à relire : CLAUDE.md §6.3, guide-mise-en-ligne.md, services-production.md, mise-en-place-stripe.md.
  - Risques : PR la plus sensible, une erreur peut couper l'accès à l'application ; `DJANGO_SITE_DOMAIN` doit rester `app.bordpro.fr` (liens des e-mails) ; surveillance UptimeRobot sur `/` (redirection au lieu d'une page).

## Décisions prises
- 2026-12-21 — `www.bordpro.fr` = vitrine, `bordpro.fr` redirige vers `www`, l'application reste sur `app.bordpro.fr` : la déplacer casserait les liens secrets déjà envoyés.
- 2026-12-21 — Le site sort avec les abonnements, pas avant.
- 2026-12-21 — Page Tarifs ajoutée : remplace « pas de page Tarifs » (F-84 et décision du 2026-11-08).
- 2026-12-21 — Slogan de la charte (« Prenez le contrôle de votre tournée. ») et non celui de la maquette ; un changement éventuel se fera partout, dans une PR à part.
- 2026-12-21 — « Bòrd Pro » dans les textes, jamais en capitales ; le logo ne change pas.
- 2026-12-21 — L'inscription reste sur invitation, l'ouverture à tous n'est pas décidée : tous les boutons, y compris ceux des trois offres, disent « Demander une invitation » et mènent au contact. Inscription ouverte : ils mènent à l'inscription, et la formule se choisit ensuite dans « Compte et offre ».
- 2026-12-21 — Visuel identique aux maquettes, textes corrigés : Radar et Paratge existent (pas « À venir ») ; vue multi-dates, itinéraire et bilan de fin de tournée « À venir » ; export `.ics` et non synchronisation ; application mobile de gestion et mention « iOS, Android » retirées ; suivi des organisateurs par un repère, sans date de relance ; « dates par spectacle » et non « planning par projet » ; contre-proposition = devis brouillon au prix choisi ; devis et factures ajoutés ; la FAQ dit ce qui se passe après l'année gratuite (accès suspendu sans abonnement, données conservées).
- 2026-12-21 — Ajouts aux maquettes : « Se connecter » dans le menu ; Contact, aide et pages légales en pied de page.
- 2026-12-21 — Polices déjà hébergées chez nous, pas de Google Fonts (vie privée) ; adresses sans `.html`.
- 2026-12-21 — Site fermé aux moteurs de recherche (`SITE_INDEXABLE`) jusqu'à la sortie ; à ouvrir en dernier.

- 2026-12-21 — Inscription ouverte : « Commencer gratuitement » seulement pour Découverte (et les boutons généraux) ; « Choisir Pilotage » et « Choisir Collectif » pour les offres payantes. Sur invitation, rien ne change.
- 2026-12-21 — `seed_demo` : la structure de démonstration est en Collectif et sa prochaine date signée est presque complète (pour les captures du site).

- 2026-12-21 — PR 1 : Paratge ne prépare ni devis ni contre-proposition (renvoyé à « Paratge R1 ») : la page dit qu'il chiffre les leviers et le prix à proposer. Remplace « contre-proposition = devis brouillon au prix choisi ».
- 2026-12-21 — PR 1 : les alertes Radar citées sont trois règles qui existent (RAD-11, RAD-29, RAD-20).
- 2026-12-21 — PR 1 : les étapes non actives du parcours ne sont plus estompées (texte illisible).
- 2026-12-21 — PR 1 : l'ancien habillage (`base_site.html`) reste sur Fonctionnalités et Contact ; le nouveau est `base_public.html`.

- 2026-12-21 — PR 2 : formules affichées selon `apps/tenants/plans.py`, pas selon la maquette : contrat de cession dès Découverte (clauses libres dès Pilotage), fiches intervenants dès Découverte, frais déclarés par l'équipe en Collectif.
- 2026-12-21 — PR 2 : la liste « Ce qui arrive » de l'ancienne page (facturation électronique, application installable) disparaît avec la maquette. « Voir les offres » mène à l'accueil jusqu'à la PR 3.
- 2026-12-21 — PR 2 : le script du sous-menu ne fait défiler rien (ni la page, ni le menu) : cela coupait le défilement de la page. Sur téléphone, le sous-menu se fait défiler au doigt. La maquette a sans doute le même défaut.

- 2026-12-21 — Une seule FAQ, sur `/faq/` : en PR 3, la page Tarifs y renvoie au lieu de reprendre celle de la maquette (qui dit Paratge « à venir »).
- 2026-12-21 — FAQ, texte de l'associé corrigé d'après le code : la signature en ligne existe (Collectif) ; les factures en retard sont signalées par l'accueil, pas par Radar ; pas de jauge des 507 heures ; frais validés ou refusés puis remboursés. Questions retirées (non tranchées ou non vérifiées) : facture électronique, licence d'entrepreneur, deux structures juridiques.
- 2026-12-21 — « FAQ » dans le menu du haut, en plus du lien « Questions fréquentes » en pied de page (demandé au test).
- 2026-12-21 — PR 3 : la page Tarifs lit ses prix dans `billing.PRICES` ; le comparatif est écrit à la main et un test le compare à `plans.py` (une nouvelle fonction exige sa ligne). Restent écrits à la main : l'accès artiste à 5 €, les exemples à 35 € et 40 €, « soit 18 € / 27 € par mois » (testé).
- 2026-12-21 — PR 3 : « Frais déclarés par l'équipe » et « Clauses libres » ont leur ligne dans le comparatif ; « Application mobile de gestion » et « Google Agenda » retirés.
- 2026-12-21 — PR 3 : sur téléphone, le comparatif se resserre pour tenir sans défilement horizontal (la maquette cachait les trois colonnes).
- 2026-12-21 — PR 4 : un réglage `DJANGO_VITRINE_HOST` ; renvois 302 entre `www` et `app` (301 pour le domaine nu) ; l'adresse `…scalingo.io` sert toujours tout.
- 2026-12-21 — PR 4 : le domaine nu n'est jamais redirigé s'il est l'adresse de l'application (`DJANGO_SITE_DOMAIN` = `bordpro.fr` bouclait).

## Points en suspens
- `www` est en ligne (2026-12-22). Restent : contrôle UptimeRobot à déplacer sur `/accounts/login/`, accessibilité du site, `SITE_INDEXABLE=True` en dernier.
- FAQ : faire valider les réponses corrigées par l'associé.
- Audit axe-core et parcours au clavier de l'accueil, de Fonctionnalités, de la FAQ, de Tarifs et de Contact pas encore faits.
- La page Contact titre « Demandez votre invitation » même quand l'inscription est ouverte : à revoir avec l'ouverture.
- Accueil et FAQ écrivent les prix à la main (la FAQ est testée contre `billing.py`, pas l'accueil).
- Les textes du nouvel accueil ne sont pas marqués pour la traduction (site en français seul).
- Données pour les moteurs de recherche (JSON-LD) : pas faites ; avant d'ouvrir l'indexation si voulu.
- Accord de l'associé sur les textes corrigés, surtout les fonctions « À venir » vendues dans Collectif, avant la livraison.
- Captures : l’accueil utilise de vraies captures (données de `seed_demo`), qui remplacent celles des maquettes. Accord de l’associé à recueillir avec les textes.
- `bordpro.fr` sans `www` : ne répond pas (la redirection OVH a dû être supprimée pour poser le CNAME de `www`). Deux voies dans le guide de mise en ligne (2 bis), à choisir avec l'associé ; aucune essayée.
- Essai réel de Stripe en mode test pas encore fait (`abonnements.md`). Il ne conditionne plus la sortie du site (décision du 2026-12-22) mais l'ouverture des abonnements : la page Tarifs affiche les prix, les boutons mènent à « Demander une invitation ».
- Ouverture de l'inscription à tous : pas décidée.
- L'accueil parle de « budget prévisionnel », la page Fonctionnalités de « prix prévu » : à harmoniser si besoin.

## Journal
- 2026-12-21 — Plan validé.
- 2026-12-21 — PR 1 : captures des maquettes (application mobile de gestion qui n'existe pas) remplacées par des captures réelles ; le budget est montré sur écran d'ordinateur, plus sur téléphone. `web-feuille-de-route.webp` est prête pour la PR 2.
- 2026-12-21 — PR 1 terminée : base commune, accueil, captures réelles, `seed_demo` enrichi.
- 2026-12-21 — PR 2 : page Fonctionnalités, capture « Mes dépenses » ; rendu vu dans Chromium à 1440 et 375 px, sans erreur ni débordement.
- 2026-12-21 — PR 2 : blocage du défilement signalé au test (sous-menu), corrigé.
- 2026-12-21 — PR FAQ terminée : page `/faq/` à partir du texte de l'associé, réponses vérifiées dans le code ; rendu vu dans Chromium à 1440 et 375 px.
- 2026-12-21 — PR 3 terminée : page `/tarifs/`, Contact au nouveau style, ancien habillage supprimé ; rendu vu dans Chromium à 1440, 1000 et 375 px (comparatif aussi à 320 px).
- 2026-12-21 — PR 4 : tri par adresse, adresses canoniques, procédure de mise en ligne.
- 2026-12-22 — Livré (`v2026-12-22`), puis `www.bordpro.fr` mis en ligne : domaine Scalingo, CNAME OVH (après suppression de la redirection OVH et de ses lignes `3|welcome`), variables, redémarrage. Décision de la réunion du 21/12 : le site sort sans attendre les abonnements, qui restent éteints (remplace « le site sort avec les abonnements »).
- 2026-12-21 — PR 4 terminée : connexion et mentions légales sans débordement à 375 px ; dernière PR du chantier.

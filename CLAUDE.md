# CLAUDE.md — SaaS « Gestion Spectacle Vivant »

> Ce fichier est lu par Claude Code au début de chaque session. Il doit rester court et à jour.
> Documentation détaillée : `docs/` (produit, marque, technique, métier, archives : voir `docs/README.md`).

## 1. Le projet en 5 lignes

Application web SaaS (**priorité ordinateur** ; la feuille de route publique se lit sur téléphone) pour les artistes auto-produits, petites compagnies et associations loi 1901 du spectacle vivant (musique surtout). Elle permet de gérer seuls **leurs dates de concert** : contrat de cession PDF, devis/facture, feuille de route mobile, suivi des paiements et dépenses.
Objectif n°1 : **simplicité radicale** (prise en main < 5 min, vocabulaire du métier, pas de jargon comptable ou juridique).
Le développeur est seul, débutant en projet professionnel, et travaille avec toi (Claude Code). **Explique tes choix en français, simplement, et privilégie toujours la solution la plus simple.**

## 2. Stack (ne pas en changer sans me demander)

- Python 3.12, **Django 5.2 LTS** (monolithe), PostgreSQL 16
- Front : templates Django + **HTMX** + **Alpine.js** + **Tailwind CSS** (`django-tailwind-cli`, pas de Node)
- PDF : **WeasyPrint** (HTML/CSS → PDF) ; **pypdf** seulement pour assembler le contrat et ses annexes en un PDF (accord du 2026-11-17)
- Auth : `django-allauth` (connexion par e-mail), modèle `User` personnalisé
- Config : `django-environ`, fichiers `.env` (jamais commités)
- Tests : `pytest`, `pytest-django`, `factory_boy` — Qualité : `ruff` (lint + format), `pre-commit`
- Prod : Scalingo (France), bucket S3 européen via `django-storages`, `whitenoise` + `gunicorn`, Sentry (UE)
- Dépendances : `pip` + `requirements/base.txt`, `dev.txt`, `prod.txt`

**Interdit sauf accord explicite** : React/Vue/SPA, Celery/Redis, DRF (API REST), ORM alternatif, bibliothèque JS lourde, Google Maps.

## 3. Commandes

```bash
docker compose up -d db                 # PostgreSQL local
python manage.py tailwind runserver     # serveur de dev + compilation Tailwind (1 seul terminal, recommandé)
python manage.py runserver              # serveur de dev seul (sans compilation Tailwind)
python manage.py makemigrations && python manage.py migrate
pytest -n auto --reuse-db               # tous les tests, en parallèle (rapide) ; ajouter --create-db après une migration
pytest -n auto --reuse-db -m "not slow" # au quotidien : sans les tests longs (démo) ; la suite complète reste obligatoire avant une PR
pytest -x -q apps/gigs                  # tests d'une app, arrêt au 1er échec
ruff check . && ruff format .           # lint + format
python manage.py check --deploy         # contrôle sécurité avant prod
```

## 4. Structure du dépôt

```
config/settings/{base,dev,test,prod}.py   # réglages séparés
config/urls.py
apps/
  accounts/       # User, Membership, inscription
  tenants/        # Tenant (la structure de l'utilisateur) + infos légales
  core/           # TenantOwnedModel, mixins de vues, utilitaires communs
  catalog/        # Show (spectacles)
  addressbook/    # Promoter, Venue, Contact
  gigs/           # Gig (la date), GigMember, calendrier
  documents/      # Contract, Quote, Invoice, génération PDF
  roadmaps/       # Roadmap, RoadmapSlot, Lodging, Meal, lien secret
  finance/        # Payment, Expense, dashboard, export CSV
  radar/          # alertes « Ce qui coince », calculées à l'affichage
templates/        # base.html + un dossier par app
static/
docs/             # produit/, marque/, technique/, metier/, archives/ (voir docs/README.md)
docs/fonctionnalites/   # un fichier de suivi par fonctionnalité planifiée (créé par /planifier-fonctionnalite)
.claude/skills/   # commandes de travail : planifier-fonctionnalite, demarrer-pr, terminer-pr (voir §9)
```

Une app = un domaine métier. Ne pas créer d'app supplémentaire sans en parler.

## 5. Lexique — À RESPECTER PARTOUT (code en anglais, interface en français)

| Code | Interface (FR) | Signification |
|---|---|---|
| `Tenant` | « Ma structure » | L'artiste, l'association ou la micro-entreprise qui **utilise l'app** (= le « PRODUCTEUR » dans le modèle de contrat fourni par le métier) |
| `Membership` | — | Lien utilisateur ↔ tenant, avec un rôle (`owner`, `member`) |
| `Show` | Spectacle | Ce que l'artiste vend (titre, durée, fiche technique, n° SACEM/objet) |
| `Promoter` | Organisateur | Le **client** qui achète le spectacle, à facturer (= « ORGANISATEUR » dans le contrat) |
| `Venue` | Lieu / Salle | L'endroit physique où a lieu la date |
| `Contact` | Contact | Personne rattachée à un `Promoter` **ou** à un `Venue` |
| `Gig` | Date | Une représentation : relie Show + Promoter + Venue + date + prix. **Objet central** |
| `Contract` | Contrat de cession | Document PDF lié à un `Gig` |
| `Quote` / `Invoice` | Devis / Facture | Documents liés à un `Gig` |
| `Roadmap` | Feuille de route | Document logistique de la date (horaires, contacts, hébergement, repas) |
| `Payment` / `Expense` | Paiement / Dépense | Argent reçu / argent dépensé pour une date |
| `radar` (app) | Radar — « Ce qui coince » | Le copilote : observe les faits (documents, logistique, échéances, obligations) et prévient ; ne modifie rien. Paratge (l'agent économique : « Mon modèle », « Et si… ») dit ce que vaut une date ; nom occitan, jamais « Partatge ». Specs : `docs/marque/sources-associe/RADAR-PARATGE/` (02 et 03 font foi) |

**Le mot « Structure »**, utilisé par le métier pour désigner l'organisateur/le lieu (le partenaire externe), **ne doit jamais être utilisé dans le code** pour éviter la confusion avec `Tenant` (la structure de l'utilisateur). Dans les échanges avec le métier, traduire mentalement : leur « Structure » = notre `Promoter`/`Venue` ; leur « Producteur » = notre `Tenant`. Ne jamais utiliser `Client` dans le code. Vocabulaire UI : « cachet », « cession », « feuille de route », « organisateur ». **Pas** de « entité », « tiers », « écriture comptable ».

## 6. RÈGLES ABSOLUES

### 6.1 Isolation des tenants (priorité n°1 — une fuite de données = fin du produit)
- Tout modèle métier hérite de `core.models.TenantOwnedModel` (FK `tenant` obligatoire).
- Toute vue qui lit ou modifie des données hérite de `core.views.TenantScopedMixin` (filtre automatique sur `request.tenant`).
- **Interdit** : `Model.objects.get(pk=...)` ou `Model.objects.all()` dans une vue sans filtre sur le tenant.
- Un formulaire ne doit jamais laisser choisir le tenant ; il est posé côté serveur. Les FK vers d'autres objets (ex. `promoter` dans un `Gig`) doivent être limitées aux objets du même tenant.
- Chaque nouveau modèle métier = **au moins un test d'isolation** (le tenant B reçoit 404 sur un objet de A, et ne le voit dans aucune liste).
- Le test `apps/core/tests/test_tenant_coverage.py` échoue si un modèle `TenantOwnedModel` n'a pas de test d'isolation.

### 6.2 Documents financiers et contractuels
- Les montants sont en `DecimalField` (jamais `float`), stockés et calculés **au centime près** ; l'arrondi à l'euro entier est un choix d'affichage réservé aux vues de synthèse (tableau de bord, listes), jamais au stockage (F-58).
- Recette **prévue** (prix du contrat), **facturée** (montant émis) et **encaissée** (paiements reçus) sont trois montants distincts à garder consultables séparément, jamais fusionnés (F-57).
- Une facture **émise** est **immuable** : correction par avoir, jamais par modification.
- Une seule fonction de calcul du solde d'une date et des prix plancher / conseillé (`apps/finance/services.py`, Paratge) : tout écran l'utilise, personne ne la recopie. Un montant issu d'un taux de charges est toujours marqué « estimation » ; aucun calcul de charges sociales réelles (§10).
- Radar = ce qui est (faits saisis) ; Paratge = ce que vaut une date et ce qui pourrait être. Aucun des deux n'envoie ni ne modifie un prix ou un document sans validation explicite de l'artiste ; aucune alerte ne bloque (les cas graves demandent une confirmation).
- Numérotation des factures : séquentielle, **sans trou**, par tenant et par année, calculée dans une transaction avec verrou (`select_for_update`).
- Les infos légales (nom, SIRET, TVA, adresse…) sont **copiées dans le document au moment de l'émission** (snapshot), pas lues dynamiquement.
- Un contrat passé au statut « signé » conserve un PDF figé.

### 6.3 Sécurité
- Aucun secret dans le code ni dans Git. Tout passe par variables d'environnement.
- Liens secrets (feuille de route) : `secrets.token_urlsafe(32)`, révocables, jamais un ID séquentiel.
- Toute vue exige la connexion, sauf inscription, connexion, pages légales, feuille de route par lien secret, page d'acceptation d'une invitation de gestionnaire (lien secret de 7 jours, à usage unique) et formulaires de complétion envoyés à un organisateur (fiche de l'organisateur, régie de tournée d'une date, fiche d'un contact ou d'un membre d'équipe) : lien secret temporaire de 7 jours, à usage unique, qui ne donne accès qu'à un formulaire ; les réponses sont vérifiées par l'utilisateur avant d'être appliquées. Même principe pour le lien de téléchargement du contrat envoyé par e-mail (7 jours, annulable, un seul PDF, pas à usage unique). Même principe pour l'invitation d'un artiste à son compte personnel (lien secret de 7 jours, à usage unique, annulable) ; ce compte ne donne accès qu'à son propre espace, jamais à la gestion. Page de signature d'un contrat par l'organisateur (F-46) : lien secret de 30 jours, annulable, dont seule l'empreinte est en base, qui donne accès à une seule version du contrat et à son certificat ; la signature exige un code envoyé par e-mail. Pages d'aide (`/aide/`) : texte public sans donnée, sans connexion, y compris pour une structure bloquée. `www.bordpro.fr` sert la vitrine et `app.bordpro.fr` l'application (réglage `DJANGO_VITRINE_HOST`, tri dans `apps/core/middleware.py`). Le webhook Stripe (`/stripe/webhook/`) se passe aussi de connexion : il n'accepte que les messages signés par Stripe. Quand l'abonnement d'une structure est terminé (« bloquée »), tous ces liens secrets répondent 404 et ses pages connectées renvoient vers « Compte et offre » ; données conservées.
- Ne jamais afficher de données personnelles dans les logs ou Sentry.

### 6.4 Simplicité
- Pas de sur-ingénierie : pas d'abstraction « au cas où ». Trois lignes répétées valent mieux qu'une abstraction prématurée.
- Une fonctionnalité du prompt client non listée dans `docs/produit/cahier-des-charges.md` (MVP) **n'est pas à coder**.

## 7. Conventions de code

- Code, noms de variables, commentaires techniques : **anglais**. Textes de l'interface, messages d'erreur, e-mails : **français** (`LANGUAGE_CODE = "fr"`, `TIME_ZONE = "Europe/Paris"`), avec `gettext_lazy` dans les modèles.
- Statuts et choix : `models.TextChoices`.
- Vues : préférer les vues basées sur classes génériques de Django ; HTMX renvoie des **fragments de template** (`_partial.html`), détectés via `request.htmx`.
- Formulaires : Django Forms / ModelForms ; les wizards sont des vues HTMX en plusieurs étapes.
- Templates : **desktop-first** (Tailwind) ; les pages publiques (feuille de route, formulaire organisateur, connexion) restent lisibles à 375 px ; composants réutilisables dans `templates/components/`.
- Interface : suivre la charte (`docs/marque/charte-graphique.md`) et le système de design (`DESIGN.md`) ; les couleurs d'état ne servent jamais à décorer, le corail est réservé à l'action principale, et toute nouvelle couleur de texte doit passer le test de contraste.
- Alpine.js uniquement pour de petits états d'interface (menu, onglets, modale).
- Logique métier dans des fonctions/services (`apps/<app>/services.py`), pas dans les vues ni les templates.
- Migrations : toujours relues avant commit ; jamais éditées après avoir été appliquées en prod.
- Commits : messages courts, à l'impératif, en anglais (`Add gig status transitions`).

## 8. Tests — définition de « terminé »

Une tâche est terminée quand :
1. `pytest` passe, `ruff check .` est propre ;
2. les cas normaux **et** les cas d'erreur sont testés ;
3. l'isolation des tenants est testée si un modèle ou une vue est concerné ;
4. les pages publiques sont utilisables sur mobile (375 px) ; les écrans connectés sont conçus pour l'ordinateur ;
5. `docs/produit/feuille-de-route.md` est mis à jour (case cochée).

## 9. Méthode de travail avec moi

- **Commence par un plan** (liste d'étapes, fichiers touchés) et attends mon accord avant de coder tout ce qui touche aux **modèles, migrations, authentification, multi-tenant ou PDF**.
- Une tâche = une branche = une petite PR (`feature/<sujet>`). Ne mélange pas plusieurs sujets.
- `main` = travail, `production` = livré : on livre par avancement de `production` sur `main` (`--ff-only`), jamais de correction directe sauf urgence. Procédure : `docs/technique/livraison.md`.
- Écris les tests avec le code, pas après.
- Si une demande contredit ce fichier ou le cahier des charges, **signale-le** au lieu de l'exécuter silencieusement.
- Si tu hésites entre deux approches, présente les deux avec leurs avantages en quelques lignes.
- Ne modifie pas ce fichier sans me le dire.

### Commandes de travail (`.claude/skills/`, à lancer à la main)
- `/planifier-fonctionnalite <slug> <description>` : lit la documentation utile, pose jusqu'à 5 questions, propose le découpage en PR ; après validation, écrit `docs/fonctionnalites/<slug>.md`. N'écrit aucun code.
- `/demarrer-pr <slug>` : lit le fichier de suivi, repère la prochaine PR non cochée, vérifie qu'aucune modification n'est en attente, crée la branche, présente le plan de cette PR et attend ma validation avant de coder.
- `/terminer-pr <slug>` : lance `pytest` et `ruff`, fait auditer par `tenant-guard` s'il existe (`.claude/agents/tenant-guard.md`, pas encore créé), débriefe, met à jour le fichier de suivi, puis commit et push après mon accord. Ne fusionne jamais.
- **En cas de désaccord entre une commande et ce fichier, ce fichier l'emporte** : branches `feature/<sujet>`, messages de commit courts à l'impératif **en anglais** (§7), case cochée aussi dans `docs/produit/feuille-de-route.md` (§8), plan validé avant tout travail sur modèles, migrations, authentification, multi-tenant ou PDF.
- Le chantier « contrat de cession » (PR A à G) a démarré avant ces commandes : il reste suivi dans `docs/produit/feuille-de-route.md` ; les commandes servent aux nouvelles fonctionnalités.

## 10. Hors périmètre (ne pas coder, ne pas proposer)

Calcul de charges sociales GUSO/intermittence, carte interactive, itinéraires calculés et temps de trajet (un simple aperçu de carte OpenStreetMap, sans calcul, est autorisé depuis le 2026-10-28 ; de simples liens « Ouvrir dans… » vers Waze, Apple Plans, OpenStreetMap et Google Maps avec l'adresse le sont depuis le 2026-12-16, sans carte ni API Google intégrée), connecteur expert-comptable/CAE, aide au choix du statut juridique, billetterie, gestion des droits SACEM, application mobile native. (Voir `docs/produit/cahier-des-charges.md` pour les évolutions prévues.)

## 11. État actuel

- Phase en cours : **fin du MVP, en production sur Scalingo (`https://app.bordpro.fr`) avec ses vrais services** (Brevo, bucket Scaleway, Sentry UE, sauvegardes, surveillance) ; voir `docs/produit/etat-du-projet.md`, page à lire en premier. Sprints 3.1 à 3.21 terminés (dont la refonte V06, la charte « blanc & contrastes francs » v1.0, l'inscription sur invitation, la gestion sociale de l'équipe, la feuille de route enrichie avec l'espace équipe, la mise en page pour ordinateur, l'annuaire de contacts à rattachements multiples avec code couleur). Branches : `main` (travail) et `production` (livré). Il reste : recette sur la production, copie des sauvegardes hors de Scalingo ; relecture professionnelle des contrats et factures ; structure juridique ; « n° de compte » de la fiche Équipe (réponse de l'associé). Le produit s'appelle **Bòrd Pro** (avec l'accent, jamais « BÒRD PRO » en capitales ni « Bord Pro »). Charte : `docs/marque/charte-graphique.md`. Guide de mise en ligne : `docs/technique/guide-mise-en-ligne.md`. L'inscription est **sur invitation** (`SIGNUP_REQUIRES_INVITATION`). Radar : V0 faite (voir plus bas) ; carte de l'annuaire et tournée : après le MVP. Acquis : onboarding, « Ma structure » (dont IBAN, BIC, téléphone, e-mail), équipe (adresse et n° GUSO visibles du seul propriétaire ; espace personnel par lien secret, déclaration de dépenses par l'équipe), navigation, CRUD des organisateurs (qualification à choix multiple et filtres), lieux (avec configuration), contacts et spectacles (durées de balances, nombre d'artistes et de techniciens, code analytique), dates (statuts, calendrier), contrat de cession unique, avec ou sans TVA selon le régime de la structure (versions, marquage « signé », PDF figé), clauses libres de la structure (onglet « Contrat » avec aperçu), mentions libres des devis et factures, stockage privé, devis, factures et avoirs (IBAN et BIC affichés), feuille de route (lien secret, aperçu de carte OpenStreetMap), annuaire de contacts, paiements, dépenses, bilan, accueil, exports CSV (avec code analytique), pages légales, export et suppression de compte, audit d'isolation. Services de production : `docs/technique/services-production.md`.
- Refonte de l'interface terminée (17 PR, 2026-11-30) ; système de design dans `DESIGN.md`, charte v4.
- Un vrai modèle de contrat de cession et un document de logique métier ont été fournis par le métier, puis complétés par un entretien, un modèle de données plus riche (voir `docs/metier/modele-spectacle.md`) et une note de cadrage technique. **Confirmé et livré le 2026-10-13 :** quatre modèles de contrat de cession au choix (remplacés depuis le 2026-11-17, voir ci-dessous) ; la coréalisation et la location de salle restent non gérées. Les autres extensions (CRM complet, hiérarchie Projet/Spectacle, coréalisation et location de salle, paie des intermittents, déclarations SACEM, signature électronique par prestataire ; la signature simple intégrée est retenue, voir ci-dessous) **restent hors du MVP tant qu'elles n'ont pas été explicitement confirmées** : voir `docs/produit/cahier-des-charges.md` §14 (Q1-Q16).
- **Direction du 2026-11-13 (remplace celle du 2026-11-12, « un seul modèle personnalisable », abandonnée)** : les quatre modèles de contrat seront remplacés par **deux modèles, avec TVA et sans TVA, choisis automatiquement par le régime de TVA de la structure** (plus de choix par l'utilisateur). Spécification : `docs/metier/sources-associees/03_specification_DEV_contrats_cession.md` (décisions D1 à D9), modèles `01` et `02`. Génération définitive bloquée par des contrôles (la prévisualisation reste toujours possible), PDF unique contrat + fiche technique + fiche d'accueil (`pypdf` autorisé pour cela). Plan en sept PR (A à G) dans `docs/produit/feuille-de-route.md` . **Chantier terminé et livré** (PR A à G, `v2026-11-17` et `v2026-11-17b`) : un seul gabarit de contrat (variante avec ou sans TVA), PDF unique avec annexes, contrôles bloquants. Les quatre anciens modèles sont retirés.
- **Contrat personnalisable** (option A, 2026-12-02, F-95, décision D11) : jusqu'à 10 clauses libres (`ContractClause`) ajoutées après les articles obligatoires, non modifiables ; une mention libre pour les devis et une pour les factures et avoirs, figées à l'émission. Aperçu du contrat sur une date fictive, sans rien enregistrer. Pas de champs dynamiques. Fusionné (#468 à #471). Suivi : `docs/fonctionnalites/contrat-personnalisable.md`.
- **Profils utilisateurs** (2026-12-08, #481 et #482) : propriétaire et gestionnaire (rôle `member`) ; le gestionnaire ne supprime pas les fiches ni les dates, n'émet pas de facture ou d'avoir, ne marque pas un contrat signé. « Ma structure › Accès » : invitation par e-mail (`AccessInvitation`), retrait. Une vue réservée au propriétaire utilise `core.views.OwnerRequiredMixin`. Suivi : `docs/fonctionnalites/profils-utilisateurs.md`. Suite des chantiers : `docs/fonctionnalites/chantiers-v1.md`.
- **Bòrd Artiste** (application artiste, 2026-12-08, trois PR) : espace équipe enrichi (prochaine date, `.ics`) ; compte personnel relié à la fiche Équipe (`Person.user`, jamais un `Membership`) sur `/mon-espace/` ; « Mes cachets / Mes heures » (brut saisi, par compte uniquement, jamais par lien secret) ; icône sur l'écran d'accueil. Suivi : `docs/fonctionnalites/application-artiste.md`.
- **Signature électronique intégrée** (F-46, retenue le 2026-12-17) : signature simple sans prestataire, formule Collectif, propriétaire seulement ; pas de nouveau statut de contrat (une demande en cours bloque les nouvelles versions). Spec : `docs/produit/spec-signature-electronique-DEV.md` ; suivi en 5 PR : `docs/fonctionnalites/signature-electronique.md`. PR 1 à 5 faites le 2026-12-17 ; livré (`v2026-12-22`).
- **Encyclopédie du Bòrd** (aide intégrée, 2026-12-18, trois PR, sans migration) : fiches Markdown dans `apps/core/aide/` (liste fermée dans `apps/core/help.py`, rendu `markdown-it-py` sans HTML brut) servies publiquement sous `/aide/` ; bulles « ? » (`templates/components/_page_help.html`) sur six écrans, qui renvoient vers une section de fiche (un test vérifie les ancres). Le développeur corrige le texte dans le Markdown, sans toucher au code. Les fiches décrivent `main` (formules, signature) ; le tableau « Les formules » est écrit à la main : à remettre à jour si `apps/tenants/plans.py` change. Livrée (`v2026-12-22`). Suivi : `docs/fonctionnalites/encyclopedie-du-bord.md`.
- **Site vitrine** (2026-12-21, `docs/fonctionnalites/site-vitrine.md`) : nouveau site (accueil, Fonctionnalités, FAQ, Tarifs, Contact, `templates/site/`) et tri par adresse `www` / `app`. Livré (`v2026-12-22`) et en ligne sur `www.bordpro.fr` ; fermé aux moteurs de recherche. Ce qui reste : `docs/produit/point-reunion-2026-12-21.md`.
- **Retours de la recette n°2** : faits et fusionnés ; suivi dans `docs/fonctionnalites/retours-recette-2.md`.
- **Livraison** : dernière en production `v2026-12-22` (formules, abonnements Stripe avec `SUBSCRIPTIONS_ENABLED` éteint, signature en ligne, aide, recette du 10/12, refonte de l'interface, nouveau site ; migrations `catalog/0011`, `documents/0020`, `gigs/0019`, `tenants/0026` à `0029`). Précédente : `v2026-12-09`. Rien en attente. Avant d'allumer les abonnements : essai réel de Stripe en mode test (`docs/technique/mise-en-place-stripe.md`).
- **Retours de la recette n°1** (44 retours de l'associé) : source `docs/marque/sources-associe/bord-pro-retours-recette-1.md`, suivi et ordre des PR dans `docs/produit/feuille-de-route.md` (« Retours de la recette n°1 »). PR 1 à 13 faites et livrées (`v2026-11-13`), revue d'ergonomie faite ; résumé dans `docs/produit/recette-1-resume-des-changements.md`.
- **Radar (copilote « Ce qui coince »)** : V0 fusionnée dans `main` (PR #363 à #376, sans migration, alertes calculées à l'affichage, rien ne bloque). Règles de départ RAD-01, 02, 10, 20, 22, 26, 29, 35, complétées depuis (RAD-11, 40 à 44, 65 ; liste à jour dans `apps/radar/rules.py`) ; page « Ce qui coince » ; pastilles sur les dates ; **bouton Radar avec pastille sur toutes les pages et modale `<dialog>` chargée par HTMX** aux actions engageantes (envoi et signature du contrat, émission devis et facture, partage de la feuille de route), les pages de confirmation restant le repli sans JavaScript. **Tout est en production** (`v2026-11-16`). Reste : confirmation d'une date et R0. **Reprise et détail : `docs/produit/feuille-de-route.md`, section « Radar » (bloc « Reprise »)**. Vérifier le rendu dans un vrai navigateur : `docs/technique/verification-visuelle.md`.
- **Paratge V0** (« Mon modèle » et « Et si… », réservé au propriétaire) : terminé, fusionné (six PR, jusqu'à #478) et livré (`v2026-12-09`). Repères dans « Ma structure › Paratge », modèle et financements sur le spectacle, frais et carte Paratge sur la date, constats dans Radar (RAD-30, 31, 33, 37), formule unique dans `apps/finance/services.py`. Reste : la tournée (R1, chantier séparé). Suivi et points en suspens : `docs/fonctionnalites/paratge.md`.
- Q8 (2026-10-01) **annulée le 2026-11-13** (décision D8) : le contrat sans TVA affiche la mention d'absence de TVA et son fondement légal, repris des informations de la structure.
- Décisions ouvertes : voir la section « Décisions à prendre » de la feuille de route.
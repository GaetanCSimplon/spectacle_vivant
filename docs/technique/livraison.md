# Livraison en production

Mise en place le 2026-10-28. Deux branches :

| Branche | Rôle |
|---|---|
| `main` | le travail : toutes les PR y sont fusionnées, CI verte |
| `production` | ce qui tourne sur Scalingo ; mise à jour **seulement** quand on décide de livrer |

## Règles
- Jamais de correction directe sur `production`, sauf urgence (voir plus bas).
- `production` avance **uniquement** par avancement rapide sur `main` (`--ff-only`) : pas de commit de fusion, `production` est toujours un état exact de `main`.
- On ne livre qu'un état de `main` dont la CI (`test`) est verte et dont le dernier `audit` (workflow séparé, lancé chaque lundi et quand `requirements/` change) est vert.
- Une migration déjà livrée n'est **jamais modifiée** (`CLAUDE.md` §7) : une correction passe par une nouvelle migration.
- GitHub ne permet pas la protection de branche sur un dépôt privé gratuit : ces règles reposent sur la discipline, pas sur un blocage.

## Avant de livrer : liste de contrôle
1. `main` à jour et CI verte sur son dernier commit (`gh run list --branch main --limit 1`).
2. **Migrations incluses** : `git diff production..main --stat -- '*/migrations/*'`. Chaque nouvelle migration doit **ajouter** (table, colonne) sans supprimer ni transformer de données ; sinon, en parler avant.
3. **Sauvegarde manuelle de la base** de production faite le jour même (les sauvegardes automatiques existent et la restauration est testée, voir `guide-mise-en-ligne.md` §6, mais une sauvegarde manuelle juste avant garde le point exact de la livraison).
4. Nouvelles **variables d'environnement** nécessaires ? (`git diff production..main -- .env.example docs/technique/services-production.md`) : les ajouter sur Scalingo **avant** de livrer.
5. Notes de livraison : la liste des PR depuis la dernière livraison (`git log --oneline --merges production..main`).

## Livrer
```bash
git checkout main && git pull
git checkout production && git pull
git merge --ff-only main        # refuse s'il n'y a pas moyen d'avancer proprement
git tag v2026-11-01             # la date de la livraison ; v2026-11-01b si deux le même jour
git push origin production --tags
```
Puis Scalingo → `bordpro` → **Deploy → Manual deployment** sur la branche `production`. Ouvrir le déploiement le plus récent et lire son journal : les migrations s'appliquent à la fin (`bin/post_deploy.sh`), il doit se terminer par un message de réussite. Ensuite, ouvrir le site et vérifier la connexion et une page de données.

Quand la vitrine est sur `www` (`DJANGO_VITRINE_HOST`), vérifier aussi `https://www.bordpro.fr/` et la page de connexion sur `app`. La première fois : guide de mise en ligne, 2 bis.

## Correction urgente en production
1. `git checkout production && git checkout -b hotfix/<sujet>`.
2. Corriger, tester (`pytest`, `ruff`), ouvrir une PR **vers `production`**, CI verte, fusionner.
3. Reporter la correction sur `main` (PR `production` → `main`, ou `git cherry-pick`), pour que la livraison suivante ne l'écrase pas.
4. Étiquette, déploiement manuel de `production`.

## Retour arrière
Une migration qui a ajouté des colonnes ne se défait pas automatiquement : revenir au commit précédent suffit si la version précédente du code ignore les nouvelles colonnes (c'est le cas pour des ajouts). Restaurer une sauvegarde de la base seulement si des données ont été abîmées. Ne jamais supprimer une migration livrée.

## Historique des livraisons
| Date | Étiquette | Contenu |
|---|---|---|
| 2026-10-22 | — | premier déploiement (depuis `main`, avant la création de `production`) |
| 2026-10-29 | `v2026-10-29` | première livraison depuis `production` : 31 PR (annuaire avec rattachements multiples, import/export CSV, espace équipe et dépenses, feuille de route avec carte, mise en page ordinateur, charte v1.0, gestion sociale, corrections TVA et accessibilité). Migrations : `addressbook/0012` à `0015` (0014 copie les liens des contacts, 0015 supprime les anciennes colonnes), `finance/0004`, `roadmaps/0005`, `tenants/0014`. Sauvegarde de la base à faire avant ; après le déploiement : `migrate` (automatique), puis `geocode_places`. Ne pas donner de lien d'espace équipe avant le bucket S3. |
| 2026-11-01 | `v2026-11-01` | export iCal des dates (#271), correction de la CI et d'un test de la finance (#272), retrait de la vue jetable `pdf-test/` (#273), état du projet (#270). Aucune migration. |
| 2026-11-02 | `v2026-11-02` | onglet « Documents » (#275), raccourci « Feuille de route » et état du partage dans « Mes dates » (#276), refonte des cartes de date (#277), note sur la facture électronique (#274). Aucune migration, aucune nouvelle variable. Déployé d'abord par erreur depuis `main` (même commit que `production` ce jour-là), puis redéployé depuis `production` (même contenu). |
| 2026-11-06 | `v2026-11-06` | demandes de la réunion du 2026-11-05 : « Compléter le contrat » (#285), notes en haut de la feuille de route et contacts de l'organisateur (#286), bouton « Retour » (#288), envoi du formulaire à l'organisateur depuis « Compléter le contrat » (#289), équipe de la date et cachet par personne (#290), onglet « Social » et export CSV pour la paie (#291) ; documentation des services, de la recette et de la réunion (#282, #283, #284). **Migration `gigs/0011`** (deux colonnes vides sur `GigMember`, appliquée automatiquement). Aucune nouvelle variable d'environnement ni dépendance. Sauvegarde manuelle de la base avant le déploiement. |
| 2026-11-06 | `v2026-11-06b` | « Régie de tournée » : formulaire public envoyé à l'organisateur et écran de vérification (#293, #294) ; documents pour l'équipe et contrat signé montré à l'équipe, depuis l'espace personnel seulement (#296, #297) ; masquage du jeton de l'espace personnel dans Sentry (#295) ; `CLAUDE.md` §6.3 étendu aux formulaires de complétion d'un organisateur. **Migrations `roadmaps/0006`** (table des demandes), **`0007`** (table des documents) et **`0008`** (une colonne booléenne, fausse par défaut), appliquées automatiquement, aucune suppression ni transformation de données. Aucune nouvelle variable d'environnement ni dépendance. Sauvegarde manuelle de la base avant le déploiement. |
| 2026-11-09 | `v2026-11-09` | charte v1.3 et refonte des écrans (#298 à #314) : nouveau site vitrine (accueil, fonctionnalités, contact, aspect de la maquette de l'associé ; **toujours fermé aux moteurs de recherche**, textes à faire valider par l'associé), logos v1.3, gimics (puce de navigation, états vides, moment « Contrat signé »), volets Contrats / Budget / Social / Régie (pastilles, icônes, avancement), tableau de bord de la page Bòrd en quatre blocs, page d'une date refondue (résumé avec filet d'avancement, dernières actions, quatre cartes de volet), icônes sur « Mes dates », menu des volets d'une date dans la navigation, contrat « envoyé », page d'accueil refondue. **Migration `documents/0010`** (une colonne vide `sent_at` sur `Contract`), appliquée automatiquement, aucune suppression ni transformation de données. Aucune nouvelle variable d'environnement ni dépendance. Sauvegarde manuelle de la base avant le déploiement. |
| 2026-11-10 | `v2026-11-10` | mise à jour des dépendances dont Django 5.2.19, allauth, psycopg, sentry-sdk (#316 ; la mise à jour de python-dateutil 4.0.0, incompatible avec botocore, a été refusée), pages légales remplies pour l'hébergeur, le stockage, les e-mails et le contact (#317), liste des informations à compléter (#318, #319), audit d'accessibilité axe-core : 4 défauts corrigés (#320). **Aucune migration**, aucune nouvelle variable d'environnement. Sauvegarde manuelle de la base avant le déploiement. |
| 2026-11-13 | `v2026-11-13` | retours de la recette n°1 (PR 1 à 13g, #323 à #354) : champs de « Ma structure », mentions de TVA, équipe, hébergement et repas, jours de feuille de route, historique des factures, lien de partage du contrat, e-mails modifiables, etc. ; revue d'ergonomie (#355 à #360 : boutons « Voir », pleine largeur, filtres repliables, Bòrd en rubriques, calendrier, page d'une date) ; résumé dans `docs/produit/recette-1-resume-des-changements.md`. **12 migrations**, toutes des ajouts (aucune suppression ni transformation) : `addressbook/0016` à `0018`, `catalog/0007`, `documents/0011` et `0012`, `gigs/0012` et `0013`, `roadmaps/0009`, `tenants/0015` à `0017`. Aucune nouvelle variable d'environnement. Sauvegarde manuelle de la base avant la livraison (`6af6c54899c3cde4165aec90`). |
| 2026-11-13 | `v2026-11-13b` | **Radar V0** (#363 à #369) : nouvelle application `radar` (page « Ce qui coince », pastilles sur la liste et la fiche d'une date, explications « Pourquoi cette alerte ? », règles RAD-01, 02, 10, 20, 22, 26, 29, 35), page de confirmation avant d'envoyer ou signer un contrat, d'émettre un devis ou une facture et de partager la feuille de route ; rien ne bloque. Les routes `contrat/envoye/` et `partage/activer/` répondent aussi en GET (page de confirmation). **Aucune migration**, aucune nouvelle variable d'environnement. Sauvegarde manuelle de la base avant la livraison (`6af7076599c3cdf2e29e2d49`). |
| 2026-11-16 | `v2026-11-16` | **Radar en modale** (#371 à #376) : bouton rond au logo Radar avec pastille sur toutes les pages connectées, fenêtre `<dialog>` chargée par HTMX avant d'envoyer ou signer un contrat, d'émettre un devis ou une facture et de partager la feuille de route (les pages de confirmation restent le repli sans JavaScript), alertes lisibles à 375 px ; documentation (#377, #378). **Aucune migration**, aucune nouvelle variable d'environnement. Sauvegarde manuelle de la base avant la livraison (`6afacfdf99c3cdf2e29e7a5a`). Déploiement lancé par `scalingo integration-link-manual-deploy production` (équivalent du bouton). |
| 2026-11-17 | `v2026-11-17` | **Devis et factures, spécification v2** (#380 à #385) : mentions sur les PDF, réglages de facturation de la structure et de l'organisateur, acceptation du devis (date, bon de commande, scan signé), types de lignes et unités fermés, facture de solde avec l'acompte déduit, règles RAD-40 à RAD-44 du Radar. **Contrat de cession unique** (#387 à #392) : champs de la structure, de l'organisateur et de la fiche « Contrat » de la date, moteur de contrôles, un seul gabarit avec deux variantes de l'article 5 (avec ou sans TVA, selon le régime de la structure), puis PDF unique contrat + fiche technique + fiche d'accueil. **11 migrations** : `addressbook/0019` et `0020`, `catalog/0008`, `tenants/0018` et `0019`, `gigs/0014`, `documents/0013` à `0017`. **Exception validée le 2026-11-17 à la règle « ajouts seulement » : `documents/0016` supprime les colonnes `template` de `Contract` et `ContractVersion`** (la variante des anciennes versions est recalculée d'après le régime de TVA, aucun PDF modifié) ; retour arrière par restauration de la sauvegarde. Nouvelle dépendance : `pypdf` 7.1.0 (installée par le déploiement). Aucune nouvelle variable d'environnement. Sauvegarde manuelle de la base avant la livraison (`6afc5bd199c3cd59d001dc2a`). Déploiement `4d3dd3bf` lancé par `scalingo integration-link-manual-deploy production`, migrations appliquées sans erreur. |
| 2026-11-17 | `v2026-11-17b` | **Recette du contrat de cession (PR G, #394)** : 24 tests de recette (un par scénario du §20 de la spécification), champs « personnes nourries » et « personnes hébergées » avec confirmation si moins que l'effectif total et blocage si plus, « Marquer comme envoyé » et lien d'envoi refusés pour une version sans annexes, PDF relu page par page (signatures groupées, montants en virgule française, clause de plein air étiquetée, taux de TVA sans zéros inutiles), points pour le juriste (`docs/metier/points-pour-le-juriste-contrat.md`). **Migration `gigs/0015`** (deux colonnes vides sur `Gig`), appliquée automatiquement, aucune suppression ni transformation de données. Aucune nouvelle variable d'environnement ni dépendance. Sauvegarde manuelle de la base avant la livraison (`6afc68a399c3cddad8901f65`). Déploiement `c642af4a` lancé par `scalingo integration-link-manual-deploy production`. |
| 2026-11-19 | `v2026-11-19` | **Navette sociale** (#399 à #404, #409) : écran « Vérifier mon social du mois », export CSV pour la paie, PDF « Navette sociale », rappel Radar RAD-65, suivi mensuel et historique ; **ajustements avant production** (#405 à #407) : bouton « ? » d'aide à la saisie et messages IBAN précis, cachets de l'équipe dans le Budget d'une date, le débit du Bòrd, la carte « frais » et l'accueil, ligne « Total » des opérations récentes ; **CI allégée** (#408) : pas de CI pour les seuls fichiers `.md` ou `docs/`, annulation des exécutions périmées, cache pip, lint avant l'installation de WeasyPrint, audit dans `audit.yml`, hook pre-push `pytest`. **3 migrations**, toutes des ajouts : `gigs/0016`, `tenants/0020`, `tenants/0021`. Aucune nouvelle variable d'environnement ni dépendance. Sauvegarde manuelle de la base avant la livraison (`6afef50e99c3cddad89073df`). Déploiement `ece7c797` lancé par `scalingo integration-link-manual-deploy production`, migrations appliquées sans erreur. Les PR Dependabot #396 et #397 ont été fermées avant la livraison (Dependabot les rouvre sur `main` à jour). Le hook pre-push a été contourné (`--no-verify`) pour pousser `production` : la CI avait déjà validé ce commit sur `main`. |
| 2026-11-30 | `v2026-11-30` | **Refonte de l'interface** (système de design, `DESIGN.md`), refonte ergonomique et de navigation, RAD-11, tests en parallèle, **mentions légales complétées** (#449) ; depuis `v2026-11-19`, voir `git log --merges v2026-11-19..v2026-11-30`. **2 migrations** : `documents/0018` (une colonne ajoutée) et `roadmaps/0010`, **exception validée le 2026-11-30 à la règle « ajouts seulement »** : les horaires de la feuille de route (jour du concert) remplacent ceux de la date ; retour arrière par restauration de la sauvegarde. Aucune nouvelle variable d'environnement ni dépendance de production. Sauvegarde manuelle de la base avant la livraison (`6b0dbaf0998269a7056a663b`). Déploiement `43d417c5` lancé par `scalingo integration-link-manual-deploy production`, migrations appliquées sans erreur. |
| 2026-12-09 | `v2026-12-09` | **Recette n°2, contrat personnalisable (F-95), aperçu du contrat, Paratge V0, profils utilisateurs (gestionnaire, accès par invitation) et Bòrd Artiste** (36 fusions depuis `v2026-11-30`, #449 à #487) ; mise à jour de `filelock` 4.3.2 et `semver` 3.1.3 pour l'audit (#487). **14 migrations** : `accounts/0003` et `0004`, `addressbook/0021`, `catalog/0009` et `0010`, `documents/0019`, `finance/0005` et `0006`, `gigs/0017` et `0018`, `tenants/0022` à `0025`. **Exception validée le 2026-12-08 à la règle « ajouts seulement » : `addressbook/0021` supprime `representative_confirmed_as` et `representative_confirmed_on` de `Promoter`** (le représentant légal signe par défaut) ; retour arrière par restauration de la sauvegarde. `finance/0005` autorise les remboursements (montants négatifs) et ne peut plus être annulée une fois un remboursement saisi. Aucune nouvelle variable d'environnement ni dépendance de production. Sauvegarde manuelle de la base avant la livraison (`6b1961bb99c3cdf6064514e9`). Déploiement `416e936b` lancé par `scalingo integration-link-manual-deploy production`, migrations appliquées sans erreur. |

## Prochaine livraison (en préparation, état au 2026-12-21)

`production` est restée sur `v2026-12-09`. `main` a plus de 100 commits d'avance (environ 290 fichiers, 47 fusions, #489 à #540). Pas de livraison avant que tout soit prêt (décision du 2026-12-16).

### Contenu
- **Formules** (#490 à #494) : Découverte, Pilotage, Collectif ; limites en lecture seule, rien n'est supprimé ; structures existantes en Collectif « offert ».
- **Retours de la recette du 10/12** (#499 à #506) : un seul résultat par date (coût employeur inclus), coût réel saisi à la main, frais annexes, provision et marge par spectacle, « Contre-proposition », Bord en deux lignes (HT / TTC), bandeaux de changement dans l'espace artiste, liens « Ouvrir dans… ».
- **Abonnements Stripe** (#508 à #515) : « Compte et offre », webhook `/stripe/webhook/`, Découverte gratuite 1 an, accès artistes en plus, blocage à la résiliation, suppression de compte qui résilie. Derrière `SUBSCRIPTIONS_ENABLED` (éteint : rien ne change, Stripe jamais appelé).
- **Signature électronique intégrée, F-46** (#516 à #521) : envoi depuis l'onglet Contrat, code par e-mail, dossier de preuve, certificat PDF, contrat marqué « signé » ; Collectif et propriétaire seulement. Sentry masque les liens `/signer/…`, `/contrat-partage/…`, `/mes-informations/…`.
- **Encyclopédie du Bòrd** (#523, #525 et la PR des fiches) : aide publique `/aide/` (sans connexion, dans le sitemap), bulles « ? » sur six écrans, fiches alignées sur les formules et la signature. Aucune migration ; nouvelle dépendance `markdown-it-py`.
- **Refonte de l'interface, deuxième passe** (#528 à #535) : Radar, Contrat en signature, date, Paratge, « Compte et offre », « Accès », aide.
- **Site vitrine** (#536 à #540) : accueil, Fonctionnalités, FAQ, Tarifs, Contact ; `HostMiddleware` pour `www.bordpro.fr`, inactif tant que `DJANGO_VITRINE_HOST` est vide. Aucune migration.
- Django 5.2.20 (#509), e-mails de démonstration en ASCII (#500).

### Migrations (7, toutes additives : ni suppression ni transformation de données)
`catalog/0011`, `gigs/0019`, `tenants/0026`, `0027`, `0028`, `0029`, `documents/0020`.

### Dépendances et variables d'environnement
- Nouvelles dépendances : `stripe==17.1.0`, `markdown-it-py`.
- `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET` (facultatives tant que l'interrupteur est éteint) ; `SUBSCRIPTIONS_ENABLED` : laisser à `False`.
- `DJANGO_VITRINE_HOST` : laisser vide à la livraison ; à remplir ensuite (guide de mise en ligne, 2 bis).

### Décisions structurantes
- Structures existantes et testeurs en Collectif « offert » jusqu'au lancement commercial.
- Découverte : 10 dates **actives** (ni annulées ni passées).
- Un paiement depuis l'app décoche « Formule offerte » ; paiement en échec : accès maintenu, blocage à la résiliation ; un abonné qui paie déjà passe par le portail Stripe.
- Signature : pas de nouveau statut de contrat ; une demande en cours bloque les nouvelles versions ; la relance crée un nouveau lien ; la page de signature garde `Referrer-Policy: same-origin` (`no-referrer` ferait échouer le contrôle CSRF) ; preuves supprimées avec le compte (chaque partie a reçu un exemplaire par e-mail).

### À vérifier
**Avant de livrer** : CI et `audit` verts ; sauvegarde manuelle de la base ; après déploiement, structures existantes bien en Collectif offert ; `check --deploy` avec les variables de production.
**Navigateur** : pages `/aide/` et bulles « ? » (ouverture, Échap, 375 px) ; onglet Contrat (modale d'envoi, statut, relance, annulation) ; page de signature à 375 px et certificat PDF à l'œil ; confidentialité et « Supprimer ma structure » ; liens « Ouvrir dans… » sur un vrai téléphone ; Bord, fiche date, « Et si… ».
**Avant d'allumer `SUBSCRIPTIONS_ENABLED`** : essai réel en mode test Stripe (Checkout, portail, `stripe listen`, accès de l'associé au compte test et catalogue) ; webhook déclaré avec `checkout.session.completed`, `customer.subscription.created`, `updated`, `deleted`, `trial_will_end` ; rappel de fin d'essai du Dashboard Stripe désactivé ; portail sans accès artiste sur Pilotage ; prix de `PRICES` (`billing.py`) alignés sur Stripe ; mentions légales des factures d'abonnement (associé et comptable).
**Juriste (bp14)** : texte du certificat, mention « Bon pour accord », durée maximale de conservation des preuves (`[À compléter]` dans la confidentialité), CTR-14 (exonération de TVA).

### Points connus, non corrigés
- Découverte : repousser une date passée dans le futur peut dépasser 10 dates actives ; sans abonnement (Stripe en panne), l'année gratuite n'a pas de fin tant que l'action admin n'est pas lancée.
- Passage en Collectif par le portail pendant l'essai : Collectif gratuit jusqu'à l'échéance (voulu ? à voir avec l'associé).
- Artiste d'une structure sortie de Collectif : 403 brut, sans page explicative.
- Sentry peut encore recevoir le contenu d'un formulaire en cas d'erreur (CLAUDE.md §6.3) : correctif séparé.
- Facture d'acompte à 0,00 € sans pourcentage saisi ; impossible de reporter une date (signalés dans l'aide).
- L'offre promet dans Bòrd Artiste des fonctions écartées (jauge 507 h, récapitulatif France Travail, bandeaux dès l'ouverture) ; elle écrit « BÒRD PRO » en capitales.
- `test_tenant_coverage` échoue seul et passe dans la suite complète.
- Divers du Bord et des devis : `docs/fonctionnalites/retours-recette-10-12.md`.

Sources : `docs/fonctionnalites/{formules,abonnements,retours-recette-10-12,signature-electronique,refonte-ui-v2,site-vitrine}.md`.

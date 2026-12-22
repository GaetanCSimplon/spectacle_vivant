# État du projet — Bòrd Pro

**Mis à jour le 2026-12-22 (livraison `v2026-12-22` faite : formules, abonnements (éteints), signature en ligne, aide, retours de la recette du 10/12, refonte de l'interface et nouveau site ; la vitrine est sur `www.bordpro.fr`).** Page à lire en premier : ce qui est en cours, ce qui bloque, ce qui reste à faire. Le détail sprint par sprint est dans `feuille-de-route.md` ; ici, une page. Résumé pour l'associé : `point-reunion-2026-12-21.md`.

**Règle de tenue** : je mets cette page à jour à chaque PR fusionnée qui change une ligne ci-dessous (la date en tête fait foi).

## Où on en est en une phrase
Les neuf critères de la recette du MVP (`cahier-des-charges.md` §11) sont couverts par du code et des tests, et l'interface a été refondue. L'application tourne sur Scalingo avec ses vrais services (e-mails Brevo, bucket Scaleway, Sentry, sauvegardes, adresse `app.bordpro.fr`). Il reste à livrer le travail de début décembre, à faire valider les textes par des professionnels et à passer la recette, avant d'ouvrir à des testeurs.

## 1. En cours
| Sujet | État | Qui agit |
|---|---|---|
| **Abonnements Stripe** (`docs/fonctionnalites/abonnements.md`) | Cinq PR **livrées** (`v2026-12-22`), interrupteur `SUBSCRIPTIONS_ENABLED` éteint. Reste : essai en mode test puis configuration (`docs/technique/mise-en-place-stripe.md`), conditions de vente | Associé, puis développeur |
| **Site vitrine et `www.bordpro.fr`** (`docs/fonctionnalites/site-vitrine.md`) | **En ligne** sur `www.bordpro.fr` depuis le 2026-12-22, l'application reste sur `app.bordpro.fr`. Reste : accord sur les textes, accessibilité, UptimeRobot sur `/accounts/login/`, `bordpro.fr` sans `www`, puis `SITE_INDEXABLE=True` | Associé, développeur |
| **Signature électronique** (`docs/fonctionnalites/signature-electronique.md`) | Cinq PR **livrées** (`v2026-12-22`). Reste : essai réel, textes à valider par le juriste | Développeur, juriste |
| **Encyclopédie du Bòrd** (aide intégrée, `docs/fonctionnalites/encyclopedie-du-bord.md`) | Trois PR faites : pages publiques `/aide/` (fiches Markdown dans `apps/core/aide/`), bulles « ? » sur six écrans, fiches alignées sur `main` (formules, signature). **Livrée** (`v2026-12-22`). Reste : relire les fiches dans l'application (ordinateur et téléphone), essayer les bulles dans un navigateur, texte de la signature en ligne à valider par le juriste | Utilisateur |
| **Formules** (`docs/fonctionnalites/formules.md`) | Quatre PR faites, **livrées** (`v2026-12-22`) | — |
| **Retours de la recette du 10/12** (`docs/fonctionnalites/retours-recette-10-12.md`) | Sept PR fusionnées, **livrées** (`v2026-12-22`). Reste : les liens « Ouvrir dans… » sur un vrai téléphone, les points en suspens du fichier de suivi | Utilisateur et associé |
| **Bòrd Artiste** (`docs/fonctionnalites/application-artiste.md`) | Livré (`v2026-12-09`, #484 à #486) : espace équipe enrichi, compte personnel par invitation, « Mes cachets / Mes heures », icône sur l'écran d'accueil. Reste : tester l'e-mail d'invitation par Brevo, essayer sur un vrai téléphone (iPhone surtout), faire relire le paragraphe de confidentialité sur les comptes artistes, vérifier la règle « 1 cachet = 12 h » | Utilisateur |
| **Profils utilisateurs** (propriétaire et gestionnaire, `docs/fonctionnalites/profils-utilisateurs.md`) | Livrés (`v2026-12-09`) : limites du gestionnaire, « Ma structure › Accès » (invitation par e-mail, retrait). Reste : tester l'e-mail d'invitation par Brevo, relire la page de confidentialité (adresses invitées), faire valider à l'associé les actions interdites au gestionnaire. | Utilisateur, associé |
| **Contrat personnalisable** (F-95, `docs/fonctionnalites/contrat-personnalisable.md`) | PR 1 à 3 fusionnées (#468 à #470) : clauses libres de la structure dans le PDF du contrat, mentions libres des devis et factures. Aperçu du contrat et icônes « Social » et « Contacts » (#471). **Livré** (`v2026-12-09`). Reste : regarder à l'œil la carte « Mentions », les PDF avec mention ou clause longue ; relecture juridique des clauses libres | Utilisateur, juriste |
| **Retours de la recette n°2** (`docs/fonctionnalites/retours-recette-2.md`) | Faits et livrés (`v2026-12-09`). Reste : les points « à confirmer à la recette » du fichier de suivi | Associé |
| **Paratge V0** (« Mon modèle » et « Et si… », `docs/fonctionnalites/paratge.md`) | Six PR livrées (`v2026-12-09`, jusqu'à #478), réservé au propriétaire : repères, modèle et financements du spectacle, frais et carte Paratge sur la date, constats dans Radar. Reste : « Et si… » à vérifier au clavier, au lecteur d'écran et sans JavaScript ; points en suspens du fichier de suivi ; la tournée (R1, chantier séparé) | Utilisateur |
| **Radar** (copilote « Ce qui coince ») | V0 faite et fusionnée (#363 à #376, sans migration) : 8 règles (RAD-01, 02, 10, 20, 22, 26, 29, 35), page « Ce qui coince », pastilles sur les dates, **bouton Radar avec pastille sur toutes les pages et modale** (envoi et signature du contrat, émission devis et facture, partage de la feuille de route). **Livré** : règles et pages (`v2026-11-13b`), modales (`v2026-11-16`). Reste : RAD-11 (plan de migration à valider), confirmation d'une date, puis R0. Détail et reprise : `feuille-de-route.md`, section « Radar » | Utilisateur (choix de la suite) ; Claude |
| **Contrat de cession unique** (spécification du 13/11) | PR A à G faites et livrées (#387 à #392 dans `v2026-11-17`, PR G dans `v2026-11-17b`) : un contrat à deux variantes de l'article 5 (avec ou sans TVA, selon le régime de la structure), contrôles de génération, PDF unique contrat + fiche technique + fiche d'accueil. Reste : recette de l'associé (page « Recette n°2 »), relecture juridique (`docs/metier/points-pour-le-juriste-contrat.md`), envoi par e-mail (V2). | Associé, juriste |
| Gestion sociale (informations d'équipe) | Faite (fiche, distribution, dépenses à rembourser) | — |
| Feuille de route enrichie, puis espace équipe (lien personnel) | Faits et fusionnés (PR 1 à 4). La déclaration de dépense par photo ne se livre qu'avec le bucket S3 ; à tester depuis un vrai téléphone | Utilisateur |
| Mise en page pour ordinateur (largeur 1440 px, deux colonnes, tableaux) | PR 1 à 4 faites (Bòrd, Accueil, Mes dates, fiche de date, listes, formulaires), PR 5 (éditeur de feuille de route avec aperçu) : fait, fusionné | — |
| Annuaire de contacts, rattachements multiples (contacts ↔ organisateurs et lieux) | Fait, fusionné ; migrations `addressbook/0013` à `0015` à appliquer à la première livraison (`migrate`) | Utilisateur |
| Code couleur de l'annuaire (contacts / organisateurs / lieux) et infobulles au survol | Fait, fusionné (PR #260) ; aucune migration | — |
| Annuaire : export et import CSV (demande de l'associé) | Faits, fusionnés ; aucune migration | — |
| Export iCal des dates (#271) | Fait, fusionné (2026-10-31) : fichier `.ics` pour une date ou toutes les dates à venir, sans aucun montant ; pas de lien d'abonnement ni de Google Agenda (Q12 écartée) ; aucune migration. Livré le 2026-11-01 (`v2026-11-01`) | — |
| CI sur `ubuntu-24.04` (#272) | Fait, fusionné : l'ancien `ubuntu-latest` ne trouvait plus un paquet de WeasyPrint | — |
| Onglet « Documents » (F-85, demande de l'associé) | Fait, fusionné (#275) et livré le 2026-11-02 (`v2026-11-02`) : documents émis, filtres type / période / spectacles ; aucune migration | — |
| Refonte visuelle des cartes de date (pastilles d'icône, couleurs de la charte) | Fait, fusionné (#277) et livré le 2026-11-02 (`v2026-11-02`) ; aucune migration | — |
| Raccourci « Feuille de route » et état du partage dans « Mes dates » | Fait, fusionné (#276) et livré le 2026-11-02 (`v2026-11-02`) : lien et interrupteur d'état (lecture seule) ; aucune migration | — |
| Retrait de la vue jetable `pdf-test/` | Fait (2026-11-01) : vue, route, gabarit et test supprimés ; les vrais PDF restent testés dans `documents` ; aucune migration | — |
| Charte v1.3 (logos, gimics, volets C/B/S/R) | Logos, puces de navigation, états vides, moment « Contrat signé », pastilles de volet, avancement de la date et tableau de bord en quatre blocs (page Bòrd) faits ; icônes de volet faites (Social et Régie à valider) ; page d'une date refondue en quatre volets (terminée : page d'une date, icônes sur « Mes dates », menu de navigation d'une date) ; page d'accueil refondue (alertes en haut, dates avec volets, cartes nuit et corail) ; restent le filigrane des PDF et l'icône RADAR ; aucune migration | Associé (icônes Social/Régie, fichier RADAR) |
| Refonte de l'interface (`docs/fonctionnalites/refonte-ui.md`, système de design dans `DESIGN.md`) | 17 PR faites (2026-11-30), aucune migration. Reste : les points en suspens du fichier de suivi (écrans non contrôlés, clavier, lecteur d'écran, points à montrer à l'associé) et la livraison en production, à vérifier | Utilisateur |
| Charte graphique v1.0 (blanc & contrastes francs) | PR 1 à 4 faites ; audit axe relancé le 2026-10-29 (0 violation, `docs/technique/audit-accessibilite.md`) ; revue des pages publiques à 375 px faite (2026-11-30) ; restent les vérifications manuelles (clavier, lecteur d'écran, zoom 200 %) | Utilisateur |
| Demandes de la réunion du 2026-11-05 (retour, libellé, gestion d'équipe, formulaires organisateur et régie de tournée, documents pour l'artiste, gestion sociale par artiste, site vitrine) | Documentées (F-86 à F-93), une PR à la fois : liste dans `feuille-de-route.md`. **Faits** : F-86 retour, F-87 libellé, F-89 envoi du formulaire, F-92 notes et contacts, F-88 équipe de la date et cachets par date (migration `gigs/0011`, livrée avec `v2026-11-06`). F-93 onglet « Social » et export CSV pour la paie. F-90 régie de tournée (migration `roadmaps/0006`, livrée avec `v2026-11-06b`). Correction de sécurité (2026-11-06) : le jeton de l'espace personnel d'un membre (`/equipe/<jeton>/`) est maintenant masqué dans Sentry comme les autres liens secrets. F-91 documents pour l'artiste (documents téléversés et contrat signé montré à l'équipe ; livrés avec `v2026-11-06b`). Site vitrine en cours (2026-11-08 : page d'accueil refaite d'après la maquette, page Fonctionnalités refaite aussi ; page Contact refaite (demande d'invitation), les trois PR du site sont faites, puis style repris de la maquette de l'associé (`static/css/vitrine.css`) ; toujours fermé aux moteurs de recherche) | Claude, après accord sur chaque plan |


## 2. Déploiement (Scalingo, app `bordpro`)
Branches : `main` (travail) et `production` (livré). **Dernière livraison : `v2026-12-22`** (formules, abonnements éteints, signature en ligne, aide, recette du 10/12, nouveau site ; 7 migrations), après `v2026-12-09`, `v2026-11-30`, `v2026-11-19`, `v2026-11-17b`, `v2026-11-17`, `v2026-11-16`, `v2026-11-13b` (Radar : règles et pages), `v2026-11-13` (retours de la recette n°1, 12 migrations), `v2026-11-10`, `v2026-11-09`, `v2026-11-06b`, `v2026-11-02`, `v2026-11-01` et `v2026-10-29`. Historique : `docs/technique/livraison.md`. Scalingo se déploie à la main depuis la branche **`production`** (jamais `main`). Rien n'est en attente de livraison. Les abonnements restent éteints jusqu'à l'essai réel de Stripe.
Guide pas à pas pour toutes les étapes ci-dessous : `docs/technique/guide-mise-en-ligne.md`. Ce que la mise en place a appris : `docs/technique/services-production.md`.

Adresse de l'application : **`https://app.bordpro.fr`** (début novembre 2026). La vitrine est sur **`www.bordpro.fr`** depuis le 2026-12-22 (CNAME OVH vers Scalingo). L'ancienne adresse `bordpro.osc-fr1.scalingo.io` répond encore.

| Étape | État | Bloqué par |
|---|---|---|
| Application en ligne, migrations automatiques | Fait | — |
| **Brevo** (e-mails de confirmation, mot de passe oublié, contact) | **Fait** : domaine authentifié (méthode manuelle chez OVH), clé SMTP sans expiration ; inscription et mot de passe oublié testés de bout en bout | — |
| Domaine sur Scalingo | **Fait** : `app.bordpro.fr`, certificat automatique, 3 variables d'adresse mises à jour | — |
| Bucket S3 privé (fichiers, PDF figés) | **Fait** : Scaleway, Paris (`fr-par`), projet dédié, application IAM `bordpro-app` ; PDF généré, contrat signé listé dans « Documents », bucket refusant l'accès direct | — |
| Compte administrateur | Fait, via la ligne de commande Scalingo | — |
| Sauvegardes de la base + test de restauration | **Fait** : quotidiennes (7 jours) et hebdomadaires (4 semaines) automatiques chez Scalingo, restauration d'une sauvegarde manuelle testée en local (PostgreSQL 17 en production, 16 en local). Reste, avant l'ouverture au public : une copie hors de Scalingo | — |
| Sentry (UE) | **Fait** : projet `bordpro`, hébergement UE, « Error monitoring » seul (les autres produits décochés), événement de test reçu sans donnée personnelle | — |
| Surveillance de disponibilité (UptimeRobot sur `https://app.bordpro.fr/`), tâche planifiée de purge | **Fait** : contrôle toutes les 5 minutes avec alerte par e-mail ; tâche `purge_deleted_tenants` à 3 h, lue par Scalingo dans `cron.json` (section « Tâches planifiées », en lecture seule dans l'interface) | — |
| `check --deploy` | **Fait** : aucun avertissement ; en-têtes (HSTS, X-Frame-Options, nosniff…), redirection HTTPS et cookie `Secure` vérifiés sur `app.bordpro.fr`. Pas de `Content-Security-Policy` (à étudier plus tard, réglage délicat avec HTMX et Alpine) | — |
| Recette §11 sur la production | **À faire** : grille dans `docs/technique/recette-production.md` | Utilisateur et associé |

**Il ne reste côté services que le contrôle final** (ci-dessous). Le lien d'espace équipe peut maintenant être donné (le bucket existe). La déclaration de dépense par photo est utilisable.

## 3. À développer avant d'ouvrir à des testeurs
Dans cet ordre :
1. ~~Fermer l'inscription publique~~ **Fait** (2026-10-25) : liste d'invités dans `/admin/`, procédure dans `docs/technique/services-production.md`. Compte administrateur créé sur la production.
2. ~~Erreur claire quand l'e-mail de confirmation échoue~~ **Fait** (2026-10-29).
3. ~~Mot de passe oublié : tester de bout en bout~~ **Fait** (2026-10-29), un défaut corrigé (e-mail d'invitation à s'inscrire envoyé aux adresses inconnues).
4. ~~Contrôle d'accès des téléchargements~~ **Fait** (2026-10-29) : aucun défaut, test dédié.
5. ~~Régime de TVA~~ **Fait** (2026-10-29) : un défaut corrigé (contrat n°1, « non assujetti » citait l'article 293 B). Les textes restent à faire valider par le comptable.
6. **Logo de la structure sur le PDF du contrat** : à confirmer avec l'associé que c'est voulu pour le MVP.

Rappels de l'Accueil regroupés à partir de trois du même genre (2026-10-29).

## 4. Hors code, mais conditionne le lancement
- Relecture professionnelle (comptable, juriste) du contrat de cession (dont les clauses libres) et des factures : **le point le plus sensible**.
- Structure juridique, CGU, registre RGPD.
- Recette réelle sur la production, puis 3 testeurs sans aide.
- Textes du nouveau site à valider par l'associé, puis `SITE_INDEXABLE=True`.
- Questions à l'associé : « n° de compte » de la fiche Équipe ; les questions de `point-reunion-2026-12-21.md`.
- Logo officiel (`LOGO_2.pdf`, vectoriel) et favicon simplifié 16 px : en attente du graphiste.

## 5. Après le MVP (décidé : rien n'est codé)
Choisi à partir des retours de la bêta (principe de la feuille de route, Phase 4).
- **RADAR : en partie fait** (voir §1 et la section « Radar » de `feuille-de-route.md` ; les sources de l'associé sont dans `docs/marque/sources-associe/RADAR-PARATGE/`, `specification-radar.md` est remplacée). Restent la **tournée**, la **géographie** et la **carte** ci-dessous (ancienne proposition, non reprise telle quelle).
- *Ancienne proposition* : RADAR de tournée et carte (spécification : `specification-radar.md`). Proposition d'implémentation, à rediscuter le moment venu :
  1. Un seul moteur de règles qui alimente le panneau RADAR et le bloc « À traiter maintenant » de Bòrd (alertes recalculées, non stockées) ; sans migration.
  2. « Ignorer / marquer traité », prochaine action sur la date, dépenses prévues contre réelles (indicateur sur la dépense, pas de nouvelle table de lignes de budget).
  3. Tournée (modèle dédié) et vue chronologique.
  4. Géographie sans service externe : table locale des communes françaises, distances à vol d'oiseau étiquetées « indicatives », carte schématique ; demande de modifier `CLAUDE.md` §10.
  5. Plus tard : synthèse de tournée en PDF ou CSV, lien de partage, contacts à proximité.
  Points à trancher : modèle « tournée » tout de suite ou non, nouvelle app `radar` (à valider, `CLAUDE.md` §4), sens de « ignorée » et « traitée ».
- **Annuaire en vue carte** (demande de l'associé, 2026-10-29) : liste à gauche (contacts, lieux, organisateurs), plan à droite avec la position de chacun, les filtres de la liste changeant le plan. Décision : **après le MVP**, avec le RADAR. À prévoir : point géographique et géocodage des organisateurs (migration), un contact étant placé à l'endroit de son organisateur ou de son lieu ; bibliothèque de carte légère et tuiles OpenStreetMap (confidentialité et conditions d'usage à vérifier) ; modification de `CLAUDE.md` §10 sur accord.
- Facturation électronique (note de cadrage : `note-facture-electronique.md`), rappels automatiques, application installable (PWA), hiérarchie Projet/Spectacle (Q10).

# Fonctionnalité : Profils utilisateurs (propriétaire et gestionnaire)

**État : terminé et fusionné le 2026-12-08 (#481, #482), pas encore livré.**

## Objectif
Distinguer le propriétaire (administrateur, tous les droits) et le gestionnaire (assistant, qui ne peut ni supprimer ni engager l'argent ou les contrats), à partir des rôles `owner` / `member` existants. Permettre au propriétaire d'inviter, voir et retirer ses gestionnaires. Le profil artiste (Bòrd Artiste) est un chantier séparé (`application-artiste`).

## Documents de référence
- CLAUDE.md (§6.1, §6.2, §6.3)
- docs/produit/cahier-des-charges.md (§2 évolutions, §3 rôles)
- docs/marque/sources-associe/BORD_PRO_Offre_Commerciale_Mise_A_Jour.docx (accès selon la formule)
- docs/marque/sources-associe/BORD_ARTISTE_cadrage_dev.md (pour le chantier suivant)
- docs/fonctionnalites/chantiers-v1.md
- docs/technique/services-production.md (Brevo)

## Découpage en PR
- [x] PR 1 — Le gestionnaire et ses limites (sans nouveau modèle)
  - Objectif : « Membre » devient « Gestionnaire » dans l'interface ; la protection « réservé au propriétaire » passe dans `core`. Le gestionnaire ne peut plus supprimer une date, un organisateur, un lieu, un contact ou un spectacle, ni émettre une facture ou un avoir, ni marquer un contrat signé, ni modifier ou supprimer un paiement : boutons cachés, 403 en accès direct. Il garde les brouillons et la saisie des dépenses.
  - Fichiers : `apps/accounts/models.py` (libellé, migration sans effet sur les données), `apps/core/views.py`, `apps/tenants/views.py`, vues de suppression de `gigs`, `addressbook`, `catalog`, `apps/documents/views.py`, `apps/finance/views.py`, gabarits concernés.
  - Tests : pour chaque action, le gestionnaire reçoit 403 et rien ne change (objet présent, aucune facture émise, numérotation inchangée) ; le propriétaire garde ses droits ; boutons absents pour le gestionnaire.
  - Documents à relire : cahier des charges §3, CLAUDE.md §6.2.
  - Risques : oublier une vue (recherche exhaustive des suppressions et actions HTMX) ; aucun effet partiel d'une action refusée.
- [x] PR 2 — Gérer les accès : inviter, voir, retirer
  - Objectif : « Ma structure › Accès » (propriétaire seul) liste propriétaire, gestionnaires et invitations en attente. Inviter par e-mail (lien secret 7 jours, usage unique, révocable ; création du compte même sur inscription par invitation ; adresse déjà rattachée à une structure refusée) ; annuler une invitation ; retirer un gestionnaire (à la reconnexion : « Vous n'avez plus accès à aucune structure », sans création de structure).
  - Fichiers : `apps/accounts/` (modèle d'invitation rattaché au tenant, migration, services, vues, adaptateur allauth, signal de création de la structure), e-mail en français, gabarits de « Ma structure ».
  - Tests : isolation (B reçoit 404 sur les invitations et accès de A) ; lien expiré, utilisé ou révoqué refusé ; adresse déjà rattachée refusée ; le compte créé n'a pas de structure à lui ; le gestionnaire ne peut ni inviter ni retirer ; le propriétaire ne peut pas être retiré ; un gestionnaire retiré perd l'accès à la requête suivante et n'arrive pas à l'onboarding.
  - Documents à relire : CLAUDE.md §6.1 et §6.3, docs/technique/services-production.md.
  - Risques : l'inscription crée aujourd'hui une structure automatiquement (à empêcher pour un invité) ; jeton masqué dans Sentry ; authentification et multi-tenant.

## Décisions prises
- 2026-12-08 — Deux chantiers séparés : profils propriétaire / gestionnaire ici, Bòrd Artiste dans `application-artiste`.
- 2026-12-08 — Actions interdites au gestionnaire : liste de la PR 1, ajustable selon les retours de l'associé.
- 2026-12-08 — Le gestionnaire garde sa visibilité actuelle sur l'argent (bilan, paiements, prix), sans les cachets de l'équipe ni Paratge.
- 2026-12-08 — Un seul propriétaire par structure.
- 2026-12-08 — Une seule structure par compte en v1.
- 2026-12-08 — Pas de limite du nombre d'accès ici : elle sera branchée au chantier « formules » (gestionnaires seulement dans Tournée Connectée, 5 accès gestionnaires et artistes confondus).
- 2026-12-08 — Restent permis au gestionnaire : créer un brouillon d'avoir, enregistrer un paiement ou un remboursement, émettre un devis, annuler une date, supprimer une dépense, un brouillon ou un élément de feuille de route, ajouter le scan d'un contrat déjà signé.
- 2026-12-08 — À la place des boutons « Émettre » (facture) et « Marquer comme signé », le gestionnaire lit que c'est réservé au propriétaire.
- 2026-12-08 — PR 2 : page d'acceptation propre à l'application (ni adaptateur allauth ni signal modifiés) ; champ `User.access_removed` pour ne pas proposer de créer une structure à un gestionnaire retiré ; le lien n'est envoyé que par e-mail (l'ouvrir vaut confirmation de l'adresse).

## Points en suspens
- Transmission de la propriété : non traitée.
- Listes des actions interdites et permises : à faire valider par l'associé (un remboursement saisi par erreur par le gestionnaire ne peut être corrigé que par le propriétaire).
- Écarts de l'offre commerciale à signaler à l'associé : « ni deuxième espace de travail » contre une option multi-structures envisagée ; connexion Google Agenda (écartée le 2026-10-31) ; signature électronique (hors MVP) ; « application mobile de gestion » (inexistante).
- Bòrd Artiste : l'offre compte les artistes parmi les accès, « distinct de l'accès de gestion » : compte personnel ou lien secret, à trancher dans `application-artiste`.

- Accès : pas de limite d'envois d'invitations ; accès absents de l'export des données ; le compte d'un gestionnaire retiré n'est pas supprimé automatiquement.
- Accès, à surveiller : un gestionnaire retiré ne peut être débloqué que par une nouvelle invitation (champ absent de l'admin) ; deux structures qui invitent le même compte existant, acceptées exactement en même temps, créeraient deux accès (très improbable).
- Accès, à vérifier : envoi réel de l'e-mail par Brevo à la recette ; mention des adresses invitées dans la page de confidentialité.

## Journal
- 2026-12-08 — Plan validé.
- 2026-12-08 — PR 1 faite (migration de libellé `accounts/0003`) : le gestionnaire et ses limites.
- 2026-12-08 — PR 2 faite (migration `accounts/0004`) : « Ma structure › Accès ».

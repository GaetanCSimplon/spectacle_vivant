# Fonctionnalité : Bòrd Artiste (application artiste)

## Objectif
Donner aux artistes et techniciens d'une structure un espace pensé pour le téléphone : prochaine date, feuilles de route, agenda, frais et, pour ceux qui ont un compte, leurs cachets ou leurs heures. Bòrd Artiste étend l'espace équipe par lien secret existant (sprint 3.19) sans le remplacer : le lien secret et le compte personnel coexistent.

## Documents de référence
- docs/marque/sources-associe/BORD_ARTISTE_cadrage_dev.md
- docs/produit/cahier-des-charges.md (§2.2 Version 1 : espace artiste / technicien ; §2.4 hors périmètre)
- docs/fonctionnalites/chantiers-v1.md (chantier 6)
- docs/fonctionnalites/profils-utilisateurs.md (invitation des gestionnaires, modèle à suivre)
- docs/produit/feuille-de-route.md (sprint 3.19 : espace équipe, déclaration de dépense)
- docs/marque/charte-graphique.md, DESIGN.md
- docs/technique/verification-visuelle.md

## Découpage en PR
- [x] PR 1 — Espace par lien enrichi
  - Objectif : accueil « Ma prochaine date » (heure, rendez-vous, lieu) ; état de chaque date écrit en toutes lettres (en option, confirmée ; « signée » traitée comme confirmée) ; dates annulées visibles avec la mention « Annulée » jusqu'à leur jour ; fichier `.ics` par date ; catégorie de dépense « Repas » ; bouton « Déclarer un frais » depuis la date, déjà présélectionnée.
  - Fichiers : `apps/tenants/services.py`, `apps/tenants/public_views.py`, `templates/tenants/team_space.html`, `templates/tenants/_team_space_gig.html`, `templates/roadmaps/public.html`, `apps/finance/models.py` (+ migration de choix), `apps/finance/forms.py`, `apps/finance/team_views.py`, `config/urls.py`.
  - Tests : états et date annulée ; une date annulée ne rouvre ni ses documents ni la déclaration de frais ; contenu du `.ics` (caractères spéciaux, date sans heure) ; frais présélectionnés ; date d'un autre membre en 404 ; « Repas » dans les exports, le bilan et Paratge.
  - Documents à relire : cadrage §2.1 à §2.3 et §2.5, charte, `CLAUDE.md` §10.
  - Risques : aucune donnée financière dans le `.ics`.
- [x] PR 2 — Compte artiste : espace, invitation, retrait
  - Objectif : relier la fiche Équipe à un compte (`Person.user`) ; `/mon-espace/` avec les mêmes écrans que par lien, une carte par structure ; le propriétaire invite depuis la fiche (lien de 7 jours, à usage unique, annulable) et peut retirer le compte. Aucun `Membership` créé.
  - Fichiers : `apps/tenants/models.py` (+ migration : `Person.user`, modèle d'invitation), `apps/tenants/services.py`, vues de `apps/tenants`, `apps/finance/team_views.py`, `apps/core/middleware.py` (pas d'onboarding pour un artiste), `config/urls.py`, pages publiques, e-mail, purge d'une structure.
  - Tests : isolation entre structures et entre membres ; aucun accès aux écrans de gestion ; lien expiré, annulé ou déjà utilisé ; compte déjà existant ; invitation réservée au propriétaire ; retrait immédiat ; suppression de la fiche ou de la structure.
  - Documents à relire : `CLAUDE.md` §6.1 et §6.3, `docs/fonctionnalites/profils-utilisateurs.md`.
  - Risques : PR la plus sensible (authentification, multi-tenant) ; une mauvaise adresse e-mail donne accès à l'espace ; compte orphelin en base (RGPD) ; `CLAUDE.md` §6.3 à compléter avec accord ; parcours allauth d'un compte sans structure à relire au plan.
- [x] PR 3 — Mes cachets / Mes heures et installation
  - Objectif : écran réservé au compte : année civile, « faits » et « à venir », brut tel que saisi, liste par date, sans jauge ; seules les dates confirmées ou signées comptent. Icône sur l'écran d'accueil (manifeste, sans mode hors ligne). Page de confidentialité et documentation.
  - Fichiers : service dans `apps/tenants/social.py` (réutilise `worked_hours`), vue, page ; `static/`, `templates/public/base_public.html`, pages légales ; `docs/`, `CLAUDE.md` §11 avec accord.
  - Tests : artiste et technicien ; montant manquant affiché « non renseigné », jamais 0 ; options et dates annulées exclues ; rien de cet écran par lien secret ; jamais le brut d'un autre membre ; manifeste sans lien secret ; affichage à 375 px vérifié dans un navigateur.
  - Documents à relire : cadrage §2.4, `docs/technique/verification-visuelle.md`.
  - Risques : fuite de montants.

## Décisions prises
- 2026-12-08 — Lien secret et compte personnel coexistent : mêmes écrans, seule l'identification change. Le compte est relié à la fiche Équipe (`Person`), jamais un `Membership`, pour qu'un oubli de contrôle ne donne pas accès à la gestion. Demande de l'associé (compte) conciliée avec les liens déjà en service.
- 2026-12-08 — Les cachets et heures ne sont visibles que par compte, jamais par lien secret (un lien transféré ne montre aucun montant).
- 2026-12-08 — Chaque membre ne voit que son propre brut et ses cachets ou heures, **sans jauge des 507 h** : elle ne compterait que cette structure, donc trompeuse. Le brut est affiché tel que saisi, jamais calculé.
- 2026-12-08 — Dates visibles : en option et confirmées (« signée » = confirmée), état écrit en toutes lettres. Une date annulée reste visible avec « Annulée » **jusqu'à son jour** (écart au cadrage « quelques jours » : la date d'annulation n'est pas enregistrée, pas de migration). Compteurs sur l'année civile en cours.
- 2026-12-08 — Frais : seule la catégorie « Repas » est ajoutée (« Autres » couvre l'imprévu), pas de champ HT (inutilisé par l'application).
- 2026-12-08 — Hors de cette version : bandeaux de changements, disponibilités et alerte Radar, mode hors ligne, abonnement à l'agenda, vue en grille par mois, récapitulatif PDF, profil modifiable par l'artiste.
- 2026-12-08 — Découpage regroupé en 3 PR (au lieu de 7) à la demande de l'utilisateur.
- 2026-12-08 — PR 1 : le « rendez-vous » est le premier horaire du programme de la feuille de route (aucun champ dédié, pas de migration) ; « ce qui reste à faire » (cadrage §2.1) n'est pas repris.
- 2026-12-08 — PR 1 : l'événement `.ics` commence à l'heure de passage et dure le temps du spectacle ; sans heure, il couvre la journée. Fichier écrit à la main (`apps/tenants/calendar_file.py`), sans bibliothèque.
- 2026-12-08 — PR 1 : pas de lien Waze (écart au cadrage §2.2, demande de l'utilisateur) : l'adresse se copie (« Copier l'adresse », déjà en place) dans l'application de navigation de son choix.
- 2026-12-08 — PR 1 : un frais demandé depuis une date de plus de 30 jours affiche « trop ancienne » au lieu de présélectionner une autre date.
- 2026-12-08 — PR 2 : invitation dans un modèle à part (`PersonInvitation`), jamais `AccessInvitation` : un lien artiste ne peut pas donner un accès de gestion. Envoyée à l'adresse de la fiche, par le propriétaire seul.
- 2026-12-08 — PR 2 : mêmes vues pour les deux accès (`/equipe/<jeton>/` et `/mon-espace/<fiche>/`) ; seule l'identification change.
- 2026-12-08 — PR 2 : un compte qui n'a plus ni structure ni fiche est supprimé (RGPD) ; comptes administrateurs gardés.
- 2026-12-08 — PR 2 : un compte artiste ne peut pas créer de structure (sinon l'inscription sur invitation serait contournée), sauf s'il a aussi une invitation d'inscription.
- 2026-12-08 — PR 2 : avec une seule structure, `/mon-espace/` y entre directement. `/equipe/` n'envoie plus une personne connectée sans structure à l'onboarding.
- 2026-12-08 — PR 2 : `CLAUDE.md` §6.3 complété avec accord.
- 2026-12-08 — PR 3 : compteurs par structure, sans cumul ; une date du jour est « à venir ». Le manifeste n'est déclaré que sur les pages du compte. `CLAUDE.md` §11 complété avec accord.

## Points en suspens
- Règles « 1 cachet = 12 h » et seuil de 507 h : à vérifier sur source officielle (France Travail) par le porteur du projet.
- Nom de l'offre : le cadrage dit « Collectif », les formules annoncées « Tournée Connectée » ; aucune restriction par formule n'est codée ici (chantier « formules »).
- Compte de l'artiste : comptabilisé dans les accès de l'offre (chantier « formules »).
- Fonctions reportées (voir Décisions) : à replanifier après cette version.
- Wording : « Déclarer une dépense » (accueil) et « Déclarer un frais » (date) à unifier.
- Données de démonstration : « Repas équipe » reste classé en « Autres ».
- À essayer sur un vrai téléphone : ouverture du `.ics` dans un agenda.
- À essayer sur un vrai téléphone (iPhone surtout) : installation, connexion dans l'application installée, retour après l'ouverture d'un PDF.
- Page de confidentialité (comptes artistes) à relire par le porteur du projet.
- Comptes artistes : pas de limite d'envois d'invitations ; l'artiste ne peut pas changer l'adresse de sa fiche ; comptes absents de l'export des données.
- À vérifier à la recette : envoi réel de l'e-mail par Brevo.
- Une adresse mal saisie sur la fiche donne l'espace à un tiers : le retrait du compte est le seul recours.

## Journal
- 2026-12-08 — Plan validé.
- 2026-12-08 — PR 1 codée sur `feature/application-artiste-espace-lien` (migration de choix `finance/0006`).
- 2026-12-08 — PR 2 codée sur `feature/application-artiste-compte` (migration `tenants/0025`).
- 2026-12-08 — PR 3 codée sur `feature/application-artiste-cachets` (sans migration).

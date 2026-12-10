# Suivi : chantiers restants avant la v1

Liste des chantiers à mener pour aboutir à la v1, **un à la fois**. Chaque chantier aura son propre fichier de suivi (`docs/fonctionnalites/<slug>.md`), créé par `/planifier-fonctionnalite <slug>` une fois ses documents fournis.

## Chantiers

| # | Chantier | Slug | État | Documents |
|---|---|---|---|---|
| 1 | Paratge (agent économique : « Mon modèle », « Et si… ») | `paratge` | **V0 terminée** (6 PR, jusqu'à #478), pas encore livrée ; tournée (R1) en chantier séparé (`docs/fonctionnalites/paratge.md`) | Existants : `docs/marque/sources-associe/RADAR-PARATGE/` (`03-PARATGE-agent.md` fait foi) |
| 2 | Paiement et abonnement (Stripe) | `abonnements` | À venir | Catalogue Stripe du 11/11/2026 (`stripe-abonnements-bord-pro.md`) à fournir |
| 3 | Profils utilisateurs : propriétaire, gestionnaire (l'artiste relève du chantier 6) | `profils-utilisateurs` | **Terminé** (#481, #482), pas encore livré | `docs/fonctionnalites/profils-utilisateurs.md` |
| 4 | Profils selon l'abonnement : Découverte, Pilotage, Collectif (ex-Tournée Connectée) | `formules` | **Planifié** (4 PR, `docs/fonctionnalites/formules.md`) | `docs/marque/sources-associe/BORD_PRO_Offre_Commerciale_Mise_A_Jour.docx` |
| 5 | Refonte du site vitrine (`bordpro.fr`) | `site-vitrine` | À venir | `docs/marque/sources-associe/maquette-site-vitrine.html` ; à fournir |
| 6 | Application artiste | `application-artiste` | À venir | À fournir |
| 7 | Dernières retouches et tests utilisateurs | `tests-utilisateurs` | À venir | — |

**Ordre décidé le 2026-12-08** (les numéros du tableau ne changent pas) : après Paratge, profils utilisateurs (3), application artiste (6), formules (4), Stripe (2), site vitrine (5), puis retouches et tests (7).

## Méthode

1. L'utilisateur fournit les documents du chantier en cours (Paratge : ajoutés à `docs/marque/sources-associe/RADAR-PARATGE/`, à côté des existants).
2. `/planifier-fonctionnalite <slug>` : lecture, questions, découpage en PR, fichier de suivi du chantier.
3. Une PR à la fois (`/demarrer-pr`, `/terminer-pr`).
4. Chantier terminé : état mis à jour ici, puis chantier suivant.

## Points en suspens
- Application artiste : enrichir l'espace équipe par lien secret (éventuellement installable, PWA) ; une application native est hors périmètre (`CLAUDE.md` §10). Compte personnel ou non (décision du 2026-10-28 : sans compte) ?
- Facture électronique (échéance 09/2027) : dans la v1 ou non ?
- Tests utilisateurs : en commencer dès maintenant plutôt qu'à la fin.

## Journal
- 2026-12-07 — Liste des chantiers donnée par l'utilisateur ; Paratge en premier, les autres un par un ensuite.
- 2026-12-07 — Paratge V0 terminé et fusionné (#478). Chantier suivant à choisir.
- 2026-12-08 — Ordre de la suite décidé ; prochain chantier : profils utilisateurs.
- 2026-12-08 — Profils utilisateurs terminé et fusionné (#481, #482). Prochain chantier : application artiste (`/planifier-fonctionnalite application-artiste`, documents à fournir).
- 2026-12-10 — Formules planifiées (`formules.md`) : « Tournée Connectée » devient « Collectif », qui contient Paratge ; signature électronique « à venir ».

# Fonctionnalité : Retours de la recette du 10/12/2026

## Objectif
Corriger les chiffres d'une date et du Bord (un seul résultat, coût employeur inclus ; devis relié au prix ; reste à facturer distinct du reste à encaisser), mettre Paratge sous les yeux au moment où l'on fixe le prix, remettre de l'ordre dans les écrans (Budget avant Contrat, Devis en premier) et compléter Bòrd Artiste (« Ouvrir dans… », bandeaux de changements). Identifiants des tickets préfixés `R10-` dans les échanges si collision avec les recettes 1 et 2.

## Documents de référence
- docs/marque/sources-associe/Bòrd Pro — Recette n°2 (10 12 2026) tickets pour Gaëtan.md (source, tickets et maquettes)
- docs/fonctionnalites/paratge.md (formule, décisions du 07/12)
- docs/marque/sources-associe/RADAR-PARATGE/03-PARATGE-agent.md (formules, contre-proposition)
- docs/fonctionnalites/formules.md (`has_feature`, offre Collectif)
- docs/fonctionnalites/application-artiste.md (espace équipe, `/mon-espace/`)
- docs/fonctionnalites/abonnements.md (OFF-01, hors de ce plan)
- CLAUDE.md §6.1, §6.2, §10 ; DESIGN.md ; docs/marque/charte-graphique.md ; docs/technique/verification-visuelle.md

## Découpage en PR
- [x] PR 1 — Un seul résultat par date, avec le coût réel (DAT-08)
  - Objectif : le résultat d'une date compte le coût employeur (coût réel saisi s'il existe, sinon estimation brut × (1 + taux), marquée « estimation ») au lieu du cachet brut. Nouveau champ `GigMember.actual_employer_cost` (vide ou montant), saisi à la main d'après la fiche de paie dans une colonne « Coût réel » de l'écran Social, propriétaire seul ; jamais calculé (§10). Suppression de l'encadré sur les cachets comptés deux fois. Paratge, la fiche date et le Bord affichent le même chiffre.
  - Fichiers : apps/gigs/models.py (+ migration) ; apps/finance/services.py (`gig_balance`, `GigBalance`, assemblage Paratge) ; formulaire et gabarit de l'écran Social ; templates/gigs/_gig_figures.html, templates/finance/_body.html ; apps/finance/bord.py ; export des données.
  - Tests : date du 12/12 → résultat 700 € sur la fiche date, le Bord et Paratge ; coût réel prioritaire sur l'estimation ; date annulée ; gestionnaire (ni cachets ni coût réel, saisie refusée) ; montant négatif refusé ; isolation ; export.
  - Documents à relire : paratge.md (décision du 07/12 remplacée) ; CLAUDE.md §6.2 et §10.
  - Risques : migration `gigs` ; un seul endroit de calcul (`apps/finance/services.py`) ; données personnelles (coût d'une personne) réservées au propriétaire.
- [x] PR 2 — Devis, prix de la date et Bord (CTR-11, BRD-05, BRD-06)
  - Objectif : quand un devis est marqué accepté, proposer « Mettre à jour le prix de la date ? » : lignes « cession » → `Gig.price`, autres lignes → `Gig.extra_fees_amount`, trace dans `PriceChange` ; le devis n'est jamais modifié. Le prévu d'une date devient cession + frais. Bord et Accueil : deux lignes chacune dans une seule base (« Prévu HT / Facturé HT / Reste à facturer HT » et « Facturé TTC / Encaissé TTC / Reste à encaisser TTC ») ; les vignettes Reste à facturer et Reste à encaisser ouvrent la liste cliquable des dates concernées.
  - Fichiers : apps/documents (vue d'acceptation du devis, service) ; apps/gigs/services.py ; apps/finance/services.py, bord.py, dashboard.py ; templates/tenants/_bord_results.html, templates/core/home.html, gabarit de confirmation.
  - Tests : devis 1 500 + 200 accepté → cession 1 500, frais 200, reste à facturer 1 700 ; refus de la mise à jour → rien ne change ; chiffres 2026 de la recette (reste à facturer 1 050 €) ; avoirs ; dates annulées ; isolation des listes de dates ; gestionnaire.
  - Documents à relire : CLAUDE.md §6.2 (F-57, F-58) ; maquette 3 de la recette.
  - Risques : prévu, facturé et encaissé restent trois montants distincts ; pas de conversion HT des paiements.
- [x] PR 3 — Création d'une date : Paratge en direct (PAR-01, DAT-10, ORG-07)
  - Objectif : provision et marge remplaçables par spectacle (`Show.contingency_rate`, `Show.safety_rate`, vides = valeur de la structure). Panneau Paratge (feu, prix plancher, prix conseillé, solde estimé) à côté du prix dans l'étape « Quand et à quel prix ? », recalculé en HTMX (GET, rien n'est enregistré). Lieu habituel de l'organisateur présélectionné. Après la création, « Plus tard » en bouton principal (aucun envoi en un clic réflexe).
  - Fichiers : apps/catalog/models.py (+ migration), forms.py ; apps/finance/services.py ; apps/gigs/forms.py, views.py ; gabarits de l'assistant de création, templates/gigs/_offer_form_dialog.html.
  - Tests : 1 000 € puis 1 500 € → feu et solde différents ; valeur du spectacle prioritaire, repli sur la structure, bornes ; spectacle sans modèle (message, rien de faux) ; spectacle d'une autre structure refusé ; propriétaire seul ; lieu présélectionné ; bouton principal « Plus tard ».
  - Documents à relire : 03-PARATGE-agent.md §4 ; maquette 1 de la recette ; DESIGN.md.
  - Risques : migration `catalog` ; accessibilité de la zone mise à jour (`aria-live`) ; isolation du paramètre spectacle.
- [x] PR 4 — Le feu partout et l'ordre des volets (PAR-02, PAR-05, PAR-07, DAT-09)
  - Objectif : feu et solde estimé dans l'en-tête de la fiche date, à côté du prix, avec lien « Et si… » ; pastille de feu dans la liste des dates et sur l'Accueil. Feu visible dans toutes les offres ; chiffres détaillés et « Et si… » réservés à Collectif, remplacés ailleurs par une phrase et un lien vers l'offre. Volets dans l'ordre Budget, Contrats, Social, Régie (menu de la date et pastilles C/B/S/R compris).
  - Fichiers : templates/gigs/gig_detail.html et fragments ; vues et gabarits des listes de dates et de l'Accueil ; apps/radar (`PARATGE_READS`) ; apps/tenants/plans.py si besoin.
  - Tests : en Pilotage feu visible et détail absent, en Collectif tout visible ; nombre de requêtes stable sur les listes ; ordre des volets ; date annulée ; gestionnaire.
  - Documents à relire : maquette 2 de la recette ; formules.md (règle NAV-D5) ; docs/technique/verification-visuelle.md.
  - Risques : performance des listes ; état écrit en toutes lettres, jamais par la couleur seule.
- [x] PR 5 — Devis et factures (PAR-03, PAR-04, CTR-12, CTR-13)
  - Objectif : dans « Et si… », « Calculer » reste ; second bouton « Préparer une contre-proposition », seulement sur une date en option, seul à créer un devis brouillon (au prix choisi). Rappel discret sur un devis dont le total HT est sous le prix plancher, sans blocage (D5). « Devis et factures » : ordre Devis, Facture d'acompte, Facture de solde, Facture totale, bouton corail = prochaine étape logique. Un seul message « Le brouillon est créé. ».
  - Fichiers : apps/finance (vue « Et si… ») ; apps/documents/billing_views.py, services ; gabarits de la carte Paratge, du devis et de « Devis et factures ».
  - Tests : bouton présent sur une date en option, absent sur une date signée ; devis brouillon créé (POST, propriétaire seul) ; devis sous le plancher → message et émission possible ; ordre et bouton principal ; un seul message ; isolation.
  - Documents à relire : 03-PARATGE-agent.md (contre-proposition) ; CLAUDE.md §6.2.
  - Risques : aucune modification d'un prix ou d'un document sans action explicite ; numérotation inchangée (brouillon sans numéro).
- [x] PR 6 — Chiffres par spectacle (SPE-04)
  - Objectif : sur « Ma structure › Spectacles », par spectacle : nombre de dates, recette prévue et encaissée, cachets bruts, coût employeur, résultat (fonction de la PR 1) ; filtre par artiste.
  - Fichiers : apps/catalog/views.py ; apps/finance/services.py (agrégation) ; gabarit de la liste des spectacles.
  - Tests : totaux au centime ; filtre ; chiffres réservés au propriétaire ; isolation.
  - Documents à relire : CLAUDE.md §6.2 (F-58, arrondi d'affichage).
  - Risques : sens de « groupe / artiste » à préciser ; nombre de requêtes.
- [x] PR 7 — Bòrd Artiste : « Ouvrir dans… » et bandeaux de changements (ART-01, ART-04)
  - Objectif : liens « Ouvrir dans… » Waze, Apple Plans, OpenStreetMap et Google Maps avec l'adresse complète du lieu (et de l'hébergement), sur la feuille de route publique et dans l'espace équipe ; aucun calcul d'itinéraire. Nouveau modèle `ArtistNotice` (TenantOwnedModel : personne, date, type, créé le, lu le) créé à l'annulation d'une date, au changement d'horaire et au changement d'hébergement ; bandeau sur l'accueil de l'artiste jusqu'à fermeture. Mention de l'accord Google Maps dans CLAUDE.md (signalée avant).
  - Fichiers : templates/roadmaps/public.html, _body.html, gabarits de l'espace équipe et de `/mon-espace/` ; apps/tenants ou apps/roadmaps (modèle + migration, services) ; apps/gigs/services.py (annulation) ; export et suppression de compte ; CLAUDE.md.
  - Tests : adresse encodée dans chaque lien ; affichage à 375 px ; annulation → bandeau visible, fermeture → disparu ; un artiste ne ferme pas le bandeau d'un autre ; isolation et test de couverture ; accès par lien secret et par compte.
  - Documents à relire : application-artiste.md ; spécification Bòrd Artiste §2.1 ; CLAUDE.md §6.3 et §10.
  - Risques : migration ; sécurité des liens secrets ; Google Maps autorisé seulement comme simple lien.

## Décisions prises
- 2026-12-16 — Un seul résultat par date, coût employeur inclus ; abandonne la décision Paratge du 07/12 (« trois montants »).
- 2026-12-16 — Frais annexes distincts du prix de cession : réutiliser `Gig.extra_fees_amount`.
- 2026-12-16 — « Coût réel » saisi à la main par le propriétaire, par membre et par date (`GigMember`), jamais calculé ; le résultat prend le réel s'il est saisi, sinon l'estimation.
- 2026-12-16 — Feuille de route « Ouvrir dans… » : Waze, Apple Plans, OpenStreetMap et Google Maps (simple lien, accord explicite de l'utilisateur).
- 2026-12-16 — Provision et marge : valeur par défaut sur la structure, remplaçable par spectacle ; le taux de charges reste sur la structure.
- 2026-12-16 — « Et si… » garde « Calculer » ; « Contre-proposition » est un second bouton, seul à créer un devis brouillon.
- 2026-12-16 — Volet Social de l'artiste : écran « Mes cachets / Mes heures » existant ; jamais le coût employeur côté artiste.
- 2026-12-16 — Bord : deux lignes, chacune dans une seule base (HT pour prévu / reste à facturer, TTC pour facturé / encaissé / reste à encaisser).
- 2026-12-16 — Mise à jour du prix proposée quand le devis est marqué accepté (pas à l'émission).
- 2026-12-16 — Bòrd Artiste : ART-01 et ART-04 dans ce plan ; ART-03 dans un chantier séparé.
- 2026-12-16 — Plan regroupé en 7 PR (au lieu de 14).
- 2026-12-16 — PR 1 : un coût réel saisi à 0 € remplace l'estimation ; les coûts réels sont exportés dans `dates.csv` (propriétaire seul) ; la Navette (PDF, CSV) ne change pas.
- 2026-12-16 — PR 1 : « même chiffre » vaut pour la fiche date et le Bord ; Paratge garde sa provision et son amortissement (même coût d'équipe, écart expliqué sur la carte).

- 2026-12-16 — PR 2 : « Encaissé » et « Reste à encaisser » (activité, Accueil) portent sur les dates affichées ; l'Accueil ne prévoit plus les options ; les factures « totale » et « solde » proposent une ligne de frais annexes, l'acompte reste sur la cession ; « Ma trésorerie » dit qu'elle est hors cachets.
- 2026-12-16 — PR 3 : le lieu habituel n'est présélectionné que s'il n'y en a qu'un ; le panneau Paratge de la création reste réservé à Collectif (le feu pour toutes les offres arrive en PR 4) ; provision et marge du spectacle saisies en %, vides = repères de la structure ; la création d'une date refuse un prix négatif, 0 € reste accepté.
- 2026-12-16 — PR 4 : le solde estimé est un chiffre détaillé, réservé à Collectif ; hors Collectif, seul le feu (fiche, listes, Accueil, création d'une date). Le feu reste réservé au propriétaire ; aucun pour une date annulée, gratuite ou à 0 € ; « non calculé » seulement dans l'en-tête de la fiche. L'ordre Budget, Contrats s'applique aussi au Bord ; le contrat bloquant reste en tête de « À faire ».
- 2026-12-16 — PR 5 : la contre-proposition est au prix saisi dans « Autre prix », sinon au prix conseillé s'il dépasse le prix de la date, sinon au prix de la date (montant écrit sur le bouton) ; le rappel du prix plancher compare le total HT du devis et reste réservé au propriétaire en Collectif ; bouton corail de « Devis et factures » = prochaine étape (devis, acompte ou totale, solde) ; « Prix prévu (HT) » y inclut les frais annexes.
- 2026-12-16 — PR 6 : filtre sur « nom du groupe / de l'artiste » du spectacle ; chiffres sur tout l'historique, dans un second tableau réservé au propriétaire, visibles dans toutes les offres.
- 2026-12-16 — PR 7 : un seul bandeau non lu par date et par type, même pendant la préparation de la feuille de route ; les horaires sont tous les créneaux du programme ; une date passée ne prévient personne ; une réactivation retire le bandeau « Date annulée » non lu.
- 2026-12-16 — PR 7 : les bandeaux ne sont pas dans l'export des données (notifications temporaires, supprimées avec la date, la personne ou la structure) ; simples liens « Ouvrir dans… » ajoutés à CLAUDE.md §10.

## Points en suspens
- PR 7 : les quatre liens « Ouvrir dans… » sont à essayer sur un vrai téléphone ; un lieu sans rue ouvre la carte sur la ville seule.
- PR 7 : aucun e-mail n'est envoyé, l'artiste voit le changement en ouvrant son espace.
- PR 5 : des frais annexes dans un devis peuvent le faire passer au-dessus du plancher alors que la cession seule est en dessous.
- PR 5 : chaque clic sur « contre-proposition » crée un nouveau devis brouillon.
- PR 4 : les dates passées ont un feu calculé avec les repères actuels.
- PR 3 : le « prix indicatif » d'un spectacle accepte encore un montant négatif (refusé ensuite à la création de la date).
- PR 2 : une facture émise sur une date annulée compte dans « Facturé » sur le Bord, pas sur l'Accueil ; impayée et sans avoir, la ligne TTC du Bord ne tombe pas juste.
- PR 2 : après un avoir partiel, « Reste à encaisser » (par date) peut différer de « Factures à encaisser » (par facture, non nette des avoirs).
- PR 2 : « frais de ces dates » (dépenses, Bord) et « frais annexes » (facturés) peuvent se confondre ; renommer le premier en « dépenses » ?
- PR 1 : une ancienne dépense « Cachets » qui double l'équipe est comptée deux fois, sans avertissement depuis le retrait de l'encadré.
- OFF-01 (Stripe et plafonds Découverte) : suivi dans docs/fonctionnalites/abonnements.md.
- CTR-14 (mention d'exonération de TVA selon le régime) : à valider par le juriste (tâche bp14).
- PAR-06 (libellé ou formule du « prix conseillé ») : décision de Jeff.
- ART-02 (récapitulatif mensuel, jauge 507 h) : vérifier avec Jeff ; PR seulement s'il veut un récap mensuel.
- ART-03 (vue mois et abonnement agenda secret) : chantier séparé.
- PR 6 : le résultat compte les coûts des dates en option et pas encore payées, il peut donc être négatif avant l'encaissement.
- PR 6 : en ordinateur étroit (1024 px), de très grands montants peuvent obliger à faire défiler le tableau pour voir « Résultat ».
- Retours de la recette n°3 (14/12, CTR-15, DAT-11, STR-10, PAR-08, FDR-05) : à planifier à part.

## Journal
- 2026-12-16 — Plan validé.
- 2026-12-16 — PR 1 faite (branche `feature/retours-recette-10-12-resultat-date`), migration `gigs/0019`.
- 2026-12-16 — PR 2 faite (branche `feature/retours-recette-10-12-devis-bord`), sans migration.
- 2026-12-16 — PR 3 faite (branche `feature/retours-recette-10-12-paratge-creation`), migration `catalog/0011`.
- 2026-12-16 — PR 4 faite (branche `feature/retours-recette-10-12-feu-volets`), sans migration.
- 2026-12-16 — PR 5 faite (branche `feature/retours-recette-10-12-devis-factures`), sans migration.
- 2026-12-16 — PR 6 faite (branche `feature/retours-recette-10-12-spectacles`), sans migration.
- 2026-12-16 — PR 7 faite (branche `feature/retours-recette-10-12-artiste`), migration `tenants/0028`. Toutes les PR du plan sont faites.
- 2026-12-16 — PR 7 fusionnée (#506). Livraison reportée : elle se fera avec les abonnements.

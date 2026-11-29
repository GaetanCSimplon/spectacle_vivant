# Fonctionnalité : Refonte de l'interface (UI)

## Objectif
Donner à toute l'application connectée une interface cohérente, lisible et à l'identité affirmée, après la refonte UX : nouveaux logos, composants communs (fond teinté, encadrés, trois niveaux de boutons, tableau unique, champs), puis chaque écran d'après des maquettes validées. Couleurs et polices inchangées ; le site vitrine (F-84) et les PDF (contrat, devis, facture) sont hors du chantier.

## Documents de référence
- PRODUCT.md (contexte produit pour le plugin `impeccable`)
- docs/produit/audit-ui-2026-11-29.md (audit des 4 pages, 23/40)
- docs/produit/sources-associees/Bord-Pro_Audit-UX-UI_2026-11-12.md
- docs/fonctionnalites/refonte-ux-audit.md
- docs/marque/charte-graphique.md (obsolète sauf couleurs et polices ; réécrite en PR 17)
- docs/produit/sources-associees/logos-11-29-2026/ (nouveaux logos SVG et PNG)
- .impeccable/mocks/ : fiche-date.html, mes-dates.html, social-du-mois.html, bord.html (maquettes validées)
- .impeccable/surfaces/templates-gigs-gig-detail-html.md (direction retenue pour la fiche date)
- docs/technique/verification-visuelle.md

## Découpage en PR
- [ ] PR 1 — Nouveaux logos
  - Objectif : remplacer les fichiers de `static/brand/` par le jeu du 29/11 (LOGO_BP1 → logo.svg, LOGO_BP_BLANC → logo-white.svg, ICON_CORAIL → icon.svg, ICON_BLEU → volet-contrats.svg, ICON_CORAIL → volet-budget.svg, ICON_OCEAN → volet-social.svg, ICON_PALE → volet-regie.svg, ICON_RADAR → radar.svg, GIMIC_* → gimic-*.svg) et régénérer les favicons et icônes d'app depuis icon.svg.
  - Fichiers : static/brand/*, templates/components/_sidebar.html, templates/components/_header.html, pages publiques qui affichent le logo.
  - Tests : apps/core/tests/test_brand_identity.py, test_brand_volets.py, test_brand_gimics.py ; vérification dans Chromium (fond blanc et fond nuit).
  - Documents à relire : charte-graphique.md §5 et §9.
  - Risques : viewBox et marges du logo blanc différentes (1759 × 462) ; ne jamais modifier les fichiers du graphiste.
- [ ] PR 2 — Composants communs
  - Objectif : fond de page teinté ; encadrés blancs ; trois niveaux de boutons (corail principal, contour nuit secondaire, bouton léger qui remplace les liens soulignés hors des phrases) ; plus de `btn-block` sur ordinateur ; tableau unique à colonnes fixes (en-tête gris clair, montants en mono alignés à droite) ; champs et cases à cocher stylés ; pastilles courtes ; onglets groupés et pastilles de filtre ; en-tête de page `components/_page_header.html` (fil d'Ariane, titre, actions) ; bouton retour stylé.
  - Fichiers : css/source.css, templates/components/, templates/base.html.
  - Tests : test_brand_contrast.py (nouveaux couples), rendu des composants, absence d'ombre floue (test existant).
  - Documents à relire : audit-ui-2026-11-29.md §3-4 ; maquettes ; verification-visuelle.md.
  - Risques : touche toutes les pages ; captures avant/après d'une dizaine d'écrans ; accessibilité (focus, cibles de 44 px et plus).
- [ ] PR 3 — Corrections simples
  - Objectif : le bouton Radar ne recouvre plus de contenu ; titre et menu « Social du mois » avec onglet actif ; « Autres actions » repérable (style `.fold`) ; montants en mono et au centime sur les écrans de détail (F-58) ; un seul titre pour une même date ; en-tête du volet Régie aligné sur les autres.
  - Fichiers : templates/radar/_widget.html, templates/tenants/social.html, templates/tenants/_tabs.html, templates/components/_sidebar.html, templates/gigs/gig_detail.html.
  - Tests : titre et onglet actif de Social, montants au centime, titre de date identique (fil d'Ariane, h1, onglet du navigateur).
  - Documents à relire : audit-ui-2026-11-29.md §4 ; CLAUDE.md §6.2.
  - Risques : faibles.
- [ ] PR 4 — Service « À faire pour cette date »
  - Objectif : une liste ordonnée de tâches tous volets confondus (le contrat bloquant d'abord), qui rassemble les règles Radar de la date et l'avancement des volets ; calculée à l'affichage, sans migration. Plan à présenter avant de coder.
  - Fichiers : apps/gigs/services.py (ou apps/gigs/todo.py), réutilisation de apps/radar/rules.py et gigs.services.date_progress.
  - Tests : ordre des tâches, date vide, date terminée, chaque volet, rôle `member`, isolation des tenants.
  - Documents à relire : docs/marque/sources-associe/RADAR-PARATGE/ (02 et 03) ; CLAUDE.md §6.2 (Radar ne modifie rien, aucune alerte ne bloque).
  - Risques : cohérence avec la page « Ce qui coince » et le bouton Radar ; une seule source de vérité pour les règles.
- [ ] PR 5 — Fiche date
  - Objectif : encadré d'en-tête nuit (pavé de date, titre, lieu, organisateur, prix, échéances, statut) avec la colonne d'avancement ; liste « À faire pour cette date » (remplace le bloc Radar de la page, le bandeau « À faire maintenant » et la frise) ; quatre tuiles de volet qui mènent aux sections (#contrats, #budget, #social, #regie) ; contacts ; volets refaits ; suivi réduit à « dernière étape / prochaine » ; « Clôturer la date » en bas.
  - Fichiers : templates/gigs/gig_detail.html, _date_gauge.html, _date_timeline.html, _volet_card_head.html, _volet_progress.html, _date_contacts.html, _date_documents.html.
  - Tests : rendu des blocs, ancres du menu de la date, 404 pour le tenant B, accès `member`.
  - Documents à relire : maquette fiche-date.html ; surface brief ; refonte-ux-audit.md (PR 5 et 6).
  - Risques : liens profonds existants (Radar, menu de la date, anciennes URL de la checklist).
- [ ] PR 6 — Cachets de l'équipe en un seul enregistrement
  - Objectif : tableau de l'équipe de la date (personne, cachets, heures, brut, état de la fiche) avec un seul bouton « Enregistrer les cachets ». Plan à présenter avant de coder.
  - Fichiers : vue et formulaire du volet Social de la date (apps/gigs), templates/gigs/_team.html.
  - Tests : validation ligne par ligne ; une erreur n'enregistre rien ; montants au centime ; un `member` ne voit pas les cachets ; isolation des tenants.
  - Documents à relire : navette-sociale.md ; CLAUDE.md §6.1, §6.2.
  - Risques : fuite des cachets vers un `member` ; perte de saisie en cas d'erreur.
- [ ] PR 7 — Mes dates
  - Objectif : tableau à partir de 1024 px (date, spectacle et lieu, organisateur, statut, avancement C·B·S·R, alerte courte, cession, Ouvrir), cartes simplifiées en dessous ; pastilles de filtre visibles avec leur nombre ; bloc des montants nuit ; groupes « À venir », « Passées », « Annulées » titrés avec leur nombre.
  - Fichiers : templates/gigs/gig_list.html, _gig_row.html, _gig_results.html, _gig_figures.html, vue de la liste (apps/gigs/views.py).
  - Tests : nombres des pastilles justes avec les filtres ; compteur = lignes affichées ; isolation des tenants.
  - Documents à relire : maquette mes-dates.html ; refonte-ux-audit.md PR 1.
  - Risques : un volet terminé ne doit pas être identifié par la seule couleur (lettre toujours visible).
- [ ] PR 8 — Social du mois
  - Objectif : bloc de chiffres en océan avec « État du mois » (transmis, paie faite, un enregistrement) ; bandeau récapitulatif des points à compléter ; tableaux communs alignés d'un spectacle à l'autre ; colonne « Fiche » courte (« 3 infos manquent ») avec bouton « Compléter » et détail accessible ; exports regroupés.
  - Fichiers : templates/tenants/social.html, _social_month.html, apps/tenants/views.py (SocialView).
  - Tests : libellé court et détail des champs manquants accessibles ; page réservée au propriétaire ; exports inchangés.
  - Documents à relire : maquette social-du-mois.html ; navette-sociale.md ; CLAUDE.md §6.3 (données personnelles).
  - Risques : n° de sécurité sociale jamais affiché hors de l'export choisi.
- [ ] PR 9 — Bòrd
  - Objectif : quatre tuiles de volet de même hauteur ; « Ce que rapportent mes dates » en grille avec le graphique ; colonne « À traiter maintenant », « Dépenses à valider », « À rembourser aux membres » ; sections repliables regroupées ; « Opérations récentes » sur toute la largeur avec étiquettes de pièces et menu « ⋯ » (annuler, rétablir la date).
  - Fichiers : templates/tenants/bord.html, _bord_results.html, _bord_status.html, _bord_total_balance.html, _bord_documents.html.
  - Tests : chiffres issus de la fonction unique (apps/finance/services.py) ; actions du menu toujours fonctionnelles ; isolation des tenants.
  - Documents à relire : maquette bord.html ; docs/produit/indicateurs-bord.md.
  - Risques : chiffres déjà vérifiés en recette ; ne pas fusionner prévu, facturé et encaissé (F-57).
- [ ] PR 10 — Maquettes des autres écrans
  - Objectif : maquettes (sans code) de tous les écrans restants, à valider avant les PR 11 à 16 : Accueil, calendrier, annuaire (organisateurs, lieux, contacts), spectacles, Ma structure et Équipe, documents (contrat, devis, factures, avoirs), paiements et dépenses, éditeur de feuille de route, formulaires et assistants, pages publiques à 375 px.
  - Fichiers : .impeccable/mocks/ ; décisions consignées dans ce fichier.
  - Tests : aucun (pas de code).
  - Documents à relire : PRODUCT.md ; maquettes validées ; audit-ui-2026-11-29.md.
  - Risques : aucun ; garder le même système de composants.
- [ ] PR 11 — Accueil et calendrier
  - Objectif : appliquer la maquette validée.
  - Fichiers : templates/core/ (accueil), templates/gigs/gig_calendar.html.
  - Tests : rendu, chiffres de l'accueil inchangés, isolation.
  - Documents à relire : maquettes PR 10.
  - Risques : statut du calendrier jamais indiqué par la seule couleur.
- [ ] PR 12 — Annuaire et spectacles
  - Objectif : appliquer les maquettes validées aux organisateurs, lieux, contacts et spectacles (listes et fiches).
  - Fichiers : templates/addressbook/, templates/catalog/.
  - Tests : rendu, filtres, isolation.
  - Documents à relire : maquettes PR 10 ; charte (code couleur de l'annuaire).
  - Risques : faibles.
- [ ] PR 13 — Ma structure et Équipe
  - Objectif : appliquer les maquettes validées aux paramètres de la structure, à l'équipe et à la fiche d'une personne.
  - Fichiers : templates/tenants/ (settings, structure_base, person_list, person_detail, person_form, account).
  - Tests : rendu, données personnelles visibles du seul propriétaire, isolation.
  - Documents à relire : maquettes PR 10 ; CLAUDE.md §6.3.
  - Risques : adresse et n° GUSO réservés au propriétaire.
- [ ] PR 14 — Documents, paiements et dépenses, éditeur de feuille de route
  - Objectif : appliquer les maquettes validées aux écrans du contrat, des devis, factures et avoirs, des paiements et dépenses, et de l'éditeur de feuille de route.
  - Fichiers : templates/documents/, templates/finance/, templates/roadmaps/.
  - Tests : rendu ; facture émise et contrat signé toujours figés (aucune action de modification) ; isolation.
  - Documents à relire : maquettes PR 10 ; CLAUDE.md §6.2.
  - Risques : ne pas toucher aux PDF ni à la logique d'émission.
- [ ] PR 15 — Formulaires et assistants
  - Objectif : appliquer les composants et la maquette aux formulaires de création et de modification et à l'assistant de création d'une date.
  - Fichiers : templates/gigs/wizard/, templates/components/_sectioned_form.html, _field_p.html, formulaires des apps.
  - Tests : validation inchangée, messages d'erreur visibles, isolation des choix (FK limitées au tenant).
  - Documents à relire : maquettes PR 10.
  - Risques : régression de validation ; accessibilité des erreurs.
- [ ] PR 16 — Pages publiques à 375 px
  - Objectif : appliquer les maquettes validées à la feuille de route publique, aux formulaires envoyés à l'organisateur, à l'espace de l'équipe, à la connexion, l'inscription et l'invitation, et aux pages d'erreur ; cocher la revue à 375 px de la charte.
  - Fichiers : templates/public/, templates/roadmaps/ (public), templates/account/, templates/allauth/, templates/403.html, 404.html, 500.html, templates/tenants/team_space*.html.
  - Tests : rendu à 375 px dans Chromium, liens secrets inchangés (expiration, usage unique), aucune donnée financière sur un lien partagé.
  - Documents à relire : maquettes PR 10 ; CLAUDE.md §6.3.
  - Risques : sécurité des liens secrets ; lisibilité sur téléphone.
- [ ] PR 17 — Système de design et charte
  - Objectif : rédiger DESIGN.md d'après le code livré (documenteur `impeccable`), réécrire docs/marque/charte-graphique.md, mettre à jour docs/produit/feuille-de-route.md et CLAUDE.md §11 (avec accord).
  - Fichiers : DESIGN.md, .impeccable/design.json, docs/marque/charte-graphique.md, docs/produit/feuille-de-route.md.
  - Tests : test_brand_*.py toujours verts.
  - Documents à relire : ce fichier ; audit-ui-2026-11-29.md.
  - Risques : aucun.

## Décisions prises
- 2026-11-29 — Couleurs et polices inchangées ; seuls les logos changent (jeu du 29/11, SVG fournis). ICON_BLEU = icône nuit.
- 2026-11-29 — Fiche date : organisation « en-tête + liste À faire + tuiles de volet », ton affirmé, en-tête en encadré normal (pas de forme de billet).
- 2026-11-29 — Largeur maximale du contenu : 1280 px, centrée.
- 2026-11-29 — Trois niveaux de boutons ; les liens soulignés deviennent des boutons légers, sauf à l'intérieur d'une phrase.
- 2026-11-29 — Périmètre : toute l'application connectée et les pages publiques ; le site vitrine (F-84) et les PDF restent hors du chantier.
- 2026-11-29 — Une seule liste « À faire pour cette date » remplace le bloc Radar de la fiche date, le bandeau « À faire maintenant » et la frise ; le bouton Radar et la page « Ce qui coince » restent.
- 2026-11-29 — Mes dates : tableau à partir de 1024 px, cartes en dessous.
- 2026-11-29 — Cachets de l'équipe : un seul bouton « Enregistrer les cachets » pour toute l'équipe de la date.
- 2026-11-29 — Le menu « Social » devient « Social du mois ».

## Points en suspens
- Tableau Mes dates à faire valider aussi par l'associé (changement d'usage).
- Icônes Social et Régie du jeu du 29/11 : confirmer qu'elles sont validées par l'associé (elles étaient « à valider » en v1.3).
- Dossier `.impeccable/live/` créé par le plugin pendant l'audit : à supprimer.
- `.impeccable/` : décider quels fichiers commiter (PRODUCT.md, surfaces/, design.json) et lesquels ignorer (mocks/, critique/).

## Journal
- 2026-11-29 — Audit `impeccable` (23/40) et maquettes des 4 pages validées.
- 2026-11-29 — Plan validé.

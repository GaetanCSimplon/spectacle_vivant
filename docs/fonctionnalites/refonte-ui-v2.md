# Fonctionnalité : Refonte de l'interface, deuxième passe (écrans rudimentaires)

## Objectif
Remettre au niveau du système de design (`DESIGN.md`) les écrans livrés depuis la première refonte et restés rudimentaires, d'après l'inventaire visuel du 2026-12-18 (Chromium, données de démo) : Radar, Encyclopédie sur téléphone, page Contrat pendant une signature, « À faire » et Paratge, « Compte et offre », « Accès ». Présentation seulement : aucun modèle, aucune migration, aucune nouvelle fonction.

## Documents de référence
- DESIGN.md (système de design, règle du corail unique)
- docs/marque/charte-graphique.md
- docs/fonctionnalites/refonte-ui.md (première refonte, méthode des maquettes)
- docs/technique/verification-visuelle.md (captures Chromium)
- docs/marque/sources-associe/RADAR-PARATGE/ (02 et 03 font foi)
- docs/fonctionnalites/signature-electronique.md
- docs/fonctionnalites/abonnements.md et docs/fonctionnalites/formules.md
- docs/fonctionnalites/encyclopedie-du-bord.md
- CLAUDE.md (§6.2 formule unique et « estimation », §6.3 pages publiques)

## Découpage en PR
- [x] PR 1 — Radar : page « Ce qui coince » et modale
  - Objectif : maquette `.impeccable/mocks/radar.html` validée avant le code. Page : carte « Ma structure » en tête, puis une carte par date dans l'ordre chronologique (titre : organisateur et date, lien vers la date) ; chaque alerte en message court (`short_message`) avec sa pastille d'importance ; « Pourquoi cette alerte ? » en lien discret ; un seul bouton corail (premier « Corriger » de la première alerte importante) ; bandeau « N importants · N à corriger · sur N dates ». Modale : même présentation, bouton « Fermer » de taille normale. Texte de RAD-22 réécrit avec un accord juste (« l'heure des balances est après celle du concert »).
  - Fichiers : templates/radar/radar.html, templates/radar/_panel.html, apps/radar/views.py (regroupement), apps/radar/rules.py (texte de RAD-22), .impeccable/mocks/radar.html.
  - Tests : ordre des groupes (structure puis dates chronologiques) ; message sans préfixe dans une carte de date ; un seul `btn-primary` ; texte de RAD-22 ; état vide ; rôle `member` ; tests d'isolation Radar existants toujours verts.
  - Documents à relire : DESIGN.md ; RADAR-PARATGE 02 et 03 ; verification-visuelle.md.
  - Risques : faibles ; captures à 1440 et 375 px (modale).
- [x] PR 2 — Encyclopédie sur téléphone
  - Objectif : les tableaux de `.help-content` défilent dans leur cadre au lieu d'être coupés ; en haut des fiches, logo + « Sommaire » + « Me connecter » ou « Retour à l'application ».
  - Fichiers : css/source.css, templates/help/page.html, éventuellement apps/core/help.py (envelopper les tableaux au rendu).
  - Tests : tableau enveloppé dans le HTML rendu ; test des ancres toujours vert ; Chromium à 375 px (aucune colonne coupée, pas de défilement de la page entière).
  - Documents à relire : encyclopedie-du-bord.md ; CLAUDE.md §6.3 (pages d'aide publiques, sans donnée).
  - Risques : page publique sans connexion : rien sur la structure ne doit y apparaître.
- [x] PR 3 — Page Contrat pendant une signature
  - Objectif : demande en cours → « Générer une nouvelle version » n'est plus corail (inactif, avec « Annulez la demande de signature pour générer une nouvelle version »), bloc « Envoyer à l'organisateur » masqué, « Relancer » devient l'action principale. Page publique de signature : espaces insécables dans « « Bon pour accord » ».
  - Fichiers : templates/documents/contract_history.html, templates/documents/signature/_send_form.html, gabarit public de signature (templates/documents/signature/).
  - Tests : avec demande en cours (pas de corail sur Générer, bloc d'envoi absent, Relancer principal) ; sans demande (inchangé).
  - Documents à relire : signature-electronique.md ; spec-signature-electronique-DEV.md.
  - Risques : n'agir que sur l'affichage (le blocage serveur existe déjà) ; ne masquer aucune action qui doit rester possible.
- [x] PR 4 — Date : « À faire » et bloc Paratge
  - Objectif : les tâches issues de Radar utilisent le message court ; le bloc Paratge prend la forme d'un volet (chiffres s'ils sont calculés, sinon ce qui manque et un seul lien pour compléter).
  - Fichiers : apps/gigs/todo.py, templates/gigs/_date_todo.html, gabarit du bloc Paratge de la date.
  - Tests : titre de tâche sans préfixe ; bloc Paratge calculé et non calculé ; bloc absent pour le gestionnaire.
  - Documents à relire : paratge.md ; RADAR-PARATGE 03.
  - Risques : Paratge reste réservé au propriétaire.
- [x] PR 5 — « Ma structure › Paratge » avec exemple chiffré
  - Objectif : sous les trois repères, un exemple « Pour un cachet de 200 € brut : prix plancher ≈ …, prix conseillé ≈ … », marqué « estimation », calculé par la fonction unique de apps/finance/services.py ; rien n'est enregistré ; le bouton « Enregistrer » rattaché au formulaire.
  - Fichiers : vue Paratge de apps/tenants, templates/tenants/paratge.html.
  - Tests : l'exemple égale le résultat du service ; mention « estimation » ; réservé au propriétaire.
  - Documents à relire : paratge.md ; CLAUDE.md §6.2.
  - Risques : ne jamais recopier la formule ; montant toujours marqué estimation.
- [x] PR 6 — « Compte et offre »
  - Objectif : bloc de synthèse nuit (formule et état) ; utilisation en jauges avec texte (« 8 / 10 dates à venir ») ; comparatif avec la colonne « Votre formule » mise en avant ; textes par état — Découverte : « Votre année gratuite se termine le {date}. Sans formule choisie à cette date, l'accès sera suspendu ; vos données restent conservées. » (corail : « Continuer vers le paiement ») ; payant : « Prochaine échéance le {date}. » (corail : « Gérer mon abonnement ») ; bloqué : encadré bordeaux « Votre abonnement est terminé. Vos données sont conservées : choisissez une formule pour reprendre. » (corail : « Continuer vers le paiement ») ; offerte : aucune action corail.
  - Fichiers : templates/tenants/account.html, éventuellement le contexte de la vue (jauges).
  - Tests : pour chacun des quatre états, le bon texte et au plus un `btn-primary` ; captures des quatre états.
  - Documents à relire : abonnements.md ; formules.md ; apps/tenants/plans.py.
  - Risques : aucun appel à Stripe ; formulaire de paiement inchangé côté serveur ; textes à faire relire par l'associé.
- [x] PR 7 — « Accès »
  - Objectif : un seul `.data-table` (personne, rôle en pastille, statut « invitation envoyée, valable jusqu'au… », action) ; filet épais corrigé.
  - Fichiers : templates/accounts/access.html.
  - Tests : invitation en attente affichée ; « Retirer » et « Annuler l'invitation » toujours présents.
  - Documents à relire : profils-utilisateurs.md.
  - Risques : faibles.
- [x] PR 8 — Encyclopédie : navigation et apparence
  - Objectif : maquette `.impeccable/mocks/aide.html` validée avant le code. Ordinateur : sommaire latéral des 11 fiches (fiche courante surlignée) et table des matières de la fiche (titres `h2`) ; téléphone : menu déroulant. Sommaire : cartes par thème au lieu du gros tableau. Apparence : en-tête nuit avec le titre de la fiche, encadrés « Piège » / « Astuce » (citations Markdown `> **Piège**` rendues par `help.py`), pastilles « Pilotage » / « Collectif », bleu de l'aide, jamais de corail. Recherche des titres (Alpine) : option, en dernier, à décider après la maquette.
  - Fichiers : templates/help/page.html, css/source.css, apps/core/help.py (table des matières, encadrés), éventuellement apps/core/aide/*.md (convention des encadrés), .impeccable/mocks/aide.html.
  - Tests : table des matières issue des `h2` ; encadré rendu pour une citation « Piège » ; fiche courante marquée `aria-current` ; test des ancres et page publique sans donnée de structure toujours verts ; Chromium à 1440 et 375 px.
  - Documents à relire : DESIGN.md (bleu réservé à l'aide) ; encyclopedie-du-bord.md ; charte-graphique.md.
  - Risques : page publique, aucune donnée sur la structure ; le texte reste corrigeable dans le Markdown seul.

Pour chaque PR : captures avant/après dans Chromium (1440 et 375 px), `pytest` et `ruff`.

## Décisions prises
- 2026-12-18 — Radar regroupé par date (carte « Ma structure » en tête, puis dates chronologiques) plutôt que par importance : on corrige date par date et la répétition disparaît.
- 2026-12-18 — Maquette HTML pour Radar seulement ; les autres écrans sont repris directement dans les gabarits, avec captures avant/après.
- 2026-12-18 — « Compte et offre » : textes et actions par état proposés par Claude (PR 6), à faire relire par l'associé.
- 2026-12-18 — « Ma structure › Paratge » : exemple chiffré accepté, calculé par le service unique, marqué « estimation ».
- 2026-12-18 — « Accès » : invitations en attente déjà affichées ; la PR 7 ne touche que la mise en forme.
- 2026-12-18 — PR 7 : les invitations en attente sont dans le même tableau que les accès actifs (rôle « Gestionnaire », statut en pastille `pill-warn`) ; cellules du tableau sans retour à la ligne (`whitespace-nowrap`), le cadre défile à 375 px.

- 2026-12-18 — Radar : boutons compacts `.btn-xs` (32 px, au-dessus du minimum de 24 px) pour les alertes, plutôt que les 44 px de `.btn-sm` ; « Pourquoi cette alerte ? » est un bouton clair avec chevron, pas un lien discret (demande de l'utilisateur).
- 2026-12-18 — Radar : dans la modale, le message n'est raccourci que pour une date précise ; la modale globale garde « Organisateur, date : » faute de carte par date.

- 2026-12-18 — PR 8 ajoutée à la demande de l'utilisateur (aide jugée impersonnelle, navigation rudimentaire) : maquette d'abord ; recherche des titres en option.
- 2026-12-18 — Encyclopédie : bleu nuit de l'aide, jamais de corail ; l'ambre du « Piège » est gardé car il signale un vrai risque (couleur d'état, pas décorative).
- 2026-12-18 — Encyclopédie : conventions Markdown `> **Piège** …` et `> **Astuce** …` pour les encadrés ; « (Pilotage) » et « (Collectif) » deviennent des pastilles ; le sommaire en cartes est repéré par l'en-tête « Fonctionnalité ».

- 2026-12-18 — Page Contrat : pendant une demande de signature, « Compléter le contrat », « Envoyer à l'organisateur » et « Marquer comme envoyé » sont masqués ; « Aperçu avant génération » et « Marquer comme signé » restent.

- 2026-12-18 — PR 4 : tâches « À faire » en message court (`short_message`, « Ma structure : » conservé) ; bloc Paratge en volet (bandeau nuit, chiffres à gauche, « Et si… » et frais à droite sur fond bleu clair) ; non calculé : ce qui manque et un seul lien « Compléter le spectacle » (fiche du spectacle).
- 2026-12-18 — PR 4, à la demande de l'utilisateur (bloc jugé trop sobre) : solde, plancher et conseillé en trois tuiles Archivo 800 (crème, bleu clair, nuit) via `tiles=True` de `_paratge_figures.html`, sans corail ni couleur d'état décorative.
- 2026-12-18 — PR 5 : exemple fixe à 200 € brut (un artiste, aucun autre frais), calculé avec les taux enregistrés par `paratge_example` (appelle `paratge()`) ; il change après « Enregistrer », pas pendant la saisie. Le bouton « Enregistrer » n'a pas changé : il était déjà dans le formulaire.

- 2026-12-18 — PR 6 : état de la page (`account_state` : bloqué, offerte, Découverte, payant) calculé dans la vue ; corail = « Continuer vers le paiement » (Découverte, bloqué), « Gérer mon abonnement » (payant, ou Découverte déjà liée à Stripe : alors le paiement reste secondaire) ; offerte : paiement en secondaire. Jauges en texte + barre (`widthratio`, plafonnée à 100 %) ; colonne « Votre formule » via `plan_index`.

- 2026-12-18 — PR 6, à la demande de l'utilisateur (pages sans volet trop ternes) : « Ce que vous utilisez » en bleu clair (`card-context`), « Exports et données » en crème (`card-cream`), pastille « Votre formule » en nuit. Règle générale pour les pages hors volet : non décidée (voir points en suspens).

## Points en suspens
- Encyclopédie : recherche des titres (option de la PR 8, non faite) ; libellé accessible des liens « 01 », « 02 » des cartes du sommaire ; capture de la page vue par un utilisateur connecté.
- Contrôler dans Chromium le bouton « Voir ce qui débloque » (Paratge, propriétaire) avec la nouvelle taille.
- Les boutons de 32 px de Radar s'écartent des 44 px du reste de l'application : à confirmer pour les autres PR.
- Relecture par l'associé des textes de « Compte et offre » (PR 6) ; captures « offerte » et « Découverte » à 1440 px non relues après la retouche de couleurs.
- Pages hors volet sans couleur (Ma structure, listes, fiches) : règle à écrire dans `DESIGN.md` (un bloc de synthèse par page : nuit, bleu clair ou crème selon son rôle ; corail et couleurs d'état inchangés), puis PR 9 ou après la PR 7.
- `test_tenant_coverage` échoue quand on ne lance pas la suite complète (comportement ancien, sans lien avec la PR).
- Aperçu du PDF sur la page publique de signature : blanc dans le Chromium de test, à vérifier sur un vrai téléphone (iPhone surtout).
- Espaces insécables : le libellé du formulaire Python `apps/documents/forms.py:321` (« Bon pour accord : je signe… ») garde des espaces normales ; captures Chromium de la PR 3 et page Contrat vue par un gestionnaire non vérifiées.
- PR 4 : captures Chromium (1440 et 375 px) non faites ; contraste du texte « estimation » sur la tuile nuit à contrôler ; « Modèle du spectacle » et « Mes repères » restent des boutons clairs (le plan disait liens).
- PR 5 : captures Chromium (1440 et 375 px) non faites ; exemple recalculé seulement après enregistrement.
- PR 7 : un `sr-only` en dernière colonne d'un tableau défilant exige `relative` sur le cadre, sinon la page déborde ; « Accès » vu par un gestionnaire non applicable (page réservée au propriétaire).
- Non inventoriés : « Mon espace » d'un artiste connecté, e-mails ; audit axe-core à refaire en fin de chantier.

## Journal
- 2026-12-18 — Inventaire visuel (Chromium, données de démo) puis plan validé.
- 2026-12-18 — PR 1 (Radar) terminée : regroupement par date, modale refaite, RAD-22 corrigé ; pytest apps/radar et ruff verts.
- 2026-12-18 — PR 2 (Encyclopédie sur téléphone) terminée : les tableaux défilaient déjà dans leur cadre, ajout d'une ombre de défilement et du `tabindex` ; barre « Sommaire » / « Me connecter » ou « Retour à l'application » ; pytest apps/core et ruff verts.
- 2026-12-18 — PR 8 (Encyclopédie : navigation et apparence) terminée d'après la maquette validée : menu des fiches et table des matières (repliés sur téléphone), bandeau nuit, encadrés Piège/Astuce, pastilles Pilotage/Collectif, sommaire en cartes ; recherche des titres non faite (option). Le lien « Retour au sommaire » est retiré des fiches (la barre du haut le remplace) ; les « Deux pièges » du sommaire deviennent deux encadrés.
- 2026-12-18 — PR 3 (Page Contrat pendant une signature) terminée : `signature_pending` dans le contexte, Relancer principal, Générer inactif avec explication, blocs d'envoi masqués, espaces insécables sur « Bon pour accord » ; pytest apps/documents et ruff verts.
- 2026-12-18 — PR 4 (Date : « À faire » et bloc Paratge) terminée : `todo.py`, `_paratge_card.html`, `_paratge_figures.html` (tuiles) ; pytest apps/gigs, radar, finance, catalog et ruff verts.
- 2026-12-18 — PR 5 (« Ma structure › Paratge » avec exemple chiffré) terminée : `paratge_example`, encadré bleu clair « estimation », test sur 305,26 € puis 300,00 € ; pytest apps/tenants, apps/finance et ruff verts ; captures Chromium non faites.
- 2026-12-18 — PR 6 (« Compte et offre ») terminée : synthèse nuit, jauges, comparatif en `.data-table` défilant à 375 px, textes par état ; captures Chromium des quatre états faites (1440 et 375 px) ; pytest apps/tenants et ruff verts.
- 2026-12-18 — PR 7 (« Accès ») terminée : un seul `.data-table` (personne, rôle en pastille, statut, action), invitations en attente dans le même tableau avec la pastille « Invitation envoyée, valable jusqu'au… » ; le filet épais venait du `divide-y` (noir par défaut), supprimé avec les listes ; `relative` sur le cadre défilant (le `sr-only` de la dernière colonne le faisait déborder à 375 px) ; captures Chromium 1440 et 375 px faites ; pytest apps/accounts, apps/tenants et ruff verts.

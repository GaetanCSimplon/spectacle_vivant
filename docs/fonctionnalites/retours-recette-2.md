# Fonctionnalité : Retours de la recette n°2

## Objectif
Corriger les défauts relevés pendant la recette n°2 de la production (`v2026-11-19`) et pendant la réunion avec l'associé du 2026-12-01 : sécurité de la déconnexion, montants des dates annulées et signataires du contrat. Rendre aussi la création du contrat moins bloquante, et ajouter les petites améliorations demandées (libellés, étapes cochées à la main, numéro de départ des factures, remboursement d'une date annulée).

## Documents de référence
- CLAUDE.md (§6.1 isolation, §6.2 documents financiers, §6.3 liens secrets)
- docs/produit/cahier-des-charges.md (F-04, F-36, F-52 à F-57, F-83)
- docs/produit/recette-2-guide-de-test.md (identifiants STR, ORG, CTR, DEV, FAC, BRD, SOC, RAD, GEN)
- docs/metier/sources-associees/03_specification_DEV_contrats_cession.md (niveaux BLOCAGE / AVERTISSEMENT, D1 à D9)
- docs/produit/specification-checklist-contractualisation.md
- docs/produit/specification-onglet-bord.md, docs/produit/indicateurs-bord.md
- docs/marque/charte-graphique.md, DESIGN.md
- Résultats de la recette : artefact « Bòrd Pro, guide de test de la recette n°2 » (résultats collés dans la conversation du 2026-12-01)

## Découpage en PR
- [x] PR 1 — Plus de page privée au retour arrière après déconnexion (GEN-01)
  - Objectif : après la déconnexion, le bouton « Précédent » du navigateur ne réaffiche plus une page privée. Les réponses des pages connectées partent avec `Cache-Control: no-store`, et la page déjà affichée n'est plus resservie depuis le cache.
  - Fichiers : `apps/core/middleware.py` (petit middleware ou ajout dans un middleware existant), `config/settings/base.py` (ordre des middlewares), tests dans `apps/core/tests/`.
  - Tests : une page connectée renvoie `no-store` ; les pages publiques (feuille de route, pages légales, connexion) gardent leur comportement ; après la déconnexion, une page privée redirige vers la connexion.
  - Documents à relire : CLAUDE.md §6.3.
  - Risques : authentification (plan à valider avant de coder) ; les PDF et fichiers statiques ne doivent pas être touchés (whitenoise) ; vérifier dans un vrai navigateur (Chromium via Playwright) que le retour arrière ne montre plus rien.

- [x] PR 2 — Montants des dates annulées (BRD-07, BRD-08 probable, réunion « Date annulée » et « Opérations récentes »)
  - Objectif : une date annulée ne compte plus de prévu, de signé ni de « à recevoir » nulle part. Ce qui a été réellement encaissé ou dépensé reste compté jusqu'au remboursement. Une date annulée sans aucun mouvement d'argent disparaît des « Opérations récentes ». Le Total du tableau devient cohérent avec les capsules du Bord.
  - Fichiers : `apps/finance/bord.py` (`operations`, `operations_total`, `expected_items`), éventuellement `apps/finance/dashboard.py`, `apps/finance/services.py` (`gig_balance`), `templates/tenants/_bord_results.html`, tests dans `apps/finance/tests/`.
  - Tests : date annulée sans argent absente du tableau ; avec un paiement, seul l'encaissé reste ; avec une dépense, la dépense reste ; Total égal à la somme des capsules ; isolation inchangée.
  - Documents à relire : cahier des charges F-36, F-57 ; specification-onglet-bord.md.
  - Risques : calculs d'argent (une seule fonction de calcul, CLAUDE.md §6.2) ; ne pas fusionner prévu, facturé et encaissé.

- [x] PR 3 — Signataire de la structure : le représentant légal par défaut (CTR-21, ORG-09, « Compléter contrat › Signature »)
  - Objectif : dans « Compléter le contrat », le signataire de la structure n'est plus demandé quand c'est le représentant légal de « Ma structure ». Un champ vide veut dire « le représentant légal », sans blocage ni confirmation à valider. Les champs ne servent que si quelqu'un d'autre signe.
  - Fichiers : `apps/documents/checks.py` (contrôles `PRODUCTEUR_SIGNATAIRE_MANQUANT`, `PRODUCTEUR_QUALITE_MANQUANTE`, confirmation `SIGNATAIRE_PRODUCTEUR`), `apps/documents/forms.py` (`ContractCompletionForm`), gabarit de complétion, `apps/documents/tests/`.
  - Tests : champ vide + représentant légal renseigné = aucun blocage et le PDF reprend le représentant ; représentant légal absent de « Ma structure » = un seul message clair ; autre signataire saisi = il apparaît dans le PDF.
  - Documents à relire : spécification du contrat (D1 à D9).
  - Risques : PDF du contrat (plan à valider) ; un contrat signé reste figé.

- [x] PR 4 — Signataire de l'organisateur : représentant légal ou autre personne habilitée (ORG-09, réunion « Organisateur › Modifier » et « Formulaire organisateur »)
  - Objectif : sur la fiche de l'organisateur et sur le formulaire envoyé à l'organisateur, le représentant légal (prénom, nom, fonction) est le signataire par défaut. Sinon, on saisit la personne habilitée à signer (prénom, nom, fonction). Plus de case ni de message de confirmation de l'habilitation : remplir le bloc suffit. Corrige le défaut « habilitation confirmée, mais le contrat demande de corriger ».
  - Fichiers : `apps/addressbook/models.py` (champs du signataire s'il diffère du représentant ; retrait de la confirmation), migration, `apps/addressbook/forms.py` (fiche et formulaire public), `apps/addressbook/services.py` (champs du formulaire public et de la relecture des réponses), `apps/documents/checks.py`, `apps/documents/services.py` (bloc organisateur du contrat), `templates/addressbook/`, `apps/tenants/data_export.py`, `apps/core/management/commands/seed_demo.py`, `apps/documents/factories.py`, tests.
  - Tests : représentant seul = signataire du contrat ; autre signataire = il prime dans le PDF ; formulaire public : les réponses restent vérifiées avant d'être appliquées ; isolation (organisateur de A introuvable pour B) ; migration des organisateurs existants sans perte.
  - Documents à relire : spécification du contrat (identité et signataire de l'organisateur) ; CLAUDE.md §6.3 (formulaire envoyé par lien secret).
  - Risques : **migration** et formulaire public (plan à valider) ; données existantes à reprendre sans rien perdre.

- [x] PR 5 — Contrat moins bloquant (CTR-13, ORG-11, STR-12, réunion « Compléter contrat »)
  - Objectif : passer en simples avertissements : contact administratif de l'organisateur, contact de production de la structure, modalités de facturation, intérieur ou plein air, et le détail du plein air (repli, procédure, référents). Le contrat affiche « À préciser » quand c'est vide. Les autres contrôles restent bloquants.
  - Fichiers : `apps/documents/checks.py`, `templates/documents/contracts/contract.html`, `apps/radar/rules.py` si RAD-10 reprend ces contrôles, `docs/metier/sources-associees/03_specification_DEV_contrats_cession.md` (note de mise à jour), tests.
  - Tests : chaque champ vide ne bloque plus et affiche « À préciser » ; un contrôle resté bloquant (SIRET, fiche technique) bloque toujours.
  - Documents à relire : spécification du contrat (tableau des niveaux, lignes 301, 333, 378).
  - Risques : PDF du contrat (plan à valider) ; le plein air protège en cas d'intempéries, d'où un avertissement visible.

- [x] PR 6 — « Génération impossible » plus lisible (CTR-16, RAD-51 probable)
  - Objectif : remplacer le grand bloc d'anomalies par un résumé court (« 3 informations à compléter ») et des rubriques repliables par thème (organisateur, structure, date, spectacle), au ton moins alarmant. L'aperçu reste toujours possible.
  - Fichiers : gabarit de la page du contrat dans `templates/documents/`, éventuellement le regroupement dans `apps/documents/checks.py`, tests de rendu.
  - Tests : les anomalies sont groupées par thème, chaque lien mène au bon écran, le compte est juste.
  - Documents à relire : DESIGN.md, charte (couleurs d'état jamais décoratives).
  - Risques : accessibilité (`<details>` natif, utilisable au clavier) ; vérifier le rendu dans un navigateur.

- [x] PR 7 — IBAN sur le contrat (CTR-24, réunion « Contrat »)
  - Objectif : le contrat affiche l'IBAN et le BIC de la structure quand ils sont renseignés. Ce n'est pas bloquant.
  - Fichiers : `apps/documents/services.py` (contexte du contrat), `templates/documents/contracts/contract.html`, note dans la spécification du contrat, tests.
  - Tests : IBAN présent = affiché ; absent = rien, sans blocage.
  - Documents à relire : spécification du contrat (§ RIB, ligne 245).
  - Risques : PDF (plan à valider) ; un contrat déjà signé garde son PDF figé.

- [x] PR A — Petits ajustements d'affichage (PR 8 et 14)
  - PR 8 — Libellés et petits ajustements (réunion « Bord » et « Accueil », BRD-09, STR-11, STR-13)
    - Objectif : « Ce que rapportent mes dates » devient « Mon chiffre d'affaires » (sous-titre « Ce que me rapportent mes dates ») ; « Argent reçu et à recevoir » devient « Ma trésorerie » (même sous-titre) ; « Solde de l'année » devient « Solde de trésorerie (prévisionnel) de l'année » ; filtre « Dépenses faites par » au-dessus du récapitulatif ; champ « catégories de licence » retiré de « Ma structure » ; n° de licence en saisie libre, non bloquant ; médiateur montré seulement pour un organisateur particulier, non bloquant.
    - Fichiers : `apps/finance/bord.py`, `templates/tenants/_bord_results.html`, `templates/gigs/_gig_figures.html`, gabarit de l'accueil, `apps/tenants/forms.py`, contrôles du médiateur dans `apps/documents/` et `apps/radar/rules.py`, tests qui citent ces libellés.
    - Tests : libellés mis à jour ; médiateur absent pour un organisateur professionnel ; licence vide non bloquante.
    - Documents à relire : indicateurs-bord.md, charte.
    - Risques : faibles ; le champ « catégories » reste en base (pas de migration), seulement retiré du formulaire et des documents.
  - PR 14 — Facture d'acompte à côté du contrat (CTR-19, CTR-23)
    - Objectif : sur la page du contrat, quand une facture d'acompte est émise, la proposer au téléchargement à côté du contrat, en second fichier. Le lien secret envoyé à l'organisateur ne change pas (un seul PDF).
    - Fichiers : gabarit de la page du contrat, vue du contrat dans `apps/documents/views.py`, tests.
    - Tests : lien affiché seulement s'il existe un acompte émis ; lien d'un autre tenant introuvable.
    - Documents à relire : CLAUDE.md §6.3.
    - Risques : faibles ; le PDF du contrat et son lien secret restent inchangés.

- [x] PR B — Étapes de la page d'une date (PR 9 et 10)
  - PR 9 — Page d'une date : devis dans le volet Budget, 4 étapes (DEV-04, réunion « Interface date » et « Volet budget »)
    - Objectif : le devis quitte le volet Contrat pour le volet Budget. Le volet Budget a 4 étapes : devis émis, devis validé, facture émise, facture payée. L'acceptation du devis devient visible depuis le volet. Vérifier l'emplacement des autres éléments.
    - Fichiers : `apps/gigs/services.py` (`date_progress`), `apps/gigs/checklist.py` (`VOLET_ITEMS`), `templates/gigs/gig_detail.html`, tests de `apps/gigs/tests/`.
    - Tests : les 4 étapes s'affichent dans l'ordre et se cochent d'après les données ; le volet Contrat ne montre plus le devis.
    - Documents à relire : specification-checklist-contractualisation.md, cahier des charges F-83.
    - Risques : faibles ; vérifier le rendu dans un navigateur.
  - PR 10 — Valider une étape à la main
    - Objectif : chaque étape automatique peut être marquée faite à la main (mention « fait à la main »), sauf les étapes d'argent (facture émise, acompte reçu, solde reçu, facture payée), qui restent automatiques. Cocher ne crée ni document ni paiement. Une étape banale ne retient plus l'avancement de la date.
    - Fichiers : `apps/gigs/checklist.py` (`AUTOMATIC_KEYS`, `set_item`, `checklist_sections`), `apps/gigs/services.py` (`date_progress` tient compte de la coche manuelle), `templates/gigs/_checklist_item.html`, `templates/gigs/_volet_steps.html`, tests.
    - Tests : une étape non financière cochée à la main compte comme faite ; une étape d'argent refuse la coche manuelle ; la coche est enregistrée avec son auteur ; isolation (B ne peut pas cocher une date de A : 404).
    - Documents à relire : specification-checklist-contractualisation.md, cahier des charges F-83 (à mettre à jour).
    - Risques : isolation (plan à valider) ; aucune migration attendue (les coches sont déjà stockées en JSON).

- [x] PR C — Artiste ou technicien, numéro de départ des factures (PR 11 et 12)
  - PR 11 — Artiste ou technicien au choix sur chaque date (SOC-04)
    - Objectif : dans le bloc Équipe d'une date, choisir si la personne travaille comme artiste (cachets) ou comme technicien (heures). La valeur par défaut vient de sa fiche. La Navette sociale utilise ce choix.
    - Fichiers : `apps/gigs/models.py` (`GigMember`), migration, formulaire et gabarit `templates/gigs/_team.html`, `apps/tenants/social.py`, tests de la Navette sociale.
    - Tests : défaut repris de la fiche ; changement enregistré ; calcul des heures (artiste = cachets × 12, technicien = heures saisies) ; isolation.
    - Documents à relire : docs/fonctionnalites/navette-sociale.md.
    - Risques : **migration** (plan à valider) ; données privées, réservées au propriétaire.
  - PR 12 — Numéro de départ des factures (FAC-03)
    - Objectif : dans « Ma structure », choisir le numéro de la première facture de l'année, seulement tant qu'aucune facture n'a été émise cette année-là. Pas de format libre.
    - Fichiers : `apps/documents/invoicing.py` (`next_document_number`), `apps/documents/models.py` (`DocumentSequence`, sans nouveau champ si possible), formulaire et vue de réglage, tests.
    - Tests : numéro de départ appliqué ; refusé après la première émission ; numérotation toujours sans trou et verrouillée (`select_for_update`) ; isolation par structure.
    - Documents à relire : cahier des charges F-52, RG-05.
    - Risques : numérotation légale ; plan à valider si un champ est ajouté.

- [x] PR D — Remboursement d'une date annulée (PR 13)
  - PR 13 — Remboursement d'une date annulée (réunion « Opérations récentes »)
    - Objectif : à l'annulation d'une date dont une facture est encaissée, proposer (sans l'imposer) de créer un avoir. Permettre ensuite de saisir le remboursement versé à l'organisateur, qui sort de l'encaissé et de la trésorerie.
    - Fichiers : `apps/finance/models.py` (remboursement, à définir : nouveau modèle ou paiement négatif lié à l'avoir), migration, `apps/finance/services.py`, `apps/finance/bord.py`, `apps/gigs/views.py` (`GigCancelView`, page de confirmation), gabarits, test d'isolation obligatoire, mise à jour du cahier des charges.
    - Tests : proposition d'avoir affichée seulement s'il y a de l'encaissé ; remboursement saisi = encaissé net réduit ; montants au centime ; isolation ; `test_tenant_coverage` vert.
    - Documents à relire : cahier des charges F-36, F-53, F-54, F-57.
    - Risques : **modèle, migration et argent** (plan à valider) ; la PR la plus délicate ; nouvelle fonctionnalité à inscrire au cahier des charges.


- [x] PR E — Contrat et facture (lot E, CTR-13, suites des PR 7 et FAC-07)
  - Sujet 15 — Frais supplémentaires en avertissement (CTR-13)
    - Objectif : `FRAIS_SANS_DESCRIPTION`, `FRAIS_SANS_MONTANT` et `FRAIS_NON_ACCEPTES` passent de blocage à avertissement ; le contrat affiche « À préciser » pour ce qui manque.
    - Fichiers : `apps/documents/checks.py` (vers la ligne 556, fonction des contrôles financiers), `templates/documents/contracts/contract.html`, `apps/radar/rules.py` si RAD-10 les compte, note dans `docs/metier/sources-associees/03_specification_DEV_contrats_cession.md`, tests de `apps/documents/tests/`.
    - Tests : chaque champ vide n'empêche plus la génération et affiche « À préciser » ; un contrôle resté bloquant (SIRET) bloque toujours.
  - Sujet 16 — IBAN modifié après la génération : contrat « à actualiser »
    - Objectif : comme pour un changement de prix, un contrat généré dont l'IBAN ou le BIC de la structure a changé est signalé « à actualiser ». Un contrat signé reste figé (aucun signal).
    - Fichiers : l'empreinte des données du contrat dans `apps/documents/` (chercher où le prix entre dans le signal « à actualiser »), tests.
    - Tests : IBAN changé = « à actualiser » ; contrat signé = rien ; IBAN inchangé = rien.
  - Sujet 17 — Aide du champ BIC
    - Objectif : remplacer « Affiché avec l'IBAN sur les contrats qui le demandent » par un texte juste (par exemple « Affiché avec l'IBAN sur vos contrats et vos factures »).
    - Fichiers : `apps/tenants/models.py`, migration `tenants` (texte d'aide seulement, aucune donnée touchée).
  - FAC-07 : rien à coder. Les conditions d'émission d'une facture (`invoicing.missing_issue_requirements` : adresse et SIRET de la structure, n° et taux de TVA si assujettie, adresse de facturation de l'organisateur) sont des mentions obligatoires et restent bloquantes.
  - Documents à relire : spécification du contrat (tableau des niveaux) ; CLAUDE.md §6.2.
  - Risques : **PDF du contrat et migration** (plan à valider avant de coder).

- [x] PR F — Bòrd et chiffres (lot F, BRD-10 et suites des PR C et D)
  - Sujet 18 — Tiroirs de détail sous les cartes du Bòrd (BRD-10)
    - Objectif : chaque carte (Contrats, Budget, Social, Régie) garde son grand chiffre et reçoit un tiroir `<details>` natif (clavier) qui rend le détail d'avant la refonte du 29/11 (commit `1719df1`, voir `git show 1719df1^:templates/tenants/_bord_results.html`) : Contrats = options, annulées, dates confirmées à compléter ; Budget = prévisionnel, signé, facturé (ou encaissé et à encaisser en trésorerie), options si confirmées, frais, reste prévu, reste réel, reste à encaisser, dont en retard ; Social et Régie = ce que les données donnent déjà, sans nouveau calcul. Les encadrés ne doivent pas grandir tant que le tiroir est fermé.
    - Fichiers : `templates/tenants/_bord_results.html`, éventuellement `css/source.css`, contexte de `apps/tenants/views.py` (`BordView`) si une valeur manque, `apps/tenants/tests/test_bord.py`.
    - Tests : chaque tiroir contient ses montants ; valeurs identiques à celles du tableau « Mon chiffre d'affaires » ; rendu vérifié dans Chromium à 1440 et 375 px.
  - Sujet 19 — Rappel « à annuler par un avoir » sur une date annulée
    - Objectif : le rappel de l'accueil ne s'affiche plus pour une facture qui a déjà un avoir émis (cas de l'acompte payé en partie puis crédité).
    - Fichiers : `apps/finance/dashboard.py` (`alerts`, boucle sur `_unpaid_invoices`), tests de `apps/finance/tests/test_cancelled_gig.py`.
  - Sujet 20 — Export CSV des factures d'une date annulée
    - Objectif : « Reste à payer » = 0 pour une facture d'une date annulée, comme à l'écran.
    - Fichiers : `apps/finance/exports.py` (`invoices_rows`), `apps/finance/tests/test_exports.py`.
  - Sujet 21 — Fiche d'une personne : dates en « Technicien »
    - Objectif : dans l'historique des dates de la fiche, une date où la personne est en « Technicien » montre ses heures, pas ses cachets.
    - Fichiers : vue et gabarit de la fiche d'une personne dans `apps/tenants/` et `templates/tenants/`, tests.
    - **Question à poser en début de PR** : le cachet d'une personne en « Technicien » reste compté dans les dépenses de la date (proposition : oui, c'est ce qu'on lui verse ; seule la Navette compte en heures).
  - Documents à relire : `docs/produit/indicateurs-bord.md`, `docs/produit/specification-onglet-bord.md`, DESIGN.md, charte ; `docs/fonctionnalites/navette-sociale.md`.
  - Risques : calculs d'argent (réutiliser les fonctions existantes, aucun nouveau calcul) ; données privées de l'équipe (propriétaire seulement). Aucune migration attendue.

- [x] PR G — Vérifications et guide de test (lot G, aucun code applicatif)
  - Sujet 22 — Guide de test de la recette n°2 à jour : ORG-10 (« À vérifier » ne bloque plus), STR-11 (plus de catégories de licence), et les comportements changés par les PR 1 à 7 et A à F. Fichier : `docs/produit/recette-2-guide-de-test.md`.
  - Sujet 23 — Contrôles à 375 px dans Chromium : page d'une date, « Ma structure », écran de la Navette (méthode : `docs/technique/verification-visuelle.md`).
  - Sujet 24 — PDF relus à l'œil : contrat avec « À préciser » (contacts, licence, frais), contrat avec IBAN, PDF de la Navette. Il faut un outil PDF → image (`pdftoppm` absent : essayer `poppler-utils` ou `pypdfium2` hors de `requirements/`) ; si impossible, le signaler.
  - Risques : aucun ; corriger dans ce lot seulement les défauts d'affichage trouvés, sinon les noter.

## Décisions prises
- 2026-12-01 — Ménage du dépôt : 146 branches fusionnées supprimées sur GitHub et en local, suppression automatique des branches après fusion activée. `feature/nav-fil-ariane` est gardée en local (commit `f97702e`, jamais poussé).
- 2026-12-01 — Date annulée : le prévu, le signé et le « à recevoir » sont retirés. L'encaissé et les dépenses réelles restent comptés jusqu'au remboursement. Une date annulée sans mouvement d'argent sort des « Opérations récentes ».
- 2026-12-01 — Date annulée encaissée : l'avoir est proposé, pas imposé (un acompte peut être conservé). Le remboursement se saisit.
- 2026-12-01 — L'IBAN revient sur le contrat (annule ce point de la spécification du 13/11).
- 2026-12-01 — Médiateur : montré seulement pour un organisateur particulier, non bloquant.
- 2026-12-01 — N° de licence : saisie libre et non bloquante, en attendant des exemples réels ; le champ « catégories » est retiré du formulaire.
- 2026-12-01 — Factures : numéro de départ réglable avant la première facture de l'année ; pas de format libre.
- 2026-12-01 — Facture d'acompte : second fichier proposé à côté du contrat dans l'application ; le lien secret envoyé à l'organisateur reste limité au seul contrat.
- 2026-12-01 — Étapes : on peut cocher à la main toute étape non financière ; les étapes de facture et de paiement restent automatiques.
- 2026-12-01 — Signataire : le représentant légal signe par défaut ; sinon on saisit la personne habilitée (prénom, nom, fonction). Plus de confirmation séparée de l'habilitation.
- 2026-12-01 — Contrat : contacts, modalités de facturation, intérieur ou plein air et détail du plein air deviennent de simples avertissements (« À préciser » dans le contrat).
- 2026-12-01 — Déconnexion (PR 1) : `no-store` sur toutes les réponses d'un utilisateur connecté, PDF et exports compris ; HTMX ne garde plus de copie des pages (`historyCacheSize: 0`), « Précédent » recharge depuis le serveur.
- 2026-12-01 — Date annulée (PR 2) : une facture émise restée impayée sort de tous les « à encaisser » ; l'accueil rappelle de l'annuler par un avoir. Le « facturé » reste compté tant qu'aucun avoir ne l'annule.
- 2026-12-01 — « Opérations récentes » (PR 2) : seules les dates confirmées ou signées ont un prévisionnel (les options affichent « – »), pour que le Total égale les capsules.
- 2026-12-01 — Signataire de la structure (PR 3) : un autre signataire doit avoir sa propre qualité, celle du représentant légal n'est jamais reprise pour lui. L'enregistrement n'est pas refusé, seule la génération définitive est bloquée.
- 2026-12-01 — Signataire de l'organisateur (PR 4) : un seul champ « prénom et nom » (pas de découpage) ; les noms déjà saisis deviennent le représentant légal ; les dates de confirmation d'habilitation sont effacées.
- 2026-12-01 — Contrat moins bloquant (PR 5) : les quatre champs de contact (nom et e-mail, des deux côtés) deviennent des avertissements ; Radar (RAD-10) ne compte plus aucun des champs assouplis ; les conditions financières du plein air laissées vides ne sont pas « À préciser » (l'article 9 s'applique).
- 2026-12-01 — Anomalies du contrat (PR 6) : une rubrique repliable par thème (structure, organisateur, date, spectacle), fermée sauf celle qui porte un bouton « Confirmer » ; une confirmation en attente reste comptée dans « à compléter » ; durée et nom du groupe renvoient à la fiche du spectacle, lieu incomplet à la fiche du lieu.
- 2026-12-01 — IBAN sur le contrat (PR 7) : sans IBAN, l'article 5 garde la phrase sur le relevé d'identité bancaire ; un changement d'IBAN après génération ne signale pas le contrat « à actualiser ». **Remplacé le 2026-12-02 (PR E, sujet 16)** : le signal est voulu.
- 2026-12-01 — Les PR 8 à 14 sont regroupées en 4 PR (A à D), avec un commit par ancienne PR : l'attente des tests dépassait le temps de travail. Écart accepté à « une petite PR par sujet » (CLAUDE.md §9). Les numéros 8 à 14 restent les repères de ce fichier.
- 2026-12-01 — Tests : pendant le travail, seulement les applications touchées ; la suite complète tourne au push (hook `pre-push`) puis en CI.
- 2026-12-01 — Accueil (PR A) : « Solde de trésorerie de l'année », sans « prévisionnel » : le montant est l'encaissé moins le dépensé. Un solde prévisionnel serait un nouveau calcul.
- 2026-12-01 — Les deux vues du Bord (PR A) portent le même sous-titre « Ce que me rapportent mes dates ».
- 2026-12-01 — Licence (PR A), structure et organisateur : numéro ou date de validité manquants = avertissement (« À préciser » si le numéro manque) ; catégories plus exigées. Licence expirée et dispense sans motif restent bloquantes. L'organisateur garde son champ « catégories ».
- 2026-12-01 — Médiateur (PR A) : rien à coder, il n'apparaît déjà que pour un particulier et ne bloque pas.
- 2026-12-01 — Budget (PR B) : les 4 lignes acompte / solde sont retirées de l'écran ; elles restent dans l'export des données.
- 2026-12-01 — Étapes (PR B) : une coche à la main compte dans l'avancement, « Mes dates » et « À faire », sans rien créer ni changer ailleurs ; les données priment (case « automatique ») ; auteur = dernière modification de la liste, pas par case ; la page se recharge après la coche d'une étape.

- 2026-12-01 — Emploi sur une date (PR C) : « selon la fiche » par défaut (champ vide), règle de calcul inchangée dans ce cas, y compris pour une personne artiste et technicienne. « Artiste » compte cachets × 12 seulement ; « Technicien » compte les heures saisies, ses cachets restent enregistrés mais sortent de la Navette.
- 2026-12-01 — Numéro de départ (PR C) : sans migration, on règle le compteur `DocumentSequence` de l'année sous le même verrou que l'émission ; format `F-AAAA-NNNN` inchangé.
- 2026-12-01 — Remboursement (PR D) : pas de nouveau modèle, un paiement négatif rattaché à l'avoir ; l'avoir est donc obligatoire avant de rembourser. Un paiement déjà remboursé ne peut être ni supprimé ni baissé en dessous du remboursé. Une erreur de remboursement se supprime puis se ressaisit.

- 2026-12-02 — Réponses aux points en suspens : CTR-18 fonctionne après nouvel essai ; RAD-50 et RAD-51, CTR-21, CTR-22, n° de licence et GEN-01 : rien à faire ; CTR-13 : oui, les frais supplémentaires deviennent des avertissements ; FAC-07 : pas d'exemple, rien à coder tant qu'aucun cas n'est remonté.
- 2026-12-02 — BRD-10 : retrouver le détail chiffré d'avant la refonte dans des tiroirs repliables sous chaque carte du Bòrd, sans grossir les encadrés.
- 2026-12-02 — Points de relecture professionnelle (licence, avoir avant remboursement, numérotation, plein air) et décisions de produit (signataire d'un particulier, « Contrat signé » coché à la main, date facturée sans devis) : laissés tels quels.
- 2026-12-02 — Pastille « à confirmer » (PR 6) : pas faite, aucune gêne signalée.
- 2026-12-02 — Les corrections restantes sont regroupées en trois lots (E, F, G), une PR par lot et un commit par sujet, pour éviter les petites PR.
- 2026-12-02 — Frais supplémentaires (PR E) : sans description, le contrat écrit « À préciser (montant) » ; sans montant (vide ou 0), « description (montant à préciser) » ; l'accord de l'organisateur n'est pas imprimé, il reste un avertissement à l'écran.
- 2026-12-02 — IBAN modifié (PR E) : un brouillon généré était déjà « à actualiser » (empreinte des données) ; un contrat envoyé est signalé par RAD-11, qui compare l'IBAN et le BIC avec ceux copiés dans la version ; rien pour un contrat signé ni pour une version écrite avant la PR 7. Sans migration.
- 2026-12-02 — Technicien (PR F) : le cachet d'une personne en « Technicien » reste compté dans les dépenses de la date ; seule la Navette (et la fiche de la personne) parle en heures.
- 2026-12-02 — Tiroirs du Bòrd (PR F) : Social montre les dépenses à valider et à rembourser de toutes les dates (dit dans le tiroir) ; Régie ne montre pas le nombre de prochaines dates (la liste est limitée à 5) ; « dates confirmées à compléter » reste une pastille hors du tiroir.

- 2026-12-02 — Vérifications (PR G) : à 375 px, aucun débordement ni erreur JS ; PDF relus avec `pypdfium2` installé hors dépôt. Seule remarque : dans le bloc Social de la page d'une date, le tableau d'équipe défile à l'horizontale (colonnes cachet et heures hors écran), écran conçu pour l'ordinateur, laissé tel quel.

## Points en suspens
### À reprendre en début de lot
- Aucun.

### À confirmer à la recette
- PR F : un tiroir ouvert agrandit toute la rangée des quatre cartes (hauteurs alignées) ; fermé, rien ne bouge.
- PR E : un contrat envoyé dont l'IBAN a changé ne montre « à actualiser » que par Radar (RAD-11), pas sur la page du contrat.
- BRD-08 (ligne « Total ») : corrigé par la PR 2, à faire confirmer.
- PR A : placement du filtre « Dépenses faites par » sous le bouton « Filtres ».
- PR A : « Reste prévu » (détail de l'accueil) n'a plus « Reste réel » en vis-à-vis ; la liste des dates garde « Ce que rapportent ces dates ».
- PR B : un « Contrat signé » coché à la main s'affiche comme signé sur la tuile et dans « Mes dates » (le contrat, le Bòrd et le « Suivi de la date » ne changent pas).
- PR B : une date facturée sans devis reste à 2/4 en Budget ; d'anciennes coches manuelles réapparaissent en « fait à la main ».
- PR 6 : le compte « à compléter » inclut les confirmations (pastille « à confirmer » si cela gêne).

### À la relecture professionnelle
- Assouplissement de la licence (spécification §12) ; sans numéro, une validité dépassée ne bloque pas.
- Remboursement à l'organisateur seulement après un avoir (PR D).
- Continuité de la numérotation avec les factures faites hors de Bòrd Pro (PR C).
- Contrat en plein air générable sans repli ni procédure d'intempéries (PR 5).

### Connus, laissés tels quels
- PR 3 : un contrat avec un nom de signataire sans qualité reste bloqué tant que la qualité manque.
- PR 4 : un organisateur particulier remplit un nom et une « qualité » de signataire.
- PR 4 : une autre personne saisie dans l'ancien bloc « Signataire du contrat » apparaît comme représentant légal (fiche à corriger à la main).
- PR D : la migration `finance/0005` ne peut plus être annulée une fois un remboursement saisi.

### Plus tard
- Envoi automatique de la facture d'acompte à l'organisateur (CTR-23), avec l'envoi du dossier par e-mail.
- FAC-07 : à rouvrir si un blocage d'émission de facture est retrouvé avec un exemple.

## Journal
- 2026-12-01 — Plan validé.
- 2026-12-01 — PR 1 codée (3046 tests, ruff propre).
- 2026-12-01 — PR 2 codée (3052 tests, ruff propre).
- 2026-12-01 — PR 3 codée (3055 tests, ruff propre), bloc « Signature » vérifié dans Chromium.
- 2026-12-01 — PR 4 codée (3057 tests, ruff propre), fiche et formulaires vérifiés dans Chromium.
- 2026-12-01 — PR 5 codée (3060 tests, ruff propre), texte du PDF relu.
- 2026-12-01 — PR 6 codée (3063 tests, ruff propre), page du contrat vérifiée dans Chromium à 1440 et 375 px.
- 2026-12-01 — PR 7 codée (3067 tests, ruff propre).
- 2026-12-01 — PR A codée (sujets 8 et 14), Bòrd, accueil et page du contrat vérifiés dans Chromium.
- 2026-12-01 — PR B codée (sujets 9 et 10), les quatre volets vérifiés dans Chromium à 1440 px.
- 2026-12-01 — PR C codée (sujets 11 et 12), bloc Équipe et « Devis et factures » vérifiés dans Chromium à 1440 px.
- 2026-12-01 — PR D codée (sujet 13, 3104 tests, ruff propre), « Annuler la date » et Budget vérifiés dans Chromium à 1440 et 375 px, « Ma trésorerie » à 1440 px.
- 2026-12-02 — Réponses aux points en suspens notées ; lots E, F et G planifiés (à démarrer par `/demarrer-pr retours-recette-2`).
- 2026-12-02 — PR E codée (sujets 15 à 17), tests de documents, radar, tenants et core verts, ruff propre ; rendu non vérifié dans Chromium (PDF relu au lot G).
- 2026-12-02 — PR F codée (sujets 18 à 21), tests de tenants, finance et gigs verts (1145), ruff propre ; cartes du Bòrd vérifiées dans Chromium à 1440 et 375 px (tiroirs fermés et ouverts), fiche d'une personne à 1440 et 375 px.
- 2026-12-02 — PR G faite (sujets 22 à 24, documentation seulement) : guide de test mis à jour, contrôles à 375 px et PDF relus ; dernière PR de la fonctionnalité.

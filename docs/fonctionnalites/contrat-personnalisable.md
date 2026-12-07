# Fonctionnalité : Contrat personnalisable (clauses et mentions libres)

## Objectif
Le contrat de cession reste un modèle unique (deux variantes de TVA). La structure peut y ajouter ses propres clauses, écrites dans un nouvel onglet « Contrat » de « Ma structure ». Le même principe, sous forme de mentions libres, s'applique aux devis et aux factures (acompte, solde, avoirs). Les articles obligatoires ne se modifient pas.

## Documents de référence
- docs/produit/cahier-des-charges.md (F-45, F-55, F-56, RG-08)
- docs/metier/sources-associees/03_specification_DEV_contrats_cession.md (§0 décisions D1 à D10, §1, §21)
- CLAUDE.md §6.1, §6.2, §7
- DESIGN.md

## Découpage en PR
- [x] PR 1 — Onglet « Contrat » et clauses de la structure (données et écran)
  - Objectif : nouvel onglet « Contrat » dans « Ma structure », visible du seul propriétaire, placé après « Fiche ». On y ajoute, modifie et supprime des clauses (titre + texte, 10 au maximum, dans l'ordre d'ajout), avec la phrase d'avertissement validée. Le PDF ne change pas encore.
  - Fichiers : `apps/documents/models.py` (`ContractClause(TenantOwnedModel)` : title, text, position), migration `documents`, `apps/tenants/views.py` / `urls.py` (`structure/contrat/`) / `forms.py` (formset lié au tenant), `templates/tenants/contract_clauses.html`, `templates/tenants/_structure_tabs.html`, `apps/tenants/data_export.py`, `apps/documents/factories.py`, cahier des charges (nouvelle F-xx), spécification 03 (D11), CLAUDE.md §11 (à signaler à l'utilisateur).
  - Tests : création, modification, suppression ; titre ou texte vide refusé ; 11e clause refusée ; membre non propriétaire = 403 ; isolation (B ne voit pas les clauses de A, 404 sur une modification) ; `test_tenant_coverage` ; présence dans l'export des données.
  - Documents à relire : CLAUDE.md §6.1, DESIGN.md, spécification 03 §0.
  - Risques : migration (nouvelle table) ; isolation du formset.
- [x] PR 2 — Clauses dans le PDF du contrat
  - Objectif : les clauses s'impriment en articles numérotés à la suite des articles obligatoires, dans les deux variantes, en prévisualisation et en génération. Un brouillon les reprend à sa prochaine génération ; un contrat signé garde son PDF figé. Aucun nouveau champ (le PDF enregistré de chaque version suffit).
  - Fichiers : `apps/documents/services.py` (`build_contract_context`), `templates/documents/contracts/contract.html`, tests.
  - Tests : aucune clause = PDF inchangé ; deux clauses = numérotées à la suite ; deux variantes ; modifier une clause après signature ne change pas le PDF signé ; contrat de B sans clauses de A.
  - Documents à relire : spécification 03 (§1, §21), CLAUDE.md §6.2.
  - Risques : PDF (plan à valider) ; coupure de page d'une clause longue, à vérifier dans le navigateur et dans le PDF.
- [x] PR 3 — Mentions libres des devis et des factures
  - Objectif : dans l'onglet « Documents », deux champs « Mention des devis » et « Mention des factures » (factures d'acompte, de solde et avoirs). La mention est copiée dans le document figé (`issuer_snapshot`) à l'émission, imprimée en bas du PDF sous les mentions légales et affichée à l'écran.
  - Fichiers : `apps/tenants/models.py` (`quote_note`, `invoice_note`), migration `tenants`, `apps/tenants/forms.py` et `views.py` (`message-templates`), `templates/tenants/message_templates.html`, `apps/documents/invoicing.py` (`build_issuer_snapshot`), `templates/documents/billing_pdf.html`, `templates/documents/document_detail.html`, `apps/tenants/data_export.py`, tests.
  - Tests : devis émis = mention des devis ; facture et avoir = mention des factures ; modifier la mention après émission ne change ni le document ni son PDF ; brouillon = mention du moment ; mention vide = rien d'affiché ; propriétaire seul ; isolation A/B.
  - Documents à relire : CLAUDE.md §6.2, F-55, F-56.
  - Risques : migration (deux champs vides par défaut) ; PDF (plan à valider) ; la mention ne remplace jamais les mentions légales de TVA.

## Décisions prises
- 2026-12-02 — Option A (clauses et mentions libres, pas de champs dynamiques) confirmée par l'associé : couvre l'essentiel du besoin, garde snapshot, facture immuable et contrat signé figé.
- 2026-12-02 — Les 4 modèles n'existent déjà plus (chantier contrat A à G, 2026-11-17) : un seul gabarit, deux variantes de TVA.
- 2026-12-02 — Onglet « Contrat » pour les clauses ; mentions des devis et factures dans l'onglet « Documents » existant.
- 2026-12-02 — Clauses = liste d'articles (titre + texte), 10 maximum, numérotés à la suite des articles obligatoires, sans réordonnancement.
- 2026-12-02 — Les clauses valent pour tous les contrats de la structure, sans retrait par contrat (ne recrée pas ce que D7 a supprimé).
- 2026-12-02 — Deux mentions : une pour les devis, une pour les factures (acompte, solde, avoirs).
- 2026-12-02 — Avertissement affiché : « Ces clauses s'ajoutent au contrat, elles ne peuvent pas remplacer ses articles obligatoires. Faites-les relire si elles engagent votre responsabilité. »
- 2026-12-02 — PR 1 : une fiche par clause (enregistrer / supprimer) plutôt qu'un formset : le tenant est posé côté serveur et une clause d'une autre structure donne 404.
- 2026-12-02 — La nouvelle exigence est F-95 (F-93 et F-94 étaient déjà pris) ; décision D11 ajoutée à la spécification 03.
- 2026-12-02 — PR 3 : les deux mentions sont figées ensemble dans `issuer_snapshot` ; le document choisit la sienne à l'affichage (`invoicing.document_note`). Les documents émis avant la PR n'ont pas la clé et n'impriment rien.
- 2026-12-02 — PR 3 : saisie sur la page « Documents » existante (formulaire `kind=notes`), 500 caractères au maximum par mention.

## Points en suspens
- Relecture professionnelle (juriste, comptable) : les clauses libres ne sont pas couvertes par la validation prévue en §21 de la spécification 03.
- À signaler : CLAUDE.md §11 à compléter par l'utilisateur (onglet « Contrat », aperçu, modèle `ContractClause`).
- Aperçu du contrat : vérifié à l'œil sans TVA seulement ; menu mobile non vérifié.
- Rendu visuel du PDF avec clauses (clause longue, coupure de page) vérifié seulement par extraction de texte : à regarder à l’œil.
- Rendu de la carte « Mentions » et du PDF avec mention non vérifié dans un navigateur.
- Réordonner les clauses, les retirer pour un seul contrat, mise en forme riche : écartés pour l'instant.

## Journal
- 2026-12-02 — Plan validé.
- 2026-12-02 — PR 1 terminée : modèle `ContractClause`, onglet « Contrat », export des données, 9 tests.
- 2026-12-02 — PR 2 terminée : clauses imprimées en articles 11 et suivants avant les signatures (6 tests ; clause de 5 000 caractères vérifiée sur 3 pages dans un vrai PDF).
- 2026-12-02 — PR 3 terminée : mentions des devis et des factures (`quote_note`, `invoice_note`), figées dans `issuer_snapshot`, imprimées sous les mentions légales, saisies dans l'onglet « Documents », ajoutées à l'export (4 + 4 tests). Rendu PDF à regarder à l'œil.
- 2026-12-07 — Ajout hors découpage : bouton « Aperçu du contrat » (PDF avec les données et clauses de la structure, organisateur et date fictifs, sans annexes, rien d’enregistré) ; icônes « Social » (deux silhouettes) et « Contacts » (carnet).
- 2026-12-07 — Aperçu et icônes fusionnés (#471) ; onglet « Contrat » vérifié dans Chromium à 1440 px.

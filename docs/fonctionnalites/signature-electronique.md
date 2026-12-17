# Fonctionnalité : Signature électronique intégrée (F-46)

## Objectif
Le propriétaire envoie le contrat de cession à signer depuis la fiche date, en le signant lui-même (« Bon pour accord »). L'organisateur signe par un lien secret et un code reçu par e-mail. Bòrd Pro garde un dossier de preuve, génère un certificat PDF, marque le contrat signé et envoie les deux PDF aux deux parties. Signature électronique simple (eIDAS art. 3.10), sans prestataire, formule Collectif.

## Documents de référence
- docs/produit/spec-signature-electronique-DEV.md (v2 du 17/12, fait foi)
- docs/produit/cahier-des-charges.md (F-43, F-44, F-46, §6.3)
- CLAUDE.md §6.1, §6.2, §6.3
- docs/fonctionnalites/profils-utilisateurs.md (propriétaire seul pour signer)
- docs/fonctionnalites/formules.md et abonnements.md (`has_feature`, `is_blocked`)
- DESIGN.md et docs/marque/charte-graphique.md (PR 2 et 4)

## Découpage en PR
- [x] PR 1 — Modèles, verrou et envoi (`feature/signature-models`)
  - Objectif : `SignatureRequest` et `SignatureEvent` (`TenantOwnedModel`), une migration `documents/00xx` additive ; `Contract.pending_signature` ; `generate_contract_pdf` et « Compléter le contrat » refusés pendant une demande `pending` ; services `send_for_signature`, `get_request_by_token`, `refresh_expiry`, `revoke` dans `apps/documents/services/signature.py` (ou `signature.py` à côté de `services.py`, à trancher au plan) ; `get_client_ip` dans `core`.
  - Fichiers : apps/documents/models.py, migrations, signature.py, services.py (verrou), admin.py (lecture seule), factories.py, apps/core (IP), tests.
  - Tests : isolation des deux modèles (et `test_tenant_coverage.py`) ; token en clair absent de la base ; SHA-256 calculé sur la version envoyée ; une seule demande `pending` par contrat et par rôle ; nouvelle version refusée pendant la demande, permise après `revoke` ; expiration à 30 jours calculée à l'affichage ; `SignatureEvent` : mise à jour et suppression refusées.
  - Documents à relire : spec §4, §5, §9.
  - Risques : migration (plan à valider avant de coder) ; isolation ; `on_delete` vers `ContractVersion` : PROTECT bloquerait la suppression en cascade d’une date ou du compte ; RESTRICT la laisse passer quand la demande part avec. À trancher au plan avec un test.
- [x] PR 2 — Page publique et code par e-mail (`feature/signature-public-page`)
  - Objectif : `signer/<token>/` (résumé, PDF intégré, formulaire), `document.pdf` servi après contrôle, `code/` et `valider/` en HTMX ; `send_otp` et `sign` (HMAC, 10 min, 5 essais, 5 envois, `select_for_update`, empreinte recontrôlée) ; limite de 20 POST par heure en comptant les événements ; 404 si structure bloquée ; e-mails d'invitation et de code (Brevo, français, jamais le code dans l'objet).
  - Fichiers : apps/documents/public_views.py, urls (publiques), signature.py, templates/documents/signature/*, templates d'e-mail.
  - Tests : parcours complet ; lien inconnu, annulé, expiré ; code faux 5 fois ; code expiré ; 6e envoi refusé ; case non cochée, nom vide ; PDF modifié après envoi ; deux signatures simultanées ; 429 ; structure bloquée ; en-têtes `noindex` et `no-referrer` ; rien de personnel envoyé à Sentry.
  - Documents à relire : spec §6.2, §7, §9 ; DESIGN.md.
  - Risques : sécurité (page sans connexion) ; lisibilité à 375 px (vérifier dans Chromium) ; délivrabilité des codes (SPF, DKIM, DMARC).
- [x] PR 3 — Certificat et finalisation (`feature/signature-certificate`)
  - Objectif : `finalize_if_complete` : certificat WeasyPrint (fichier séparé), SHA-256 stocké, `mark_contract_signed(gig)`, e-mail aux deux parties avec contrat et certificat joints ; lien en lecture seule 30 jours après signature.
  - Fichiers : signature.py, templates/documents/pdf/signature_certificate.html, e-mail de confirmation.
  - Tests : certificat généré une fois, empreinte du contrat citée, chronologie complète ; contrat et date passés en « signé » avec la version envoyée ; e-mail avec deux pièces jointes ; texte eIDAS présent.
  - Documents à relire : spec §8.
  - Risques : PDF (plan à valider avant de coder) ; texte du certificat à relire par le juriste (bp14).
- [x] PR 4 — Côté producteur (`feature/signature-producer-ui`)
  - Objectif : fonction `e_signature` dans `tenants/plans.py` (Collectif) ; onglet Contrat : « Envoyer pour signature » (modale HTMX, modale Radar avant), statut lisible, Relancer (1 par 24 h), Annuler, Télécharger le certificat ; vues propriétaire seulement ; mention « à l'étude » retirée de « Compte et offre ».
  - Fichiers : apps/documents/views.py, urls.py, forms.py, apps/tenants/plans.py, templates de l'onglet Contrat, apps/radar/rules.py (action).
  - Tests : isolation des vues connectées (404) ; gestionnaire 403 ; Pilotage et Découverte : bouton absent et POST refusé ; relance limitée ; annulation remet la nouvelle version possible.
  - Documents à relire : spec §6.1 ; DESIGN.md ; profils-utilisateurs.md.
  - Risques : droits (propriétaire, formule) ; corail réservé à l'action principale.
- [x] PR 5 — Durcissement et documentation (`feature/signature-hardening`)
  - Objectif : tests manquants de la spec §10, relecture sécurité, politique de confidentialité (finalité « preuve de signature »), rappel sur l'écran de suppression de compte, site vitrine si la signature y est annoncée, `docs/produit/feuille-de-route.md` et `CLAUDE.md` §11 à jour.
  - Fichiers : tests, templates légaux, écran de suppression de compte, docs.
  - Tests : suite complète ; `check --deploy`.
  - Documents à relire : spec §9, §10.
  - Risques : textes juridiques à valider avant la mise en production.

## Décisions prises
- 2026-12-17 — Fonctionnalité retenue (F-46) : signature simple sans prestataire ; `CLAUDE.md` §6.3 et cahier des charges mis à jour.
- 2026-12-17 — Pas de statut `awaiting_signature` : une demande `pending` bloque les nouvelles versions ; le Radar, la checklist et les filtres ne changent pas.
- 2026-12-17 — La demande pointe vers la `ContractVersion` envoyée, sans copie du PDF. 2026-12-17 (PR 1) : `RESTRICT` et non `PROTECT`, pour que la suppression d'une date ou d'une structure passe quand la demande part avec.
- 2026-12-17 — Adresse IP : dernière valeur de `X-Forwarded-For` (la première peut être inventée par le navigateur). `signature.py` à côté de `services.py`. L'e-mail d'invitation est envoyé en PR 2. « Marquer comme signé » à la main et « Retirer la mention envoyé » sont bloqués pendant une demande.
- 2026-12-17 (PR 3) — Certificat ajouté à l'export de compte et à la purge (`stored_files`). Si la date ne peut plus passer en « signée » (annulée entre-temps), la signature et le certificat restent valables, le contrat n'est pas forcé et l'e-mail le signale. Le lien de l'organisateur vaut 30 jours après la signature (`expires_at` repoussé).
- 2026-12-17 — Formule Collectif seulement ; propriétaire seulement (le gestionnaire ne marque pas un contrat signé).
- 2026-12-17 — Lien valable 30 jours ; un seul signataire côté organisateur.
- 2026-12-17 — Preuves supprimées avec le compte du producteur ; les deux parties ont leurs exemplaires par e-mail.
- 2026-12-17 — Case « Bon pour accord » (et non « Lu et approuvé »), comme le contrat depuis le 2026-11-16.

## Points en suspens
- Juriste (bp14) : texte du certificat (§8, point 5), mention « Bon pour accord », durée maximale de conservation.
- SPF, DKIM et DMARC du domaine d'envoi Brevo à vérifier avant la PR 2.
- Première valeur de `X-Forwarded-For` derrière le routeur Scalingo : à vérifier en production.
- Réglage de l'IP : dernière valeur de `X-Forwarded-For` à confirmer en production (déjà listé).
- `test_tenant_coverage` échoue seul sur `main` (ordre de chargement) : il passe dans la suite complète.
- Pas de livraison avant les abonnements (décision du 2026-12-16).
- Rendu visuel du PDF du certificat à relire à l'œil (PR 3) ; l'e-mail de confirmation et le texte eIDAS aussi (bp14).

- 2026-12-17 — PR 2 : `sign` marque seulement la demande « signée » ; le passage du contrat en « signé » et le certificat viennent en PR 3 (`finalize_if_complete`). `send_invitation` existe mais n'est appelée qu'en PR 4. Les 20 POST par heure comptent les codes envoyés et refusés (pas les formulaires incomplets). La page publique exige JavaScript (HTMX), sans repli.
- 2026-12-17 (PR 4) — La relance envoie un **nouveau lien** (seul le hash du jeton est en base) : l'ancien lien cesse de marcher. URLs sous la date (`contrat/signature/...`). L'envoi exige une date confirmée. Le bouton « Marquer comme signé » passe en secondaire quand la signature intégrée est offerte.
- PR 4 : rendu de la modale et de l'onglet Contrat à vérifier dans le navigateur ; texte de l'e-mail de relance à relire (bp14). Si l'e-mail d'invitation ne part pas, le lien est perdu : « Relancer » en crée un nouveau.

- 2026-12-17 (PR 5) — La page de signature garde `Referrer-Policy: same-origin` (`no-referrer` fait échouer le contrôle CSRF du formulaire) ; le PDF et le certificat sont en `no-referrer`. Le site vitrine garde « En cours de développement » jusqu'à la livraison.

## Journal
- 2026-12-17 — Spec relue contre le code (v2), plan en 5 PR enregistré.
- 2026-12-17 — PR 1 faite : modèles, migration `documents/0020`, `signature.py`, verrou, `get_client_ip`, 18 tests.
- 2026-12-17 — PR 2 faite : page publique, code par e-mail, signature, 13 tests ; rendu vérifié dans Chromium à 375 px.
- 2026-12-17 — PR 3 faite : `finalize_if_complete`, certificat WeasyPrint, e-mail aux deux parties, téléchargements publics, export de compte ; 6 tests. Rendu du PDF du certificat à relire à l'œil.
- 2026-12-17 — PR 4 faite : envoi (modale Radar), statut, relance, annulation, certificat, formule `e_signature` ; 19 tests. Rendu à vérifier dans le navigateur.
- 2026-12-17 — PR 5 faite : confidentialité (finalité « preuve de signature » et conservation, durée à valider par le juriste), rappel sur l'écran de suppression, Sentry masque désormais `/signer/<jeton>/`, `/contrat-partage/<jeton>/` et `/mes-informations/<jeton>/` (le jeton partait en clair), en-têtes du PDF testés. `check --deploy` : à relancer avec les réglages de production.

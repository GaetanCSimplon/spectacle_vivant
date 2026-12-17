# Signature électronique des contrats de cession : spécification technique (pour Gaëtan)

**Version 2 · 17/12/2026** (v1 du 14/12 relue contre le code) · Rédigé pour Jeff Bonnier · Piste B de l'étude « Signature électronique dans Bòrd Pro » (signature simple, développée dans Bòrd Pro, sans prestataire).

> **Statut : retenue le 2026-12-17** (F-46 du cahier des charges, `CLAUDE.md` §6.3 mis à jour). Suivi : `docs/fonctionnalites/signature-electronique.md`. Décisions du 17/12 : pas de nouveau statut de contrat (§4.3), formule Collectif seulement, preuves supprimées avec le compte, lien de 30 jours et un seul signataire côté organisateur.

---

## 1. Ce qu'on construit, en une phrase

Le producteur envoie le contrat de cession à signer depuis la fiche date. L'organisateur reçoit un lien secret, lit le PDF, saisit son nom et sa qualité, coche « Bon pour accord », reçoit un code par e-mail, le saisit et signe. Bòrd Pro enregistre un dossier de preuve, génère un certificat de signature, passe le contrat en « signé » et envoie les deux PDF aux deux parties.

**Niveau juridique visé** : signature électronique **simple** au sens d'eIDAS (art. 3.10). Pas de signature avancée, pas de cachet, pas d'horodatage qualifié dans cette version.

---

## 2. Ce qui existe déjà et qu'on réutilise

| Brique existante | Où | Réutilisation |
| --- | --- | --- |
| Version figée du contrat (`ContractVersion.pdf_file`, jamais modifiée ni supprimée) | `apps/documents` | C'est le document signé : la demande pointe vers la version, sans copie. On calcule son empreinte SHA-256 à l'envoi |
| Stockage privé (S3 européen, `django-storages`) | prod | Contrat, certificat, servis uniquement par une vue après contrôle du lien |
| Liens secrets `secrets.token_urlsafe(32)`, révocables | feuille de route, formulaire organisateur, `ContractShareLink` | Même principe pour le lien de signature ; vue publique sur le modèle de `PublicContractDownloadView` |
| Lien organisateur temporaire (7 jours, usage unique) | formulaire de complétion | Même logique d'expiration et de révocation |
| `mark_contract_signed(gig)` (fige la version, `signed_at`, contrat et date à « signé ») | `documents/services.py` | Appelé tel quel par la finalisation |
| `mark_contract_sent(gig)` | `documents/services.py` | Appelé à l'envoi : la checklist et le Radar voient « contrat envoyé » sans retouche |
| `has_feature(tenant, ...)` | `tenants/plans.py` | Nouvelle fonction `e_signature`, réservée à Collectif |
| `is_blocked(tenant)` | `tenants/billing.py` | Structure bloquée : le lien de signature répond 404, comme les autres liens secrets |
| `OwnerRequiredMixin` | `core/views.py` | Envoi, relance, annulation : réservés au propriétaire (le gestionnaire ne marque pas un contrat signé) |
| Modale Radar avant « Marquer comme signé » (RAD-01, 10, 29) | `radar` | Même modale avant « Signer et envoyer » |
| E-mails transactionnels (Brevo) | en production | Lien d'invitation, code, confirmation |
| HTMX + fragments `_partial.html` | partout | Étapes de la page de signature sans recharger |

**Contraintes du `CLAUDE.md` respectées** : pas de nouvelle app (tout va dans `apps/documents`), pas de Celery (tout est synchrone ou calculé à l'affichage), pas d'API REST, pas de bibliothèque JS, logique métier dans `services.py`.

---

## 3. Le parcours

```
PRODUCTEUR (connecté)                       ORGANISATEUR (lien secret, sans compte)
─────────────────────                       ─────────────────────────────────────
Fiche date → onglet Contrat
« Envoyer pour signature »
  ├─ choisit le signataire (contact de l'organisateur, e-mail prérempli)
  ├─ le PDF est figé, SHA-256 calculé
  ├─ demande « en attente » : nouvelle version du contrat refusée
  └─ e-mail d'invitation envoyé  ───────────►  Ouvre le lien /signer/<token>/
                                               ├─ lit le PDF
                                               ├─ saisit nom + qualité, coche « Bon pour accord »
                                               ├─ « Recevoir mon code » → e-mail avec code à 6 chiffres
                                               └─ saisit le code → « Signer »
                                                    ├─ dossier de preuve enregistré
                                                    ├─ certificat PDF généré
                                                    ├─ contrat → « Signé »
Le producteur voit « Signé le … par … »  ◄──────────┴─ e-mail aux deux parties (contrat + certificat)
```

**Signature du producteur** : il est connecté, donc identifié par son compte. Il signe en cliquant « Signer et envoyer » au moment de l'envoi (nom et qualité préremplis depuis « Ma structure », case « Bon pour accord »). Pas de code par e-mail pour lui. Son action est enregistrée dans le même dossier de preuve.

**Ordre** : producteur d'abord, organisateur ensuite. Un seul signataire côté organisateur dans cette version.

---

## 4. Modèle de données (`apps/documents/models.py`)

### 4.1 `SignatureRequest` (hérite de `TenantOwnedModel`)

Une demande de signature = un signataire pour un contrat.

| Champ | Type | Rôle |
| --- | --- | --- |
| `contract` | FK `Contract` (même tenant) | Contrat à signer |
| `role` | `TextChoices` : `producer`, `promoter` | Qui signe |
| `signer_email` | `EmailField` | Adresse vérifiée par le code (organisateur) |
| `signer_name_expected` | `CharField` | Nom proposé à l'envoi (modifiable par le signataire) |
| `token_hash` | `CharField(64)`, unique, indexé | **Empreinte** SHA-256 du token. Le token en clair n'est jamais stocké, il n'existe que dans l'e-mail |
| `status` | `TextChoices` : `pending`, `signed`, `revoked`, `expired` | État |
| `expires_at` | `DateTimeField` | Envoi + 30 jours (aligné sur la règle Radar « contrat non signé : 30 jours ») |
| `version` | FK `ContractVersion`, `on_delete=PROTECT` | La version exacte envoyée (son PDF n'est jamais modifié) |
| `document_sha256` | `CharField(64)` | Empreinte du PDF au moment de l'envoi |
| `signed_name` | `CharField` | Nom tapé par le signataire |
| `signed_capacity` | `CharField` | Qualité tapée (« Président », « Directrice »…) |
| `signed_at` | `DateTimeField` null | Date et heure de signature |
| `signed_ip` | `GenericIPAddressField` null | Adresse IP au moment de la signature |
| `signed_user_agent` | `TextField` | Navigateur |
| `otp_hash` | `CharField` | Empreinte du code en cours (jamais le code en clair) |
| `otp_expires_at` | `DateTimeField` null | Validité du code : 10 minutes |
| `otp_attempts` | `PositiveSmallIntegerField` | Essais sur le code en cours (max 5) |
| `otp_sent_count` | `PositiveSmallIntegerField` | Codes envoyés pour cette demande (max 5, puis blocage) |
| `certificate_file` | `FileField` (stockage privé) | Certificat de signature PDF |
| `certificate_sha256` | `CharField(64)` | Empreinte du certificat |

Contraintes : une seule demande `pending` par contrat et par rôle (`UniqueConstraint` conditionnelle).

### 4.2 `SignatureEvent` (hérite de `TenantOwnedModel`)

Journal **en ajout seul** : on ne modifie ni ne supprime jamais une ligne.

| Champ | Type |
| --- | --- |
| `request` | FK `SignatureRequest` |
| `kind` | `TextChoices` : `sent`, `opened`, `otp_sent`, `otp_failed`, `otp_locked`, `otp_verified`, `signed`, `reminder_sent`, `revoked`, `expired` |
| `at` | `DateTimeField(auto_now_add)` |
| `ip` | `GenericIPAddressField` null |
| `user_agent` | `TextField` |
| `details` | `JSONField` (ex. nombre d'essais, adresse d'envoi) |

Protection : `save()` refuse une mise à jour (`if self.pk: raise`), `delete()` lève une exception, et l'admin Django est en lecture seule.

### 4.3 `Contract` : aucun changement de modèle (décision du 17/12)

Pas de statut `awaiting_signature` : le contrat reste « brouillon » jusqu'à la signature. « En attente de signature » se déduit d'une demande `pending` (une propriété `Contract.pending_signature`). Tant qu'elle existe, `generate_contract_pdf` refuse une nouvelle version et le formulaire « Compléter le contrat » est en lecture seule. Pour corriger, le producteur annule la demande (`revoked`) puis en renvoie une nouvelle. Ainsi le Radar, la checklist, l'onglet Documents et les filtres, qui testent `draft`/`signed`, ne changent pas.

---

## 5. Services (`apps/documents/services/signature.py`)

Toute la logique est ici, pas dans les vues.

| Fonction | Ce qu'elle fait |
| --- | --- |
| `send_for_signature(contract, signer_email, signer_name, producer_user, request)` | Vérifie le statut (brouillon, au moins une version, pas de demande en cours), prend la dernière version, calcule le SHA-256 de son PDF, crée la demande producteur (signée tout de suite) et la demande organisateur (`pending`), génère le token, stocke son empreinte, appelle `mark_contract_sent`, envoie l'e-mail d'invitation, crée les événements. Le tout dans une `transaction.atomic()` |
| `get_request_by_token(raw_token)` | Retrouve la demande par empreinte du token ; renvoie 404 si absente, `revoked` ou `expired` |
| `refresh_expiry(sig_request)` | Expiration calculée **à l'affichage** (pas de tâche planifiée) : si `expires_at` est passé et que la demande est `pending`, on la passe en `expired` et on crée l'événement |
| `send_otp(sig_request, ip, ua)` | Refuse au-delà de 5 envois ; tire un code à 6 chiffres (`secrets.randbelow`), stocke son empreinte (HMAC-SHA256 avec `SECRET_KEY`), valable 10 minutes, remet les essais à 0, envoie l'e-mail, crée l'événement |
| `sign(sig_request, raw_code, typed_name, capacity, accepted, ip, ua)` | Dans une transaction avec `select_for_update()` : contrôle le statut, l'expiration du code, le nombre d'essais (5 max, sinon `otp_locked`) ; compare le code en temps constant (`hmac.compare_digest`) ; **recalcule le SHA-256 du PDF stocké et le compare à `document_sha256`** (si différent : on bloque et on alerte via Sentry, sans données personnelles) ; enregistre nom, qualité, date, IP, navigateur ; passe en `signed` ; appelle `finalize_if_complete()` |
| `finalize_if_complete(contract)` | Si toutes les demandes sont signées : génère le certificat (WeasyPrint), calcule son SHA-256, appelle `mark_contract_signed(gig)` (logique existante, qui fige la même version), envoie l'e-mail de confirmation aux deux parties avec contrat et certificat en pièces jointes |
| `revoke(sig_request, user)` | Annulation par le producteur : les deux demandes passent en `revoked`, une nouvelle version redevient possible |
| `send_reminder(sig_request, user)` | Relance **manuelle** (bouton) : renvoie l'invitation avec le même lien ; maximum 1 par 24 h |

**Adresse IP derrière Scalingo** : prendre la première valeur de `X-Forwarded-For` posée par le routeur Scalingo. À vérifier une fois en production. Une fonction utilitaire unique `get_client_ip(request)` dans `core`.

---

## 6. Vues et URLs

### 6.1 Côté producteur (connecté, `TenantScopedMixin` + `OwnerRequiredMixin`, formule Collectif)

| URL | Vue | Rôle |
| --- | --- | --- |
| `contrats/<pk>/signature/envoyer/` | `SendForSignatureView` (POST, modale HTMX) | Choix du signataire, case « Bon pour accord », « Signer et envoyer » ; modale Radar avant |
| `contrats/<pk>/signature/relancer/` | POST | Relance manuelle |
| `contrats/<pk>/signature/annuler/` | POST + confirmation | Annulation |
| `contrats/<pk>/signature/certificat/` | GET | Téléchargement du certificat (stockage privé) |

Dans l'onglet Contrat de la fiche date : statut lisible (« En attente de signature depuis le 3 mars, lien ouvert le 4 mars », « Signé le 5 mars par Marie Dupont, directrice »), boutons Relancer / Annuler / Télécharger.

### 6.2 Côté organisateur (public, sans connexion)

| URL | Méthode | Rôle |
| --- | --- | --- |
| `signer/<token>/` | GET | Page de signature : résumé (spectacle, date, lieu, montant), PDF intégré, formulaire. Enregistre `opened` au premier affichage |
| `signer/<token>/document.pdf` | GET | Sert le PDF depuis le stockage privé après contrôle du token (`Content-Disposition: inline`). Jamais d'URL S3 publique |
| `signer/<token>/code/` | POST (HTMX) | Envoie le code, renvoie le fragment « Saisissez le code reçu à m***@exemple.fr » |
| `signer/<token>/valider/` | POST (HTMX) | Signe ; renvoie le fragment de confirmation avec lien de téléchargement |

Structure bloquée (`is_blocked`) : 404, comme les autres liens secrets. En-têtes des pages publiques : `X-Robots-Tag: noindex`, `Referrer-Policy: no-referrer` (pour que le token ne fuite pas), protection CSRF normale. Lisible à 375 px.

**Après signature**, le lien reste valable 30 jours en lecture seule (téléchargement des deux PDF), puis renvoie une page « Ce lien a expiré, le contrat signé vous a été envoyé par e-mail ».

---

## 7. E-mails (Brevo, en français)

| E-mail | Destinataire | Contenu |
| --- | --- | --- |
| Invitation à signer | Organisateur | Qui envoie, quel spectacle, quelle date, bouton « Lire et signer le contrat », date d'expiration |
| Code de vérification | Organisateur | Code à 6 chiffres, valable 10 minutes, « Si vous n'êtes pas à l'origine de cette demande, ignorez ce message » |
| Relance | Organisateur | Même lien, ton court |
| Contrat signé | Les deux parties | Contrat PDF + certificat PDF en pièces jointes, rappel des signataires et des dates |

Règle : jamais le code dans l'objet de l'e-mail (il s'afficherait dans les notifications).

---

## 8. Le certificat de signature (PDF, WeasyPrint)

**Décision importante : le certificat est un fichier séparé, on ne l'ajoute pas à la fin du contrat.** Ajouter une page modifierait le PDF et donc son empreinte : on ne pourrait plus prouver que le document signé est celui envoyé. Le certificat cite l'empreinte du contrat, ce qui relie les deux fichiers.

Contenu :

1. Titre « Certificat de signature électronique » et référence Bòrd Pro de la demande
2. Contrat : titre, numéro et version, spectacle, date, lieu, nom du fichier, **empreinte SHA-256** du PDF
3. Pour chaque signataire : nom tapé, qualité, structure, adresse e-mail (vérifiée par code pour l'organisateur ; compte Bòrd Pro pour le producteur), date et heure (Europe/Paris et UTC), adresse IP, navigateur
4. Chronologie : envoi, ouverture, code envoyé, code validé, signature (issue de `SignatureEvent`)
5. Méthode : « Signature électronique simple au sens de l'article 3.10 du règlement (UE) n° 910/2014 (eIDAS). Identification du signataire par code à usage unique envoyé à son adresse e-mail. Intégrité du document garantie par son empreinte SHA-256. »
6. Mode de vérification : « Pour vérifier que votre exemplaire est bien celui qui a été signé, calculez son empreinte SHA-256 et comparez-la à celle ci-dessus. »

L'empreinte du certificat est stockée en base (`certificate_sha256`). **Le texte du point 5 est à faire relire par le juriste (tâche bp14).**

---

## 9. Sécurité et RGPD

| Point | Règle |
| --- | --- |
| Token | `secrets.token_urlsafe(32)` ; seule son empreinte SHA-256 est en base |
| Code | 6 chiffres, 10 minutes, 5 essais, 5 envois maximum par demande ; empreinte HMAC en base |
| Limitation de débit | Comptée en base (pas de Redis), en comptant les `SignatureEvent` de la demande sur la dernière heure : au-delà de 20, réponse 429 |
| Double signature | `select_for_update()` dans une transaction |
| Intégrité | SHA-256 du PDF recalculé à la signature ; blocage si différent |
| Isolation des tenants | `SignatureRequest` et `SignatureEvent` héritent de `TenantOwnedModel` ; tests d'isolation obligatoires (§10) |
| Journaux et Sentry | Jamais d'adresse IP, d'e-mail, de code ni de token dans les logs ou Sentry |
| Données personnelles | IP, navigateur et e-mail du signataire sont des données personnelles : ajouter la finalité « preuve de signature » à la politique de confidentialité |
| Conservation | Dossier de preuve conservé aussi longtemps que le contrat. Durée maximale à confirmer avec le juriste (bp14) |
| Suppression de compte | **Décidé le 17/12** : les preuves sont supprimées avec le compte, comme le reste. Les deux parties ont reçu contrat et certificat par e-mail ; l'écran de suppression le rappelle |

---

## 10. Tests (définition de « terminé »)

**Isolation**
- Le tenant B reçoit 404 sur la demande, les événements et le certificat du tenant A (vues connectées).
- `test_tenant_coverage.py` passe avec les deux nouveaux modèles.

**Parcours normal**
- Envoi → ouverture → code → signature → contrat « signé », deux PDF envoyés, 6 événements dans le bon ordre.

**Cas d'erreur**
- Lien inconnu, annulé, expiré : 404 ou page « lien expiré ».
- Code faux (5 fois) : blocage `otp_locked`.
- Code expiré (après 10 minutes, via `freezegun` ou `timezone.now` simulé).
- Sixième demande de code : refusée.
- Case « Bon pour accord » non cochée, nom vide : refus.
- PDF modifié dans le stockage après l'envoi : signature bloquée.
- Deux signatures simultanées : une seule réussit.
- Demande en cours : nouvelle version du contrat et « Compléter le contrat » refusés.
- Gestionnaire (`member`) : envoi, relance et annulation refusés (403).
- Formule Pilotage ou Découverte : bouton absent, envoi refusé.
- Structure bloquée : lien de signature en 404.
- `SignatureEvent` : mise à jour et suppression refusées.

**Divers**
- Le token en clair n'apparaît nulle part en base.
- Les pages publiques sont lisibles à 375 px.
- Aucune donnée personnelle dans les messages envoyés à Sentry.

---

## 11. Découpage en PR et estimation

Estimations en jours de Gaëtan, à valider par lui.

| PR | Branche | Contenu | Estimation |
| --- | --- | --- | --- |
| 1 | `feature/signature-models` | Modèles, migration, verrou « demande en cours », services d'envoi, de token et d'empreinte, tests d'isolation | 1,5 j |
| 2 | `feature/signature-public-page` | Page publique, PDF servi après contrôle, code par e-mail, signature, limitations | 2 j |
| 3 | `feature/signature-certificate` | Certificat WeasyPrint, finalisation, e-mail de confirmation avec pièces jointes | 1,5 j |
| 4 | `feature/signature-producer-ui` | Onglet Contrat : envoi, statut, relance, annulation, téléchargement | 1 j |
| 5 | `feature/signature-hardening` | Tests d'erreur et de concurrence, en-têtes, relecture sécurité, mise à jour de la doc | 1 j |
| | | **Total** | **7 j environ** |

Rappel `CLAUDE.md` §9 : plan à faire valider par Jeff avant la PR 1 (modèles et migrations) et la PR 3 (PDF).

---

## 12. Prérequis avant de commencer

- [x] Fonctionnalité inscrite au cahier des charges (F-46, 2026-12-17) et à la feuille de route (§5.3).
- [x] E-mails Brevo opérationnels en production. **À vérifier** : SPF, DKIM et DMARC du domaine d'envoi, sinon les codes partent en spam.
- [x] Bucket S3 européen privé en production (Scaleway).
- [x] `CLAUDE.md` §6.3 : page de signature par lien secret ajoutée aux pages publiques autorisées.
- [ ] Juriste (tâche bp14) : texte du certificat, mention « Bon pour accord », durée de conservation.
- [ ] Politique de confidentialité mise à jour.

---

## 13. Hors périmètre de cette version

- Signature avancée ou qualifiée, code par SMS, vérification de pièce d'identité.
- Cachet électronique (PAdES) et horodatage qualifié par un tiers (piste C de l'étude, plus tard si besoin).
- Plusieurs signataires côté organisateur, ordre de signature configurable.
- Devis (piste A « Bon pour accord » en ligne) : pourra réutiliser `SignatureRequest` sans code par e-mail, dans une PR séparée.
- Contrats de travail (CDDU) : écartés pour le moment.
- Tout prestataire de signature extérieur.

---

## 14. Questions ouvertes pour Jeff

Tranchées le 2026-12-17 :

1. Lien valable 30 jours.
2. Un seul signataire côté organisateur.
3. Preuves supprimées avec le compte du producteur.
4. Formule Collectif seulement (Pilotage garde « Marquer comme signé » à la main).

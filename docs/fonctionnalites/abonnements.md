# Fonctionnalité : Abonnements (paiement Stripe)

## Objectif
Brancher les formules (Découverte, Pilotage, Collectif) sur Stripe : l'année gratuite de Découverte est un essai Stripe créé avec la structure, l'abonné gère son abonnement dans le portail client Stripe, et l'app recopie la formule et les accès artistes à chaque message de Stripe. À la fin de l'essai sans paiement, ou après une résiliation, l'accès est bloqué et les données sont conservées. Les structures existantes et les testeurs restent en formule « offerte », hors Stripe.

## Documents de référence
- docs/produit/sources-associees/BORD_PRO_stripe-abonnements_dev.md (spécification de l'associé, fait foi : catalogue, `lookup_key`, mécanisme de Découverte, événements)
- docs/fonctionnalites/formules.md (droits et limites déjà livrés, `apps/tenants/plans.py`)
- docs/produit/cahier-des-charges.md (§1.5 modèle économique)
- docs/marque/sources-associe/BORD_PRO_Offre_Commerciale_2026-12-10.docx
- CLAUDE.md (§6.1 isolation, §6.3 sécurité et pages sans connexion)

## Découpage en PR
- [x] PR 1 — Le socle : l'abonnement enregistré sur la structure
  - Objectif : ajouter la bibliothèque `stripe` et les réglages `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `SUBSCRIPTIONS_ENABLED` (variables d'environnement). Nouveaux champs de `Tenant` : `plan_offered` (« Formule offerte »), identifiants Stripe du client et de l'abonnement, état de l'abonnement, fin d'essai, prochaine échéance. Migration de données : toutes les structures existantes deviennent « offertes ». Fonction `sync_subscription` qui traduit un abonnement Stripe en formule (essai `decouverte` → Découverte ; `pilotage_*` → Pilotage ; `collectif_*` → Collectif + quantité de `acces_sup_*` dans `extra_artist_accesses` ; option sur Pilotage ignorée et signalée à Sentry ; annulé → bloqué). Une structure offerte n'est jamais modifiée par Stripe. Admin : case « Formule offerte », identifiants Stripe en lecture seule. Limite de Découverte : 10 dates **actives** (au lieu de toutes les dates).
  - Fichiers : `requirements/base.txt`, `config/settings/base.py`, `.env.example`, `apps/tenants/models.py` (+ migrations de schéma et de données), `apps/tenants/billing.py` (nouveau), `apps/tenants/admin.py`, `apps/tenants/plans.py` (dates actives).
  - Tests : chaque état d'abonnement donne la bonne formule et le bon nombre d'accès ; une structure offerte est ignorée ; la migration rend « offertes » les structures existantes ; une date non active ne compte pas dans la limite de Découverte. Aucun appel réel à Stripe (abonnements d'exemple dans les tests).
  - Documents à relire : spécification Stripe §2 et §4, docs/fonctionnalites/formules.md.
  - Risques : migration de données sur la production (relire avant commit) ; définition de « date active » (voir « Points en suspens »).
- [x] PR 2 — Le webhook : Stripe prévient l'app
  - Objectif : page publique `/stripe/webhook/` qui n'accepte que les messages signés par Stripe. `checkout.session.completed` rattache client et abonnement à la structure de la session ; `customer.subscription.created`, `updated`, `deleted` : l'app relit l'abonnement chez Stripe et le recopie avec `sync_subscription` (idempotent, insensible à l'ordre des messages, pas de table d'événements). Ajout de cette exception au §6.3 de CLAUDE.md (à signaler).
  - Fichiers : `apps/tenants/views.py` (ou `apps/tenants/webhooks.py`), `config/urls.py`, CLAUDE.md.
  - Tests : signature absente ou fausse → 400 ; message valide → formule mise à jour ; même message deux fois → même résultat ; abonnement inconnu → aucune structure touchée ; un message de la structure A ne modifie jamais la structure B.
  - Documents à relire : spécification Stripe §4 (tableau des événements), CLAUDE.md §6.3.
  - Risques : sécurité (signature, exemption CSRF limitée à cette vue) ; aucune donnée personnelle dans les logs ni Sentry.
- [x] PR 3 — Découverte à la création de la structure
  - Objectif : interrupteur `SUBSCRIPTIONS_ENABLED` allumé → `create_tenant_for_user` crée chez Stripe le client et l'abonnement `pilotage_mensuel` avec 365 jours d'essai, sans carte (`trial_settings.end_behavior.missing_payment_method = cancel`, `metadata.offre = decouverte`) ; la structure démarre en Découverte. Interrupteur éteint → Collectif offert, comme aujourd'hui.
  - Fichiers : `apps/tenants/services.py`, `apps/tenants/billing.py`.
  - Tests : interrupteur allumé → Stripe appelé avec les bons paramètres, structure en Découverte ; éteint → aucun appel ; Stripe en panne → structure créée quand même en Découverte, à relancer depuis l'admin.
  - Documents à relire : spécification Stripe §4.
  - Risques : l'inscription dépend de Stripe (ne jamais la bloquer).
- [x] PR 4 — Page « Compte et offre »
  - Objectif : afficher la formule, « gratuit jusqu'au … » ou « prochaine échéance le … », les accès artistes. Bouton « Gérer mon abonnement » (portail client Stripe). Boutons « Choisir Pilotage / Collectif », mensuel ou annuel (Checkout Stripe) pour une structure offerte ou bloquée ; option accès artiste proposée seulement avec Collectif, à la même périodicité, quantité 1 à 20. Prix appelés par `lookup_key`. Page réservée au propriétaire.
  - Fichiers : `apps/tenants/views.py`, `apps/tenants/urls.py`, `apps/tenants/billing.py`, gabarit de « Compte et offre ».
  - Tests : Checkout créé avec les bons prix (option seulement en Collectif, même périodicité) ; gestionnaire refusé ; impossible d'ouvrir le portail d'une autre structure (isolation).
  - Documents à relire : spécification Stripe §2 et §3, DESIGN.md, charte.
  - Risques : accessibilité, charte (corail réservé à l'action principale).
- [x] PR 5 — Fin de l'année gratuite et blocage
  - Objectif : `customer.subscription.trial_will_end` → e-mail de rappel (Brevo) avec lien vers « Compte et offre ». Structure bloquée → toutes les pages connectées renvoient vers « Compte et offre », sauf export et suppression du compte et déconnexion ; les liens secrets ne répondent plus (feuille de route, formulaires organisateur, téléchargement du contrat, espace équipe, `/mon-espace/`, invitations). Une structure offerte n'est jamais bloquée.
  - Fichiers : `apps/tenants/billing.py`, middleware dans `apps/core/`, vues publiques concernées, gabarit de l'e-mail.
  - Tests : structure bloquée → redirection partout sauf export et suppression ; chaque lien secret répond « indisponible » ; données intactes ; structure offerte jamais bloquée.
  - Documents à relire : spécification Stripe §4, CLAUDE.md §6.3.
  - Risques : oublier un lien secret (dresser la liste exhaustive dans la PR).

## Décisions prises
- 2026-12-11 — On s'abonne depuis « Ma structure › Compte et offre », avec un compte existant (l'inscription reste sur invitation). Les liens de paiement Stripe ne sont pas utilisés par l'app.
- 2026-12-11 — Phase de tests : mode test Stripe (clés de test, fausses cartes) pour le paiement ; structures existantes et testeurs en Collectif « offert » (case dans l'admin, Stripe n'y touche pas) jusqu'au lancement commercial, puis décision structure par structure.
- 2026-12-11 — Découverte suit la spécification de l'associé (façon A) : essai Stripe de 365 jours sur `pilotage_mensuel`, sans carte, créé avec la structure ; Stripe compte les jours et annule à l'échéance.
- 2026-12-11 — Accès bloqué : tout renvoie vers « Compte et offre » sauf export et suppression du compte ; les liens secrets cessent de répondre ; paiement en échec (`past_due`) : accès maintenu pendant les relances de Stripe, blocage à la résiliation.
- 2026-12-11 — Changements de formule, de périodicité, d'accès artistes, de carte et résiliation : par le portail client Stripe ; l'app recopie `Tenant.plan` et `extra_artist_accesses` depuis Stripe (plus réglés à la main pour une structure abonnée).
- 2026-12-11 — Limite de Découverte : 10 dates **actives**, comme dans la spécification (remplace « quel que soit leur statut » du chantier formules).
- 2026-12-11 — Interrupteur `SUBSCRIPTIONS_ENABLED` : éteint, rien ne change (nouvelles structures en Collectif offert) ; allumé au lancement commercial.
- 2026-12-16 — Date active : non annulée et pas encore passée. Réactiver une date à venir est refusé quand la limite est atteinte.
- 2026-12-16 — PR 1 : pas de migration de données, `plan_offered` vaut vrai par défaut (la PR 3 le passe à faux à la création d'un abonnement).
- 2026-12-16 — Pas de livraison en production avant ce chantier : la prochaine livraison comprendra les abonnements, avec les formules et les retours de la recette du 10/12 restés sur `main`. *Levée le 2026-12-22 : livré (`v2026-12-22`) avec `SUBSCRIPTIONS_ENABLED` éteint.*
- 2026-12-16 — Un paiement terminé depuis l'app (`checkout.session.completed`) décoche « Formule offerte » : la personne a choisi de payer. Les autres messages n'y touchent pas.
- 2026-12-16 — Webhook : la structure est retrouvée par `client_reference_id` (paiement) puis par le client Stripe ; l'app relit toujours l'abonnement chez Stripe, structure verrouillée.
- 2026-12-16 — Suppression demandée : l'abonnement s'arrête à la fin de la période payée, reprend si la demande est annulée (sauf s'il avait été résilié par l'abonné), et est résilié à la purge ; si Stripe ne répond pas, la purge est retentée le lendemain.
- 2026-12-17 — Accès artistes en plus : quantité (0 à 20) saisie sur la page « Compte et offre », envoyée comme ligne du Checkout ; pas d'`optional_items`. Option ignorée hors Collectif, même périodicité que la formule.
- 2026-12-17 — Un abonné qui paie déjà (actif, en retard de paiement, ou essai de Pilotage/Collectif) ne relance pas de Checkout : il passe par le portail. Découverte et structures offertes ou bloquées peuvent choisir une formule.
- 2026-12-17 — Blocage : structure non offerte dont l'abonnement est `canceled`, `unpaid` ou `paused`. Propriétaire renvoyé vers « Compte et offre » ; gestionnaire : page d'explication (403) ; liens secrets : 404. Découverte sans abonnement (Stripe en panne) : jamais bloquée.
- 2026-12-17 — Au paiement depuis l'app, l'ancien abonnement (essai Découverte) est résilié chez Stripe.

## Points en suspens
- Avant d'allumer `SUBSCRIPTIONS_ENABLED` : la page de confidentialité doit citer Stripe (nom de la structure et e-mail du propriétaire transmis).
- Essai réel en mode test Stripe pas encore fait : attend de l'associé un accès au compte en mode test et le catalogue (`lookup_key`). À faire avant d'allumer l'interrupteur.
- Découverte sans abonnement (Stripe en panne à l'inscription) : aucune relance automatique ; tant que l'action admin n'est pas lancée, l'année gratuite n'a pas de fin.
- Découverte : repousser une date passée dans le futur peut dépasser les 10 dates actives (non bloqué).
- Passage en Collectif par le portail pendant l'essai : l'essai continue chez Stripe, donc Collectif gratuit jusqu'à l'échéance. Voulu ? À voir avec l'associé.
- Double rappel de fin d'essai : réglage du Dashboard Stripe (§5) et e-mail Brevo de l'app. N'en garder qu'un.
- Réglage du portail client par l'associé : ne pas permettre l'option accès artiste sur Pilotage (l'app l'ignorerait mais l'abonné paierait).
- Mentions légales des factures d'abonnement (vendeur HopHopHop Conseil), proratisation des accès ajoutés en cours d'année : associé et comptable.
- La spécification écrit « BÒRD PRO » en capitales (la marque s'écrit « Bòrd Pro ») : à signaler à l'associé.
- PR 4 (fait) : le Checkout envoie `client_reference_id` = identifiant de la structure, et réutiliser son client Stripe s'il existe.
- Un ancien message de paiement renvoyé à la main depuis Stripe redécocherait « Formule offerte » (cas rare).
- Mise en ligne : déclarer `/stripe/webhook/` dans Stripe avec `checkout.session.completed` et `customer.subscription.created`, `updated`, `deleted` (PR 5 : `trial_will_end`) ; renseigner `STRIPE_WEBHOOK_SECRET`. Essai réel avec `stripe listen` pas encore fait.
- Les prix affichés sur la page sont écrits en dur (`PRICES` dans `billing.py`) : à garder alignés avec Stripe.
- PR 5 (fait) : au paiement, l'ancien abonnement (essai Découverte) est résilié chez Stripe. Désactiver le rappel du Dashboard Stripe au lancement : l'app envoie le sien. Déclarer aussi `customer.subscription.trial_will_end` dans le webhook.
- Checkout et portail pas encore essayés en mode test Stripe.
- Hors chantier : sur les autres pages, Sentry peut recevoir le contenu d'un formulaire en cas d'erreur (CLAUDE.md §6.3) : correctif séparé à faire.

## Journal
- 2026-12-11 — Plan validé.
- 2026-12-16 — Prochain chantier : PR 1. Migrations déjà en attente de livraison : `catalog/0011`, `gigs/0019`, `tenants/0026` à `0028`.
- 2026-12-16 — PR 1 implémentée (branche `feature/abonnements-socle`), migration `tenants/0029`.
- 2026-12-16 — PR 2 implémentée (branche `feature/abonnements-webhook`), sans migration.
- 2026-12-16 — PR 3 implémentée (branche `feature/abonnements-decouverte`), sans migration.
- 2026-12-17 — PR 4 implémentée (branche `feature/abonnements-compte-offre`), sans migration. Accès artistes en plus : quantité saisie sur notre page (0 à 20), pas `optional_items`. Choisir une formule depuis Découverte crée un nouvel abonnement ; l'essai de Découverte reste chez Stripe jusqu'à son terme (à résilier ? voir PR 5).
- 2026-12-17 — PR 5 implémentée (branche `feature/abonnements-blocage`), sans migration. Blocage = `is_blocked` (non offerte, abonnement `canceled`/`unpaid`/`paused`) ; liens secrets fermés dans leurs fonctions de recherche ; middleware `BlockedTenantMiddleware`.

# Mise en place de Stripe (abonnements)

Guide pas à pas pour brancher l'app sur Stripe. Le code est terminé (chantier `docs/fonctionnalites/abonnements.md`, PR 1 à 5) ; il reste la configuration. Spécification de l'associé : `docs/produit/sources-associees/BORD_PRO_stripe-abonnements_dev.md`.

**Qui fait quoi** : 🧑‍💼 = l'associé (il a la main sur le compte Stripe) · 💻 = le développeur.

**Règle d'or** : tout se fait d'abord en **mode test** (clés `sk_test_…`, fausses cartes), puis on refait la configuration en **production**. Le mode test est un espace séparé : catalogue, webhook et portail doivent y être recréés.

---

## Étape 1 — Catalogue en mode test 🧑‍💼
Recréer dans le mode test (Produits) les produits et prix de la spécification §2, en **TTC** (« TVA incluse »). Les `lookup_key` doivent être exactement :

| Produit | lookup_key | Prix |
|---|---|---|
| Pilotage | `pilotage_mensuel` | 20 €/mois |
| Pilotage | `pilotage_annuel` | 216 €/an |
| Collectif | `collectif_mensuel` | 30 €/mois |
| Collectif | `collectif_annuel` | 324 €/an |
| Option accès artiste | `acces_sup_mensuel` | 5 €/mois |
| Option accès artiste | `acces_sup_annuel` | 54 €/an |

- [ ] Les six prix existent en mode test avec le bon `lookup_key` (l'app les cherche par ce nom, jamais par identifiant).
- [ ] Pas de produit « Découverte » : l'année gratuite est un essai sur `pilotage_mensuel`, créé par l'app.

## Étape 2 — Clé secrète de test 🧑‍💼 → 💻
- [ ] Développeurs → Clés API (mode test) : relever la clé secrète `sk_test_…` et la transmettre par un canal sûr (jamais par e-mail en clair, jamais dans Git).

## Étape 3 — Portail client (mode test) 🧑‍💼
Paramètres → Facturation → Portail client :
- [ ] Activer le portail.
- [ ] Autoriser : changement de formule, modification de la quantité des accès artistes, mise à jour de la carte, résiliation.
- [ ] **Ne pas** proposer l'option « accès artiste » sur Pilotage (l'app l'ignorerait, mais l'abonné la paierait).

## Étape 4 — E-mails Stripe 🧑‍💼
Paramètres → Facturation → Abonnements et e-mails :
- [ ] **Désactiver** le rappel avant la fin d'un essai gratuit (l'app envoie le sien : sinon double e-mail).
- [ ] Garder : e-mail d'échec de paiement, envoi des factures et reçus.
- [ ] Informations publiques : nom `Bòrd Pro`, libellé de relevé `BORD PRO`. Marque : logo, icône, couleurs (spécification §5).

## Étape 5 — Essai en local 💻
1. Dans `.env` (jamais commité) :
   ```
   STRIPE_SECRET_KEY=sk_test_...
   STRIPE_WEBHOOK_SECRET=whsec_...   # donné par « stripe listen », voir ci-dessous
   SUBSCRIPTIONS_ENABLED=True
   ```
2. Installer la CLI Stripe puis, dans un terminal : `stripe listen --forward-to localhost:8000/stripe/webhook/`. Elle affiche un `whsec_…` temporaire : le mettre dans `STRIPE_WEBHOOK_SECRET` et relancer le serveur.
3. Lancer `python manage.py tailwind runserver`, puis vérifier (carte de test `4242 4242 4242 4242`, date future, CVC quelconque) :
   - [ ] Créer une structure avec un nouveau compte : un client et un abonnement d'essai de 365 jours apparaissent dans Stripe (mode test) ; la structure est en **Découverte**.
   - [ ] « Ma structure › Compte et offre » : choisir **Pilotage** mensuel, payer → la formule devient Pilotage, « Formule offerte » est décochée.
   - [ ] Idem avec **Collectif** annuel + 2 accès artistes → Collectif avec 2 accès supplémentaires.
   - [ ] « Gérer mon abonnement » ouvre le portail ; y changer de formule ou de quantité → l'app suit (quelques secondes).
   - [ ] Depuis Découverte, payer une formule → l'ancien essai est **résilié** dans Stripe.
   - [ ] `stripe trigger customer.subscription.trial_will_end` (ou un essai raccourci) → un e-mail de rappel arrive au propriétaire (console en dev).
   - [ ] Annuler l'abonnement dans le Dashboard → la structure est **bloquée** : le propriétaire est renvoyé vers « Compte et offre », un lien de feuille de route répond 404, l'export et la suppression restent accessibles, les données sont intactes.
   - [ ] Un gestionnaire d'une structure bloquée voit la page d'explication.
4. Noter tout ce qui casse (message d'erreur complet) pour correction.

## Étape 6 — Configuration en production 🧑‍💼
Refaire dans le mode **live** :
- [ ] Étapes 3 et 4 (portail, e-mails).
- [ ] Vérifier le catalogue live (spécification §2) : mêmes `lookup_key`.
- [ ] **Clé restreinte** (Développeurs → Clés API → créer une clé restreinte) avec écriture sur : Customers, Subscriptions, Prices (lecture), Checkout Sessions, Customer portal. La transmettre au développeur.
- [ ] **Webhook** : Développeurs → Webhooks → ajouter un point de terminaison :
  - URL : `https://app.bordpro.fr/stripe/webhook/`
  - Événements : `checkout.session.completed`, `customer.subscription.created`, `customer.subscription.updated`, `customer.subscription.deleted`, `customer.subscription.trial_will_end`
  - Relever le secret de signature `whsec_…` et le transmettre au développeur.

## Étape 7 — Scalingo 💻
- [ ] Livrer le code (`production` avance sur `main`, `--ff-only`) en suivant `docs/technique/livraison.md`. La livraison embarque les migrations en attente (`catalog/0011`, `gigs/0019`, `tenants/0026` à `0029`, `documents/0020`).
- [ ] Variables d'environnement Scalingo :
  ```
  STRIPE_SECRET_KEY=<clé restreinte live>
  STRIPE_WEBHOOK_SECRET=<secret du webhook live>
  ```
  (`SUBSCRIPTIONS_ENABLED` reste **à False** à ce stade.)
- [ ] Dans le Dashboard Stripe : « Envoyer un événement de test » vers le webhook → réponse 200 (400 = mauvais secret ; 404 = secret vide côté app).
- [ ] Les structures existantes et les testeurs restent « offertes » : Stripe n'y touche pas.

## Étape 8 — Allumer 💻 + 🧑‍💼
Avant :
- [x] La page de confidentialité cite Stripe (faite).
- [ ] Mentions légales des factures d'abonnement validées avec le comptable (vendeur : HopHopHop Conseil tant que Bòrd Pro n'est pas une société distincte).
- [ ] Décision de l'associé : Collectif obtenu par le portail pendant l'essai = gratuit jusqu'à l'échéance de l'essai. Voulu ?
- [ ] Décision : conditions générales de vente.

Puis :
- [ ] `SUBSCRIPTIONS_ENABLED=True` sur Scalingo, redémarrage.
- [ ] Faire **un vrai paiement** avec une carte réelle (puis remboursement depuis Stripe) pour valider la chaîne complète.
- [ ] Les nouvelles structures démarrent en Découverte avec leur année gratuite.
- [ ] Structure par structure, décider quoi faire des structures « offertes » (décocher « Formule offerte » dans l'admin quand on les passe au payant).

## Dépannage
| Symptôme | Cause probable |
|---|---|
| Webhook : 400 | Mauvais `STRIPE_WEBHOOK_SECRET` (chaque webhook, et `stripe listen`, a le sien) |
| Webhook : 404 | `STRIPE_WEBHOOK_SECRET` vide |
| « Missing prices » au choix d'une formule | Un `lookup_key` manque dans le mode (test ou live) utilisé |
| Bouton « Choisir » absent | `SUBSCRIPTIONS_ENABLED` éteint, ou abonnement déjà payant (passer par « Gérer mon abonnement ») |
| Paiement fait, formule inchangée | Webhook non reçu : consulter Développeurs → Webhooks → tentatives de livraison |
| Structure sans année gratuite (Stripe en panne à l'inscription) | Relancer l'action admin « Créer l'essai Découverte chez Stripe » |
| Prix affichés ≠ prix Stripe | `PRICES` est écrit en dur dans `apps/tenants/billing.py` : l'aligner |

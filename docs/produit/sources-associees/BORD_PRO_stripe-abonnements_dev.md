# Abonnements Stripe BÒRD PRO : configuration et règles (pour le développeur)

**Mise à jour : 10/12/2026** · compte Stripe « Bòrd Pro » (production, `acct_1RlpQQCzdNAY0Uc0`).

## 1. Décisions (Jeff)
- Tous les prix sont **TTC** (prix « TVA incluse » dans Stripe, `tax_behavior=inclusive`). Pas de calcul automatique de taxe.
- **Découverte = 1 an gratuit, sans carte bancaire.** Relance avant la fin ; **accès bloqué** si aucun abonnement payant n'est pris à l'échéance. **Plafonds : 10 dates actives, 30 contacts, 1 spectacle** (10/12).
- **Radar et Paratge sont disponibles** (10/12). Paratge reçoit des mises à jour régulières.
- **Option (10/12) : accès ARTISTE supplémentaire, réservé à l'offre Collectif.** Sans droits de gestion. Il se prend dans le même paiement que la formule (élément facultatif, quantité au choix).
- **Signature électronique : « à l'étude »**, non incluse.
- **Marque unique : Bòrd Pro.** Le nom HopHopHop ne doit pas apparaître côté client (seules les mentions légales des factures peuvent l'exiger, à confirmer avec le comptable).
- Visuels : logo « b sticker » (tuile inclinée de la charte v1.3).

## 2. Catalogue actif

| Produit | ID produit | Prix | lookup_key | ID prix |
| --- | --- | --- | --- | --- |
| Abonnement Bòrd Pro – Pilotage (1 accès, Radar) | prod_VYS3i2pSUnrYHI | 20 €/mois TTC | `pilotage_mensuel` | price_1UXL9GCzdNAY0Uc0o9McP7D9 |
| | | 216 €/an TTC | `pilotage_annuel` | price_1UadbVCzdNAY0Uc0OaHiBvNn |
| Abonnement Bòrd Pro – Collectif (5 accès, Radar, Bòrd Artiste, Paratge) | prod_VYSHhPrMiCJdNJ | 30 €/mois TTC | `collectif_mensuel` | price_1UXLN6CzdNAY0Uc01H870Usg |
| | | 324 €/an TTC | `collectif_annuel` | price_1UadbWCzdNAY0Uc0VT2WgUD5 |
| OPTION – Accès artiste supplémentaire (Collectif) | prod_VYkh145e4pjGso | 5 €/mois TTC | `acces_sup_mensuel` | price_1UadbXCzdNAY0Uc0TGdMMoke |
| | | 54 €/an TTC | `acces_sup_annuel` | price_1UadbXCzdNAY0Uc0IZGGTnxX |

Règles :
- Appeler les prix par leur **lookup_key**, jamais par leur ID.
- Métadonnées : `offre` (pilotage, collectif, option_acces, decouverte), `periodicite` (mensuel, annuel), `acces_inclus` (1 ou 5, sur le produit) ; sur l'option : `reserve_a=collectif`, `type_acces=artiste`.
- **L'option ne se vend qu'avec Collectif.** Côté appli : refuser l'ajout d'un `acces_sup_*` à un abonnement Pilotage ; un accès supplémentaire est un accès Bòrd Artiste, jamais un accès gestionnaire.
- Une option mensuelle ne s'ajoute qu'à une formule mensuelle, une option annuelle qu'à une formule annuelle (Stripe impose la même périodicité dans un abonnement).
- Les listes de fonctionnalités (`marketing_features`) des 3 produits sont à jour au 10/12.

Archivés le 11/11 (réactivables, ne pas utiliser) : produit « Abonnement Découverte – 1 an offert puis payant » et ses prix ; ancien produit « Bòrd Découverte » et son prix à 0 € ; prix annuels en paiement unique (216 €, 324 €) ; option à 5 € HT.

## 3. Liens de paiement (Payment Links)

| Lien | Contenu | Option accès artiste | URL |
| --- | --- | --- | --- |
| Pilotage mensuel | 20 €/mois | **non proposée** (retirée le 10/12) | https://buy.stripe.com/3cIcN45dg1Gx7iH2cHdjO00 |
| Pilotage annuel | 216 €/an | **non proposée** (retirée le 10/12) | https://buy.stripe.com/6oUcN4bBE1Gx5az4kPdjO01 |
| Collectif mensuel | 30 €/mois | facultative, 5 €/mois, quantité 1 à 20 | https://buy.stripe.com/fZubJ0fRU84V32r9F9djO02 |
| Collectif annuel | 324 €/an | facultative, 54 €/an, quantité 1 à 20 | https://buy.stripe.com/fZu5kCbBEgBr0Uj04zdjO03 |
| Découverte | Pilotage mensuel, 365 jours offerts, sans carte, annulé à l'échéance sans paiement | non proposée | https://buy.stripe.com/aFacN4dJM5WN46v8B5djO04 |

- Tous les liens demandent le nom de la structure (facultatif).
- Après paiement : page de confirmation Stripe. **À faire** : redirection vers l'appli (`after_completion.redirect.url`, avec `{CHECKOUT_SESSION_ID}`) quand l'URL existera.
- Recommandation : la page Tarifs du site porte les boutons vers ces liens. La **grille tarifaire Stripe** (pricing table) ne permet pas d'ajouter l'accès supplémentaire dans le même paiement (d'après la documentation Stripe).

### Quand l'appli créera ses propres Checkout Sessions
```
mode = subscription
line_items = [{ price: <lookup_key de la formule>, quantity: 1 }]
# seulement si la formule est Collectif :
optional_items = [{ price: acces_sup_<même périodicité>, quantity: 1,
                    adjustable_quantity: { enabled: true, minimum: 1, maximum: 20 } }]
subscription_data.metadata.offre = pilotage | collectif
```

## 4. Découverte : mécanisme à coder
Pas de produit Découverte : c'est un **essai gratuit de 365 jours sur `pilotage_mensuel`**, sans carte.

```
mode = subscription
line_items = [{ price: pilotage_mensuel, quantity: 1 }]
payment_method_collection = if_required
subscription_data.trial_period_days = 365
subscription_data.trial_settings.end_behavior.missing_payment_method = cancel
subscription_data.metadata.offre = decouverte
```

| Événement / état Stripe | Action dans Bòrd Pro |
| --- | --- |
| `status = trialing` et `metadata.offre = decouverte` | Accès Découverte : **10 dates actives, 30 contacts, 1 spectacle** ; sans Radar, feuilles de route, documents de tournée, gestion sociale, exports, Bòrd Artiste ni Paratge |
| `customer.subscription.trial_will_end` | Relance e-mail (Brevo) avec lien vers le portail client Stripe : ajouter une carte ou passer en Collectif |
| `customer.subscription.deleted` (fin d'essai sans paiement) | **Bloquer l'accès**, afficher « Choisir une formule » ; données conservées |
| Carte ajoutée avant l'échéance | L'abonnement passe en Pilotage payant à la fin de l'essai |
| `customer.subscription.updated` | Recalculer le nombre d'accès : `acces_inclus` + quantité de l'élément `acces_sup_*` (accès artistes) |
| `checkout.session.completed` | Créer / rattacher la structure ; lire les lignes de la session (l'option peut avoir été ajoutée) |

## 5. Réglages Dashboard (à faire par Jeff, non disponibles par l'API)
- Paramètres → Facturation → Abonnements et e-mails : **e-mail de rappel avant la fin d'un essai gratuit**, envoi des factures, e-mail en cas d'échec de paiement.
- Paramètres → E-mails clients : reçus (« Paiements réussis »).
- **Portail client** : activer, autoriser la modification de quantité (ajout / retrait d'accès artistes) et le changement de formule.
- Paramètres → Informations publiques : nom public `Bòrd Pro`, libellé de relevé `BORD PRO`.
- Paramètres → Marque : icône `STRIPE_icone_b-sticker.png`, logo `STRIPE_logo_horizontal.png`, couleur #10243F, accent #FF695B (fichiers : COMM/LOGO/STRIPE/).

## 6. Points ouverts
- Devis et factures dans Découverte : l'offre commerciale du 10/12 indique « Basique » (déduction, non décidé).
- Ajout d'accès en cours d'année pour un abonné annuel : proratisation Stripe par défaut (à confirmer).
- Mentions légales des factures (vendeur réel : HopHopHop Conseil tant que Bòrd Pro n'est pas une société distincte) : à valider avec le comptable.

Sources : https://docs.stripe.com/billing/subscriptions/trials/free-trials · https://docs.stripe.com/payment-links/promotions · https://docs.stripe.com/payments/checkout/pricing-table · https://docs.stripe.com/payments/checkout/cross-sells

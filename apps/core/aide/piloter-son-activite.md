# 09. Piloter l'économie de mes tournées

[Retour au sommaire](00%20-%20Sommaire.md)

**De quoi parle cette fiche ?** De l'économie de vos tournées : ce que coûtent et rapportent vos spectacles et vos dates. Bòrd Pro n'est pas une application de gestion de toute votre structure : il ne tient pas votre comptabilité et ne suit pas votre budget général (loyer, salaires permanents, subventions de fonctionnement…).

## Mon modèle économique : à quoi ça sert ?

Mon modèle et Paratge sont réservés à la formule Collectif.

Avant de donner un prix à un organisateur, il faut savoir ce que la date vous coûte. Dans Bòrd Pro, deux écrans travaillent ensemble :

- **Mon modèle**, sur chaque spectacle : vos coûts ;
- **Paratge** : vos repères (cotisations, imprévus, marge), puis le résultat du calcul.

Ces écrans sont réservés au propriétaire.

Vous obtenez une estimation de :
- votre **coût plateau** : les cachets, plus les cotisations ;
- vos **frais par date** : technique, route, administratif et paie, autres ;
- la part du **coût de création** à récupérer sur chaque date ;
- le **prix plancher** et le **prix conseillé**.

⚠️ Ce sont des ordres de grandeur, pas un calcul de paie. Faites vérifier vos taux par votre prestataire de paie ou votre comptable.

## Comment je construis mon modèle ?

### Étape 1 : mes repères (une fois pour la structure)

**Ma structure → Paratge**, puis **Enregistrer**.

| Repère | Ce que c'est | Valeur de départ |
|---|---|---|
| **Charges patronales (%)** | Estimation des cotisations ajoutées au cachet brut | 45 % |
| **Provision pour imprévus (%)** | Part du prix mise de côté | 5 % |
| **Marge de sécurité (%)** | Coussin entre le prix plancher et le prix conseillé | 10 % |

### Étape 2 : Mon modèle (pour chaque spectacle)

Ouvrez le spectacle, puis **Modifier le modèle** (ou remplissez **Mon modèle** à la création).

| Champ | Ce que j'y mets |
|---|---|
| **Cachet brut par artiste** | Le brut d'un artiste pour une date |
| **Nombre d'artistes** | Les artistes payés (rempli d'après la distribution) |
| **Frais techniques par date** | Matériel, location… et les techniciens (voir ci-dessous) |
| **Frais de route par date** | Carburant, péages, véhicule |
| **Administratif / paie par date** | Paies, contrats, prestataire ou logiciel. 0 si fait en interne |
| **Autres frais par date** | Le reste |
| **Coût de création** | Ce qui a été dépensé avant la première date |
| **Dates prévues sur la saison** | Sert à répartir la création et les aides |

⚠️ **Et les techniciens ?** Le modèle ne multiplie que les artistes. Ajoutez le coût des techniciens, **cotisations comprises**, dans **Frais techniques par date**.

Si vous avez une aide, ajoutez-la dans **Financements**. Seules les aides à l'état **Acquis** sont comptées.

Le cadre **Mon modèle** affiche alors le résultat d'une date type, au prix indicatif du spectacle.

### Étape 3 : vérifier sur une vraie date

Sur la date, le cadre **Paratge** fait le même calcul avec le prix négocié.
- Si tous les cachets de l'équipe de la date sont saisis, il les utilise (techniciens compris). Retirez alors les techniciens des **Frais techniques** de cette date, pour ne pas les compter deux fois.
- Ajustez les frais dans **Les frais de cette date**, puis **Enregistrer les frais**.
- **Et si…** permet d'essayer un autre prix sans rien enregistrer, avec **Calculer**.

## Comment je lis le résultat ?

| Affichage | En clair |
|---|---|
| **Saine** | Le prix atteint au moins le prix conseillé |
| **Juste** | Les coûts sont couverts, mais le prix est sous le prix conseillé |
| **Perte** | Le prix ne couvre pas les coûts |
| **Solde prévisionnel** | Ce qui reste après les coûts et la provision |
| **Prix plancher** | En dessous, la date vous coûte de l'argent |
| **Prix conseillé** | Le plancher avec votre marge de sécurité |
| **Cachet brut maximum par artiste** | Ce que ce prix permet de payer |
| **Dates pour amortir la création** | Nombre de dates à ce prix pour récupérer la création |

### Un exemple

4 artistes à 180 € brut, cotisations à 45 %, 250 € de technique, 150 € de route, 60 € d'administratif. Création : 3 000 €, dont 1 000 € d'aide acquise, sur 20 dates. Imprévus 5 %, marge 10 %.

- Coût plateau : 4 × 180 × 1,45 = **1 044 €**
- Frais de la date : **460 €**
- Part de création : (3 000 − 1 000) ÷ 20 = **100 €**
- **Prix plancher : 1 688 €** HT
- **Prix conseillé : 1 887 €** HT

| Prix proposé | Résultat | Solde prévisionnel |
|---|---|---|
| 1 200 € | Perte | − 464 € |
| 1 800 € | Juste | + 106 € |
| 2 500 € | Saine | + 771 € |

La commission d'un chargé de diffusion ou d'un agent n'est pas prévue : si vous en payez une, ajoutez-la dans **Autres frais**.

## Comment je sais où j'en suis ?

**Accueil** : solde de trésorerie de l'année, **Reste à encaisser**, **Alertes et rappels**, **Prochaines dates**.

**Bòrd** (le bilan détaillé, avec le prévu et le réel, est réservé à Pilotage et Collectif) : trois onglets, **Tableau de bord**, **Dépenses**, **Documents émis**.
1. Choisissez **Mon chiffre d'affaires** ou **Ma trésorerie**.
2. Filtrez par période, spectacle, statut, chiffres à afficher (prévisionnel, signé, facturé HT).
3. **Filtrer**.

En clair : le chiffre d'affaires, c'est ce que vous vendez ; la trésorerie, c'est l'argent qui est vraiment rentré et sorti.

## Comment j'exporte pour mon comptable ?

Pilotage et Collectif.

1. **Exporter mes chiffres (CSV)** (Accueil ou **Ma structure → Compte et offre**).
2. Choisissez les dates **Du** et **Au**.
3. Téléchargez : **Factures et avoirs émis**, **Recettes (paiements reçus)**, **Dépenses**.

## C'est quoi, Radar ?

Radar est réservé à Pilotage et Collectif.

Radar relit vos dates et votre structure et signale ce qui manque ou ne colle pas. Il ne modifie rien et ne bloque rien.

1. Cliquez sur le bouton Radar, présent sur les pages.
2. Les points sont classés **Important** ou **À corriger**.
3. **Pourquoi cette alerte ?** l'explique ; **Corriger** vous mène au bon endroit.
4. **Voir tout ce qui coince** donne la liste complète.

# Recette Paratge V0, pas à pas (en local)

## Préparation

- Serveur : `python manage.py tailwind runserver`, puis `http://localhost:8000/`.
- Propriétaire : `test@example.org` (mot de passe inchangé).
- Membre : `membre-test@example.org` (mot de passe non versionné ; au besoin `python manage.py changepassword membre-test@example.org`).
- Structure « Compagnie du Test », repères : charges 45 %, imprévus 5 %, marge 10 %.
- Les dates sont repérées par leur nom d'évènement (G1 à G11) dans « Mes dates ».
- Faire les étapes **dans l'ordre** : quand une étape demande de remettre une valeur, le faire, sinon les montants suivants changent.

| Spectacle | Contenu |
|---|---|
| A - Référence (prix 2 500 €) | 4 artistes à 250 €, technique 300, route 450, autres 100, création 6 000, 12 dates, aide à la création de 2 000 € **demandée** |
| B - Surplus | même modèle, aide à la création de 8 000 € **acquise** (2 000 € de surplus) |
| C - Sans modèle | 2 artistes, aucun cachet saisi |

Abréviations : solde / plancher / conseillé / cachet maximum. Tous les montants sont en euros.

## 1. Repères (Ma structure › Paratge)

- [ ] La page affiche 45, 5 et 10.
- [ ] Saisir 150 ou -1 : refusé avec un message.
- [ ] Mettre la provision à 10 et enregistrer : G1 affiche un solde de **-550,00** (plancher 3111,11, conseillé 3500,00, « jamais à ce prix »). **Remettre 5.**

## 2. « Mon modèle » (Ma structure › Spectacles)

- [ ] A : date type **Perte**, -425,00 / 2947,37 / 3294,12 / 176,72, 80 dates pour amortir. En attente : 2 000 €.
- [ ] B : **Juste**, 75,00 / 2421,05 / 2705,88 / 262,93, 0 date pour amortir.
- [ ] C : pas de chiffres, il manque « cachet brut par artiste ».
- [ ] « Modifier le modèle » sur A : les valeurs saisies sont là, aucune n'est perdue après enregistrement.

## 3. Financements et surplus

- [ ] A : passer l'aide de 2 000 € à « Acquis » : -258,33 / 2771,93 / 3098,04 / 205,46, sans rechargement de page. **Remettre « Demandé »** : retour à -425,00.
- [ ] A : ajouter un financement à 0 ou négatif : refusé. Ajouter 100 € « Envisagé » : les chiffres ne bougent pas. Le supprimer.
- [ ] B : le surplus de 2 000 € et la question « que faire ? » sont affichés.
- [ ] Choisir de le reporter sur les dates : 241,67 / 2245,61 / 2509,80 / 291,67, toujours **Juste** (2 500 < 2509,80). L'alerte RAD-37 disparaît de « Ce qui coince ». **Revenir à « décider plus tard »** : elle réapparaît.

## 4. Carte Paratge sur les dates (en bas de la fiche)

| Date | Feu | Solde | Plancher | Conseillé | Cachet max. | À vérifier aussi |
|---|---|---|---|---|---|---|
| G1 Perte | Perte | -425,00 | 2947,37 | 3294,12 | 176,72 | « modèle du spectacle » |
| G2 Juste (3 100) | Juste | 145,00 | 2947,37 | 3294,12 | 275,00 | |
| G3 Saine (4 000) | Saine | 1000,00 | 2947,37 | 3294,12 | 422,41 | |
| G4 Équipe complète | Perte | -135,00 | 2642,11 | 2952,94 | 176,72 | « cachets de l'équipe », « par personne payée » |
| G5 Équipe incomplète | Perte | -425,00 | 2947,37 | 3294,12 | 176,72 | mention « incomplets » |
| G6 Frais de la date | Juste | 25,00 | 2473,68 | 2764,71 | 254,31 | route à 0, technique reprise du spectacle |
| G7 Surplus | Juste | 75,00 | 2421,05 | 2705,88 | 262,93 | |
| G8 Sans modèle | aucun | | | | | liste ce qui manque, pas de « Et si… » |
| G9 Sans prix | Perte | -2800,00 | 2947,37 | 3294,12 | 0,00 | « jamais à ce prix » (à juger, voir fin) |
| G10 Annulée | pas de carte | | | | | |

- [ ] Chaque ligne du tableau est conforme.
- [ ] Le feu se lit par son texte, pas seulement par sa couleur.
- [ ] Les montants qui dépendent du taux de charges sont marqués « estimation ».

## 5. Frais de la date

- [ ] G6, « Les frais de cette date » : le champ technique est vide et indique la valeur du spectacle.
- [ ] G6 : saisir route = 450 et enregistrer : « Frais enregistrés », solde **-425,00**. Remettre 0 : solde 25,00.
- [ ] G6 : saisir un montant négatif : refusé, rien n'est modifié après rechargement.
- [ ] Créer une date avec le spectacle A : ses frais sont préremplis (300 / 450 / 0 / 100). La supprimer.
- [ ] Changer les frais de route de A à 500 : G1 ne bouge pas (frais copiés à la création). Remettre 450.

## 6. « Et si… »

Sur G1, une case à la fois, puis la décocher :

| Levier | Feu | Solde | Plancher | Conseillé | Cachet max. |
|---|---|---|---|---|---|
| Autre prix 3 300 | Saine | 335,00 | 2947,37 | 3294,12 | 307,76 |
| Transport pris en charge | Juste | 25,00 | 2473,68 | 2764,71 | 254,31 |
| Hébergement et repas pris en charge | Perte | -325,00 | 2842,11 | 3176,47 | 193,97 |
| Financements en attente obtenus | Perte | -258,33 | 2771,93 | 3098,04 | 205,46 |

- [ ] Chaque levier donne la ligne attendue.
- [ ] G4 : retirer une personne : **Juste**, 155,00 / 2336,84 / 2611,76 / 235,63. L'équipe réelle de la date reste à 4.
- [ ] G5 : on ne peut pas retirer de personnes.
- [ ] Autre prix négatif : « Simulation impossible ».
- [ ] Recharger la page : le prix, l'équipe, les frais et les financements sont inchangés.

## 7. Radar (« Ce qui coince »)

Alertes économiques attendues au départ :

- [ ] RAD-30 (à corriger) : G1, G4, G5, G11.
- [ ] RAD-31 (à savoir) : G2, G6, G7.
- [ ] RAD-33 : G5 (cachets incomplets), G8 (modèle incomplet).
- [ ] RAD-37 : spectacle B.
- [ ] G9 : seulement RAD-35 (prix manquant). G10 : aucune alerte.
- [ ] « Voir ce qui débloque » mène à la carte Paratge de la date.
- [ ] G11 : générer le contrat, puis « Marquer comme signé » : la fenêtre Radar montre RAD-30 et laisse continuer.

## 8. Droits (se connecter en membre, fenêtre privée)

- [ ] Aucune carte Paratge sur les dates, aucun « Mon modèle » ni financement sur les spectacles.
- [ ] Pas d'onglet « Paratge » ; `/structure/paratge/` donne un refus (403).
- [ ] « Ce qui coince » ne montre aucune alerte RAD-30, 31, 33 ou 37.
- [ ] Le formulaire d'un spectacle ne propose pas les champs du modèle.

## 9. Clavier, lecteur d'écran, sans JavaScript (jamais vérifiés à la main)

- [ ] « Et si… » au clavier : Tab et Espace suffisent, le focus reste sur la case cochée.
- [ ] Un lecteur d'écran (NVDA) annonce le nouveau résultat.
- [ ] JavaScript désactivé : « Calculer », « Enregistrer les frais » et l'ajout d'un financement fonctionnent.

## Points connus, à juger pendant la recette

- Une date sans prix affiche quand même « Perte » sur sa carte.
- RAD-37 écrit « 2000,00 € » sans séparateur de milliers ; les cartes écrivent les montants sans espace entre les milliers.
- Non couvert en V0 : tournée, contre-proposition, « option confirmée ».

## Noter un problème

Étape, date ou spectacle, attendu, obtenu, capture d'écran.

# Bòrd Pro — Recette n°2 (10/12/2026) : tickets pour Gaëtan

Dec 10, 2026 · @Someone · Validé par Jeff le 10/12/2026

> Recette faite sur l'app en ligne (`bordpro.osc-fr1.scalingo.io`), sans rien envoyer à personne. Rien n'est à coder avant validation du plan pour tout ce qui touche aux modèles, migrations et PDF (CLAUDE.md §9). Les numéros de tickets suivent la recette n°1 (derniers connus : NAV-04, STR-09, ORG-06, DAT-07, SPE-03, CTR-10, BRD-04, FDR-04) : **à recaler** si des numéros ont été utilisés depuis. Deux nouveaux préfixes : **PAR** (Paratge) et **ART** (Bòrd Artiste), plus **OFF** (offre et abonnements).

## 0. En bref

1. **Les chiffres d'abord (P1)** : le devis et le prix de la date ne sont pas reliés ; « Reste à encaisser 0 € » cache ce qui reste à facturer ; le résultat d'une date oublie les charges.
2. **Paratge à mettre en avant (P1)** : c'est notre argument de vente. Il doit apparaître **au moment où l'on fixe le prix**, pas en bas de la fiche date.
3. **Ordre et clics (P2)** : Budget avant Contrat, Devis en premier, pas d'envoi par défaut juste après la création d'une date.
4. **Bòrd Artiste (P2)** : la moitié de la spécification du 12/11 manque (Waze, cachets et 507 h, agenda, alertes).
5. **Avant toute vente (P1)** : brancher Stripe et les plafonds de l'offre Découverte.

**Date de test à utiliser** : 20/03/2027, Le Sonambule, Jo2PLainp Live (`/dates/14/`), prix 1 500 € HT, avec un devis brouillon à 1 700 € (cession 1 500 € + défraiement 200 €). Exemple « charges » : date du 12/12/2026 (`/dates/10/`).

## 1. Tickets

| ID | Type | Prio | Constat (vérifié le 10/12) | Attendu | Test d'acceptation |
| --- | --- | --- | --- | --- | --- |
| CTR-11 | Bug | P1 | Devis brouillon à 1 700 € (cession + défraiement) : « Prix prévu » et « Reste à facturer » de la date restent à 1 500 €. Non testé après émission (pour ne pas consommer de numéro). | Le devis et le prix de la date sont reliés. À la validation du devis, proposer : « Mettre à jour le prix de la date ? ». Distinguer **prix de cession** et **frais annexes** (défraiements, hébergement…). | Devis validé à 1 700 € → la date affiche cession 1 500 € + frais 200 €, reste à facturer 1 700 €. |
| BRD-05 | Bug | P1 | Accueil et Bord : « Reste à encaisser 0 € » alors que 1 050 € HT ne sont pas facturés (prévu 5 350 €, facturé 4 300 €). | Deux vignettes : **Reste à facturer (HT)** et **Reste à encaisser** (factures émises non payées), chacune avec la liste des dates concernées. | Sur 2026 : Reste à facturer = 1 050 €, liste cliquable des dates. |
| DAT-08 | Bug | P1 | Date du 12/12 : « Dépensé » compte le cachet brut (200 €) ; le coût employeur estimé (290 €) est affiché à côté mais pas déduit. Reste réel 790 € au lieu de 700 €. Paratge donne un 3e chiffre. | **Un seul résultat** par date, charges estimées incluses (même repère que Paratge : brut × 1,45, décision D4). Supprimer l'encadré technique sur les doublons de cachets. | Date du 12/12 → résultat 700 €, identique dans la fiche date, le Bord et Paratge. |
| BRD-06 | UX | P2 | Bord : Encaissé TTC (4 570 €) supérieur au Facturé HT (4 300 €) sur la même ligne. Incompréhensible. | Une seule base (HT ou TTC) par ligne de chiffres, ou une ligne d'explication de l'écart. | Les quatre montants de la ligne sont dans la même base. |
| PAR-01 | Feature | P1 | Étape « Quand et à quel prix ? » : le champ Prix HT est nu. Paratge n'apparaît qu'en bas de la fiche date, après la Régie. | Panneau Paratge **en direct** à côté du champ Prix : feu Saine / Juste / Perte, prix plancher, prix conseillé, solde estimé. Calcul en HTMX à la saisie (pas de JS lourd). | Saisir 1 000 € puis 1 500 € → le feu et le solde changent sans recharger la page. |
| PAR-02 | Feature | P1 | Paratge est en bas de la fiche date. | Feu + solde estimé dans l'**en-tête** de la fiche date, à côté du prix de cession, avec lien « Et si… ». | Visible sans faire défiler. |
| PAR-03 | Feature | P2 | Pas d'aide à la négociation. | Sur une date en **option** : bouton « Préparer une contre-proposition » (prévu dans la spécification Paratge). | Bouton visible sur une date en option, absent sur une date signée. |
| PAR-04 | Feature | P2 | — | Devis : rappel discret si le total HT passe **sous le prix plancher**. Aucun blocage (décision D5). | Devis à 1 000 € sur la date de test → message affiché, émission possible. |
| PAR-05 | Feature | P3 | — | Pastille de feu par date dans la liste des dates et sur l'Accueil. | Feu visible sur chaque ligne. |
| PAR-06 | UX | P2 | Date de test : prix demandé 1 500 €, « prix conseillé » 1 387,50 €. On croit qu'on demande trop. | Revoir le libellé (ce que représente le chiffre) ou la formule. **Décision de Jeff à prendre.** | Libellé validé par Jeff. |
| PAR-07 | Feature | P2 | Paratge est réservé à l'offre Collectif. | Le **feu** est visible dans toutes les offres ; chiffres détaillés et « Et si… » réservés à Collectif, avec une phrase et un lien vers l'offre (règle NAV-D5). | En Pilotage : feu visible, détail remplacé par l'explication. |
| DAT-09 | UX | P2 | Fiche date : volets dans l'ordre Contrats, Budget, Social, Régie. | **Budget avant Contrat** (le devis précède le contrat) : Budget, Contrats, Social, Régie. Menu de la date et pastilles C/B/S/R dans le même ordre. | Ordre identique partout. |
| CTR-12 | UX | P2 | « Devis et factures » : « Facture d'acompte » en bouton principal, « Devis » en dernier. | Ordre : **Devis**, Facture d'acompte, Facture de solde, Facture totale. Bouton principal = la prochaine étape logique (Devis s'il n'y en a pas). | Sans devis : Devis est le bouton corail. |
| DAT-10 | UX | P2 | Juste après « Créer la date », une fenêtre propose d'envoyer le formulaire à l'organisateur, avec « Envoyer » en bouton principal. Risque d'envoi involontaire. | « Plus tard » en bouton principal, ou un simple encart non bloquant dans la fiche date. | Après création, aucun envoi possible en un seul clic réflexe. |
| ORG-07 | UX | P3 | Étape Lieu : « Le Sonambule (lieu habituel) » est signalé mais pas présélectionné. | Présélectionner le lieu habituel de l'organisateur. | Organisateur Le Sonambule → lieu déjà choisi. |
| CTR-13 | Bug | P3 | Devis : « Le brouillon est créé » s'affiche deux fois. | Un seul message. | — |
| SPE-04 | Feature | P2 | Ma structure › Spectacles : liste sans chiffres. | Par spectacle : nombre de dates, CA prévu et encaissé, cachets bruts, coût employeur estimé, résultat. **Filtre par groupe / artiste.** | Filtre « Jo2PLainp » → seuls ses spectacles et leurs totaux. |
| ART-01 | Feature | P2 | Feuille de route : « Itinéraire » ouvre OpenStreetMap avec la **ville seule**, sans l'adresse du lieu. | Bouton **« Ouvrir dans Waze »** (lien externe) + lien carte, avec l'adresse complète du lieu. Aucun calcul d'itinéraire (CLAUDE.md §10). | Clic → Waze sur l'adresse exacte du lieu. |
| ART-02 | Feature | P2 | Absent. | Écran **Mes cachets / Mes heures** : compteurs confirmés et à venir, brut, jauge vers 507 h (repère seulement), récapitulatif mensuel PDF. Spécification Bòrd Artiste §2.4. | Artiste avec 4 dates → compteurs et jauge cohérents avec Social. |
| ART-03 | Feature | P3 | Agenda : seulement un fichier .ics par date. | Vue mois + lien d'abonnement agenda secret et révocable (spéc. §2.3). | Abonnement ajouté une fois, nouvelles dates qui apparaissent seules. |
| ART-04 | Feature | P2 | La date du 23/07/2027 est « Annulée » sans aucune alerte dans l'espace artiste. | **Bandeaux de changements** sur l'accueil de l'artiste (annulation, nouvel horaire, nouvel hébergement), à fermer une fois lus (spéc. §2.1). Orféo Mobile prévient déjà des changements (sources de la spéc. du 12/11). | Annuler une date → bandeau visible chez l'artiste jusqu'à fermeture. |
| OFF-01 | Feature | P1 | « Compte et offre » : « pas encore d'offre payante » alors que les liens de paiement Stripe sont actifs. Plafonds Découverte non appliqués (ce compte a 3 spectacles). | Brancher Stripe (Checkout, webhooks) et les plafonds Découverte : 10 dates actives, 30 contacts, 1 spectacle. Voir `stripe-abonnements-bord-pro.md` §4. | Compte Découverte → 11e date refusée avec un message et un lien vers les offres. |
| CTR-14 | À vérifier | P2 | Le devis affiche l'exonération « art. 261-7-1° b du CGI » (associations). | Vérifier le régime choisi dans la fiche structure ; pour un entrepreneur individuel en franchise, on attendrait plutôt « art. 293 B » (**hypothèse**). À faire valider par le juriste (tâche bp14). | Mention conforme au régime de la structure. |

## 2. Maquettes

Ces maquettes montrent l'intention, pas le design final : suivre la charte (corail réservé à l'action principale, état toujours écrit en toutes lettres, jamais signalé par la couleur seule).

### Maquette 1 — Création de date, étape Prix (PAR-01)

*Diagram: Le prix se fixe avec Paratge sous les yeux (Création de date · étape Prix avec le panneau Paratge)*

Le panneau se recalcule à chaque saisie du prix (HTMX). Chiffres repris de la date de test du 20/03/2027.

### Maquette 2 — En-tête de la fiche date (PAR-02, PAR-03, DAT-09)

*Diagram: Le prix et son feu Paratge en tête de la fiche date (Fiche date · en-tête avec feu Paratge et volets réordonnés)*

Le feu reste visible dans toutes les offres ; le détail et « Et si… » sont réservés à Collectif (PAR-07).

### Maquette 3 — Bord (BRD-05, BRD-06)

*Diagram: Le Bord montre ce qui reste à facturer, pas seulement à encaisser (Bord · vignettes avec Reste à facturer et liste des dates)*

Montants du Bord 2026 relevés le 10/12. La ligne de la liste est un exemple : le détail par date reste à vérifier dans l'app.

## 3. Ordre de travail proposé

1. **Sprint chiffres** : CTR-11, BRD-05, DAT-08, BRD-06.
2. **Sprint Paratge** : PAR-01, PAR-02, PAR-06 (après décision de Jeff), puis PAR-03, PAR-04, PAR-07.
3. **Avant la mise en vente** : OFF-01, CTR-14.
4. **Confort** : DAT-09, CTR-12, DAT-10, SPE-04, ORG-07, CTR-13.
5. **Bòrd Artiste** : ART-04, ART-01, ART-02, puis ART-03.

## 4. Ce qui fonctionne bien (à garder)

- Création d'une date en 5 étapes claires, avec récapitulatif modifiable.
- Devis pré-rempli avec le prix de cession.
- Fiche structure complète (SIRET, TVA, IBAN, médiateur, numérotation verrouillée après la première facture).
- Cachet de référence sur la fiche de chaque artiste ; page Social du mois avec coût employeur estimé et export pour la paie.
- Espace artiste : prochaine date, feuille de route, déclaration de frais avec photo, suivi du remboursement, ajout à l'agenda par date.

Architecture de référence : doc « Bòrd Pro — Architecture de navigation (pour le dev) » et Whiteboard « Arborescence de l'app ».

## 5. Suite : recette n°3

Les retours du 14/12/2026 et les suivants sont regroupés dans le document [Bòrd Pro — Recette n°3 : tickets pour Gaëtan](https://claude.ai/artifact/AweryUitAY5DTG1qheWhz3) (CTR-15, DAT-11, STR-10, PAR-08, FDR-05).

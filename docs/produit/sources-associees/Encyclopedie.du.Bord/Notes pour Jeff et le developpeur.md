# Encyclopédie du Bòrd : notes pour Jeff et le développeur

14 décembre 2026. Ce document n'est pas destiné aux testeurs.

## Comment les fiches ont été vérifiées

- Base : code de la branche `production` (fc36d43), lancé en local avec les données de démonstration. Rien n'a été touché en ligne.
- Vérifié par exécution : création de date, acompte, solde, paiement, annulation, réactivation, génération, envoi et signature du contrat.
- Repris des écrans et du code, sans exécution complète : acceptation du devis, invitations par e-mail, comptes artistes, formulaires en ligne, import CSV, géocodage, envoi réel des e-mails.
- À faire : relire les fiches en cliquant sur app.bordpro.fr, sur ordinateur et sur téléphone.
- La branche `main` ajoute des formules (Découverte, Pilotage, Collectif) qui limitent des fonctions. À leur mise en ligne, les fiches 01, 04, 07, 08 et 09 seront à mettre à jour.

## À traiter avant les tests

| Priorité proposée | Type | Constat | Suggestion |
|---|---|---|---|
| P1 | Bug | Sur une date sans pourcentage d'acompte, **Facture d'acompte** crée « Acompte de 0 % », 0,00 €. Elle s'émet définitivement et consomme un numéro (reproduit). | Bloquer l'émission à 0 €, ou demander le pourcentage au clic |
| P1 | Feature | Aucun écran pour changer le jour, le lieu, l'organisateur ou le spectacle d'une date (lu dans le code). Un report oblige à annuler et recréer. | Ajouter « Reporter la date » avec historique, et une règle pour les documents déjà émis |
| P2 | À vérifier | L'application parle encore du GUSO : champ **N° GUSO** (fiche équipe, formulaire en ligne, exports), texte du PDF de la Navette, page de confidentialité. Les fiches ne le mentionnent plus. | Retirer le champ et la mention pour le public professionnel |
| P2 | UX | Le PDF de la Navette tutoie (« Complète », « Fais la paie ») et affiche « Offre Collectif » (lu dans le code). | Vouvoyer, retirer la mention d'offre |
| P2 | Feature | **Mon modèle** ne multiplie que les artistes : les techniciens sont à glisser dans les frais techniques, cotisations calculées à la main. | Ajouter nombre et cachet des techniciens au modèle |
| P3 | Feature | Paratge ne propose pas de ligne pour la commission d'un chargé de diffusion ou d'un agent. | Ajouter un taux de commission (le calcul le prévoit déjà) |
| P3 | UX | Radar : « les balances est prévue après le concert » (faute d'accord). | Corriger l'accord |

## À réfléchir : gérer toute la structure ?

Aujourd'hui, les fiches présentent Bòrd Pro comme un outil d'économie de tournée.

| Outil | Ce qu'il annonce | Source |
|---|---|---|
| Bòrd Pro | Dates, contrats, factures, dépenses, modèle économique par spectacle. Exports CSV | Code de la version en ligne |
| Orféo | Module budget (projet, date, spectacle), factures, export vers la comptabilité et la paie (sPAIEctacle) | [Module budget](https://orfeo.pro/blog/spectacle-vivant-orfeo-permet-de-gerer-le-budget-en-equipe-et-en-temps-reel), [export](https://www.orfeo.pro/blog/tourneurs-gerez-ladministratif-de-vos-dates-de-a-a-z) |
| Bob Booking | Budgets, devis, contrats, factures, récapitulatifs de paie, exports comptables. Dès 33 € HT/mois (Open), 205 € HT/mois (Classic) | [Tarifs](https://bob-booking.com/tarifs/) |

**Déduction, à confirmer par une démonstration :** d'après ces pages, ni Orféo ni Bob Booking ne remplace un logiciel de comptabilité ou de paie ; ils exportent vers eux.

**Recommandation :** ne pas viser la comptabilité. Si l'on élargit, commencer par un budget annuel de la structure qui additionne les tournées et les charges fixes, avec export.

## Choix de rédaction

- Vouvoiement, comme dans l'application.
- Les boutons sont cités en gras, tels qu'affichés.
- Aucune promesse sur ce qui n'existe pas (signature en ligne, paie, envoi automatique).

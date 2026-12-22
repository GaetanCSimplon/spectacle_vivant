# Point Bòrd Pro — 21 décembre 2026

## En bref
- **En production** (`app.bordpro.fr`) : la version du **9 décembre**.
- **Terminé mais pas en ligne** : 47 lots de travail (#489 à #540) : formules, abonnements, signature en ligne, aide, nouveau site.
- **Pour le mettre en vente** : essayer puis configurer Stripe, valider les textes et le juridique, livrer, brancher `www.bordpro.fr`.

## 1. Ce qui change par rapport à la production

| Sujet | Ce que l'utilisateur verra | Reste à vérifier |
|---|---|---|
| **Formules** | Découverte (gratuite 1 an : 10 dates à venir, 30 contacts, 1 spectacle, 1 accès), Pilotage (Radar, feuilles de route, social, exports), Collectif (en plus : Paratge, Bòrd Artiste, signature, 5 accès). Les structures actuelles passent en Collectif « offert ». | — |
| **Abonnements** | Page « Compte et offre » : choisir et payer (Stripe), gérer ou résilier. Pilotage 20 €/mois ou 216 €/an, Collectif 30 € ou 324 €, accès artiste en plus 5 € ou 54 €. Accès bloqué après résiliation, données conservées. Éteint tant qu'on ne l'allume pas. | Jamais essayé avec un vrai compte Stripe |
| **Signature en ligne** (Collectif) | Le propriétaire envoie le contrat, l'organisateur signe avec un code reçu par e-mail, certificat PDF. | Textes par le juriste ; essai réel de bout en bout |
| **Retours de la recette du 10/12** | Un seul résultat par date (coût employeur compris), « Contre-proposition », Bòrd en HT / TTC, changements signalés aux artistes, liens « Ouvrir dans… ». | Les liens sur un vrai téléphone |
| **Aide (« Encyclopédie du Bòrd »)** | Pages publiques `/aide/` et bulles « ? » sur six écrans. | Relecture des fiches dans l'application |
| **Présentation des écrans** | Radar, contrat, date, Paratge, « Compte et offre », « Accès » et aide retravaillés. | Quelques écrans à relire à l'œil |
| **Nouveau site** | Accueil, Fonctionnalités, Tarifs, Questions fréquentes, Contact, d'après les maquettes, avec captures réelles. | Accord sur les textes ; `www` pas branché |

### Écarts voulus entre le site et les maquettes (à valider ensemble)
- Radar et Paratge sont présentés comme existants (la maquette les disait « à venir »).
- Marqués « À venir » : vue de tournée multi-dates, itinéraire sur carte, bilan de fin de tournée.
- Retirés : application mobile de gestion, « iOS / Android », synchronisation Google Agenda (nous avons un export d'agenda).
- Slogan de la charte, « Bòrd Pro » jamais en capitales, captures réelles à la place des visuels.
- Page Questions fréquentes : votre texte, corrigé d'après l'application ; retirés : facture électronique, licence d'entrepreneur, deux structures juridiques.

## 2. Ce qui reste à faire

### A. Brancher Stripe (détail : `docs/technique/mise-en-place-stripe.md`)

| Étape | Qui |
|---|---|
| 1. En mode test : créer les 6 prix avec les noms exacts, activer le portail client, régler les e-mails (couper le rappel de fin d'essai de Stripe) | Associé |
| 2. Transmettre la clé de test par un canal sûr, ou donner un accès au compte | Associé |
| 3. Essai complet en local : essai gratuit, paiement, changement de formule, résiliation, blocage | Développeur |
| 4. En mode réel : mêmes réglages, clé restreinte, webhook `https://app.bordpro.fr/stripe/webhook/` | Associé |
| 5. Livrer, ajouter les clés sur Scalingo, envoyer un événement de test | Développeur |
| 6. Allumer (`SUBSCRIPTIONS_ENABLED=True`), faire un vrai paiement puis le rembourser | Les deux |

### B. Livrer en production (`docs/technique/livraison.md`)
Sauvegarde manuelle de la base, 7 migrations (ajouts seulement), vérifier que les structures existantes sont bien « offertes », `check --deploy`. Vérifier aussi : adresse IP enregistrée à la signature, et réglages SPF / DKIM / DMARC des e-mails.

### C. Mettre le site sur `bordpro.fr`
Le code est prêt et inactif. Prévu (décision du 21/12) : le site sur **`www.bordpro.fr`**, `bordpro.fr` qui y renvoie, l'application **reste** sur `app.bordpro.fr` (sinon les liens déjà envoyés cassent).

À faire après la livraison (détail : `guide-mise-en-ligne.md`, 2 bis ; rien n'a été essayé) :

| Étape | Qui |
|---|---|
| 1. Scalingo : ajouter le domaine `www.bordpro.fr` | Développeur |
| 2. OVH : supprimer les enregistrements existants sur `www`, créer un CNAME vers `bordpro.osc-fr1.scalingo.io.` | Associé |
| 3. Attendre le certificat HTTPS | — |
| 4. Scalingo : `DJANGO_VITRINE_HOST=www.bordpro.fr` ; ajouter `www.bordpro.fr,bordpro.fr` à `DJANGO_ALLOWED_HOSTS` et `https://www.bordpro.fr` à `DJANGO_CSRF_TRUSTED_ORIGINS` ; **ne pas changer** `DJANGO_SITE_DOMAIN` | Développeur |
| 5. Redéployer, tester, adapter la surveillance UptimeRobot | Développeur |
| 6. En dernier : `SITE_INDEXABLE=True` (ouverture aux moteurs de recherche) | Développeur |

**Et `bordpro.fr` sans `www` ?** OVH n'accepte pas de CNAME sur le nom nu. Deux voies :
- **Hébergement web OVH** qui redirige vers `www` : simple, le reste de la zone DNS ne bouge pas. À vérifier : est-il inclus avec le nom de domaine ?
- **Déplacer la zone DNS** chez un fournisseur qui le permet : il faut tout recopier (e-mails, Brevo), et la sécurité HTTPS s'étendrait à tous les sous-domaines, webmail compris.

`www.bordpro.fr` fonctionne sans cette étape. Si l'on voulait que l'adresse **affichée** soit `bordpro.fr` (et non `www`), il faudrait la seconde voie, `DJANGO_VITRINE_HOST=bordpro.fr`, et un petit développement pour renvoyer `www` vers `bordpro.fr`.

### D. Avant d'ouvrir au public

**Juridique**
- [ ] Conditions d'utilisation : tarifs, durée, résiliation, tribunal, médiation (crochets « À compléter » encore visibles).
- [ ] Conditions générales de vente.
- [ ] Confidentialité : durée de conservation des preuves de signature et des factures après suppression.
- [ ] Factures d'abonnement : mentions à valider (vendeur : HopHopHop Conseil).
- [ ] Juriste : contrat de cession, clauses libres, exonération de TVA, certificat et mention « Bon pour accord ».

**Vérifications**
- [ ] Recette sur la production.
- [ ] Site : contrôle d'accessibilité et navigation au clavier.
- [ ] Vrais téléphones (iPhone surtout) : signature, feuille de route, espace artiste.
- [ ] Copie des sauvegardes hors de Scalingo.

**Défauts connus, à corriger avant d'ouvrir** (signalés au 18/12, l'aide prévient l'utilisateur)
- [ ] Une facture d'acompte sans pourcentage saisi est créée à 0,00 € et peut être émise.
- [ ] On ne peut pas reporter une date (ni changer lieu, organisateur ou spectacle) : il faut l'annuler et la recréer.

**Plus petit, côté développeur**
- [ ] Artiste d'une structure sortie de Collectif : page d'erreur sans explication.
- [ ] Sentry peut recevoir le contenu d'un formulaire en cas d'erreur.
- [ ] Mise à jour des bibliothèques en attente (#524).

## 3. Questions à trancher en réunion

**Sortie**
1. Quelle date de lancement ? On attend les abonnements (décision du 16/12), ou on livre avant, paiement éteint ?
2. Inscription : toujours sur invitation, ou ouverte à tous ? (le site s'adapte par un réglage)
3. Les structures « offertes » (testeurs) : jusqu'à quand, et à quelles conditions ensuite ?
4. `bordpro.fr` sans `www` : quelle voie ?

**Offre et argent**
5. Passer en Collectif pendant l'année gratuite la rend gratuite jusqu'à son échéance : voulu ?
6. Votre document d'offre promet des fonctions écartées (jauge des 507 heures, récapitulatif France Travail, alertes dès l'ouverture) : corriger l'offre ou les prévoir ?
7. Vendre Collectif avec des fonctions « À venir » (tournée multi-dates, bilan) : d'accord ?
8. Qui valide les factures d'abonnement et les conditions de vente (comptable, juriste) ? Quand ?

**Site**
9. Textes, captures et écarts de la section 1 : validés ?
10. Suivi de fréquentation : aucun aujourd'hui, en veut-on un ?

**Produit**
11. Recette n°3 (retours du 14/12 : CTR-15, DAT-11, STR-10, PAR-08, FDR-05) : avant ou après le lancement ?
12. Défauts « facture à 0 € » et « report de date » : avant le lancement ?
13. « Prix conseillé » de Paratge : libellé ou formule à changer ?

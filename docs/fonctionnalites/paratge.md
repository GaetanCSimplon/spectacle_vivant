# Fonctionnalité : Paratge V0 (« Mon modèle » et « Et si… »)

## Objectif
Dire à l'artiste ce que doit valoir une date (prix plancher, prix conseillé, cachet maximum), si elle tient (feu Saine / Juste / Perte) et ce qui peut la débloquer (« Et si… »), à partir du modèle économique de chaque spectacle. Paratge calcule et prépare ; il ne modifie ni n'envoie rien. Les constats économiques sont affichés par Radar. Périmètre : la V0 de la spécification (§10) ; la tournée (R1) fera l'objet d'un chantier séparé.

## Documents de référence
- docs/marque/sources-associe/RADAR-PARATGE/03-PARATGE-agent.md (fait foi : formules §4, jeu de test §4.3)
- docs/marque/sources-associe/RADAR-PARATGE/01-A-LIRE-EN-PREMIER.md
- docs/marque/sources-associe/RADAR-PARATGE/04-PARATGE-nom-et-sens.md (vocabulaire, orthographe)
- docs/marque/sources-associe/RADAR-PARATGE/02-RADAR-copilote.md §9 (interconnexion)
- docs/marque/sources-associe/RADAR-PARATGE/05-paratge-outil-modele-economique.html et `PARATGE - HopHopHop.xlsx` (outil d'origine, pour comparer)
- CLAUDE.md §6.2, DESIGN.md, docs/technique/verification-visuelle.md

## Découpage en PR
- [x] PR 1 — La formule unique et les repères de la structure
  - Objectif : la seule fonction de calcul de Paratge (solde prévisionnel, prix plancher, prix conseillé, cachet maximum, dates pour amortir, feu), pure, en `Decimal` ; réglage des repères (taux de charges existant, provision imprévus 5 %, marge de sécurité 10 %) sur « Ma structure › Paratge ». Pas de champ commission (0 %, masquée) : paramètre de la fonction seulement.
  - Fichiers : apps/finance/services.py ; apps/tenants/models.py (+ migration) ; apps/tenants/views.py, forms.py ; templates/tenants/paratge.html.
  - Tests : les 5 cas du §4.3 au centime ; « — » si 1 − k − r (− m) ≤ 0 ; « jamais à ce prix » ; 0 date prévue ; 403 pour un membre ; valeurs hors bornes refusées.
  - Documents à relire : 03 §2 et §4 ; CLAUDE.md §6.2.
  - Risques : arrondi (au centime seulement à la fin) ; migration `tenants`.
- [x] PR 2 — « Mon modèle » sur le spectacle
  - Objectif : bloc « Mon modèle » dans le formulaire et la fiche du spectacle (cachet brut par artiste, technique, route, administratif / paie, autres frais, coût de création, dates prévues ; choix du surplus reporté en PR 3) ; « date type » calculée au prix indicatif. Le nombre d'artistes payés réutilise `Show.artists_count`.
  - Fichiers : apps/catalog/models.py (+ migration), forms.py, views.py ; templates/catalog/show_form.html, show_detail.html.
  - Tests : enregistrement ; bloc invisible et non modifiable pour un membre ; isolation (404) ; calcul de la date type.
  - Documents à relire : 03 §2 ; DESIGN.md.
  - Risques : migration `catalog` ; disposition du formulaire en blocs (test « aucun champ perdu »).
- [x] PR 3 — Les financements du spectacle
  - Objectif : liste de financements sur la fiche du spectacle (type, montant, état envisagé / demandé / acquis, affectation création / diffusion) ; seuls les acquis comptent, les autres affichés « en attente » ; choix du surplus (reporté de la PR 2), proposé seulement s'il y a un surplus.
  - Fichiers : apps/catalog/models.py (`ShowFunding`, TenantOwnedModel, + migration) ; vues HTMX d'ajout, modification, suppression ; fragment de gabarit ; export et suppression de compte.
  - Tests : isolation (404, absent des listes, test de couverture) ; seuls les acquis comptent ; surplus et ses trois choix ; montant négatif refusé ; propriétaire seul.
  - Documents à relire : 03 §3.
  - Risques : nouveau modèle (export des données, suppression de compte).
- [x] PR 4 — Les frais de la date et la carte Paratge sur la date
  - Objectif : frais technique, route, administratif, autres sur la date, copiés du spectacle à la création et modifiables ; frais vide = valeur du spectacle (dates anciennes). Plateau = cachets de l'équipe de la date s'il y en a, sinon artistes × cachet du modèle. Carte sur la fiche de la date : solde prévisionnel « estimation », prix plancher, prix conseillé, cachet maximum, feu (texte + couleur).
  - Fichiers : apps/gigs/models.py (+ migration), apps/gigs/services.py (copie à la création) ; apps/finance/services.py (assemblage des données d'une date) ; formulaire et vue des frais ; gabarit de la fiche de la date ; éventuellement seed_demo.
  - Tests : copie à la création ; repli sur le spectacle ; cachets de l'équipe prioritaires ; date annulée ; données incomplètes (rien de faux affiché) ; propriétaire seul ; isolation.
  - Documents à relire : 03 §2 et §4 ; docs/technique/verification-visuelle.md.
  - Risques : migration `gigs` ; ne pas confondre avec « reste prévu » et « reste réel » (inchangés).
- [x] PR 5 — Les constats Paratge dans Radar
  - Objectif : règles RAD-30 (feu Perte, à corriger), RAD-31 (feu Juste), RAD-33 (cachets ou taux manquants), RAD-37 (surplus d'aide à la création, sur le spectacle), lisant la formule ; bouton « Voir ce qui débloque » vers la carte de la date ; RAD-30 visible dans la modale existante de signature.
  - Fichiers : apps/radar/rules.py, views.py ; gabarits Radar.
  - Tests : chaque règle déclenchée et non déclenchée ; aucun constat économique pour un membre ; rien ne bloque.
  - Documents à relire : 03 §8 et §9 ; 02 §9.
  - Risques : numéros RAD-40 à 42 déjà pris dans le code (sans effet sur la V0).
- [x] PR 6 — « Et si… » sur la date
  - Objectif : leviers cochables sur la carte de la date (autre prix, retirer un membre, frais pris en charge par l'organisateur, financements en attente obtenus) ; recalcul HTMX ; rien n'est enregistré.
  - Fichiers : vue renvoyant un fragment ; templates/…/_paratge_card.html ; un peu d'Alpine si besoin.
  - Tests : effet de chaque levier ; aucune écriture en base ; propriétaire seul ; isolation ; prix négatif ou membre d'une autre date refusés.
  - Documents à relire : 03 §5 et §6.
  - Risques : sécurité (membre proposé limité à la date) ; accessibilité des cases et de la zone mise à jour.

## Décisions prises
- 2026-12-07 — Périmètre limité à la V0 (§10 de la spécification) ; tournée, jours à vide, prévu / réel, contre-proposition et devis brouillon, avant / après et graphiques renvoyés à un chantier « Paratge R1 ».
- 2026-12-07 — « Mon modèle » et financements sur la fiche du spectacle ; repères dans « Ma structure › Paratge » ; tout est réservé au propriétaire ; pas de restriction par formule tant que les abonnements n'existent pas.
- 2026-12-07 — Option 3b : les frais de la date sont copiés du spectacle à la création et modifiables sur la date ; les cachets viennent de l'équipe de la date quand elle existe.
- 2026-12-07 — Trois montants distincts conservés : « reste prévu », « reste réel » (Bòrd, inchangés) et « solde prévisionnel » (Paratge, estimation) ; chacun calculé par une seule fonction de apps/finance/services.py.
- 2026-12-07 — §12 de la spécification validé : ligne « administratif / paie » reprise ; commission à 0 % et masquée ; « 507 h » non reprises.
- 2026-12-16 — Recette du 10/12 (DAT-08) : les « restes » d'une date comptent le coût employeur (coût réel saisi, sinon estimation). Le « solde prévisionnel » de Paratge garde sa formule, avec le même coût d'équipe ; la carte explique l'écart.
- 2026-12-07 — PR 1 : le taux de charges (`employer_cost_rate`) quitte « Fiche › Social » et se règle seulement dans « Ma structure › Paratge » ; il sert toujours à l'écran Social.
- 2026-12-07 — PR 1 : les trois repères se saisissent en pourcentages entiers et sont stockés en fractions.
- 2026-12-07 — PR 1 : le feu compare les montants arrondis au centime (ceux affichés) ; avec 0 artiste le cachet maximum vaut « — » ; sans prix conseillé calculable, « Perte » si le solde est négatif, sinon « Juste ».
- 2026-12-07 — PR 2 : le choix du surplus passe en PR 3 (sans financement, il n'aurait aucun effet).
- 2026-12-07 — PR 2 : la date type exige le cachet brut et au moins 1 artiste, plus les dates prévues si un coût de création est saisi ; un frais vide compte pour 0.
- 2026-12-07 — PR 3 : les financements se saisissent dans la carte « Mon modèle » de la fiche (pas de page dédiée), la carte entière est rechargée par HTMX ; une seule vue pour ajouter, modifier, supprimer et choisir le surplus ; suppression en un clic.
- 2026-12-07 — PR 3 : avec une aide à la diffusion acquise ou un surplus reporté, la date type exige les « dates prévues » ; sans coût de création saisi, toute aide à la création acquise est un surplus.
- 2026-12-07 — PR 3 : l'affectation « Une tournée » n'est pas proposée avant la R1.
- 2026-12-07 — PR 4 : les cachets de l'équipe ne comptent que si **tous** sont saisis, sinon le modèle du spectacle (mention « incomplets » sur la carte) ; une personne saisie à la main, sans champ cachet, est ignorée.
- 2026-12-07 — PR 4 : les cachets des techniciens comptent dans le plateau ; un cachet à 0 € ne compte pas comme personne payée ; le « cachet maximum » est alors « par personne payée ».
- 2026-12-07 — PR 4 : frais de la date vide = valeur actuelle du spectacle (0 saisi reste 0) ; modifiables même contrat signé (imprimés nulle part) ; pas de carte sur une date annulée ; export des frais pour le propriétaire seul.
- 2026-12-07 — PR 5 : RAD-30 est « À corriger » (spécification 03 §8, « C ») et non « Important » ; RAD-33 : une alerte par date ; les dates annulées, gratuites ou sans prix n'ont aucun constat économique.
- 2026-12-07 — PR 5 : RAD-37 apparaît sur « Ce qui coince » et le bouton Radar ; la fiche du spectacle montre déjà le surplus.
- 2026-12-07 — PR 5 : les fonctions de Radar prennent `owner=False` par défaut (un oubli masque un constat au lieu de le montrer à un membre) ; les listes de dates chargent en une fois l'équipe et les financements lus par Paratge (`PARATGE_READS`).
- 2026-12-07 — PR 6 : « hébergement et repas pris en charge » agit sur « autres frais » (pas de frais séparés sur la date) ; « option confirmée » renvoyée à la R1 (sans effet sur le solde d'une date) ; la carte Paratge reste en bas de la fiche.
- 2026-12-07 — PR 6 : « Et si… » est une requête GET qui n'écrit rien ; seuls les leviers qui peuvent changer le résultat sont proposés ; retirer des personnes n'est possible que si les cachets de l'équipe sont complets ; pas de volet s'il manque des données.

## Points en suspens
- À la livraison : migrations additives `catalog/0009_show_paratge_model` et `catalog/0010_show_funding`.
- Renuméroter les règles Radar RAD-40 à 42 du code (SIREN, licence, médiateur) avant Paratge R1, qui utilise ces numéros.
- Offre qui contiendra Paratge (spécification : « Collectif » ; formules annoncées : Découverte, Pilotage, Tournée Connectée) : à trancher au chantier des formules.
- Point D6 de la spécification : certaines aides à la diffusion peuvent devoir être rendues si une date est annulée (hypothèse, non traitée en V0).
- La spécification (03 §9) veut que la carte Paratge reprenne les alertes de complétude de la date (RAD-35…) : prévu dans aucune PR.
- La démo (`seed_demo`) ne remplit pas « Mon modèle » : la carte y indique les données manquantes.
- À la livraison : migration additive `gigs/0018_gig_paratge_costs`.
- À la livraison : migration additive `tenants/0024_paratge_rates`.
- RAD-29 et RAD-43 écrivent encore les montants avec un point (« 50.00 € ») au lieu d'une virgule.
- « Et si… » : lecteur d'écran, clavier et parcours sans JavaScript à vérifier à la main.

## Journal
- 2026-12-07 — Plan validé.
- 2026-12-07 — PR 1 faite (branche `feature/paratge-formule`) : formule unique et repères de la structure.
- 2026-12-07 — PR 2 faite (branche `feature/paratge-mon-modele`) : « Mon modèle » sur le spectacle.
- 2026-12-07 — PR 3 faite (branche `feature/paratge-financements`) : financements du spectacle et choix du surplus.
- 2026-12-07 — PR 4 faite (branche `feature/paratge-frais-date`) : frais de la date et carte Paratge.
- 2026-12-07 — PR 5 faite (branche `feature/paratge-radar`) : constats Paratge dans Radar.
- 2026-12-07 — PR 6 faite (branche `feature/paratge-et-si`) : « Et si… » sur la date. Paratge V0 est complet.

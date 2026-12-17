# Fonctionnalité : Formules (Découverte, Pilotage, Collectif)

## Objectif
Donner à chaque structure une formule (Découverte gratuite, Pilotage, Collectif) qui décide des fonctions accessibles et des limites. Une structure au-delà de ses limites garde ses données en lecture et ne peut plus en créer. Le paiement (Stripe) est un chantier séparé (`abonnements`) : ici, la formule se change dans l'admin.

## Documents de référence
- docs/marque/sources-associe/BORD_PRO_Offre_Commerciale_2026-12-10.docx (fait foi depuis le 2026-12-10 : Collectif, Paratge, Bòrd Artiste, signature « à l'étude », Découverte gratuite 1 an)
- docs/marque/sources-associe/BORD_PRO_Offre_Commerciale_Mise_A_Jour.docx (version précédente, remplacée ; disait « Tournée Connectée »)
- docs/fonctionnalites/chantiers-v1.md
- docs/marque/sources-associe/RADAR-PARATGE/03-PARATGE-agent.md (§ offres : Pilotage = Radar seul, Collectif = Radar + Paratge)
- docs/fonctionnalites/profils-utilisateurs.md, docs/fonctionnalites/application-artiste.md (accès gestionnaires et artistes)
- docs/produit/cahier-des-charges.md (§2 modèle économique, Q9 ; « 3 dates par an » à remplacer)
- CLAUDE.md (§6.1, §6.2 : aucune alerte ne bloque, les cas graves demandent une confirmation)

## Découpage en PR
- [x] PR 1 — Le socle : formule de la structure et page « Abonnement »
  - Objectif : le champ `Tenant.plan` (existant, inutilisé, valeur `free`) devient un `TextChoices` `decouverte` / `pilotage` / `collectif`. Migration de données : toutes les structures existantes passent en Collectif. Un seul service répond à « a accès à X ? » et « limite atteinte pour Y ? ». Un mixin de vue (sur le modèle d'`OwnerRequiredMixin`) et une variable de gabarit s'appuient dessus. Page « Ma structure › Abonnement » : formule, usage (dates, contacts, spectacles, accès) et tableau des formules ; pas de changement de formule en ligne.
  - Fichiers : `apps/tenants/models.py` (+ migrations de schéma et de données), `apps/tenants/plans.py` (nouveau : table des droits et limites, calcul de l'usage), `apps/core/views.py` (mixin), `apps/tenants/context_processors.py`, `config/settings/base.py`, `apps/tenants/views.py` et `urls.py`, gabarits de « Ma structure », admin du tenant.
  - Tests : chaque formule donne les bons droits et limites ; la migration met les structures existantes en Collectif ; l'usage compté ne lit que la structure courante (isolation) ; page accessible au propriétaire, refusée au gestionnaire si on la réserve au propriétaire.
  - Documents à relire : offre commerciale (tableau « Tous les accès »), CLAUDE.md §6.1.
  - Risques : migration de données sur la production (relire avant commit) ; valeur par défaut des nouvelles structures (voir « Décisions »).
- [x] PR 2 — Les limites de Découverte
  - Objectif : 10 dates, 30 contacts professionnels, 1 spectacle, 1 utilisateur. Une fois la limite atteinte : boutons de création remplacés par un message « Passez à Pilotage » (lien vers « Abonnement »), refus côté serveur en accès direct, rien de créé. Le reste reste lisible et modifiable. Invitations de gestionnaires réservées à Collectif.
  - Fichiers : vues de création de `apps/gigs/` (dont l'assistant de création de date et la duplication), `apps/addressbook/` (contacts, y compris import et création rapide HTMX), `apps/catalog/`, `apps/tenants/views.py` (Accès), gabarits et composant de message réutilisable dans `templates/components/`.
  - Tests : la 11e date, le 31e contact et le 2e spectacle sont refusés (création directe, HTMX, assistant, duplication, import) sans rien enregistrer ; supprimer une date libère une place ; Pilotage et Collectif sans limite ; isolation (les dates d'une autre structure ne comptent pas).
  - Documents à relire : offre commerciale (Découverte).
  - Risques : oublier un chemin de création (recherche exhaustive des `create` et `save` de ces modèles) ; définir ce qu'est un « contact professionnel » (voir « Points en suspens »).
- [x] PR 3 — Fonctions réservées à Pilotage et Collectif
  - Objectif : en Découverte, Radar (page, bouton, pastilles, modales, constats), feuilles de route (création et modification), documents de tournée, gestion sociale et navette, exports comptables et paie, agenda (`.ics`), comparaison prévu / réel et bilan détaillé, clauses libres du contrat sont masqués et refusés côté serveur, avec un message « Disponible avec Pilotage ». Le contrat de cession, les devis, les factures, les paiements et les dépenses restent. Les feuilles de route existantes restent consultables et leurs liens secrets actifs.
  - Fichiers : `apps/radar/` (vues, et l'endroit où le bouton et les pastilles sont injectés), `apps/roadmaps/views.py`, `apps/tenants/views.py` (Social, export de la navette), `apps/finance/views.py` (exports, bilan), `apps/gigs/views.py` (`GigIcalView`, `GigCalendarExportView`), `apps/documents/` (clauses libres), gabarits et menu.
  - Tests : pour chaque fonction, Découverte reçoit le refus et ne voit pas l'entrée, Pilotage y accède ; une feuille de route existante reste lisible et son lien public répond toujours ; les actions engageantes passent sans la modale Radar en Découverte.
  - Documents à relire : docs/produit/feuille-de-route.md (Radar), docs/fonctionnalites/navette-sociale.md.
  - Risques : fonction oubliée ; le repli sans JavaScript des modales Radar ; l'export complet des données (RGPD) n'est pas un « export comptable » et reste ouvert à tous.
- [x] PR 4 — Fonctions réservées à Collectif
  - Objectif : Paratge (repères, « Mon modèle », carte de la date, constats RAD-30, 31, 33, 37) et Bòrd Artiste (invitation d'un artiste, `/mon-espace/`) réservés à Collectif. Quota de 5 accès (gestionnaires et artistes confondus) au-delà duquel l'invitation est refusée, sauf accès artistes supplémentaires comptés par l'admin (pas encore facturés). La déclaration de frais par l'équipe (espace équipe par lien secret et `/mon-espace/`) est aussi réservée à Collectif ; la feuille de route partagée à l'équipe reste avec Pilotage. L'interface dit « Bòrd Artiste » (et non « Espace artiste ») comme l'offre. Mention « Signature électronique : à l'étude » sur la page « Compte et offre ».
  - Fichiers : `apps/tenants/views.py` (`ParatgeView`, Accès, invitation d'artiste), `apps/tenants/public_views.py`, `apps/catalog/` (modèle et financements), `apps/gigs/` (carte Paratge), `apps/radar/rules.py`, `apps/tenants/plans.py`, gabarits.
  - Tests : Pilotage n'accède ni à Paratge ni à l'espace artiste et ne voit pas les constats économiques ; en Pilotage, l'espace équipe par lien secret affiche la feuille de route mais refuse la déclaration de frais (les frais déjà déclarés restent visibles du gestionnaire) ; 6e accès refusé en Collectif ; un accès supplémentaire saisi dans l'admin autorise un artiste de plus mais pas un gestionnaire ; isolation des accès comptés.
  - Documents à relire : docs/fonctionnalites/paratge.md, docs/fonctionnalites/application-artiste.md, 03-PARATGE-agent.md (« Radar sans Paratge »).
  - Risques : la formule unique de `apps/finance/services.py` sert aussi au solde et au bilan : ne restreindre que l'affichage Paratge, pas le calcul ; un artiste déjà connecté quand la structure quitte Collectif.

## Décisions prises
- 2026-12-10 — « Tournée Connectée » s'appelle désormais **Collectif** ; Paratge est dans Collectif seulement, Pilotage a Radar sans Paratge.
- 2026-12-17 — Signature électronique simple intégrée retenue pour Collectif (F-46, `signature-electronique.md`) ; la mention « à l'étude » sera retirée par la PR 4 de ce chantier.
- 2026-12-10 — Signature électronique : prestataire en discussion ; affichée « à l'étude » (et non plus « à venir ») dans Collectif, rien n'est codé (offre du 2026-12-10).
- 2026-12-10 — Au-delà d'une limite ou après un passage à une formule inférieure : lecture seule de l'existant et blocage de la création ; aucune donnée supprimée.
- 2026-12-10 — Découverte : 10 dates au plus, quel que soit leur statut ; on compte les dates existantes (en supprimer une libère une place).
- 2026-12-10 — Toutes les structures existantes passent en Collectif jusqu'au branchement de Stripe ; les nouvelles aussi tant que l'inscription est sur invitation (à revoir au chantier `abonnements`).
- 2026-12-10 — Contrat « basique » de Découverte : génération du contrat de cession gardée, clauses libres et suivi documentaire complet réservés à Pilotage.
- 2026-12-10 — Budget « simplifié » de Découverte : paiements et dépenses gardés ; comparaison prévu / réel, bilan détaillé et Paratge retirés.
- 2026-12-10 — Feuilles de route d'une structure repassée en Découverte : consultables, liens secrets actifs, ni création ni modification.

- 2026-12-10 — PR 1 : l'onglet existant « Compte et offre » est enrichi (pas de nouvel onglet « Abonnement »). Nouvelles structures en Collectif par défaut.
- 2026-12-10 — PR 2 : une réponse d'organisateur qui ajouterait un contact au-delà de la limite est refusée en entier (rien n'est appliqué). L'import CSV crée ce qui rentre et ignore le reste. Les contacts comptés sont ceux de l'annuaire seulement.
- 2026-12-10 — Accès comptés : propriétaire et gestionnaires, invitations en cours, fiches Équipe avec compte. Contacts comptés : annuaire seulement.
- 2026-12-10 — Offre du 2026-12-10 : Découverte est **gratuite pendant 1 an**, sans carte bancaire ; rappel avant l'échéance, puis accès suspendu sans abonnement payant, données conservées. Relève du chantier `abonnements` (rien à coder ici).
- 2026-12-10 — Offre du 2026-12-10 : accès artiste supplémentaire à 5 € TTC / mois ou 54 € TTC / an (remise annuelle de 10 % appliquée), pris avec l'abonnement et à la même périodicité, ajoutable ou retirable ensuite. Facturation : chantier `abonnements`.
- 2026-12-10 — Frais déclarés par l'équipe depuis son téléphone : réservés à Collectif, car l'offre les range dans Collectif (« Partage en tournée », Bòrd Artiste, « frais déclarés par l'équipe »).
- 2026-12-10 — PR 4 : le propriétaire compte dans les 5 accès de Collectif. Les accès artistes supplémentaires (`Tenant.extra_artist_accesses`, admin) relèvent le quota des artistes seulement. Une structure qui quitte Collectif : `/mon-espace/` fermé (403) pour elle, comptes et données conservés.
- 2026-12-10 — Offre du 2026-12-10 : l'« application mobile de gestion » est retirée de Pilotage ; « Devis, contrats et factures » restent « basiques » en Découverte (déjà le cas : devis et factures gardés).

## Points en suspens
- Artiste d'une structure qui a quitté Collectif : il reçoit un 403 brut ; une page explicative reste à faire.
- « Vue de tournée multi-dates » et « bilan de fin de tournée et historique exportable » de Collectif : relèvent de Paratge R1, pas encore fait.
- L'offre du 2026-12-10 promet dans Bòrd Artiste ce que le produit a écarté (docs/fonctionnalites/application-artiste.md, décisions du 2026-12-08) : **jauge des 507 heures** (écartée : elle ne compterait que cette structure), **récapitulatif mensuel pour France Travail** (récapitulatif hors version) et **changements importants affichés dès l'ouverture** (bandeaux hors version). À trancher avec l'associée : corriger l'offre ou planifier ces fonctions.
- Découverte gratuite 1 an : date de départ de l'année (création de la structure ?) et suspension à l'échéance, à préciser au chantier `abonnements`.
- L'offre écrit encore « BÒRD PRO » en capitales (la marque s'écrit « Bòrd Pro ») : à signaler à l'associée.

## Journal
- 2026-12-10 — Plan validé.
- 2026-12-10 — PR 1 faite (socle : `Tenant.plan`, `apps/tenants/plans.py`, mixin, page « Compte et offre »). Rien n'est encore bloqué.
- 2026-12-10 — PR 2 faite (`PlanLimitMixin`, `room_left`, boutons remplacés, import partiel). Pas de duplication de date dans le code. La régie de tournée (création de contact) n'est atteignable qu'avec Pilotage (PR 3) : non limitée. Une réponse d'organisateur avec un nouveau contact au-delà de 30 est refusée en entier.
- 2026-12-10 — PR 3 faite (fonctions Pilotage et Collectif refusées en Découverte). Feuilles de route existantes en lecture seule (PDF, lien public, arrêt du partage) ; clauses déjà saisies conservées dans le contrat. `plan_features` est un dict. Restent : page Bòrd (bilan détaillé) non modifiée, modale de confirmation sans alerte Radar mais ouverte, formulaires de l'éditeur de feuille de route encore affichés en lecture seule.
- 2026-12-10 — Nouvelle offre commerciale (`BORD_PRO_Offre_Commerciale_2026-12-10.docx`) comparée à la précédente : signature « à l'étude », Découverte gratuite 1 an, prix annuel de l'option, Bòrd Artiste détaillé. Fichier de suivi et cahier des charges (§1.5, F-37, F-94, Q9 close) ajustés ; aucun droit ni limite des PR 1 à 3 à changer. Frais déclarés par l'équipe ajoutés à la PR 4. PR 3 fusionnée (#492) ; feuille de route du produit à jour (grille tarifaire tranchée, PR 3 cochée, PR 4 ajoutée).
- 2026-12-10 — PR 4 faite (Paratge et Bòrd Artiste réservés à Collectif, frais d'équipe, quota 5 accès, `Tenant.extra_artist_accesses` relevant le quota des artistes seulement, migration `0027`). Structure qui quitte Collectif : `/mon-espace/` répond 403 et disparaît de la liste, comptes et données conservés. Un renvoi d'invitation n'occupe pas de place de plus. Reste : retours à voir au navigateur.

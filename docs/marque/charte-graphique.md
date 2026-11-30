# Bòrd Pro — charte graphique appliquée à l'application

Version 4 — 2026-11-30 (après la refonte de l'interface). Ce document dit **ce que la marque impose** : nom, ton, sens des couleurs, accessibilité, logos. **Comment c'est construit** (valeurs, composants, mise en page) : `DESIGN.md` à la racine, relevé dans le code. Sources de l'associé : `BORD_PRO_charte_visuelle.html`, `BRD_PRO_design-tokens.css` (+ `.md`), `sources-associe/brief-marque-2026-10-15.md` ; logos : `docs/produit/sources-associees/logos-11-29-2026/`.

## 1. Nom et ton
- Le produit s'écrit **Bòrd Pro** (avec l'accent, jamais « Bord Pro » ni « BÒRD PRO » en capitales). Le menu de la structure reste « Bòrd ».
- Slogan : **Prenez le contrôle de votre tournée.** Sous-titre : *Contacts, dates, contrats, budgets et équipe : tout au même endroit.* Écran de connexion : le slogan seul.
- Ton direct, phrases courtes, verbes d'action, vouvoiement. À éviter : « assistant » (pour parler du produit), « carnet de route », métaphores maritimes, clichés du spectacle, « solution innovante », « disruptif », « all-in-one ».
- Mention des CGU et des écrans contrat et facturation : *Bòrd Pro facilite la préparation et le suivi administratif ; il ne remplace pas les obligations légales ni un conseil juridique, social ou comptable personnalisé.*

## 2. Couleurs et sens
Les jetons `--bord-*` sont dans le bloc `:root` de `css/source.css` ; `test_brand_contrast.py` le lit et vérifie chaque couple (WCAG : 4,5:1 pour du texte, 3:1 pour un graphique ou le bord d'un champ).

| Couleur | Valeur | Sens |
|---|---|---|
| Nuit | `#102440` | texte, titres, navigation, synthèse ; volet Contrats |
| Corail | `#FF695B` | l'action principale d'un écran, la page active du menu ; volet Budget. Texte **nuit** dessus, jamais blanc |
| Océan | `#007299` | volet Social, focus, organisateur, recette des graphiques |
| Crème | `#F5F2EA` | date, lieu, information secondaire |
| Bleu clair | `#E2F1F6` | contexte et aide, organisateur ; volet Régie (contour nuit) |
| Fond de page | `#EEF1F5` | fond teinté derrière les encadrés blancs |
| Vert | `#1F6B4A` sur `#E4F0E8` | confirmé, signé, payé |
| Ambre | `#714700` sur `#FFF0C8` | option, en attente, échéance |
| Bordeaux | `#8E1F3F` sur `#F6E3EB` | à compléter, problème, retard, action destructrice |

- Une couleur ne porte jamais seule le sens : pictogramme, mot ou lettre l'accompagnent.
- Les couleurs d'état ne servent jamais à décorer ; le corail n'est jamais un état d'erreur.
- Quatre volets, toujours avec leur lettre ou leur nom : **C**ontrats (cession, signatures), **B**udget (devis, factures, paiements, dépenses), **S**ocial (équipe, cachets, paie), **R**égie (feuille de route).

### Écarts assumés avec les jetons de l'associé
1. Texte « à suivre » : `#714700` au lieu de l'ambre `#E3A21A` (environ 2:1 sur blanc), gardé pour les pictogrammes.
2. Contour des champs : `#6F7A8A` au lieu de `#C4CFDA`, trop clair pour repérer un champ.
3. Interlettrage des titres : −0,04 em (les sources se contredisaient).
4. IBM Plex Mono « 450 » n'existe pas dans nos fichiers : 400 et 500.
5. Favicon 16 px : réduction du symbole, sous le minimum de 32 px.
6. Fond de page teinté et non blanc (refonte du 2026-11-29).

## 3. Accessibilité
- Bouton principal corail à texte nuit (blanc sur corail : 2,8:1). Pas de texte corail sur crème (2,5:1).
- Liens : nuit souligné ; dans un aplat, la couleur du bloc, soulignée.
- Statuts : texte foncé sur teinte claire. « Signée » se distingue de « Confirmée » par un fond plein.
- Cibles : **48 px** pour les boutons et les champs ; **44 px** pour les boutons de ligne, onglets et menus.
- Anneau de focus de 3 px : océan, blanc sur nuit et océan, nuit sur corail et crème.

## 4. Typographie, formes, icônes
- **Archivo** pour les titres, **Instrument Sans** pour le texte, **IBM Plex Mono** pour les dates, heures et montants. Hébergées chez nous (`static/fonts/`, licence OFL). Le nom du logo est une image, jamais recomposé en police.
- Aplats : aucune ombre floue sur les encadrés, aucun dégradé décoratif. Pas de mode sombre.
- Icônes au trait, `currentColor`. Pas de micro, note de musique, rideau ni guitare.
- Les PDF de contrat, de devis et de facture sont les documents de l'utilisateur : ils **ne reprennent pas** l'habillage de la marque.

## 5. Logos et icônes (`static/brand/`)
**Jeu du 2026-11-29**, copié à l'identique des originaux. Fournis par le graphiste, **jamais modifiés** (ni recolorés, déformés, filtrés ou recadrés).

| Fichier | Rôle | Où |
|---|---|---|
| `logo.svg` | logo horizontal (1769 × 454) | fond blanc, crème ou bleu clair |
| `logo-white.svg` | logo blanc (1759 × 462) | fond nuit, océan ou corail |
| `icon.svg` | symbole, tuile corail à « b » nuit (800 × 843) | source des favicons et icônes d'app |
| `volet-contrats/budget/social/regie.svg` | tuiles nuit, corail, océan, bleu clair (Social et Régie : à confirmer par l'associé) | avancement d'une date, 32 px minimum, pas sur un bloc de leur couleur |
| `radar.svg` | icône Radar (inchangée : le fichier reçu le 29/11 est incomplet) | bouton Radar |
| `gimic-nuit/accent/creme.svg` | formes décoratives, à plat | états vides, « Contrat signé », site |

Les logos n'ont plus de marge intégrée : l'espace autour se règle dans la page (zone de protection : environ la moitié de la largeur du symbole ; symbole 32 px minimum). Les PNG (favicons, `icon-192/512.png`, `apple-touch-icon.png`) sont générés depuis `icon.svg`.

## 6. Checklist avant publication
- [x] Nom « Bòrd Pro » avec accent partout (testé).
- [x] Slogan à l'inscription, sur l'accueil vide et dans les e-mails.
- [x] Une seule action corail par écran ; les actions qui détruisent sont bordeaux.
- [x] Couleurs d'état jamais décoratives ; statut = pictogramme et mot.
- [x] Aucune ombre floue sur les encadrés (testé).
- [x] Logo adapté au fond.
- [x] Mention juridique dans les CGU et sur les écrans contrat et facturation.
- [x] Pages publiques revues à 375 px (2026-11-30, Chromium).

## 7. Historique
- 2026-10-21 : première charte (nom, slogan, logo).
- 2026-10-23 : refonte V06 (archivée dans `docs/archives/charte-v06/`).
- 2026-10-27 : charte « blanc & contrastes francs » v1.0.
- 2026-11-09 : pack v1.3 provisoire (`sources-associe/charte-v1.3-pack-2026-11-04/`) : volets, gimics, logos, depuis remplacés.
- 2026-11-30 : refonte de l'interface et nouveaux logos (`docs/fonctionnalites/refonte-ui.md`), système de design dans `DESIGN.md`.

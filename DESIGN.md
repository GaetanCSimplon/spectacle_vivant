---
name: Bòrd Pro
description: Le système de design de l'application, relevé dans le code livré.
colors:
  nuit: "#102440"
  corail: "#ff695b"
  corail-survol: "#f55f4e"
  ocean: "#007299"
  creme: "#f5f2ea"
  bleu-clair: "#e2f1f6"
  fond-page: "#eef1f5"
  surface: "#ffffff"
  bord-carte: "#dce3ea"
  entete-tableau: "#f4f6f9"
  fond-champ: "#fafbfc"
  bouton-leger: "#e9eef3"
  bouton-leger-survol: "#dce4ec"
  ligne-a-faire: "#fff4f2"
  texte-secondaire: "#465a6c"
  filet: "#c4cfda"
  contour-champ: "#6f7a8a"
  succes: "#1f6b4a"
  succes-fond: "#e4f0e8"
  attention: "#714700"
  attention-fond: "#fff0c8"
  danger: "#8e1f3f"
  danger-fond: "#f6e3eb"
  graphique-depense: "#d9473a"
typography:
  headline:
    fontFamily: "Archivo, ui-sans-serif, system-ui, sans-serif"
    fontSize: "2.125rem"
    fontWeight: 800
    lineHeight: 1.1
    letterSpacing: "-0.04em"
  title:
    fontFamily: "Archivo, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.5rem"
    fontWeight: 800
    lineHeight: 1.2
    letterSpacing: "-0.04em"
  body:
    fontFamily: "Instrument Sans, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Instrument Sans, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 500
  data:
    fontFamily: "IBM Plex Mono, ui-monospace, monospace"
    fontWeight: 400
    fontFeature: "tnum"
rounded:
  controle: "12px"
  carte: "16px"
  pastille: "9999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "16px"
  lg: "24px"
components:
  button-primary:
    backgroundColor: "{colors.corail}"
    textColor: "{colors.nuit}"
    rounded: "{rounded.controle}"
    padding: "10px 20px"
    height: "48px"
  button-primary-hover:
    backgroundColor: "{colors.corail-survol}"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.nuit}"
    rounded: "{rounded.controle}"
  button-light:
    backgroundColor: "{colors.bouton-leger}"
    textColor: "{colors.nuit}"
    rounded: "{rounded.controle}"
  button-light-hover:
    backgroundColor: "{colors.bouton-leger-survol}"
  button-danger:
    backgroundColor: "{colors.danger}"
    textColor: "{colors.surface}"
    rounded: "{rounded.controle}"
  card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.nuit}"
    rounded: "{rounded.carte}"
    padding: "16px"
  input:
    backgroundColor: "{colors.fond-champ}"
    textColor: "{colors.nuit}"
    rounded: "{rounded.controle}"
    padding: "10px 12px"
    height: "48px"
---

# Design System: Bòrd Pro

Source des valeurs : `css/source.css` et `templates/components/`. En cas d'écart, le code a raison et ce fichier est à corriger. Le sens des couleurs, le ton et les logos sont dans `docs/marque/charte-graphique.md`. Hors de ce système : le site vitrine (`templates/site/`, `static/css/vitrine.css`) et les PDF.

## Overview

**Creative North Star : « le bureau de tournée »**

Un outil de travail sur ordinateur : des encadrés blancs posés sur un fond légèrement teinté, un bloc nuit pour les chiffres ou l'identité d'une page, une seule action corail. La couleur sert à se repérer (volets, annuaire, états), jamais à décorer.

**Ce qui le caractérise :**
- Une barre latérale nuit à gauche, le contenu centré sur 1280 px au plus.
- Trois niveaux de boutons, un seul tableau, un seul style de champ.
- Dates, heures et montants en chiffres à chasse fixe.
- Aplats : pas d'ombre floue sur les encadrés, pas de dégradé décoratif.

## Colors

### Primary
- **Nuit** (`nuit`) : texte, titres, navigation, blocs de synthèse, cases cochées, onglet actif.
- **Corail** (`corail`) : l'action principale et la page active du menu ; aussi la couleur du volet Budget. Toujours avec du texte nuit.

### Secondary
- **Océan** (`ocean`) : volet Social, anneau de focus, organisateur dans l'annuaire, recette des graphiques.
- **Crème** (`creme`) : pavé de date, lieu dans l'annuaire, bloc d'information.
- **Bleu clair** (`bleu-clair`) : aide et contexte, organisateur, volet Régie (avec contour nuit).

### Neutral
- **Fond de page** (`fond-page`) et **surface** (`surface`) : le fond teinté détache les encadrés blancs.
- **Bord de carte** (`bord-carte`) pour les encadrés ; **filet** (`filet`) pour les séparateurs de tableau ; **contour de champ** (`contour-champ`, 3:1 au moins) pour ce que l'on doit repérer.
- **En-tête de tableau**, **fond de champ**, **bouton léger** : trois gris-bleu très pâles.

### États
Vert (`succes`) : confirmé, signé, payé. Ambre (`attention`) : option, en attente, échéance. Bordeaux (`danger`) : retard, erreur, à compléter, action destructrice. Gris : annulé. Texte foncé sur teinte claire, avec pictogramme et mot.

### Named Rules
**La règle du corail unique.** Une seule action corail par écran. Aucun gabarit ne cite le corail : il passe par les classes.
**La règle jamais la couleur seule.** Un état, un volet ou un type de contact a toujours aussi un mot, une lettre ou un pictogramme.

Les échelles `blue-*`, `gray-*`, `stone-*`, `green-*`, `amber-*` et `red-*` de Tailwind sont redéfinies autour de ces couleurs. Le test `apps/core/tests/test_brand_contrast.py` lit le bloc `:root`.

## Typography

**Titres :** Archivo 800, largeur 112 %, interlettrage −0,04 em. **Texte :** Instrument Sans. **Données :** IBM Plex Mono, chiffres tabulaires. Les trois sont hébergées dans `static/fonts/`.

### Hierarchy
- **Headline** : titre de page, 30 px, puis 34 px dès 640 px.
- **Title** : titre d'encadré, 20 px puis 24 px (`h3` : 18 px).
- **Body** : 16 px, y compris dans les champs (pas de zoom au focus sur téléphone).
- **Label** : libellé de champ, 14 px ; en-tête de tableau, 12 px en capitales.
- **Data** : classe `.data`, ou `.num` dans un tableau (aligné à droite).

### Named Rules
**La règle du mono.** Réservé aux dates, heures et montants : jamais pour un e-mail ou un téléphone.

## Layout

- Contenu centré, `max-w-[80rem]` (1280 px). Dès 1024 px, barre latérale de 240 px ; en dessous, barre blanche et menu burger.
- Le bouton Radar a sa place réservée : marge à droite sur ordinateur, fin de page sur téléphone.
- Écrans connectés conçus pour l'ordinateur ; pages publiques conçues pour 375 px, en colonne étroite.
- Formulaires : `.form-grid` (une colonne, deux dès 768 px, trois dès 1280 px avec `.form-grid-3`). Un texte long prend toute la ligne.
- `.btn-block` : pleine largeur sous 1024 px seulement (connexion et inscription : toujours).
- Tableaux : « Mes dates » (`.gig-table`) devient des cartes sous 1024 px ; les autres défilent.
- Espacement de base : 4 px.

## Elevation & Depth

La profondeur vient des tons : fond teinté, encadré blanc à bord fin, bloc plein pour la synthèse. Aucune ombre floue sur les encadrés ; seules de petites bulles d'aide flottantes peuvent en avoir une.

## Shapes

Contrôles 12 px (`rounded-lg`), encadrés 16 px (`rounded-xl`), pastilles d'état en pilule. Les rayons de 24 et 28 px restent disponibles pour les grandes cartes et sections. Contours d'un trait, 2 px pour le bouton secondaire.

## Components

### Buttons
`.btn` (48 px de haut) plus un niveau :
1. **Principal** `.btn-primary` : corail, texte nuit.
2. **Secondaire** `.btn-secondary` : blanc, contour nuit de 2 px.
3. **Léger** `.btn-light` : gris-bleu avec chevron « › » ; remplace les liens soulignés hors d'une phrase.

`.btn-danger` (bordeaux) pour détruire. `.btn-sm` (44 px) dans une ligne ou un en-tête. `.btn-download` et `.btn-upload` ajoutent une flèche. Désactivé ou en cours d'envoi : même forme, plus pâle. Lien : nuit souligné.

### Cards / Containers
`.card` : blanc, bord fin, 16 px. Blocs pleins : `.card-navy` (synthèse), `.card-accent` (Budget), `.card-ocean` (Social), `.card-regie` (Régie), `.card-context`, `.card-cream`. `.card-link` pour un encadré cliquable. `.fold` : section repliable (`<details>`). `.volet-panel` : colonne de contexte d'un volet.

### Inputs / Fields
48 px, fond très pâle, contour `contour-champ`. Case cochée : nuit à coche blanche. Champ refusé : bordure bordeaux de 2 px, fond rosé, message sous le champ. Formulaire long : résumé des erreurs en haut (`_error_summary.html`), blocs (`_sectioned_form.html`), barre `.save-bar` fixe dès 1024 px. « ? » à côté du libellé (`_format_help.html`). Confirmation : `.confirm-actions`.

### Tables
Un seul composant, `.data-table`, dans un encadré : en-tête grisé, montants à droite en mono, ligne survolée en bleu très pâle. Dans un encadré, ajouter `wrap-break-word`. Menu d'une ligne : `.row-menu` (« ⋯ »). Titre et nombre de lignes : `_list_heading.html`.

### Chips
- **État** : `.pill` avec `.pill-good`, `.pill-good-strong`, `.pill-warn`, `.pill-bad`, `.pill-neutral` (suivi : `.pill-sign`, `.pill-prospect`).
- **Volet** : `_volet_chip.html` (lettre C, B, S, R et nom) ; avancement `.volet-step` (plein = fait, hachuré = commencé).
- **Annuaire** : `.entity-promoter`, `.entity-venue`, `.entity-contact`.
- **Document** : `.doc-tag`. **Filtre** : `.filter-chip`.

### Navigation
Barre latérale nuit : liens blancs, page active en corail gras avec une barre à gauche. Onglets et bascules : `.segmented` (actif : nuit plein). En haut de page : bouton retour, puis fil d'Ariane. Assistant : `.steps`.

### Autres
Messages `.message-success|error|warning|info`. État vide : `_empty_state.html` (gimic nuit, un titre, une phrase, une action). Fiche en lecture : `.facts`. Icônes : `_icon.html`, trait, `currentColor`. Focus : anneau de 3 px, océan sur fond clair, blanc sur nuit et océan, nuit sur corail, crème et Régie.

## Do's and Don'ts

### Do:
- **Do** réutiliser une classe ou un composant existant avant d'en créer un.
- **Do** placer le contenu dans des encadrés blancs sur le fond teinté.
- **Do** écrire le mot à côté de la couleur et du pictogramme.
- **Do** vérifier un nouvel écran dans un navigateur à 1440, 1100 et 375 px.

### Don't:
- **Don't** mettre deux actions corail sur un écran, ni du texte blanc sur corail.
- **Don't** utiliser le vert, l'ambre ou le bordeaux pour décorer.
- **Don't** ajouter une ombre ou un dégradé décoratif.
- **Don't** ajouter une couleur de texte sans test de contraste.
- **Don't** appliquer l'habillage de la marque aux PDF de contrat, devis et facture.

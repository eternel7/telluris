# Bois en fabrication et bois magiques — plan

**État :** lot prêt à importer (`jsons/bois_fabrication_a_importer.json`, 20/12/2026). Restent les sources des bois des légendes (§ 7).
**Contenu :** table `dev/bois_table.py`, lot `dev/gen_bois_fabrication.py`.
**Moteur :** `utils/fabrication.py` (`TAGS_FAMILLE`, `familles_matiere`, `conflits_combinaison`), `utils/bois.py` (découpe), `utils/commande.py` (`matiere_acceptee`).
**Compétence :** `telluris-economie` § Une matière par FAMILLE.

## 1. Décidé (Auteur, 20/12/2026)

- **Famille `bois`** : au plus UN bois par pièce, comme un seul métal. Lue sur le tag `bois`.
- Les familles en vigueur : métal, cuir, tissu, gemme ou perle, **bois**, cristal, matière de monstre.
- **Place « monstre »** : toute matière à créature d'origine (`source_espece`) ou partie de carcasse, quelle que soit sa rareté. Les sous-produits génériques sans créature (sang, os, crocs…) restent libres.
- La rareté n'est plus une famille (« une seule légendaire » retirée).

### Questionnaires du 20/12/2026

- **Bois des légendes retenus (24)**, chacun en **pièce unique** (aucune chaîne de découpe), tag `bois`, sans essence ni créature :
  - Nord et monde celtique : Frêne d'Yggdrasil (légendaire), Chêne de Brocéliande (très rare), Pommier d'Avalon (légendaire), Sorbier (rare) ;
  - Méditerranée et Proche-Orient : Cèdre de Humbaba (très rare), Olivier ardent de Melqart (légendaire), Chêne de Dodone (très rare), Laurier de Daphné (rare) ;
  - Égypte et Déluge : Perséa d'Héliopolis (légendaire), Acacia de Shittim (rare), Bois de gopher (très rare), Sycomore de Nout (rare) ;
  - Asie et Amériques : Pêcher de Xiwangmu (légendaire), Ashvattha (très rare), Fusang (légendaire), Yaxche (très rare) ;
  - folklore : Sureau (peu commun), Aubépine des tertres (rare), Figuier Ruminal (rare), Saule de Huluppu (rare) ;
  - nouveaux bois simples : Coudrier (peu commun), Cornouiller de Romulus, Houx, Buis (communs).
- **Essences ordinaires** : seules les peu communes et rares apportent, par leur **rondin** (20 rondins).
- **Familles de pièces, ciblage étroit** : arc, arbalète, catalyseur, instrument (bois de luthier), **bouclier** (`fabrication_bouclier`, sous-catégorie des boucliers) et **arme d'hast** (`fabrication_hast`, lu sur le tag `hast` de l'arme : `commande.TAGS_FORME_ARME`). Jamais `fabrication_arme` ni `fabrication_armure` : ni épée de cèdre, ni capuchon de cèdre.
- **Place « monstre »** : aucun bois retenu ne vient d'une créature (le cèdre vient de la forêt que garde Humbaba, pas de lui). La question reste ouverte pour un futur bois de dryade.

## 2. État des lieux (dump du 19/12/2026)

- **300 pièces de bois**, 50 essences (tag `essence_<slug>`), six calibres de `BOIS_A_COUPER` : `arbre` 50, `tronc` 50, `gros_rondin` 49, `rondin` 51, `petit_rondin` 49, `branche` 51. Palmiers : chaîne réduite.
- **Tag `bois` déjà posé** sur 303 items (les 300 + une sève, une hampe, un manche). Il sert déjà au filtre « Bois » des boutiques (`filtres_boutique`) et au stock de bois de la colonisation. La famille le réutilise : rien à poser pour elle.
- **Aucun bloc `fabrication`** sur un bois : `fabrication.apporte` est faux, donc `commande.matiere_acceptee` les refuse. Aujourd'hui la famille n'a aucun effet en jeu.
- **Aucune recette** ne consomme un calibre de bois.
- Raretés : `commun` 182 · `peu_commun` 18 · `rare` 19 (Alisier, Palissandre, Santal) · **`peu commun` 81** (voir § 3).
- Familles de pièces déjà ouvertes et presque vides : `fabrication_arc` et `fabrication_arbalete`, une matière chacune.
- ⚠️ Piège : la sous-catégorie `planche` désigne les **planches de livres** (`planche_carte_…`), pas du bois.

## 3. Anomalie `peu commun` (corrigée par le lot du 20/12/2026)

- **81 items** ont la rareté `peu commun` (avec une espace) au lieu de `peu_commun`.
- Essences : Arganier, Aulne, Caroubier, Châtaignier, Doum, If, Iroko, Merisier, Orme, Peuplier, Pin cembro, Saule, Sycomore, Tremble. Tous calibres : `arbre`, `tronc`, `gros_rondin`, `rondin`, `petit_rondin`, `branche`.
- **Source :** la table de `dev/gen_essences_bois.py` (`"peu commun"` en dur, l. 58 à 80 environ).
- **Effets dès aujourd'hui :**
  - prix : `characters` lit `MULT_RARETE.get(rarete, 1)`, donc ×1 (commun) au lieu de ×10 ;
  - quêtes : `quetes` fait de même (×1).
- **Effets le jour où le bois apportera :**
  - barème de dégâts et de PA lu comme `commun` (`rarete_matiere`) ;
  - `rarete_minimale_matiere` ignore la matière.
- **Correction :**
  - corriger la table du générateur ;
  - écrire un générateur de correction qui relit le dump et n'émet que `rarete` sur ces 81 docs (un seul fichier à importer, delta seul) ;
  - test idempotent avant et après import (CLAUDE.md § 14 bis).

## 4. Pourquoi c'est une bonne idée

- **Comble un manque :** 300 bois en base, aucun n'entre dans une pièce, et les arcs et arbalètes n'ont presque rien à façonner.
- **Règle naturelle :** une pièce a un corps de bois, comme elle a un métal. La famille n'empêche pas les assemblages évidents : hampe de bois avec pointe de métal, arc avec corde de tissu ou de tendon.
- **S'appuie sur l'existant :** une essence magique est une essence de plus, avec sa chaîne de découpe (`utils/bois.py`, `gen_essences_bois.py`) et le bûcheron de colonisation.
- **Variété des trois places :** la place « monstre » couvre 434 des 503 matières qui apportent. Le bois élargit le petit vivier des autres places (environ 70 matières aujourd'hui).

## 5. Bois magiques : remarques

- ⚠️ **Règle d'écriture de l'Auteur : adapter les mythes réels plutôt qu'inventer.** Pistes à arbitrer :
  - **frêne d'Yggdrasil** : à relier à `docs/plan_yggdrasil.md` (rang S) ;
  - **chêne de Dodone** : oracle ;
  - **if** : arbre funéraire, bois d'arc par excellence (déjà essence `peu commun`) ;
  - **sorbier** : protection contre les enchantements ;
  - **sureau** : bois de baguette dans le folklore ;
  - **gui** : druides, sans être un bois ;
  - **Ashvattha** : figuier sacré, arbre renversé des Upanishads ;
  - **cèdre du Liban** : Gilgamesh, forêt de Humbaba ;
  - **arbres de Brocéliande** : Merlin et Viviane, canon de Camelot.
- **Interaction avec la place « monstre » :** un bois tiré d'une créature (dryade, arbre animé, Humbaba) portera une `source_espece`, donc il occupe les deux places `bois` et `monstre`. Décider si c'est voulu.
- **Quel calibre porte le bloc `fabrication` ?** Un seul calibre par essence évite d'en avoir six équivalents dans l'overlay ✨. Candidats : `rondin` (corps d'arme, de bâton) ou `branche` (baguette, arc).
- **Rareté :** l'échelle reste celle de `MULT_RARETE`. Barème des dégâts et des PA selon la rareté (`BAREME_DEGATS`, `BAREME_PA`) ; une matière ne confère qu'un palier de rareté au-dessus du sien (`RARETE_ECART_MAX`).
- **Ce que le bois apporte :**
  - arcs et arbalètes : portée, dés ;
  - bâtons : catalyseur (canalisation, PM) ;
  - hampes : allonge ;
  - boucliers : PA.
  Tout se règle par les tags `fabrication_<famille de pièce>` de la matière.
- **Bois ordinaires aussi ?** Faire apporter un peu aux essences rares (Palissandre, Santal, Alisier) donne une progression avant les bois mythiques.

## 6. Questions ouvertes (à l'Auteur)

1. D'où tire-t-on chaque bois des légendes (lieu, donjon, arc narratif, marchand) ? Aujourd'hui, ils existent sans source : l'overlay ✨ les propose « ni ici ni sur vous ».
2. Un bois de créature (dryade, arbre animé) occupe-t-il aussi la place « monstre » ?

## 7. Ordre de réalisation proposé

1. ✅ Corriger `peu commun` (§ 3).
2. ✅ Arbitrer les essences, le calibre, les familles (§ 1).
3. ✅ Lot `dev/gen_bois_fabrication.py` (dump, delta seul, un fichier).
4. ✅ Bois des légendes créés (`bois_table.LEGENDES`). Reste : leurs sources et leur lore, en séance.
5. ✅ Tests : `tests/test_gen_bois_fabrication.py`, `tests/test_commande.py` § bois.

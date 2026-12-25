# Le Colisée rejouable — bestiaire et conception

**État :** choix tranchés par l'Auteur le 25/12/2026 (questionnaire), **construits le même jour** : moteur `utils/arene.py`, contenu `dev/gen_combats_du_colisee.py`, salles à visiter `dev/gen_salles_du_colisee.py` ; tout s'importe par `jsons/rome_a_importer.json`. Cadre déjà décidé (`docs/lore/systemes/20261215_fetes_en_jeu.md` § 6) : combats ordinaires toute l'année ; grands jeux du 4 au 19 septembre, plus gros monstres, bourse, souvenir, relation avec Rome, image des Jeux.

## 1. Les monstres, par dangerosité

- **Mesure** : `potentiel.rang_espece` (celle de `/admin/table`) sur le dump du 24/12/2026, un spécimen seul au grade *combattant*. Le nombre et le grade montent la difficulté : l'arène de l'arc (une manticore, deux minotaures, tous de rang D) se joue aux grades 4 et 5.
- **Retenus** : ce que la Guilde peut prendre vivant et tenir en cage.
- **Écartés** : êtres uniques ou nommés, anges, gardiens de l'Hekla et du Paradis, esprits sans corps, fées, peuples doués de parole, montures, petit gibier.

### Le sable
| Rang | Monstres (mesure du jeu) |
|---|---|
| **S+** | Dragon Empereur 842 · Dragon rouge 689 · Dragon blanc 610 |
| **S** | Roc 597 · Dragon 435 |
| **A** | Balaur 386 · Mngwa 331 · Songomby 273 · Wyvern 255 |
| **B** | Petit Dragon 236 · Griffon 212 · Mapinguari 212 · Wendigo 202 · Hippogriffe 193 · Aigle géant 193 · Gargouille 182 · Impundulu 177 · Kongamato 175 |
| **C** | Camazotz 173 · Ušumgallu 169 · Scorpion géant 159 · Naga 139 · Mušḫuššu 135 · Homme-scorpion 133 · Chauve-souris géante 130 · Xiuhcóatl 128 · Nasnas 124 · Nue 111 · Ver des sables 109 · Harpie 109 |
| **D** | Serpopard 104 · Bašmu 101 · Cockatrice 97 · Troll 87 · Géant ou titan 86 · Hrímþurs 86 · Loup Géant 84 · Minotaure 78 · Manticore 78 · Pard 74 · Monocéros 72 · Leucrocotta 72 · Chimère 69 · Serpent géant 69 · Araignée géante 67 · Éléphants 66 · Mammouth 66 · Cyclope 66 · Orc 65 · Mère-gelée 59 · Salamandre de braise 59 · Ours Polaire 55 |
| **E** | Éale 49 · Grands singes 47 · Hippopotames 47 · Ours 47 · Bonnacon 45 · Golem de Fer 45 · Crocodile 42 · Bisons 39 · Buffles 39 · Taureau 39 · Fauves 39 · Troglodyte 39 · Hyènes 38 · Loup 38 · Gorgone 35 · Basilic 34 · Golem de Pierre 34 · Gobelin des Marais 31 · Ichneumon 31 · Sanglier 30 · Golem de Chair 30 · Gobelin 26 |
| **F** | Gobelin Chamanique 22 · Lapin cornu 20 · Rat géant 17 · Slime 12 · Serpent 11 · Araignée 10 |

### L'arène inondée (naumachie, retenue) — demande une carte de combat d'eau
| Rang | Monstres (mesure du jeu) |
|---|---|
| **A** | Mokele-Mbembe 269 |
| **C** | Murène géante 169 · Kelpie 138 · Each-Uisge 138 |
| **D** | Murène de bassin 98 · Dobhar-chú 89 · Ahuizotl 83 · Kappa 65 |
| **E** | Bunyip 48 · Hippopotames 47 · Hydrus 45 · Crocodile 42 |

### Les morts-vivants (retenus)

| Rang | Monstres (mesure du jeu) |
|---|---|
| **A** | Dragon Zombie 294 |
| **C** | Strigoï 107 |
| **D** | Draugr 94 · Chevalier du Sang 94 · Horreur 67 · Corneille Noire 56 |
| **E** | Squelette 35 |
| **F** | Goule 23 · Zombie 12 |

### Écartés par l'Auteur : les démons sans nom

| Rang | Monstres (mesure du jeu) |
|---|---|
| **C** | Démon Guerrier 125 |
| **D** | Démon Mineur 50 |
| **E** | Rejeton démoniaque 41 |
| **F** | Démon Servant 24 |

## 2. Combats réguliers, par rang (décidé)
- Spiculus tient l'affiche : un combat par rang de guilde, de F à A, ouvert à qui a ce rang à Rome ou à Lutècia. On peut toujours redescendre d'un rang, jamais monter au-dessus du sien.
- En jeu : service `arene`, doc `arene:colisee`. Trois ou quatre affiches par rang (sable, morts-vivants, eau), une tirée par jour de Telluris, la même pour tous.
- **Rythme** : un combat par jour de Telluris (2 heures réelles) et par personnage.
- Gains : l'XP des monstres, une bourse modeste (XP des bêtes × `ARENE_CUIVRE_PAR_XP`), aucune dépouille. Aucune épreuve de rang : la Guilde garde les siennes.
- La fosse de l'arc (quête du pape) reste à part.

## 2 bis. Le sable, les nettoyeurs, le Repas (décidé, Auteur 25/12)
- Le public reste dans les gradins. Le sable est aux combattants et aux **nettoyeurs** : gladiateurs qui rentrent vivante la bête victorieuse (chaîne, magie, longues piques) → le texte d'une **défaite** dans l'arène les montre.
- **Repas du sable**, 3 septembre : `dev/gen_repas_du_sable.py` (lieu, jeton, cinq PNJ, trois énigmes, souvenir). L'image `colisee_de_rome01` y est réservée.
- Images à produire, dont la vue ordinaire des gradins et la carte d'eau : `docs/prompts_colisee.md`.

## 3. Grands jeux (4 – 19 septembre, décidé)
- `event:rome_jeux_du_colisee` : seize jours de Telluris, soit 32 heures réelles, une fois par mois réel.
- Trois combats livrés dans l'ordre, de rang B, A puis S, puis la bête de l'année, tirée par édition (un S+ de la liste).
- Au premier succès : le souvenir ; à chaque édition : bourse, relation avec Rome, ligne au carnet.
- **Précisé à la construction** (à confirmer par l'Auteur) : inscription dès le rang **B**, puis chaque étape s'ouvre par la victoire précédente, bête S+ comprise ; souvenir, carnet et relation dès la **première** victoire de l'édition ; bourse × `ARENE_JEUX_FACTEUR` ; le combat des jeux prend le combat du jour.

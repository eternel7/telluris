# Rome plus crédible — conception

**État :** écrit le 25/12/2026, à importer (`jsons/rome_credible_a_importer.json`). Source : critique remise par l'Auteur, `docs/archives/lore/cites/20261225_critique_du_recit_de_rome.md`. Complète `docs/plan_paradis.md`.

## 1. Arbitrages de l'Auteur (25/12/2026)

| Sujet | Décision |
|---|---|
| Troisième attitude au Paradis | **Suspendre sans clore** : « Pas sans savoir. » On redescend le sceau en poche ; Rome réagit ; la décision reste ouverte. Refuser n'est plus « croire Lucifer » |
| ⚠️ Ce que fait vraiment le sceau (**Auteur seul**) | Les deux à la fois. **Fin de tout recours** : l'issue était le seul chemin par où une cause jamais jugée pouvait remonter ; ouverte, un recours reste possible, mais autre chose peut l'emprunter. **Soupape** : scellée, la pression monte et l'Hekla déborde ; ouverte, la prison fuit lentement |
| Traces du choix | Gizurr, Raphaël, les gardiens de Rome, les Limbes, les trois archanges neufs |
| Saint-Ange | Bâtie après un **blocus du Panthéon** : un hiver, avant la Vague, les familles fermèrent la porte aux Templiers pour obtenir un droit de regard sur Saint-Pierre ; des relèves ne rentrèrent pas |
| Quatre familles | Crescentii (carrières, maçons ; reprendre Saint-Ange) · Pierleoni (quais ; un péage sur les portails) · Frangipani (jeux, paris ; la première place) · Colonna (terres, eaux ; **faiseurs de majorité**, ne proposent jamais rien) |
| Le peuple | Aucune voix, mais le **pouvoir d'arrêter** |
| Deux voies, sable et cire | La seconde se gagne chez les **opposants** à la première, par un dialogue d'abord hostile |
| Paradis | Une **enquête** par-dessus les quatre combats |
| Hiérarchie des mystères | Majeur : le trône vide, que les onze phrases reflètent en bas · relais : l'arbre mort, vers Yggdrasil · curiosités locales : Capitole, Porte du grain |
| Douzième phrase | On découvre seulement que **c'était une question** |
| Successeur de Grégoire | Scellé : il songe à en taire une, et comprend son prédécesseur · refusé : il en écrit une, la sienne · suspendu : il hésite |
| ⚠️ Arche du grain (**Auteur seul**) | Murée par **le Sénat seul**, par honte de sa dette ; la papauté le sait et s'en sert. Enquête de rang S à cadrer |
| Archanges de plus | **Rémiel**, **Sariel**, **Raguël** : dialogue seul, passage ouvert avant le combat |

## 2. Les trois archanges

| | Lieu, relié à | Charge | Sa faille |
|---|---|---|---|
| **Rémiel** | salle de l'attente ← la balance | les âmes jamais jugées | elles demandent « jusqu'à quand ? » ; on lui a répondu que c'était bien transmis |
| **Sariel** (féminine) | cabinet des copies ← la galerie | les fautes de l'esprit | deux copies de l'article neuf : « nulle issue », « nul recours » |
| **Raguël** | chemin de ronde ← les marches de l'envoi | surveiller les autres anges | jamais reçu l'ordre de cesser |

**L'enquête** (`enigme:la_loi_recopiee`, chez Raguël, après avoir vu les trois) : chacun copie, transmet ou garde, et aucun n'a de nouvelles de celui qui a dicté. Résolue, elle ouvre trois questions à Métatron ; aucune n'a de réponse.

## 3. La seconde voie

- Même id de quête, autre donneur : **Cencio** (Frangipani, au Colisée) pour le sable, **Stefania Colonna** (antichambre) pour la cire. 800 XP chacune.
- Présents seulement quand l'autre voie est faite. Deux étapes, une seule bonne réponse à chacune ; une mauvaise renvoie à l'accueil, on peut recommencer.
- Aucun effet de plus sur la porte. Réputation dite par Grégoire, Othon, Junia et Livilla (sable, cire, ou les deux).

## 4. Deux quêtes facultatives

| | Rien à signaler (la pieuse) | Le jour sans barges (le peuple) |
|---|---|---|
| Donneur | **Marcia**, scribe de Saint-Ange | **Carbo**, chef des haleurs, quai aux grains |
| Parcours | énigme des cinq rapports → Acca rend le sien → Marcia | énigme des quatre métiers chez Nonia → la corde nouée → Carbo |
| Ce qu'on apprend | on veille aussi bien qu'avant ; on ne lit plus ceux qui veillent | ce que la ville perd si chacun s'assied |
| Issues, définitives | Grégoire · Pétronille · Marozia (par Albéric) | soutenir (Aurelia) · négocier (Sciarra) · vendre le jour (Jordan) |
| XP | 250, puis 200 | 250, puis 200 (vendre : 300 cuivres de plus) |

- Une issue = une **course** (`services.transport`), 24 h réelles, reproposée si elle échoue. ⚠️ **Un seul donneur de course écrit par lieu** (`transport.donneur_present` prend le premier) : verrouillé par test.

## 5. Réponses à la critique, sans mécanique
- **Retour** : Grégoire change la garde sans dire pourquoi (Othon et Pétronille s'en plaignent) ; Marozia compare le silence des cinq revenants ; Livilla, Nonia et Junia ont chacune leur rumeur, toutes fausses ; Spiculus annonce les noms et non plus les morts.
- **Motifs de l'expédition** : Grégoire (sa phrase), Marozia (l'apprendre la première), Othon (pourquoi l'Enfer vous a-t-il laissé repartir ?), Jordan (un péage à cette porte aussi).
- **Hilaire** raconte quatre accords : la date, ce qui manque à la page, jamais son avis.
- **Fêtes** : le huitième jour des Saturnales (Albéric, Chreste) ; qui paie, qui cuit et qui choisit au Repas du sable (Nonia, Tullia, Carpophore).

## 6. Production
- `dev/gen_rome_credible.py` ; textes `dev/rome_credible_textes.py`, quêtes et personnages `dev/rome_credible_quetes.py` ; images `dev/gen_images_rome_credible.py` (8, lot Gemini).
- Tout ce que le lot pose dans un dialogue existant porte le préfixe `rc_`. Les générateurs de l'Hekla et du Paradis le reposent s'ils sont rejoués (`reporter`).
- Verrouillé par `tests/test_rome_credible.py`.

## 7. Reste à faire
- **La Porte du grain**, enquête de rang S : à cadrer (`telluris-scenarios`).
- **Deux portraits en réserve** (Auteur, 25/12), pour un PNJ à venir : `pnj/archange_a_la_lanterne01.webp`, `pnj/batelier_humain_m01.webp`.
- Cases des trois passages du Paradis : à ajuster dans l'éditeur au besoin.

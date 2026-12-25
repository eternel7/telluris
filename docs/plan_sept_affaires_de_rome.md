# Les sept affaires de Rome — conception

**État :** écrites le 25/12/2026, à importer (`jsons/sept_affaires_de_rome_a_importer.json`) **après** le déploiement des images (générées, sur la branche). Source de l'Auteur : `docs/archives/lore/cites/20261225_sept_quetes_romaines.md`.

## 1. Cadre (questionnaire de l'Auteur, 25/12/2026)
- Sept quêtes facultatives, **sans rang**, ordre libre, dans la Rome pécheresse ; la difficulté tient aux trois combats.
- **Une issue définitive** par affaire, sans code neuf.
- **Fil commun** : Livilla, à *La Table des Sept Péchés du Palatin*, puis la tablette.
- Les péchés ne sont **jamais nommés** dans un texte du jeu (verrouillé par test).
- L'origine de la décadence reste tue ; aucune trace de plus que celles de `plan_paradis.md` § 13.

## 2. Forme commune
1. Rumeur chez Livilla (AVANT seulement).
2. Quête principale : rapporter un objet au commanditaire (300 XP). Une énigme par affaire.
3. **Pièce à conviction**, un seul exemplaire à la fois ; redonnée si elle se perd, tant qu'aucune issue n'est réussie.
4. Trois ou quatre destinataires, apports exclusifs : une promesse à la fois ; la première tenue ferme les autres. Une promesse abandonnée rouvre le choix.
5. Écho chez Livilla et chez ceux qu'on n'a pas choisis.

## 3. Les affaires
| | Affaire | Commanditaire | Objet demandé | Énigme | Combat | Pièce à conviction |
|---|---|---|---|---|---|---|
| I | Le dernier empereur | Anicius | sceau aux lauriers (Decimus) | l'arbre cousu (Eutrope) | — | dossier d'Eutrope |
| II | Le prix du grain | Rabirius | trois bordereaux (Fausta) | trois convois (Vibius) | caves à grain | registres de Vibius |
| III | Le banquet des derniers jours | Apicius | caisse froide (Matius) | le plat qui rend malade (Chreste) | — | clé des celliers |
| IV | Les chambres de Marozia | Cæcilia | anneau de Lucius | quatre lampes (Thaïs) | — | carnet des lampes |
| V | Les noms effacés | Hilaire, à la Curie | estampage (Prisca) | la corde du graveur (Prisca) | — | plaques des gardiens de l'arche |
| VI | Le sang du Colisée | Carpophore | constat de Galien | le corps de Titus (Galien) | bêtes lâchées (après la quête) | livre des paris |
| VII | Le Sénat des absents | Aurelia | relevé de la conduite (Cocceius) | qui attend qui (Frontin) | chambre des eaux | procès-verbaux d'Hilaire |

| | Issues (destinataire) — ce qui reste |
|---|---|
| I | révéler (Eutrope) · accepter (Anicius) · honorer les ouvriers (Paccia) · faire chanter (Mucia) |
| II | dénoncer (Albéric) · redistribuer (Nonia) · négocier (Rabirius) |
| III | secourir (Rufilla) · dénoncer (Volumnia) · dîner (Apicius) · saboter (Matius) — hors la première, trois maisons brûlent |
| IV | libérer (Lucius) · protéger (Syra) · négocier (Marozia) · exploiter (Jordan Pierleoni) — Lucius sort libre dans tous les cas |
| V | rétablir (Prisca) · publier (Naso) · archiver (Hilaire) · vendre (Sciarra Colonna) |
| VI | écraser (Batiatus) · fuir (Crixus) · négocier (Carpophore) · révéler (Spiculus) |
| VII | réparer soi-même (Cocceius) · forcer le Sénat (Frontin) · Templiers (Pétronille) · abandonner (Cethegus) |

**Gains** : les issues intéressées paient en cuivre (3 000 à 8 000), les autres en XP (150 à 250).

## 4. Fin
Sept affaires closes : Livilla pose un objet par table, le joueur dit ce qu'il a fait de chacune. Une affaire sans issue arrête le récit. Au bout, la tablette (arbre mort, phrase des murs). Qui est passé par la nécropole reconnaît l'arbre. Trois origines sont avancées, aucune n'est retenue.

## 5. Choix d'écriture à connaître
- **Porte de Carthage** : rumeur chez Jordan Pierleoni et Vibius, jamais une issue (l'enquête de rang S reste à cadrer).
- **Templiers au Capitole** : personne n'en parle.
- **Marozia** ne tient pas la maison des lampes : un sénateur anonyme en est propriétaire.
- **Filocalus** : un rival, Vitalis, a retiré la cale sans vouloir le tuer.
- **IV** : aucun contenu sexuel ; tous adultes (Lucius a vingt-six ans).

## 6. Mise en jeu
- `dev/gen_sept_affaires_de_rome.py` ; textes `dev/sept_affaires_textes.py`, personnages `dev/sept_affaires_pnj.py`.
- **Un PNJ = une offre** : Anicius, Rabirius, Apicius, Hilaire et Carpophore ont deux docs (avant / après leur affaire), jamais présents ensemble. Le second n'apparaît qu'à la visite suivante.
- Lucius et Crixus paraissent aussi à la visite suivante (énigme résolue ; quête rendue).
- Relus, une issue ajoutée : Albéric, Spiculus, Pétronille.
- Salles de combat : grilles et images existantes (`modele`), aucune battlemap neuve.
- Positions des sept lieux dans Rome : cases praticables proches du quartier, **à ajuster dans l'éditeur**.
- Images : `dev/gen_images_sept_affaires.py` (31 portraits, 7 lieux, 2 illustrations), prompts `dev/batch/sept_affaires/prompts.md` ; générées en deux lots le 25/12/2026 (40 puis 11 reprises, ≈ 1,02 €) ; `ruelle_des_porteuses_d_eau01` retouchée à la main (filet d'eau, peau verte) : une régénération effacerait la retouche. Livilla garde un museau de chat.

Verrouillé par `tests/test_sept_affaires_de_rome.py`.

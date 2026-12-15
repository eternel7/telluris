# Roadmap — manques de contenu

Ce qui manque en jeu, relevé dans le code, les fichiers d'images et le dump. Une ligne = un constat
vérifiable ; la cocher quand le dump le dément.

- **Dernier relevé :** 15/12/2026, dump `telluris-dump-20261215-201633.json`.
- **Méthode :** lieux, PNJ, espèces et `event:*` du dump, fichiers de `templates/resources/`, récits de
  `docs/lore/`. Les manques techniques (tests, outils) n'y sont pas.

## 1. Fêtes des cités (`event:*`)

Moteur et premier lot (France, 9 fêtes) en jeu depuis le 15/12 — `docs/lore/systemes/20261215_fetes_en_jeu.md`.

### Images et musique

- [ ] **Aucune image d'événement** : 0 des 9 `event:*` ne porte `images` (`{lieu: [fichiers]}`, lu par
  `fetes.vue_image`). Les lieux en fête gardent leur image ordinaire.
- [ ] **Aucune musique d'événement** : 0 des 9 ne porte `musique`.
- [ ] `/admin/evenements` ne signale pas une image ABSENTE du doc, seulement un fichier introuvable
  (`evenements_admin.manques`) : ses « 0 manque » ne disent rien des images.
- [ ] **Foire du Lendit** : la plaine (`grandes_halles_alimentaires_europe02.jpg`) et ses deux étals
  (`negoce_europe_lutecia02/03.webp`) empruntent des images d'autres lieux.
- [ ] Porte de la plaine du Lendit (Lutècia, case (52, 4)) **provisoire**, à recaler dans l'éditeur.

### Fêtes décidées, cité en base, sans `event:*`

- [ ] **Rome** : Lupercales, Saturnales, courses du Corso, Jeux du Colisée (arène).
- [ ] **Camelot** : Grand Tournoi (lices), Cour de la merveille.
- [ ] **Égypte** : Grande Procession d'Alexandrie, fête de la Crue, Belle fête de la Vallée, jour du soleil (Abou Simbel).
- [ ] **Mu** : Matariki, Makahiki. **Atlantis** : conseil des dix rois.
- [ ] **Rendez-vous de toutes les cités** : pèlerinage d'Aix, Althing (Reykjavik).
- [ ] **Bruges** : tir au papegai, foire de mai. **Petra** : fête des sources. **Aksoum** : fête du haras royal.
  **Akureyri** : Þorrablót.
- [ ] **Lyon** : quatre foires, fête des lumières. **Tokyo** : Sanja Matsuri, Setsubun, feux de Ryōgoku.
  **Pékin** : fête des Lanternes. **Teotihuacan** : Feu nouveau, jeu de balle. **Sydney et Melbourne** :
  fête des trois frères. **Bucarest** : nuit des Sânziene.
- [ ] **Épreuves d'arène et d'escorte** : aucune dans le premier lot (apport et énigmes seulement) ;
  Colisée et lices en dépendent.

### Fêtes qui attendent leur cité (absente du dump)

Venise, Constantinople, Cordoue (Jeux floraux), Gênes, Carthage, Babylone (Akitu), Tyr (egersis),
Londres, Pichao, Muziris, Uppsala, Novgorod et Kiev, Athènes, Antioche, Jérusalem, Caffa et Trébizonde,
Fès et Tolède, cités du Rhin.

## 2. Bibliothèques

Catégories `bibliotheque` / `grande_bibliotheque` en jeu depuis le 22/11 (tenanciers, enseignes, icône 📚,
gabarits d'images depuis le 15/12) — aucun lieu jusqu'ici.

- [ ] **Lutècia** : « Le Lutrin des Écoles » et « La Grande Bibliothèque du Palais » prêts, images
  comprises — `jsons/bibliotheques_lutecia_a_importer.json`, **à importer** (images à pousser d'abord).
- [ ] **Alexandrie** : aucune bibliothèque, alors que la Grande Bibliothèque est au cœur de son lore
  (gouvernement du Musée et de la Bibliothèque).
- [ ] **Villes à scriptorium sans bibliothèque** : Auxerre (2), Chartres (2), Rhemi (2), Orléans (1),
  Reykjavik (1).
- [ ] **Cordoue** (bibliothèque de 400 000 volumes au lore) : attend sa cité.
- Outil : `dev/gen_bibliotheques_lutecia.py` est propre à Lutècia ; à généraliser (une cité en paramètre)
  pour les suivantes.

## 3. Cités presque vides

Sous-lieux par cité (Lutècia : 132, Auxerre : 91, Rhemi : 90, Chartres : 85, Orléans : 59). Une fête a
besoin de lieux où se poser ; ces cités n'en ont presque pas :

- [ ] Aksoum 0 · Rome 4 · Atlantis 4 · Bruges 4 · Lyon 4 · Pékin 4 · Melbourne 4.
- [ ] Tokyo 5 · Akureyri 5 · Teotihuacan 5 · Sydney 5 · Camelot 8 · Abou Simbel 8 · Bucarest 10 ·
  Alexandrie 12 · Petra 14.

## 4. Portraits

- [ ] `pnj:templier_nain_m_01` : portrait déclaré, fichier absent de `templates/resources/pnj/`.
- [ ] PNJ sans portrait : `pnj:grand_coesre` (peut-être voulu : personne ne le décrit pareil),
  `pnj:le_courant`, `pnj:le_fort_du_hraun`, `pnj:le_maitre_de_la_vente`, `pnj:ra_mu`.
- Espèces : les 318 ont leur image (aucun manque).

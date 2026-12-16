# Roadmap

Une ligne = un constat vérifiable ; la cocher quand le dump ou le code le dément.

- **Dernier relevé :** 16/12/2026, dump `telluris-dump-20261215-201633.json`.
- **Méthode :** lieux, PNJ, espèces et `event:*` du dump, fichiers de `templates/resources/`, `jsons/`,
  récits de `docs/lore/`, documents de conception et de plan (`docs/*.md`), limites notées dans les
  compétences `.claude/skills/`.
- **Quatre parties :** A. manques de contenu · B. fait mais pas fini · C. évoqué, jamais réalisé ·
  D. long terme.

# A. Manques de contenu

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

Sous-lieux par cité (Lutècia : 132, Auxerre : 91, Rhemi : 90, Chartres : 85, Orléans : 59, Reykjavik : 43,
Mu : 27, Aix : 22). Une fête, une personnalité ou un arc ont besoin de lieux où se poser ; ces cités n'en
ont presque pas :

- [ ] Aksoum 0 · Rome 4 · Atlantis 4 · Bruges 4 · Lyon 4 · Pékin 4 · Melbourne 4 · Le Caire 4 · Londres 4.
- [ ] Tokyo 5 · Akureyri 5 · Teotihuacan 5 · Sydney 5 · Camelot 8 · Abou Simbel 8 · Douvres 9 ·
  Bucarest 10 · Alexandrie 12 · Calais 13 · Petra 14.

## 4. Portraits

- [ ] `pnj:templier_nain_m_01` : portrait déclaré, fichier absent de `templates/resources/pnj/`.
- [ ] PNJ sans portrait : `pnj:grand_coesre` (peut-être voulu : personne ne le décrit pareil),
  `pnj:le_courant`, `pnj:le_fort_du_hraun`, `pnj:le_maitre_de_la_vente`, `pnj:ra_mu`.
- Espèces : les 318 ont leur image (aucun manque).

## 5. Fichiers à importer en attente (`jsons/` comparé au dump)

- [ ] `bibliotheques_lutecia_a_importer.json` : 4 docs absents du dump (§ 2).
- [ ] `musique_donjon_mp3_a_importer.json` : `donjon:devant_la_porte_scellee` porte encore le `.wav` au dump.
- [ ] Les huit autres `*_a_importer.json` sont en base à l'identique ; les deux du vallon des Gelées n'en
  diffèrent que par les grilles et les nœuds, retouchés depuis dans l'éditeur (à ne pas réimporter). Ces dix
  fichiers sont à supprimer.

# B. Fait, mais pas fini ou pas appliqué partout

## 6. Influence politique

En jeu depuis le 08/12 (offres kill / collect / visite / transport, antichambre, opinions cachées).
Personnalités : Reykjavik 10, Mu 8, Lutècia 7, Auxerre 7.

- [ ] **Choix au rendu** (`conception_interactions_influence.md` § 4, « ressort principal ») : absent.
- [ ] **Faveurs débloquées par l'étape** (§ 5) et **dette consommée** par une faveur : absentes.
- [ ] **Horloge politique par cité** (canon `20261201_influence_politique.md` § 14) : absente.
- [ ] **Milieux** et paliers de milieu (pègre : inconnu → client → obligé → initié) : absents.
- [ ] Objectifs **escorte, secours, chasse, énigme** : non branchés sur les offres d'influence.
- [ ] Mu : Cristalliers pilotés par l'étape de Rongo, mémoire de la voie suivie face à Échidna
  (`conception_influence_mu.md`).
- [ ] Cités sans personnalité : Rhemi, Chartres, Orléans, Aix et toutes les cités hors de France, sauf
  Reykjavik et Mu.

## 7. Colonisation

Première tranche en jeu depuis le 13/11 ; une seule implantation au dump.

- [ ] Sept modèles génériques `lieu:modele_colonie_<palier>` : **images provisoires**
  (`colonie_*_generique01.jpg`) et **grilles ouvertes sans mur** ; aucun modèle régional ni propre à un pays.
- [ ] Valeurs de départ de `rules:colonisation` (prix, production, consommation, barèmes, menace) jamais
  réglées sur des parties réelles.

## 8. Donjons, accès, énigmes

- [ ] Objectif **`eradication` multi-espèces** : absent (« dette assumée », `telluris-quetes-pnj`).
- [ ] **Cycle de reset** d'un donjon : crochet en place, non câblé.
- [ ] Énigme ouverte depuis un **passage de donjon** : impossible (dialogue et bouton de lieu seulement).
- [ ] Énigmes : générateur seul, pas d'éditeur dans `/admin` (prévu « plus tard », `conception_enigmes.md`).

## 9. Reliques et contenants

- [ ] Dix reliques et objets du lore en base (sac de Manannán, sac de Rhiannon, coquille d'Oduduwa,
  carquois d'Arjuna, pot d'Anansi, coffres de Thot, tente de Pari Banou, outre d'Éole, gourde de
  Li Tieguai, kibisis) : **aucune source**. Aucune quête, aucun coffre, aucune vente ne les cite. Seules
  les copies (besace, urne, coffre de retrait, sac de Grendel, havresac de mimique) se vendent, chez Villard.
- [ ] Règle « une relique par personnage » : à poser avec la première source.

## 10. Images et grilles provisoires

- [ ] Combat **devant la porte scellée** (Mu) : image de l'antre (`IMAGE_COMBAT_PORTE`) et `grille_antre`.
- [ ] **Sanctuaire-portail de Nidaros** : portail générique (`portail_de_temple_europe02.png`).
- [ ] **Puits de Chartres** (Minotaure) : grille du labyrinthe provisoire, portes à recaler.
- [ ] Types de propriété **auberge, maison des arts, chemin** : images provisoires.

## 11. Outils et moteur

- [ ] Grille d'une cité **lue par matières** (`gen_grille_image.py --matieres --sans-nav`) : ligne de commande
  seule, pas dans l'éditeur (🔍).
- [ ] Combat : les chips d'effets ne s'affichent que pour le joueur ; un ennemi affaibli ne se voit qu'au journal.
- [ ] Magie : l'exigence d'arme ne garde pas les capacités des monstres ; auras hostiles et aura à
  `condition` non prises en charge.
- [ ] Traversées maritimes : la seule mer en jeu est la Manche (6 routes Calais ↔ Douvres).
- [ ] Doc périmée : `telluris-social-ui` (§ Tavernes, deux fois) dit `allow_origins=["*"]` et « aucune limitation
  de débit ». Le CORS est pourtant limité à `APP_BASE_URL` et `utils/cadence.py` fixe un plafond. Seule
  l'absence de jeton CSRF reste à vérifier (cookies `SameSite=Lax`).

# C. Évoqué ou décidé, jamais réalisé

- [ ] **Affaires disputées entre joueurs** (Auteur, 08/12, `conception_interactions_influence.md` § 9) : doc
  partagé `dispute:*`, rival PNJ après 24 h, accords de taverne, gêne par la pègre ; aucune ligne de code.
- [ ] **Soulèvements** à l'intérieur des remparts (canon de l'influence, 04/12) : dépend de l'horloge politique.
- [ ] **Mandats, fonctions, élections** (`systeme_politique_telluris.md` § 5, § 8.3) : proposition, jamais arbitrée.
- [ ] **Compétences demandant un moteur neuf** (`propositions_competences_vocations.md`) : active selon
  le terrain, bonus selon les PV, repousser ou attirer une cible, invocation par compétence, canalisation
  par compétence, munition spéciale.
- [ ] **Quêtes de tableau en sept points** : « non retenu pour l'instant » (Auteur, 05/12), à cadrer à part.
- [ ] **Obtention des reliques** : île de Man (rang A), Annwn (rang S), carquois d'Arjuna à Muziris.
- [ ] **Treize Trésors** de Bretagne : reportés.
- [ ] Lore à écrire : le prix et les suites du passage de Cerbère (`20261124_de_mu_aux_mondes_divins.md`).

# D. Long terme — les étapes suivantes

## 12. Trame principale (rangs A → S+)

| Rang | Arc | État |
|---|---|---|
| D → B | catacombes, route de Saint-Denis, la porte qui ne devait pas s'ouvrir | en jeu |
| A | Mu, *Le serpent sous la cité* | en jeu (26/11) |
| A | *L'Hekla* | en jeu (28/11) |
| **S** | ***Rome, vers le Paradis*** | **conçu** (`plan_paradis.md`, 11/12), rien en jeu |
| S | *Yggdrasil* (Uppsala) | une ligne de trame ; Uppsala absente du dump |
| S+ | *Celui qui était avant* | une ligne de trame |

- [ ] **Paradis — préalables** : Rome n'a que 4 sous-lieux. Manquent les lieux de surface (Château
  Saint-Ange, Panthéon, Colisée, bibliothèque du Sénat, grotte de la Louve, porte du Capitole, Saint-Pierre et
  sa nécropole), Marozia et le Sénat (acte I, adossé à l'influence), l'archiviste de la commanderie de
  Reykjavik.
- [ ] **Paradis — production** : `dev/gen_quetes_du_paradis.py` (absent), images en lot Gemini, deux donjons
  (grades 5 et 6).
- [ ] **Yggdrasil** : cadrage (phase A de `telluris-scenarios`), puis `docs/plan_yggdrasil.md` ; ensuite la
  cité d'Uppsala.
- [ ] **S+** : cadrage, une fois Yggdrasil arbitré.

## 13. Le monde

- [ ] **Cités dont le lore est écrit mais absentes du dump** : Venise, Gênes, Constantinople, Cordoue,
  Babylone, Carthage, Tyr. Elles débloquent leurs fêtes (§ 1) et leurs bibliothèques (§ 2).
- [ ] **Étoffer les cités presque vides** (§ 3) avant d'y poser fêtes, personnalités ou arcs ; Rome d'abord
  (Paradis).
- [ ] **Asie et Amériques** : leurs monstres existent déjà, mais ces régions restent dormantes. Tokyo, Pékin
  et Teotihuacan n'ont que 4 à 5 sous-lieux.
- [ ] **Mers** : d'autres traversées après la Manche (Venise, Gênes, Méditerranée), une fois leurs ports en base.

## 14. Les systèmes, dans l'ordre de leurs dépendances

1. Influence : choix au rendu → faveurs → horloge politique → milieux → affaires disputées → soulèvements.
2. Influence : personnalités des autres cités, à mesure qu'elles s'étoffent.
3. Fêtes : un lot par cité existante, puis les épreuves d'arène et d'escorte (Colisée, lices de Camelot).
4. Colonisation : images et grilles définitives des modèles, modèles régionaux, puis équilibrage sur des
   parties réelles.
5. Reliques : une source par relique, avec les arcs de rang A et S qui les portent.

## 15. Ordre proposé (à arbitrer par l'Auteur)

1. **Court** : vider les imports en attente (§ 5), corriger la doc périmée (§ 11), remplacer les images
   provisoires (§ 10).
2. **Rome** : étoffer la cité, puis l'arc du Paradis (§ 12).
3. **Influence** : le choix au rendu et les faveurs (§ 6).
4. **Cadrage d'Yggdrasil**, en parallèle d'une nouvelle cité au lore écrit (§ 13).

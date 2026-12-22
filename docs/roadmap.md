# Roadmap

Une ligne = un constat vérifiable ; la RETIRER quand le dump ou le code le dément (rien de fait ne reste ici).

- **Dernier relevé :** 22/12/2026 (Paradis, influence et dépouilles de l'Enfer en base), dump
  `telluris-dump-20261222-110458.json` ; 19/12/2026 (images de nuit et de fête, modèles de colonie, icônes des cités, JPG → WebP), dump `telluris-dump-20261219-134050.json` ; 18/12/2026 (temps : critique du système, `docs/temps_reponse_critique.md`), 17/12/2026 (jour / nuit).
- **Méthode :** lieux, PNJ, espèces et `event:*` du dump, fichiers de `templates/resources/`, `jsons/`,
  récits de `docs/lore/`, documents de conception et de plan (`docs/*.md`), limites notées dans les
  compétences `.claude/skills/`.
- **Cinq parties :** 0. plan initial · A. manques de contenu · B. fait mais pas fini · C. évoqué, jamais
  réalisé · D. long terme.
- **Page :** `/admin/roadmap` (carte 🧭 Roadmap de `/admin`, après le lore).

# 0. Plan initial — état des cinq phases

Le plan large d'origine de Telluris, case par case. ✅ en jeu · 🟡 en partie, autrement que prévu ·
◻️ absent.

## Phases 1 à 3 — fondations, boucle de jeu, profondeur : ✅ toutes

- **1.1 Progression** : stats dérivées, XP, dépense de points, rangs, changement de vocation.
- **1.2 Inventaire et équipement** : modèle d'item, inventaire, effets sur les stats, interface.
- **1.3 Économie de base** : cuivre / argent / or, marchands des lieux, achat-vente, prix.
- **2.1 Quêtes** : modèle, tableau de la guilde par rang, accepter / suivre / rendre, objectifs simples.
- **2.2 Rencontres** : tables par zone, tirage au déplacement, combat / événement / ressource / rien.
- **2.3 Combat** : initiative, actions par vocation et équipement, jets, récompenses, grille.
- **3.1 Donjons** : salles, connexions, entrée, portes, pièges, coffres, boss.
- **3.2 PNJ et dialogues** : modèle, choix, marchands, maîtres de guilde, donneurs, aubergistes.
- **3.3 Magie et ressources** : consommables, sorts à PM et composants, récolte, fabrication par recettes.

## Phase 4 — social et méta-jeu

| Case | État | Où on en est |
|---|---|---|
| 4.1 Créer / rejoindre une guilde (Duo → Légion) | 🟡 | La guilde du joueur existe **dans une implantation** (colonisation § 9 : cinq échelons du Village à la Ville, rejoindre, quitter, coffre). Il n'y a ni guilde hors implantation, ni tailles Duo → Légion. |
| 4.1 Tableau de bord de guilde | 🟡 | L'onglet de l'implantation : membres, recrues, expéditions, matériel commun. |
| 4.1 Quêtes de guilde SSS+ | ◻️ | Les rangs s'arrêtent à S+ ; aucune quête de guilde du joueur. |
| 4.1 Réputation collective | ◻️ | Les relations de lieu et l'influence restent individuelles. |
| 4.2 Affinité −100 / +100 | ✅ | Recrues et compagnons. |
| 4.2 Compagnons temporaires | ✅ | Contrat de mission, compagnons-joueurs. |
| 4.2 Synergie en combat selon l'affinité | ◻️ | L'affinité règle les départs, les parts et le négociateur, rien en combat. |
| 4.3 Acheter / louer une propriété | ✅ | Chambre → Domaine, location d'auberge. |
| 4.3 Revenus passifs | ✅ | Ateliers et caisse, échanges avec la cité. |
| 4.3 QG de guilde | 🟡 | La maison de la guilde du joueur, dans une implantation seulement. |

## Phase 5 — monde vivant

| Case | État | Où on en est |
|---|---|---|
| 5.1 Événements globaux du serveur (invasion, épidémie, festival) | 🟡 | Les **fêtes** suivent le calendrier, sans tick, et seule la France en a. Ni invasion, ni épidémie, ni événement de serveur ; menace locale des implantations. |
| 5.1 Réactions des lieux | 🟡 | Lieux en fête, routes plus sûres, auberges pleines (fêtes seulement) ; jour / nuit affiché, sans effet ni contenu (§ 10 bis). |
| 5.1 Quêtes générées en réponse | 🟡 | Épreuves d'apport des fêtes, secours autour des cités ; rien en réponse à une crise. |
| 5.2 Prix selon l'offre et la demande | ✅ | Marché, stocks, tick d'atelier. |
| 5.2 Routes commerciales entre cités | 🟡 | Quêtes de transport et portée des recettes ; ni route marchande, ni flux entre cités (les échanges restent à l'intérieur d'une cité). |
| 5.2 Impact des joueurs sur l'économie locale | ✅ | Relations de lieu, ateliers, ventes. |
| 5.3 Choisir un emplacement | ✅ | Voie de colonisation : case de pays, fiche de site, charte. |
| 5.3 Bâtiments fondateurs | ✅ | Bâtiments posés, chantiers, fortifications (images et grilles des modèles provisoires, § 7). |
| 5.3 Attirer des colons | ✅ | Colons escortés, population comptée. |
| 5.3 Gérer la cité | 🟡 | Stocks, sécurité, moral, menace, paliers jusqu'à la Ville. Valeurs jamais réglées sur des parties réelles ; aucun portail propre (« perspective lointaine »). |

## Au-delà du plan initial (en jeu)

Écoles de magie et compétences de vocation, renseignement 🔎, montures, recrutement et compagnie, influence
politique, énigmes, fêtes et calendrier, cycle jour / nuit, colonisation, propriétés à ateliers, commandes sur mesure, traversées,
portails de Notre-Dame, banc de quête 🧪, lore consultable et écoutable.

# A. Manques de contenu

## 1. Fêtes des cités (`event:*`)

Moteur et premier lot (France, 9 fêtes) en jeu depuis le 15/12 — `docs/lore/systemes/20261215_fetes_en_jeu.md`.

### Images et musique

- [ ] `/admin/evenements` ne signale pas une image ABSENTE du doc, seulement un fichier introuvable
  (`evenements_admin.manques`) : ses « 0 manque » ne disent rien des images.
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
gabarits d'images depuis le 15/12) — deux lieux, à Lutècia.

- [ ] **Alexandrie** : aucune bibliothèque, alors que la Grande Bibliothèque est au cœur de son lore
  (gouvernement du Musée et de la Bibliothèque).
- [ ] **Villes à scriptorium sans bibliothèque** : Auxerre (2), Chartres (2), Rhemi (2), Orléans (1),
  Reykjavik (1).
- [ ] **Cordoue** (bibliothèque de 400 000 volumes au lore) : attend sa cité.
- Outil : `dev/gen_bibliotheques_lutecia.py` est propre à Lutècia ; à généraliser (une cité en paramètre)
  pour les suivantes.

## 3. Cités presque vides

Sous-lieux par cité (Lutècia : 134, Auxerre : 91, Rhemi : 90, Chartres : 85, Orléans : 59, Reykjavik : 43,
Mu : 27, Aix : 22). Une fête, une personnalité ou un arc ont besoin de lieux où se poser ; ces cités n'en
ont presque pas :

- [ ] Aksoum 0 · Atlantis 4 · Bruges 4 · Lyon 4 · Pékin 4 · Melbourne 4 · Le Caire 4 · Londres 4.
- [ ] Tokyo 5 · Akureyri 5 · Teotihuacan 5 · Sydney 5 · Camelot 8 · Abou Simbel 8 · Douvres 9 ·
  Bucarest 10 · Alexandrie 12 · Rome 12 (Paradis, 22/12) · Calais 13 · Petra 14.

## 4. Portraits

- [ ] `pnj:templier_nain_m_01` : portrait déclaré, fichier absent de `templates/resources/pnj/`.
- [ ] PNJ sans portrait : `pnj:grand_coesre` (peut-être voulu : personne ne le décrit pareil),
  `pnj:le_courant`, `pnj:le_fort_du_hraun`, `pnj:le_maitre_de_la_vente`, `pnj:ra_mu`.
- Espèces : les 318 ont leur image (aucun manque).

## 5. Fichiers à importer en attente (`jsons/` comparé au dump)

- Aucun au dump `20261222-154049` : artisans de légende (19 docs), grands démons (104) et ouvrages historiques (4) y sont tous, à l'identique.

# B. Fait, mais pas fini ou pas appliqué partout

## 6. Influence politique

En jeu depuis le 08/12 (antichambre, opinions cachées), huit objectifs depuis le 22/12 : kill, collect, visite,
transport, chasse, escorte, secours, énigme. Décisions possibles et impacts : `docs/decisions_politiques.md`.
Personnalités : Reykjavik 10, Mu 8, Lutècia 7, Auxerre 7.

Choix au rendu en jeu depuis le 22/12 (remettre, remettre à un autre, vendre, garder puis monnayer, détruire) :
quinze affaires « connu » des quatre cités.

- [ ] Choix au rendu : convertir la Confiance + de la vente (chef de la pègre) en milieu clandestin, quand les
  milieux existeront (Auteur, 22/12).
- [x] **Faveurs débloquées par l'étape** (§ 5) et **dette consommée** : remise, renseignement, laissez-passer dès l'étape Interlocuteur (22/12). Restent, avec les sessions du conseil : être consulté, obtenir un vote ou un soutien.
- [ ] **Sessions du conseil par cité** (canon `20261201_influence_politique.md` § 14) : absentes. Une par **saison de
  Telluris**, au calendrier commun (`utils/calendrier.py`, aucune horloge de plus) ; doc d'état par cité, réclamé comme
  `nuit_cite:*` (question, soutiens, décision, numéro de la dernière session traitée — jamais en arrière si le
  calendrier est réglé). Arbitré (22/12) : équinoxes et
  solstices ; décision valable une année de Telluris, mandat deux années ; avis = siège hésitant, allié = sa voix, plafond
  par siège ; Reykjavik : gouverneur et sièges, Althing en été. Reste à fixer : le plafond, les annonces.
- [ ] **Milieux** et paliers de milieu (pègre : inconnu → client → obligé → initié) : absents.
- [ ] Secours d'influence impossible à **Auxerre** : aucun lieu de péril ouvert autour de la cité (carte réservée au
  rendez-vous d'une escorte écrite, donjons gardés) ; vaut aussi pour le secours du comptoir de Borin.
- [ ] Mu : Cristalliers pilotés par l'étape de Rongo, mémoire de la voie suivie face à Échidna
  (`conception_influence_mu.md`).
- [ ] Cités sans personnalité : Rhemi, Chartres, Orléans, Aix et toutes les cités hors de France, sauf
  Reykjavik et Mu.

## 6 bis. Artisans de légende (prochaine étape, Auteur 22/12)

Un artisan de légende intervient sur **n'importe quel objet apporté**, même sans recette, dans les limites de
fabrication ordinaires ; il demande que les matières lui soient fournies (réserve propre selon l'artisan).

- **Constat (dump 22/12)** : 12 armes et armures façonnables n'ont **aucune recette**, donc aucun artisan : les trois
  fouets des Furies (Alecto, Mégère, Tisiphone), Croc des Malebranche, Fléau du glouton, Rame du nocher, Sceptre du
  juge des âmes, Trident du Styx, Bracelets de terre d'Antée, Écaille de mue impériale, Kársnautr, Seiðstafr.
  Deux autres sont `non_personnalisable` (dépouilles du géant du Mont-Saint-Michel).
- **Arbitré (Auteur, 22/12)** : Islande, puis Norvège (Nidaros), puis Irlande ; chaque artisan accepte tout objet de SA
  famille ; une épreuve (quête) une fois pour toutes, puis une offrande rare par pièce ; matières apportées par le
  joueur, petite réserve facturée selon l'artisan ; rumeurs par les clients des tavernes, les artisans de Reykjavik,
  un livre et 🔎 Se renseigner. Objets d'Islande : toutes
  les armes et les armures de métal ; aucun rang exigé ; images : prompts et coût d'abord.
- **Documents** : récit `docs/lore/monde/20261222_artisans_mythiques.md` · règles et lots
  `docs/lore/systemes/20261222_artisans_de_legende.md` · liste complète des 34 artisans
  `docs/archives/lore/monde/20261222_artisans_mythiques.md`.
- [x] **Moteur** (22/12) : `utils/artisans_legende.py`, bloc `artisan_legende` d'un lieu ; plafonds et familles inchangés.
- [x] **Lot 1, Islande** : écrit avec ses 9 images et importé (22/12, dump `20261222-154049`).
- **Tranché (Auteur, 22/12)** : la braise reste dans le donjon ; l'épreuve est de rang B de fait.
- [x] **Lot 2, Norvège** (22/12) : les fils d'Ivaldi et la cité de **Nidaros**, avec 31 images ; écrit (`dev/gen_nidaros.py`),
  **à importer** (`jsons/nidaros_a_importer.json`). Armes et bijoux partagés avec les deux frères ; verdict définitif, −45 au perdant.
- [ ] **Lot 3, Irlande** : Goibniu, Luchta, Credne ; l'île est dessinée sur `lieu:angleterre`, sans lieu ni traversée pour l'atteindre.

## 7. Colonisation

Première tranche en jeu depuis le 13/11 ; une seule implantation au dump.

- [ ] **Grilles des 15 modèles de milieu** (en jeu le 19/12, `lieu:modele_colonie_<palier>_<milieu>` : campement,
  hameau, bourgade × forêt, montagne, désert, côte, neige) : hameau et bourgade reprennent la grille du générique,
  le campement une grille ouverte sans mur — toutes à refaire dans `/admin/lieux` (mer, oasis, rochers).
- [ ] Village → ville : modèles génériques seuls ; aucun modèle propre à un pays.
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
- Sac de Manannán : source **conçue** le 16/12 (`docs/plan_sac_de_manannan.md`, port neuf, traversée à marée,
  Enbarr), rien en jeu ; elle apporte la condition réutilisable `cycle` (marée, nuit).

## 10. Images et grilles provisoires

Relevé du 19/12 (dump `20261219-134050`) : aucun lieu sans image, aucune image de nuit ni de fête introuvable.

- [ ] **Emprunts d'un autre lieu** : `la_penne_du_parvis` (empenneur) et `le_cierge_du_parvis` (cirier) ←
  `atelier_d_artisan_europe_lutecia04/02` ; `temple_portail_de_saint_austrelin` ← `temple_europe01`.
- [ ] **Quais de Calais et de Douvres** : une image pour trois quais par port.
- [ ] **Quatre paires JPG / WebP de même nom mais d'images différentes** (conversion du 19/12,
  `dev/convertir_jpg_webp.py`) : `towns/armurerie_europe02`, `towns/armurerie_europe03`,
  `pnj/diseur_de_loi_hobbit_m_reykjavik01`, `pnj/gouverneur_nain_m_reykjavik01`. La base cite le WebP ; le JPG
  est à supprimer ou à renommer s'il doit servir.
- [ ] **Treize portraits en double** dans les tirages (recrues, guides) : leur JPG, restauré parce qu'un doc
  d'état le cite, coexiste avec son WebP. Les quelque 290 JPG gardés pour les docs d'état ne passeront en WebP
  qu'avec une réécriture de ces docs.
- Voulu, à laisser : salles de combat de l'Enfer sur l'image de leur lieu (modèle `lieu → lieu`) ; cartes de combat
  génériques des rencontres (`map00NN`, `catacombes000N`) ; portraits d'un même PNJ dans plusieurs lieux (Aélis,
  le prêtre de Malakor qui se déplace…) ; images génériques des portes de rempart de France.

## 10 bis. Cycle jour / nuit (en jeu depuis le 17/12)

Moteur : `utils/calendrier.py` (nuit = 1/3 du jour, 20:00 → 04:00), condition `periode`, en-tête ☀/🌙,
voile de nuit, aube et crépuscule visuels sur /play ; horloge du client recalée sur le serveur, guichet de
retrait de nuit chez les artisans, `{moment}` contrôlé par le linter (18/12). Reste à faire :

- [ ] **Aucun contenu n'emploie `periode`** : ni PNJ de nuit, ni barrière nocturne, ni réplique `{moment}`.
- [ ] Un PNJ de nuit n'**apparaît** qu'à la prochaine entrée dans le lieu (tirage à l'entrée) ; un PNJ de
  jour, lui, s'efface bien à 20:00.
- [ ] **Quêtes** (spec § 6.3) : aucun objectif ni délai lié à la période (rencontre de nuit, escorte à
  finir avant la nuit, attendre l'aube).
- [ ] **Aucun effet de jeu** de la nuit : rencontres, routes, donjons inchangés (spec § 6.4, § 6.5).
- [ ] Aube et crépuscule absents de **/combat** (voile tout-ou-rien) ; aucun voile sur un lieu sans grille.
- [ ] **Boutiques la nuit** (comptoir clos, en jeu ; négociants ouverts et services PNJ `vente` / `rachat` clos depuis le 18/12) : l'annonce d'une boutique proche ne dit pas qu'elle est fermée ; l'écriture au scriptorium reste ouverte la nuit (voulu : écrire n'est pas commercer) ;
  le bouton 🏷️ « volets clos » ne change qu'au rechargement (le serveur tranche).
- [ ] **Guichet de nuit** (18/12, « Vos commandes » seule, « Retirer » seul) : rendu jamais vu dans un
  navigateur, seule la logique des sections est testée.
- [ ] L'horloge du client n'est recalée qu'au chargement de /play et /combat : une correction de l'heure du PC
  en cours de session décale l'affichage jusqu'au rechargement.
- [ ] **Condition `cycle:*`** du sac de Manannán (`plan_sac_de_manannan.md`) : son `cycle:nuit` doit lire
  `calendrier.periode_journee`, jamais refaire le calcul.

**Propositions (à arbitrer par l'Auteur)** :

- [ ] Nuit plus dangereuse hors des cités : facteur des combats de zone la nuit (variable de monde, comme
  `EVENT_ROUTES_FACTEUR`), et espèces `nocturne` qui ne sortent ou ne se multiplient que la nuit.
- [ ] Couvre-feu : portes de rempart fermées la nuit sauf laissez-passer ; gardes de nuit aux portes.
- [ ] 🔎 de la pègre la nuit (receleurs, informateurs nocturnes).
- [ ] Furtivité : bonus de dissimulation la nuit à ciel ouvert, lanterne ou torche qui l'annule.
- [ ] Fêtes nocturnes (feux de la Saint-Jean, Lumières) : `periode` sur une ambiance ou une image d'événement.
- [ ] Nuit à l'auberge : on se réveille à l'aube, réplique de l'aubergiste selon `{moment}`.
- [ ] Habillage : musique de nuit, fenêtres éclairées, ciel étoilé sur les cartes de pays.

**Temps du monde — suites de la critique du 18/12** (`docs/temps_reponse_critique.md`, partie 2) :

- [ ] **Aperçu avant de régler le calendrier** (`/admin/dev-tools`) : date avant/après, fêtes qui s'ouvrent ou
  se ferment, limite « une nuit par jour » rouverte ou bloquée ; rappel que les délais réels ne bougent pas.
- [ ] `CYCLE_TRANSITION_HEURES` ne porte pas son unité (heures de Telluris) : renommage avec repli de lecture,
  ou laissé tel quel (CLAUDE.md § 5 bis ne vise que les nouvelles variables).
- [ ] **Saisons locales** selon la latitude de la cité (hémisphère), puis **météo régionale** : rien en jeu,
  décision de l'Auteur avant tout code (cartes déjà géoréférencées, `georef:*`).
- [ ] **Annonce d'une fête** distincte de son début, propagée aux cités voisines avec un délai :
  `EVENT_HORIZON_JOURS` est aujourd'hui uniforme.
- [ ] **Vieillissement** : à acter qu'aucun personnage ne vieillit au rythme du calendrier accéléré.

## 11. Outils et moteur

- [ ] Grille d'une cité **lue par matières** (`gen_grille_image.py --matieres --sans-nav`) : ligne de commande
  seule, pas dans l'éditeur (🔍).
- [ ] Combat : les chips d'effets ne s'affichent que pour le joueur ; un ennemi affaibli ne se voit qu'au journal.
- [ ] Magie : l'exigence d'arme ne garde pas les capacités des monstres ; auras hostiles et aura à
  `condition` non prises en charge.
- [ ] Traversées maritimes : la seule mer en jeu est la Manche (6 routes Calais ↔ Douvres).
- [ ] Aucun jeton CSRF (cookies `SameSite=Lax` seuls) ; le plafond par IP ne garde que la demande de
  réinitialisation du mot de passe, pas les écritures publiques des tavernes.

# C. Évoqué ou décidé, jamais réalisé

- [ ] **Affaires disputées entre joueurs** (Auteur, 08/12, `conception_interactions_influence.md` § 9) : doc
  partagé `dispute:*`, rival PNJ après 24 h, accords de taverne, gêne par la pègre ; aucune ligne de code.
- [ ] **Soulèvements** à l'intérieur des remparts (canon de l'influence, 04/12) : dépend des sessions du conseil.
- [ ] **Mandats, fonctions, élections** (`systeme_politique_telluris.md` § 5, § 8.3) : proposition, jamais arbitrée.
- [ ] **Compétences demandant un moteur neuf** (`propositions_competences_vocations.md`) : active selon
  le terrain, bonus selon les PV, repousser ou attirer une cible, invocation par compétence, canalisation
  par compétence, munition spéciale.
- [ ] **Quêtes de tableau en sept points** : « non retenu pour l'instant » (Auteur, 05/12), à cadrer à part.
- [ ] **Obtention des reliques** : Annwn (rang S), carquois d'Arjuna à Muziris (île de Man : conçue, § 9).
- [ ] **Treize Trésors** de Bretagne : reportés.
- [ ] Lore à écrire : le prix et les suites du passage de Cerbère (`20261124_de_mu_aux_mondes_divins.md`).
- [ ] Lore à écrire : pourquoi la marée du sac de Manannán suit le temps RÉEL (12 h 25) et non le calendrier
  accéléré de Telluris (critique du 18/12, § 7.2).
- [ ] **Les banques dans Telluris** (à trier, 21/12) : réponse ChatGPT `docs/a trier/les-banques-dans-telluris.md`,
  toute en proposition — conservation, transferts par les portails, financement, réserves de cristaux, influence ;
  Banque de Saint-Georges (Gênes, crypte de San Lorenzo). À arbitrer (questionnaire), puis séance de lore et, si
  retenu, cadrage du système (services bancaires d'abord).

# D. Long terme — les étapes suivantes

## 12. Trame principale (rangs A → S+)

| Rang | Arc | État |
|---|---|---|
| D → B | donjon des catacombes, route de Saint-Denis, la porte qui ne devait pas s'ouvrir, traces des Grigori (20/12) | en jeu, sauf la quête « Les rats de la crypte » |
| A | Mu, *Le serpent sous la cité* | en jeu (26/11) |
| A | *L'Hekla* | en jeu (28/11) ; gardiens interrogeables et Voix de Lucifer (lot du 20/12) |
| **S** | ***Rome, vers le Paradis*** | en jeu (22/12) ; restent les portes de Rome |
| S | *Yggdrasil* (Uppsala) | cadrage arbitré (`plan_yggdrasil.md`, 22/12) ; Uppsala absente du dump |
| S+ | *Celui qui était avant* | une ligne de trame |

- [ ] **Paradis — portes de Rome** : neuf cases posées sur le sol praticable le plus proche du monument, à ajuster
  dans l'éditeur.
- [ ] **Condition `influence_min`** (proposée) : aucune condition ne lit l'étape d'influence ; l'épreuve de Marozia est
  donc une quête. À trancher avant le prochain arc politique.
- [ ] **Quête « Les rats de la crypte »** (rang D, trame) : absente du jeu ; seuls le donjon des catacombes et l'épreuve de Philibert existent.
- [x] **Yggdrasil — cadrage** (22/12) : `docs/plan_yggdrasil.md`.
- [x] **Uppsala — séance de lore** (22/12) : `docs/lore/cites/20261222_histoire_d_uppsala.md`.
- [ ] **Yggdrasil — production** : cité d'Uppsala et donjon des tertres, puis l'arc et les deux
  répliques à ajouter au Paradis (Aélis, Métatron).
- [ ] **S+** : cadrage, une fois Yggdrasil arbitré.

### 12 bis. Trame en trois fils — ce qui reste à faire

Source : document de l'Auteur « Trame principale de Telluris — propositions et philosophie de conception »,
archivé dans `docs/archives/lore/personnages/20261220_trame_principale_trois_fils.md` (§ cité entre crochets) ;
arbitrage du 20/12/2026 et propositions dans la séance `docs/lore/personnages/20261220_trame_principale_trois_fils.md`.
Fait le 20/12 : la séance et ses reports, les gardiens de l'Hekla interrogeables, la Voix de Lucifer,
les traces des Grigori de D à B, l'amorce d'Yggdrasil.

- [ ] **Indices personnels à Mu** [§ 8 Acte II, § 11.3] : rien, à Mu, ne touche encore aux malheurs initiaux
  du héros (`intro.raison`) ; seule l'Hekla le fait (registre de Minos). Sans causalité certaine.
- [x] **Face-à-face avec Métatron** [§ 4.2, § 11.6] (22/12) : ce qu'il sait, croit et tait.
- [x] **Révélation du Paradis** [§ 4.3] (22/12) : une lecture de l'ordre par raison de départ.
- [x] **Indice Paradis → Yggdrasil** [§ 5, § 11.7] (22/12) : mur rouge reconnu, jamais prouvé ; relevé de Mu relu par Aélis.
- [x] **Question propre d'Yggdrasil** [§ 5, § 11.8] (22/12) : « les mondes précèdent-ils les dieux qui les gouvernent ? »,
  cadrée dans `plan_yggdrasil.md`.
- [ ] **Courants d'héritiers des Grigori** [§ 6.4, § 7] : conservateurs, chercheurs, dissidents, héritiers
  autoproclamés — décidés, aucun en jeu. Forme et première voix à trancher (personnalité d'influence de Lutècia ?
  `plan_traces_grigori.md`) ; opposition par l'influence seulement.
- [ ] **Antagonistes institutionnels** [§ 7] : conservateurs du savoir, chercheurs, défenseurs de l'ordre divin —
  à porter par le système d'influence (dépend du § 14.1) ; proposition : une part des Templiers de Rome contre
  l'aventurier au rang S.
- [ ] **Coût des révélations et conséquences différées** [§ 9.4, § 9.5] : aucune trace des Grigori n'a encore de
  suite (Maëlys : « ne les montrer qu'à moi ») ; choix de Mu et de l'Hekla à faire peser sur Rome et Yggdrasil.
- [ ] **Propositions de la séance, à arbitrer** : Métatron fut Hénoch ; Métatron parle hénochien ; chaîne de
  transmission Grigori → Révélateurs ; Métatron lit un ordre qui ne nommait pas l'aventurier.
- [ ] **Trois priorités narratives** (à trier, 21/12) : `docs/a trier/propositions-trois-priorites-narratives.md`,
  propositions à arbitrer — protagoniste acteur (décisions, pas destinée), matrice des révélations par arc,
  fil des Grigori matériel et institutionnel (quête « Les copies divergentes », Aélis relais, Maëlys mémoire) ;
  sept décisions à trancher en fin de document, puis report dans la séance des trois fils et les lignes ci-dessus.
- [ ] **Acte VI, S+** [§ 8 Acte VI] : Archives akashiques comme mémoire faillible, observateurs ou auteurs —
  cadrage après Yggdrasil (§ 12).

## 13. Le monde

- [ ] **Cités dont le lore est écrit mais absentes du dump** : Venise, Gênes, Constantinople, Cordoue,
  Babylone, Carthage, Tyr. Elles débloquent leurs fêtes (§ 1) et leurs bibliothèques (§ 2). **Babylone d'abord**
  (Auteur, 22/12) : `docs/plan_babylone.md`.
- [ ] **Étoffer les cités presque vides** (§ 3) avant d'y poser fêtes, personnalités ou arcs ; Rome d'abord
  (Paradis).
- [ ] **Asie et Amériques** : leurs monstres existent déjà, mais ces régions restent dormantes. Tokyo, Pékin
  et Teotihuacan n'ont que 4 à 5 sous-lieux.
- [ ] **Mers** : d'autres traversées après la Manche (Venise, Gênes, Méditerranée), une fois leurs ports en base.

## 14. Les systèmes, dans l'ordre de leurs dépendances

1. Influence : sessions du conseil → milieux → affaires disputées → soulèvements.
2. Influence : personnalités des autres cités, à mesure qu'elles s'étoffent.
3. Fêtes : un lot par cité existante, puis les épreuves d'arène et d'escorte (Colisée, lices de Camelot).
4. Colonisation : images et grilles définitives des modèles, modèles régionaux, puis équilibrage sur des
   parties réelles.
5. Reliques : une source par relique, avec les arcs de rang A et S qui les portent.
6. Guilde du joueur (plan initial 4.1) : hors implantation, tailles Duo → Légion, puis réputation
   collective et quêtes de guilde.
7. Synergie d'affinité en combat (plan initial 4.2).
8. Jour / nuit : contenu `periode` (PNJ, barrières, répliques), puis les effets arbitrés (§ 10 bis).
9. Monde vivant (plan initial 5.1, 5.2) : événements de crise (invasion, épidémie) sur le modèle paresseux des
   fêtes, avec quêtes en réponse ; routes marchandes entre cités, une fois les mers ouvertes (§ 13).
10. *Potentiel, non décidé* — musique sans coupure : page cadre `/jeu` (iframe) qui garde la musique
    pendant les rechargements de `/play` et `/combat` ; plan `docs/plan_cadre_musique.md`. Au-delà : zéro
    rechargement (changement de lieu reconstruit par requêtes), bien plus lourd.

## 15. Ordre proposé (à arbitrer par l'Auteur)

1. **Artisans de légende** : Islande, puis Norvège et Irlande (§ 6 bis) — décidé par l'Auteur le 22/12.
2. **Influence** : les sessions du conseil (§ 6).
3. **Yggdrasil** (cadré le 22/12 ; Uppsala d'abord), en parallèle de **Babylone** (§ 13).

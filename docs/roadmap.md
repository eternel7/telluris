# Roadmap

Une ligne = un constat vérifiable ; la RETIRER quand le dump ou le code le dément (rien de fait ne reste ici).

- **Dernier relevé :** 24/12/2026 (Uppsala, Yggdrasil, Lu Ban et le Bagage, pièges, murs dressés en base), dump
  `telluris-dump-20261224-152435.json`.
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
| 5.1 Événements globaux du serveur (invasion, épidémie, festival) | 🟡 | Les **fêtes** suivent le calendrier, sans tick, et seules la France et Uppsala en ont. Ni invasion, ni épidémie, ni événement de serveur ; menace locale des implantations. |
| 5.1 Réactions des lieux | 🟡 | Lieux en fête, routes plus sûres, auberges pleines (fêtes seulement) ; la nuit, boutiques closes et presque aucun contenu (§ 10 bis). |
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
portails de Notre-Dame, artisans de légende, pièges, murs dressés, banc de quête 🧪, lore consultable et écoutable.

# A. Manques de contenu

## 1. Fêtes des cités (`event:*`)

Moteur et premier lot (France, 9 fêtes) en jeu depuis le 15/12 — `docs/lore/systemes/20261215_fetes_en_jeu.md` ;
grand blót d'Uppsala depuis le 22/12.

### Images et musique

- [ ] `/admin/evenements` ne signale pas une image ABSENTE du doc, seulement un fichier introuvable
  (`evenements_admin.manques`) : ses « 0 manque » ne disent rien des images.
- [ ] `event:uppsala_grand_blot` : aucune image.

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
Londres, Pichao, Muziris, Novgorod et Kiev, Athènes, Antioche, Jérusalem, Caffa et Trébizonde,
Fès et Tolède, cités du Rhin.

## 2. Bibliothèques

Catégories `bibliotheque` / `grande_bibliotheque` en jeu depuis le 22/11 (tenanciers, enseignes, icône 📚,
gabarits d'images depuis le 15/12) — trois lieux, tous à Lutècia.

- [ ] **Alexandrie** : aucune bibliothèque, alors que la Grande Bibliothèque est au cœur de son lore
  (gouvernement du Musée et de la Bibliothèque).
- [ ] **Villes à scriptorium sans bibliothèque** : Auxerre (2), Chartres (2), Rhemi (2), Orléans (1),
  Reykjavik (1), Nidaros (1).
- [ ] **Cordoue** (bibliothèque de 400 000 volumes au lore) : attend sa cité.
- Outil : `dev/gen_bibliotheques_lutecia.py` est propre à Lutècia ; à généraliser (une cité en paramètre)
  pour les suivantes.

## 3. Cités presque vides

Sous-lieux par cité (descendance `lieu_parent`) : Lutècia 137, Auxerre 91, Rhemi 90, Chartres 85, Orléans 59,
Reykjavik 43, Mu 32, Uppsala 27, Nidaros 18, Rome 16, Calais 13. Une fête, une personnalité ou un arc ont besoin de lieux où
se poser ; ces cités n'en ont presque pas :

- [ ] Aksoum 0.
- [ ] À 4 : Alexandrie · Atlantis · Bruges · Bucarest · Le Caire · Camelot · Londres · Lyon · Melbourne · Pékin.
- [ ] À 5 : Akureyri · Sydney · Teotihuacan · Tokyo.
- [ ] De 6 à 10 : Abou Simbel 6 · Aix 6 · Douvres 7 · Petra 10.

## 4. Portraits

- [ ] `pnj:templier_nain_m_01` : portrait déclaré, fichier absent de `templates/resources/pnj/`.
- [ ] PNJ sans portrait : `pnj:grand_coesre` (peut-être voulu : personne ne le décrit pareil),
  `pnj:le_courant`, `pnj:le_fort_du_hraun`, `pnj:le_maitre_de_la_vente`, `pnj:ra_mu`.
- Espèces : les 338 ont leur image (aucun manque).

## 5. Fichiers à importer en attente (`jsons/` comparé au dump)

- Aucun : tous les lots sont en base au dump du 25/12 (10:27).

# B. Fait, mais pas fini ou pas appliqué partout

## 6. Influence politique

En jeu depuis le 08/12 (antichambre, opinions cachées), huit objectifs depuis le 22/12 : kill, collect, visite,
transport, chasse, escorte, secours, énigme. Décisions possibles et impacts : `docs/decisions_politiques.md`.
Personnalités : Reykjavik 10, Mu 8, Lutècia 7, Auxerre 7, Rome 2.

Choix au rendu en jeu depuis le 22/12 (remettre, remettre à un autre, vendre, garder puis monnayer, détruire) :
quinze affaires « connu » des quatre cités.

- [ ] Choix au rendu : convertir la Confiance + de la vente (chef de la pègre) en milieu clandestin, quand les
  milieux existeront (Auteur, 22/12).
- [ ] **Faveurs** (remise, renseignement, laissez-passer en jeu dès l'étape Interlocuteur, 22/12) : restent, avec les
  sessions du conseil, être consulté, obtenir un vote ou un soutien.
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
  Reykjavik, Mu et Rome. Nidaros a sa fiche politique (`20261201_influence_politique.md`), le roi et le jarl en PNJ,
  aucune opinion à gagner.

## 6 bis. Artisans de légende

En jeu : la **Forge des Deux Frères** (Islande), le **Comptoir d'Ivaldi** (Nidaros) et la **Maison des Mille
Mécanismes** de Lu Ban, avec le Bagage (`docs/conception_bagage.md`). Chacun
travaille toute pièce apportée de ses familles, même sans recette, après une épreuve puis contre une offrande par pièce.
Règles : `docs/lore/systemes/20261222_artisans_de_legende.md` ; les 34 artisans :
`docs/archives/lore/monde/20261222_artisans_mythiques.md`.

- [ ] **Lu Ban** : recaler les portes de Pékin et le seuil de Tokyo dans l'éditeur.
- [ ] **Lot 4, Irlande** : Goibniu, Luchta, Credne ; l'île est dessinée sur `lieu:angleterre`, sans lieu ni traversée pour
  l'atteindre.

## 7. Colonisation

Première tranche en jeu depuis le 13/11 ; une seule implantation au dump, au palier Village.

- [ ] **Grilles des 15 modèles de milieu** (en jeu le 19/12, `lieu:modele_colonie_<palier>_<milieu>` : campement,
  hameau, bourgade × forêt, montagne, désert, côte, neige) : hameau et bourgade reprennent la grille du générique,
  le campement une grille ouverte sans mur — toutes à refaire dans `/admin/lieux` (mer, oasis, rochers).
- [ ] Village → ville : modèles génériques seuls ; aucun modèle propre à un pays.
- [ ] Valeurs de départ de `rules:colonisation` (prix, production, consommation, barèmes, menace) jamais
  réglées sur des parties réelles.

## 8. Donjons, accès, énigmes

- [ ] Objectif **`eradication` multi-espèces** : absent (« dette assumée », `telluris-quetes-pnj`).
- [ ] **Cycle de reset** d'un donjon : crochet en place, non câblé.
- [ ] **Pièges** (23/12 : types, exploration ; 28 lieux) : dégâts et densités jamais réglés sur des parties réelles ; pas de
  fouille volontaire hors combat ; arènes des boss de l'Enfer et reste du monde sans piège.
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

Relevé du 24/12 : aucun lieu sans image, aucune image de nuit ni de fête introuvable.

- [ ] **Emprunts d'un autre lieu** : `la_penne_du_parvis` (empenneur) et `le_cierge_du_parvis` (cirier) ←
  `atelier_d_artisan_europe_lutecia04/02` ; `temple_portail_de_saint_austrelin` ← `temple_europe01`.
- [ ] **Quais de Calais et de Douvres** : une image pour trois quais par port.
- [ ] **Images libres à placer** (aucun doc ne les cite) : `towns/armurerie_europe06` à `09`, `towns/auberge_europe10/11`,
  `battle_maps/map0026/0027`.
- Voulu, à laisser : salles de combat de l'Enfer sur l'image de leur lieu (modèle `lieu → lieu`) ; cartes de combat
  génériques des rencontres (`map00NN`, `catacombes000N`) ; portraits d'un même PNJ dans plusieurs lieux (Aélis,
  le prêtre de Malakor qui se déplace…) ; images génériques des portes de rempart de France.

## 10 bis. Cycle jour / nuit (en jeu depuis le 17/12)

Moteur : `utils/calendrier.py` (nuit = 1/3 du jour, 20:00 → 04:00), condition `periode`, en-tête ☀/🌙,
voile de nuit, aube et crépuscule visuels sur /play ; horloge du client recalée sur le serveur, guichet de
retrait de nuit chez les artisans, `{moment}` contrôlé par le linter (18/12). Reste à faire :

- [ ] **Presque aucun contenu n'emploie `periode`** : deux choix de Sinfjötli (Yggdrasil) ; ni PNJ de nuit, ni barrière
  nocturne, ni réplique `{moment}`.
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
- [ ] **Plafonds et garde d'origine (PR #637) : à vérifier sur le serveur.** Avant la mise à jour :
  `TRUST_PROXY_HOPS=1` dans `.env` si un reverse-proxy est devant l'app (sinon tous les joueurs partagent
  les mêmes plafonds par IP), `APP_BASE_URL` = adresse publique, puis `docker compose up -d` (⟳ ne relit pas
  `.env`). Après : connexion, une action en jeu, un message en taverne, connexion Apple si elle est active.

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
- [ ] **Jérusalem** (à trier) : réponse ChatGPT `docs/a trier/decrire-jerusalem-telluris.md`, toute en proposition ;
  à arbitrer (questionnaire), puis séance de lore.
- [ ] **L'après-Yggdrasil** (à trier, 25/12) : réponse ChatGPT
  `docs/a trier/apres-yggdrasil-archives-akashiques-et-joueur.md`, toute en proposition — trois gardiens, Archives
  akashiques, rencontre avec le Joueur, trois voies, suites. À arbitrer (questionnaire) sur les huit points de canon
  listés en fin de document, puis séance de lore ; elle sert de matière au cadrage du S+ (§ 12).

# D. Long terme — les étapes suivantes

## 12. Trame principale (rangs A → S+)

| Rang | Arc | État |
|---|---|---|
| D → B | donjon des catacombes, route de Saint-Denis, la porte qui ne devait pas s'ouvrir, traces des Grigori (20/12) | en jeu, sauf la quête « Les rats de la crypte » |
| A | Mu, *Le serpent sous la cité* | en jeu (26/11) |
| A | *L'Hekla* | en jeu (28/11) ; gardiens interrogeables et Voix de Lucifer (20/12), onze grands démons facultatifs et « Les voix d'en bas » (22/12) |
| **S** | ***Rome, vers le Paradis*** | en jeu (22/12) ; restent les portes de Rome |
| S | *Yggdrasil* (Uppsala) | en jeu (22/12, `plan_yggdrasil.md`), images et grilles comprises |
| S+ | *Celui qui était avant* | une ligne de trame |

- [ ] **Paradis — portes de Rome** : neuf cases posées sur le sol praticable le plus proche du monument, à ajuster
  dans l'éditeur.
- [ ] **Rome — la Porte du grain** : enquête facultative de rang S, à cadrer (les trois traces d'Asmodée sont écrites, `dev/gen_traces_d_asmodee.py`)
  (`docs/plan_paradis.md` § 13).
- [ ] **Rome plus crédible** : écrit le 25/12, **à importer** (`jsons/rome_credible_a_importer.json`, `docs/plan_rome_credible.md`).
- [ ] **Sept affaires de Rome** : en jeu (importées le 25/12) ; restent les positions des sept lieux dans l'éditeur (`docs/plan_sept_affaires_de_rome.md`).
- [ ] **Condition `influence_min`** (proposée) : aucune condition ne lit l'étape d'influence ; l'épreuve de Marozia est
  donc une quête. À trancher avant le prochain arc politique.
- [ ] **Quête « Les rats de la crypte »** (rang D, trame) : absente du jeu ; seuls le donjon des catacombes et l'épreuve de Philibert existent.
- [ ] **S+** : cadrage, Yggdrasil étant arbitré depuis le 22/12. Matière à trier :
  `docs/a trier/apres-yggdrasil-archives-akashiques-et-joueur.md` (§ C).

### 12 bis. Trame en trois fils — ce qui reste à faire

Source : document de l'Auteur « Trame principale de Telluris — propositions et philosophie de conception »,
archivé dans `docs/archives/lore/personnages/20261220_trame_principale_trois_fils.md` (§ cité entre crochets) ;
arbitrage du 20/12/2026 et propositions dans la séance `docs/lore/personnages/20261220_trame_principale_trois_fils.md`.
Propositions de la séance : toutes tranchées (22/12, 24/12). Fait le 20/12 : la séance et ses reports, les gardiens de l'Hekla interrogeables, la Voix de Lucifer,
les traces des Grigori de D à B, l'amorce d'Yggdrasil. Fait le 22/12 : le face-à-face avec Métatron, la révélation du
Paradis selon la raison de départ, l'indice du mur rouge, la question propre d'Yggdrasil.

- [x] **Indices personnels à Mu** [§ 8 Acte II, § 11.3] (24/12) : `dev/gen_fil_personnel_mu.py`, à importer — Échidna
  croit que les dieux font les héros en leur ôtant leur maison, puis en doute ; Aélis la contredit ; retour après l'Hekla.
- [ ] **Courants d'héritiers des Grigori** [§ 6.4, § 7] : conservateurs, chercheurs, dissidents, héritiers
  autoproclamés — décidés ; seule voix en jeu, une conservatrice, Pétronille (Rome, contre Marozia, 22/12). Restent les
  autres courants, et une première voix à Lutècia (`plan_traces_grigori.md`) ; opposition par l'influence seulement.
- [ ] **Antagonistes institutionnels** [§ 7] : conservateurs du savoir, chercheurs, défenseurs de l'ordre divin —
  à porter par le système d'influence (dépend du § 14.1) ; à Rome, Pétronille en tient lieu (22/12).
- [ ] **Coût des révélations et conséquences différées** [§ 9.4, § 9.5] : aucune trace des Grigori n'a encore de
  suite (Maëlys : « ne les montrer qu'à moi ») ; choix de Mu et de l'Hekla à faire peser sur Rome et Yggdrasil.
  Décidé (24/12) : les conséquences suivent le personnage, jamais le monde commun.
- [ ] **Quête « Les copies divergentes »** (Auteur, 24/12) : porte la chaîne de transmission Grigori → Révélateurs, retenue
  comme **hypothèse d'érudits**, jamais prouvée. Copies d'un même texte qui ne s'accordent pas, dans les bibliothèques et
  scriptoriums ; Aélis en relais, Maëlys en mémoire. Cadrage arbitré (24/12, rang B,
  facultative) : `docs/plan_copies_divergentes.md`. Reste : les questions du § 10, puis l'écriture et le générateur.
- [ ] **Rumeur d'Architectes** (Auteur, 24/12) : les trois frères auraient lu l'idée des portails dans des inscriptions
  hénochiennes ; aucune réplique ne la porte encore.
- [ ] **Trois priorités narratives** : les sept décisions de `docs/a trier/propositions-trois-priorites-narratives.md` sont
  tranchées (22/12, 24/12 ; reportées dans la séance des trois fils). Restent la fiche de décisions de l'aventurier par arc,
  la matrice des révélations et l'inventaire des traces des Grigori (chantiers 1 à 3 du document).
- [ ] **Acte VI, S+** [§ 8 Acte VI] : Archives akashiques comme mémoire faillible, observateurs ou auteurs —
  cadrage à faire (§ 12). Conclusion décidée (24/12) : que faire du savoir, choix personnels qui se combinent.

### 12 ter. Ressorts émotionnels — cinq moments à produire

Arbitrés par l'Auteur le 25/12/2026 (cinq questionnaires) ; récit : `docs/lore/personnages/20260925_creer_trois_revirements_emotionnels.md` ;
décisions et points à vérifier en fin de `docs/archives/lore/personnages/20261225_ressorts_emotionnels.md`.

- [x] **Séance de lore** (25/12) : cinq décisions reportées dans les récits, le rédigé et la frise ; document archivé.
- [x] **Noms et Lignées** (Auteur, 25/12) : Églantine (elfe), Colombe Mercier (hobbit, sœur de Milo, `lieu:la_maison_des_conserves`), Marjolaine (humaine, apprentie
  d'Élise), Pasquino (Félin, guide du pape).
- [x] **Portraits** générés (`dev/gen_images_ressorts.py`) : Églantine ×3, Pasquino, Marjolaine, Aélis au pied de l'arbre ; à brancher en jeu.
- [ ] **Auxerre — l'enfant du village** : une fille elfe, reconnue en ville, à retrouver en forêt pour Malakor en 45 min
  réelles (trop tard, elle est blessée), puis à la tête d'une bande d'enfants ; vers le rang C ou B, caisse de 20 cristaux
  jaunes en un jour réel, vol de nuit à la cathédrale (jets d'Agilité, puis de Chance), caisse que le joueur peut garder ;
  échec : un œil en moins et de la rancœur ; réussite : 1 ou 2 cristaux redemandés à chaque rencontre. À coder d'abord :
  délai en minutes, recherche en retard qui n'échoue pas.
- [ ] **Lutècia — ceux qui restent** : un proche de Milo, un proche d'Élise, présents seulement si le mort concerné l'est.
- [ ] **Rome — le guide du pape** : accompagne partout sauf au Colisée, part avant Saint-Pierre ; fautes découvertes après
  trois des sept affaires (sinon il part sans explication), choix définitif (dénoncer, couvrir, rompre) ; le pape l'a choisi
  pour que cela se sache. À cadrer avec les sept affaires et `docs/plan_rome_credible.md`.
- [ ] **Yggdrasil — Aélis s'arrête** : au retour du puits d'Urd, elle annonce qu'elle n'ira pas plus loin (la suite est la quête
  d'identité du héros, plus de la connaissance de Telluris ; elle pense ne pas la mériter), puis propose **Babylone** pour sa
  propre recherche sur les portails (§ 13). Pèse sur le cadrage du S+.
- [ ] **Enfer — Élise reste** : seconde visite des Limbes, elle a compris et ne veut pas revenir ; la première visite ne change pas.

## 13. Le monde

- [ ] **Cités dont le lore est écrit mais absentes du dump** : Venise, Gênes, Constantinople, Cordoue,
  Babylone, Carthage, Tyr. Elles débloquent leurs fêtes (§ 1) et leurs bibliothèques (§ 2). **Babylone d'abord**
  (Auteur, 22/12) : `docs/plan_babylone.md` ; restent à trancher le rang d'ouverture, les deux personnalités et la copie
  de la Tablette.
- [ ] **Étoffer les cités presque vides** (§ 3) avant d'y poser fêtes, personnalités ou arcs.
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

1. **Artisans de légende** : l'Irlande (§ 6 bis), Lu Ban et le Bagage étant en jeu — ordre décidé par l'Auteur le 23/12.
2. **Influence** : les sessions du conseil (§ 6).
3. **Babylone** (§ 13).

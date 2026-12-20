---
name: telluris-scenarios
description: Narrative design method for Telluris scenarios at every scale — single quest, quest series, narrative arc, regional arc, major plot, cosmological thread. Covers anchoring a quest in the world and giving it a reason to exist, the seven dramatic phases, complication/conflict/resolution, NPC sheets and narrative functions, gameplay variety and designed failure, choices and proportionate consequences, mystery and clue design with revelation circles, arc structure in acts, MMORPG persistence, portal/dungeon checklists, the quality grid and the two-phase method (framing → development) with the standard scenario sheet. Load before DESIGNING any story content — a quest, an enquête, an arc, a questline, a PNJ's storyline — or reviewing one, including French requests such as « conçois une quête », « imagine un arc », « scénario », « série de quêtes », « intrigue », « fiche de scénario », « cette quête est-elle bonne ? ». Pair with telluris-lore (what is true) and telluris-quetes-pnj (how it runs in game).
---

Référentiel de conception narrative : **comment** construire une histoire dans Telluris. Trois niveaux distincts, qui se renvoient l'un à l'autre :

| Niveau | Dit | Où |
|---|---|---|
| Bible | ce qui est **vrai** dans le monde | **telluris-lore** + `docs/lore/redige/00_cahier_des_regles.md` |
| Référentiel | comment **construire** une histoire | cette compétence |
| Scénarios | les histoires **jouées** | `docs/plan_<arc>.md` (conception) · récit canon dans `docs/lore/` · `dev/gen_*.py` (en jeu) |

Mécanique en jeu (conditions, trois états AVANT/PENDANT/APRÈS, donjons, escortes, énigmes, banc 🧪) : **telluris-quetes-pnj**.

⚠️ Une décision prise pour une quête ne devient **jamais** en silence une règle du monde : si elle touche le cahier, la soumettre à l'Auteur puis l'y reporter (telluris-lore § Qui fait foi).

**Déjà posé ailleurs — appliquer, ne pas répéter ici** : monde plus grand que le joueur, mystère jamais résolu, vérité / croyance / connaissance (cahier § Trois niveaux), adapter plutôt qu'inventer, aucune guerre, joueur au neutre, pas d'artisanat par le joueur, persistance personnelle de la trame, pas de contenu isolé, chaînes de découverte, contenu qui se renouvelle (cahier § Concevoir le contenu) ; libertés du concepteur vs décisions de l'Auteur (cahier § Les libertés des concepteurs) ; méthode d'un texte neuf (telluris-lore § Méthode).


### Principes d'une quête
- **Ancrée** : découle d'au moins un élément du monde — géographie, institution, cité, histoire, espèce, donjon/portail, ressource, croyance, PNJ ou événement antérieur. Justifiable par l'existence même du lieu.
- **Raison d'exister** : une fonction identifiable (lieu, histoire, personnage, ressource, mécanique, dilemme, relation, mystère, évolution d'une région). « Pourquoi le joueur doit-il vivre ça ? »
- **Joueur acteur** : il enquête, explore, combat, négocie, escorte, protège, infiltre, résout, choisit, subit. Aucune cinématique en jeu : la narration passe par les dialogues, les lieux et les objets.
- **Cohérence avant spectacle** : une exception aux règles du monde s'explique, et peut devenir l'intrigue.
- **PNJ autonomes** : identité, motivations, objectifs, défauts, relations, savoir **éventuellement faux**, moyens et limites. Un PNJ ment, se trompe, cache, interprète mal ; jamais un simple distributeur.
- **Gratification** proportionnée à la difficulté et aux conséquences : matérielle · progression (XP, rang, réputation) · géographique (accès) · relationnelle · institutionnelle (titre, laissez-passer) · narrative (révélation) · ludique (mécanique neuve).
- **Progression du savoir** : environnement immédiat → institutions → relations entre cités → territoires sauvages et donjons → grands événements → remise en question → origines des phénomènes → réalité méta. Un indice précoce est permis ; distinguer ce que le joueur **peut découvrir** de ce qu'il **peut comprendre**. Placement par rang : telluris-lore `references/personnages_quetes.md`.
- **Une quête peut être excellente sans servir la trame** : histoires humaines, locales, tragiques, drôles — aucune obligation de toucher au Grand Mystère.


### Échelles et familles
**Échelles** (chaque scénario a la sienne et une place dans la structure générale ; elles s'imbriquent) : événement · quête simple · quête à étapes · quête secondaire · série · arc narratif · arc régional · arc majeur · trame cosmologique.

**Familles** (une dominante, d'autres en appoint) : exploration · enquête · combat et défense · diplomatie et politique · ressources et commerce · personnages et relations · mythologie et cosmologie.


### Structure dramatique
Sept phases, guide et non gabarit : situation initiale → déclencheur → investigation/préparation → complications → point culminant → résolution → épilogue (évolution + ouverture). Une enquête peut s'ouvrir sur une révélation ; une exploration peut primer sur le conflit.
- **Structures** par échelle (quête : sept points · donjon : Fichtean · arc : voyage du héros · compagnon : Story Circle ; Freytag, trois actes, Save the Cat) : [references/structures.md](references/structures.md).
- **Accroches** (déclencheurs : lettre, disparition, phénomènes, cargaison, faction, rumeur, dilemme, menace, allié, lieu dans le besoin, découverte, lien personnel) : [references/accroches.md](references/accroches.md).

- **Complication** : née de la situation et des personnages, jamais plaquée (le monstre protège un village, le commanditaire est la cause, la victime a organisé sa disparition, l'objet nuit à son porteur, la menace en cache une pire, le problème vient d'une décision légitime).
- **Conflit** identifiable, pas forcément un antagoniste : deux personnages, individu/institution, communauté/milieu, civilisation/menace, croyance/réalité, deux intérêts légitimes.
- **Résolution** — jamais réduite à « tuer le boss / rapporter l'objet » : résolu ? à quel prix ? qui gagne, qui perd ? qu'est-ce qui a changé ? que reste-t-il à découvrir ? Imparfaite, temporaire ou ambiguë si l'intrigue le veut.


### Personnages
- **Fonctions** (cumulables, réversibles) : commanditaire · guide · témoin · allié · opposant · antagoniste · victime · médiateur · révélateur d'information.
- **Fiche** (détail proportionné à l'importance) : identité · Lignée et apparence (foule mêlée) · âge, situation · origines · fonction sociale · personnalité · motivations · objectifs · peurs et faiblesses · relations · savoir · secrets · évolution dans le scénario. Nom, race et vocation réels : le dump fait foi.
- **Récurrence** : un PNJ revient avec une relation changée ; il reconnaît actes, promesses, échecs, alliances. Distinguer la **relation individuelle** (conditions de dialogue sur les quêtes passées) de la **réputation d'une maison** (relations de lieu) : un Templier peut apprécier le joueur et désapprouver ses actes.


### Gameplay
- **Activités** listées par quête, et vérifiées contre ce que le jeu sait faire : se déplacer, observer, chercher (🔎 renseignement), combattre sur grille, résister, fuir, escorter, transporter, protéger, négocier (dialogue), choisir, résoudre une énigme (`enigme:*`), faire fabriquer (**commande** à un artisan — jamais « fabriquer » soi-même), bâtir (dans une implantation). Un verbe sans mécanique ⇒ le proposer, ne pas le supposer (CLAUDE.md §13).
- **Alternance** : une longue quête ne répète pas une action (enquête → traces → zone dangereuse → combat → découverte → choix de méthode → retour).
- **Difficulté** jamais par les seuls PV : pression du temps (délai de course), ressources, terrain, coordination, incertitude, nombre de participants.
- **Échec conçu** : temporaire (refaire une phase) · partiel (perte) · narratif (l'histoire tourne mal) · définitif (une possibilité disparaît pour ce joueur) · fuite. Préférer une conséquence à un verrou ; la défaite relève à 1 PV (cahier) ; une preuve n'est jamais perdue (telluris-quetes-pnj § Garde-fous).


### Choix et conséquences
- **Portée** : 1 local (dialogue, récompense) · 2 personnage (relation, destin) · 3 régional (lieu, communauté, institution) · 4 majeur (histoire du monde — trame, donc Auteur).
- **Types** : moral, pragmatique, économique, politique, relationnel, stratégique, informationnel. Les meilleurs opposent **deux solutions défendables**, jamais une bonne et une mauvaise.
- **Conséquence proportionnée et visible** : variantes de dialogue, PNJ présent ou absent, lieu qui apparaît, récompense — pas forcément une branche entière.
- **Mémoire des choix** (arcs) : décision · contexte · PNJ concernés · conséquence immédiate · différée · continuité à respecter — section « Continuité » du `docs/plan_<arc>.md`.


### Mystères et révélations
- **Indices** : une information essentielle passe par **plusieurs voies indépendantes** (témoignage, document, vestige, comportement de créature, phénomène magique, artefact, comparaison, expérimentation) ; le joueur avance sans tout trouver.
- **Témoins qui varient** : chaque PNJ apporte un indice ou une théorie **différente** (fossoyeur contre guérisseuse), jamais deux fois la même chose.
- **Recontextualiser** plutôt qu'ajouter : la créature maléfique protège un mécanisme, le dieu a des limites, la catastrophe était un sacrifice, l'artefact religieux est une technique — sans invalider arbitrairement l'acquis.
- **Doute après** : au moins un PNJ garde une théorie contraire.
- **Retournements** (dix classiques + retournement de rang, fausse menace extérieure, mythe adapté ; garde-fous et terrains mystère / quête / politique) : [references/retournements.md](references/retournements.md).
- **Une réponse rend la précédente insuffisante** : chaque révélation modifie le sens d'un mystère déjà rencontré, elle n'en ajoute pas seulement un ; le joueur formule des hypothèses raisonnables et voit pourquoi elles cèdent. L'ambiguïté tient à des indices concrets et concurrents, jamais à l'absence d'information.
- **Une révélation coûte** : une relation qui change, une institution qui s'oppose, une personne en danger, un lieu fermé, une croyance fragilisée, deux objectifs incompatibles. Les conséquences se **diffèrent** (Mu, Hekla, Rome portent sur les arcs suivants), jamais toutes soldées dans la quête où l'on choisit.
- **Trois fils de la trame** (personnel · Grigori · mondes ; `docs/lore/personnages/20261220_trame_principale_trois_fils.md`) : ils se croisent sans se confondre. Le fil personnel : les faits vécus sont vrais, le sens que le héros leur donne vacille. Les **Grigori ne sont jamais « l'explication à tout »** : des observateurs aux traces réinterprétées, pas la cause des portails, des religions ni des grands événements. Un indice transversal (le « même lieu » de Maëlys, l'hénochien) revient de rang en rang avec un sens différent.
- **Le méta jamais confirmé tôt** : rendre plausible que les dieux dépendent d'une structure, jamais prouver que Telluris est un terrain de jeu ; même les Archives akashiques sont faillibles.
- **Cercles de la trame cosmologique**, préparés longtemps à l'avance : phénomènes inexpliqués → anomalies du monde → incohérences des récits → traces d'interventions divines → limites des dieux → Révélateurs → nature extérieure de Telluris → concepteurs et joueurs.


### Arcs
- **Éléments** : situation initiale, problème central, enjeu, personnages centraux, intrigues secondaires, progression, événements marquants, révélation ou culmen, résolution, conséquences durables.
- **Actes** : I Introduction (territoire, personnages, problème) · II Développement (exploration, rencontres, premières complications) · III Crise (aggravation, révélations, objectifs remis en cause) · IV Dénouement (confrontation, choix, résolution) · Épilogue (conséquences, ouverture).
- **Facultatives** : enrichissent, jamais indispensables à la compréhension, sauf voie de découverte compensatoire (modèle : les sept quêtes de Mu, ordre libre, indices indépendants).
- **Intrigues secondaires** : autre point de vue, histoire du territoire, conséquences du conflit, PNJ récurrent, préparation d'une révélation — elles ne convergent **pas** toutes vers le même antagoniste.


### Spécificités du MMORPG
- **Histoire personnelle ≠ histoire collective** ; persistance de chaque événement à préciser (individuelle, groupe, locale…). Règle du monde : cahier § Le joueur et les autres. ⚠️ Aucun événement de serveur ni mondial n'existe en jeu : à proposer, jamais supposer.
- **Public** : solo · groupe (compagnons, compagnons-joueurs) · plus large. Le collectif donne des **rôles complémentaires** (combattant, soigneur, éclaireur, magicien, protecteur, stratège…), pas plus d'ennemis.
- **Répétable** : distinguer la quête narrative unique, la mission récurrente (tableaux), l'événement dynamique (zones, secours), le donjon qui se renouvelle. Une répétition **mécanique** ne fait pas sauver éternellement la même personne.
- **Conséquences sans fragmenter** : personnelles (dialogues, titres, récompenses) · locales contrôlées (états définis d'un lieu ou d'un PNJ, conditions) · collectives (encadrées, rares).


### Contraintes propres à Telluris
- **Institutions** dans leur domaine (telluris-lore § Institutions) ; hors domaine ⇒ justification narrative.
- **Portail utilisé** — préciser : origine connue, état, stabilité, destination connue ou supposée, accès, dangers, ressources, contrôle, conséquences d'une anomalie ; toujours **transversal** ou **de donjon**.
- **Donjon** — règles propres mais définies : géographie, temporalité, physique, population intelligente, renouvellement, fermeture, lien avec Telluris.
- **Ressource stratégique** (cristaux de mana…) : place identifiable dans l'économie — portails, richesse d'une cité, commerce, territoires, pouvoir des Architectes (telluris-economie).
- **Géographie réelle** comme matériau : distances, reliefs, climats, fleuves, côtes, sites historiques. Un arc régional s'appuie sur son terrain ; les portails ne rendent ni routes ni logistique insignifiantes.
- **Mythes** : séparer réalité des mondes mythologiques, croyances de Telluris, interprétations des Révélateurs, déformations ; l'ambiguïté (dieu ? monstre ? donjon ? intervention extérieure ?) peut durer.


### Qualité — avant intégration
Grille : cohérence · intérêt narratif · intérêt ludique · originalité · personnages · progression · rythme · choix · conséquences · intégration au monde.

**Contrôle** : (1) le joueur a-t-il une raison de s'y intéresser ? (2) a-t-il vraiment quelque chose à faire ? (3) le monde, ou sa compréhension, est-il différent après ? Trois non ⇒ la quête n'a pas sa place.

**Défauts** : tâches sans progression · PNJ-instructions · antagoniste sans motif · retournement artificiel · révélation non préparée · choix sans effet perceptible · combat injustifié · récompense disproportionnée · incohérence du monde · savoir du joueur ignoré · structure et mécaniques répétées · quête « importante » qui ne laisse **aucune trace** (au moins un signe visible : un PNJ part ou arrive, un lieu apparaît ou disparaît).


### Méthode — cadrage puis développement
Ne pas écrire le détail avant le cadrage.

**Phase A — Cadrage** : 1 intention (but narratif, intérêt ludique, rôle dans Telluris, ce que le joueur en retire) · 2 emplacement (région, cité, lieu, milieu, institutions, histoire) · 3 échelle (nombre de missions, obligatoires/facultatives) · 4 conflit (problème, causes, intérêts, enjeux) · 5 personnages · 6 révélations (su au départ, à découvrir, caché, vrai, réservé à plus tard) · 7 choix · 8 gameplay · 9 issues et ce qui reste · 10 validation (grille ci-dessus + complémentarité avec l'existant).

**Phase B — Développement** : synopsis · actes · quêtes · objectifs · séquences de jeu · PNJ et dialogues (trois états) · indices · choix et conséquences · récompenses · conditions de progression · liens avec d'autres scénarios · continuité. Aboutit à un document implémentable, puis au générateur.

**Fiche standard** : [references/fiche_scenario.md](references/fiche_scenario.md) — cible documentaire, rien à remplir d'emblée.

**Avec l'Auteur**
- Questionnaire `AskUserQuestion` (CLAUDE.md §13 bis) **seulement** sur les choix structurants : tonalité, nature du conflit, place des personnages, poids des révélations, type de gameplay, liberté du joueur, résolution, conséquences — et tout ce que le cahier soumet à l'Auteur. Questions groupées par thème, argumentées, alternatives réellement distinctes, recommandée en tête.
- Le reste se décide sans demander ; une proposition s'améliore sans revalidation.
- Une décision validée est acquise ; une décision nouvelle ne contredit jamais en silence une antérieure — signaler la contradiction et la faire arbitrer ; signaler les conséquences imprévues d'un choix.
- **Livrables** : concept, fiche, arborescence des quêtes, continuité → `docs/plan_<arc>.md` (modèle `docs/plan_hekla.md`) ; récit canon → séance du lore (format telluris-lore) ; PNJ, lieux, quêtes → générateur `dev/gen_*.py` et **un seul** fichier à importer (CLAUDE.md §18).

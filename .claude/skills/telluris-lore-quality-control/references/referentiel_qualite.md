# Référentiel de qualité — critères des huit contrôles

Chaque contrôle se passe **séparément** et produit ses propres anomalies. Un contrôle sans objet pour le type de document (ex. Narration pour un nom d'enseigne) est noté « sans objet », pas « conforme ».

Les contrôles d'ancrage Telluris renvoient au cahier des règles (`docs/lore/redige/00_cahier_des_regles.md`) et à `telluris-lore` § Règles d'écriture : **en cas d'écart entre cette liste et ces sources, les sources gagnent**.

---

## A. Validation rédactionnelle

### 1. Forme
- Orthographe, grammaire, conjugaison, accords, ponctuation (typographie française : espaces insécables avant `; : ! ?`, guillemets « », majuscules des noms propres).
- Phrases construites, syntaxe claire, aucune ambiguïté de référent (« il », « celle-ci »).
- Pas de répétitions inutiles, lourdeurs, tournures redondantes.
- Ton et registre adaptés au type (chronique du monde, dialogue, fiche, description d'objet, ambiance).
- Titres, listes et paragraphes cohérents ; mise en forme stable (niveaux de titres, listes homogènes).
- **Ancrage Telluris** : séance de `monde/`, `cites/`, `personnages/` = **récit d'abord**, puis `## 🗂 Échanges de travail` réduit à son en-tête ; récit sans « l'Auteur dit… », sans date de décision ; proposition en `?{…}?` sur une seule ligne ; aucune trace de décision remplacée (ligne barrée, « remplace la décision du… »).
- **Ancrage Telluris** : le joueur au **neutre**, adressé en « vous » ; aucun accord masculin forcé.
- **Ancrage Telluris** : **montrer plutôt que dire** (dialogue, ambiance, description, récit) : émotion et atmosphère portées par les sens, les gestes, les actes, un détail précis, pas par l'adjectif qui les nomme ; aucun ressenti dicté au joueur ; sans objet pour tableaux, fiches, `systemes/`, textes d'interface et objectif de quête (règle complète : telluris-lore § Règles d'écriture).
- **Ancrage Telluris** : **dialogue** — chaque réplique a un but, une voix propre au PNJ (fonction, rang, cité ; aucun cliché de Lignée), émotion devinée et non annoncée, sous-texte, aucun exposé (« comme vous le savez… »), savoir à la mesure de la place du PNJ (règle complète : telluris-lore § Règles d'écriture).

### 2. Terminologie
- Un concept garde **le même nom et le même sens** dans tout le document et avec le corpus.
- Noms propres conformes à `entites.json` (nom + variantes admises : Lutecia / Lutèce dans un nom propre, Rhemi…).
- Vocabulaire établi respecté : **portail transversal** vs **portail de donjon** toujours précisés ; Anthropes / Lignées ; rangs de la Guilde ; noms des ères ; institutions (Paladins, Templiers, Architectes, Guilde).
- Pas d'anachronisme lexical (électricité, dates terrestres, vocabulaire chrétien dans l'histoire d'une cité ; noms réels d'édifices admis, fonction tellurienne).

### 3. Narration (structure et intelligibilité)
- Objectif identifiable, périmètre défini.
- Progression logique ; transitions entre sujets.
- Faits établis, hypothèses, légendes et interprétations **distingués** dans le texte.
- Conclusion ou synthèse quand le format le justifie.
- Niveau de détail proportionné à l'importance du sujet ; digressions maîtrisées.
- Compréhensible sans lire tout le corpus (renvois plutôt que présupposés).
- **Ancrage Telluris** : une séance par sujet ; un passage répété d'un récit à l'autre devient un renvoi. Texte tiré au hasard (rumeur, ambiance) **autonome**.

---

## B. Validation canonique

### 4. Cohérence (avec le canon)
- Respect des faits, événements, décisions validés (rangs 1-3 de `hierarchie_sources.md`).
- Aucune contradiction géographique, historique, causale non qualifiée.
- Caractéristiques des Lignées, institutions, personnages, phénomènes respectées (dump pour les PNJ en jeu).
- Règles de magie, technologie, cosmologie respectées.
- Aucun **ajout implicite** qui modifie une règle fondamentale (ex. un sort qui transporte d'un lieu à un autre, un portail transversal sans utilité, une cité menacée par une autre cité).
- Noms, dates, lieux, relations, fonctions cohérents.
- **Mystères ouverts** non résolus ; théories présentées comme théories.
- Contradiction possiblement volontaire (croyance, légende, erreur historique, mensonge, point de vue) : qualifiée par l'arbre du protocole **avant** d'être une anomalie.

### 5. Chronologie et causalité
- Événements inscrits dans une chronologie plausible et conforme à `chronologie.json` (ère, bornes, ordre relatif).
- Chaque évolution a une cause identifiable ou est explicitement donnée comme inexpliquée.
- Institutions : origine, fonction, évolution compréhensibles.
- Découvertes jamais surgies sans contexte.
- Conséquences d'un événement majeur perceptibles ensuite (la Vague, l'apparition des donjons…).
- Connaissances des personnages conformes à leur époque et à leur situation.
- Anachronismes justifiés par Telluris (l'inversion de l'ordre réel des mythes est **admise** ; la comparer à la Terre ne l'est pas).
- Causalités ni inversées, ni simplifiées artificiellement.

### 6. Crédibilité et profondeur
- Chaque création a une **fonction** dans le monde (cahier, § Chaque chose a une raison d'être).
- Institutions : moyens, contraintes, responsabilités.
- Sociétés : intérêts, conflits **non guerriers** entre Anthropes (commerce, politique, influence), conséquences.
- Motivations compréhensibles des personnages et organisations ; le monde ne tourne pas autour du héros.
- Ressources : origine, utilité, **rareté justifiée** (lieu et danger, jamais épuisement définitif), valeur cohérente.
- Répercussions des événements importants.
- Pas de solution narrative qui règle tout ; pas de surcharge.
- Conséquences sociales, économiques, politiques, culturelles, écologiques considérées si pertinentes.
- **Adapter plutôt qu'inventer** : appui sur un mythe ou une histoire réels quand le sujet s'y prête.
- La Lignée reste secondaire ; foule mêlée par défaut ; émotion sobre (morts banales, pas de romance imposée).

### 7. Gameplay (compatibilité MMORPG)
- Compatible avec les systèmes connus (compétences `telluris-*` correspondantes ; le dump pour les chiffres — aucun chiffre du lore ne fait foi contre le jeu).
- Traduisible en situations jouables si destiné au jeu (quête, activité, exploration, interaction politique) ; voir `telluris-scenarios` pour une quête ou un arc.
- Capacités décrites ⊆ possibilités des personnages (pas de téléportation au-delà d'un saut d'une case ; **pas d'artisanat par le joueur** hormis écrire, débiter du bois, poser un piège).
- Interactions joueurs ↔ PNJ prévues ; dépendance entre joueurs par ce que le jeu permet.
- Persistance : trame personnelle, actions collectives durables sans fermer de contenu aux autres ; décision politique réversible.
- Le monde ne dépend pas d'un personnage principal unique.
- Contraintes de production et de lisibilité (un donjon-monde = une suite de salles ; une seule horloge) — le niveau [Technique] ne fuit pas dans le texte du monde.

### 8. Référentiel (décisions validées)
- Aucune décision validée modifiée, contournée ou présentée comme corrigée.
- Une **contradiction ouverte** connue (`telluris-lore` § Contradictions ouvertes, `chronologie.json` → `contradictions`) dont le texte dépend est **signalée**, pas tranchée.
- Une création **soumise à l'Auteur** non décidée n'est jamais validée comme canon.
- Aucune trace de décision remplacée dans le lore (git garde l'historique).
- Les reports attendus sont repérés : une date nouvelle ⇒ `chronologie.json` ; une entité nouvelle ⇒ `entites.json` ; une règle touchée ⇒ cahier.

# Interactions d'influence — missions automatiques auprès des personnalités d'une cité

**Statut** : conception arbitrée le 06/12/2026 (§ 8), test à Lutècia. Moteur en jeu le 08/12/2026 (offres kill / collect / visite / transport, antichambre, opinions) : telluris-quetes-pnj § Influence politique ; choix au rendu (§ 4) en jeu le 22/12/2026 ; faveurs de l'interlocuteur (§ 5) en jeu le 22/12/2026 ; restent les sessions du conseil (avis, votes, soutiens).
**Canon** : `docs/lore/systemes/20261201_influence_politique.md` (six opinions, étapes, sept milieux, sessions du conseil, aucune guerre, aucun coup de force, le joueur ne dirige jamais une cité décrite).

## 1. Principe

Le modèle est le tableau de la Guilde : des offres **générées depuis l'état du monde**, périmées paresseusement, acceptées puis rendues. La différence est dans la récompense, qui touche d'abord **la relation à une personnalité**, et non surtout l'XP ou l'argent.

- **Donneur** : une des neuf personnalités de la cité. On ne lui parle pas directement : on passe par son **antichambre** (secrétaire, intendant, sergent, sacristain, lieutenant de la pègre).
- **Générateur** : chaque offre est une **mécanique déjà en jeu** (transport, escorte, collecte, chasse, secours, 🔎 renseignement, énigme, marchandage, vol au coffre, pièges) habillée par le **motif** de la personnalité. Aucune mécanique de jeu nouvelle pour la plupart des offres.
- **Accès** : l'**étape** de la relation (inconnu → connu → interlocuteur → allié/rival) choisit ce qui est proposé ; le **palier du milieu** (§ 7 du canon) ouvre la pègre et les cercles.
- **Contrepartie** : presque chaque offre a un **perdant** désigné, une autre personnalité dont une opinion baisse. C'est ce qui fait de l'automatique une politique, et pas une jauge à remplir.

## 2. Ce que touche une interaction

| Couche | Ce qui bouge | Exemple |
|---|---|---|
| **Opinions** (moteur, par personnalité) | Confiance · Respect · Dépendance · Crainte · Dette · Intérêt | Escorte réussie : Confiance +, Respect + |
| **Étape** (affichée) | Déduite des opinions | Connu → interlocuteur |
| **Milieu** (reconnaissance) | Un palier dans un des sept milieux | Commerce : client → associé |
| **Ressource** du joueur | Légitimité, Richesse, Information, Réseau | Une preuve gardée = Information |
| **Perdant** | Opinion d'une autre personnalité en baisse | Le marchand voit son convoi saisi : Intérêt − |
| **Cité** | Un poids sur la **prochaine session du conseil** (canon : une par saison de Telluris) | Soutien aux Templiers sur le rationnement des cristaux |

Légende ci-dessous : `+` léger, `++` net, `+++` fort ; `−` pour une baisse. Les chiffres viendront du jeu en cours.

## 3. Catalogue par personnalité

Colonnes : **mécanique** réutilisée · **impact** sur le donneur · **perdant** possible · **étape** minimale.

### 3.1 Dirigeant (prince, prévôt, gouverneur…)

| Interaction | Mécanique | Impact | Perdant | Étape |
|---|---|---|---|---|
| Porter un pli scellé à une cité voisine | transport (cargaison unique, délai) | Confiance + | — | inconnu |
| Escorter un émissaire jusqu'à une ville liée | escorte | Confiance +, Respect + | — | connu |
| Prendre le pouls d'un quartier avant une taxe | 🔎 renseignement sur un lieu | Dépendance +, Information | — | connu |
| Régler une affaire sans bruit (un débordement à étouffer) | chasse discrète + délai court | Dette ++ | Chef religieux ou garde : Intérêt − (on leur a caché l'affaire) | interlocuteur |
| Retrouver un document de succession | énigme de déduction ou collecte d'un document unique | Dette +++ ; **choix au rendu** (§ 4) | selon à qui on le remet | interlocuteur |
| Être consulté sur la question de la session | dialogue à choix, compte comme un soutien | Intérêt ± selon l'avis | celui dont on contrarie l'intérêt | interlocuteur |

### 3.2 Maître de Guilde

| Interaction | Mécanique | Impact | Perdant | Étape |
|---|---|---|---|---|
| Rapatrier un groupe en péril | secours | Respect ++ | — | inconnu |
| Trancher une répartition de butin contestée | dialogue à choix entre deux aventuriers PNJ | Confiance + ou Crainte + | l'aventurier débouté | connu |
| Vérifier qu'un contrat du conseil est tenable | 🔎 sur le donjon visé | Dépendance + | Dirigeant : Intérêt − si l'on conclut contre lui | connu |
| Ouvrir l'accès d'un donjon disputé | commission d'éradication + transport d'autorisation chez les Templiers | Dette ++, milieu Aventuriers + | Templiers : Intérêt − | interlocuteur |
| Recruter pour la Guilde | amener une recrue (recrutement) jusqu'au relais | Dépendance + | — | connu |

### 3.3 Commandant des Templiers

| Interaction | Mécanique | Impact | Perdant | Étape |
|---|---|---|---|---|
| Patrouille au pied du temple | combat de zone autour du portail (kill) | Respect + | — | inconnu |
| Rapporter des échantillons d'une anomalie | collecte en donjon | Dépendance +, milieu Portails + | — | connu |
| Débusquer des aventuriers entrés sans droit | 🔎 + visite d'un lieu ; **choix** : les livrer ou les avertir | Confiance ++ ou Dette de la Guilde + | Maître de Guilde (si livrés) ou Templiers (si avertis) | connu |
| Tenir le temple pendant un débordement | combat d'arrivée à un lieu (bloc `combat_arrivee`) | Respect +++ | — | interlocuteur |
| Témoigner au conseil pour un moratoire | soutien à la prochaine session | Intérêt ++ | Grand marchand, Maître de Guilde : Intérêt − | interlocuteur |

### 3.4 Commandeur des Paladins

| Interaction | Mécanique | Impact | Perdant | Étape |
|---|---|---|---|---|
| Nettoyer un relais abandonné | kill sur un lieu de route | Respect + | — | inconnu |
| Convoyer des remèdes vers un hameau | transport (vivres, délai court) | Confiance ++, milieu Cultes + | — | inconnu |
| Escorter des pèlerins | escorte | Confiance + | — | connu |
| Enquêter sur un paladin qui rançonne | 🔎 puis dialogue ; **choix** : dénoncer, couvrir, le pousser à rendre | Confiance ++ ou Dette + | les voyageurs (couvrir) ou l'ordre (dénoncer en public) | interlocuteur |

### 3.5 Architecte en chef

| Interaction | Mécanique | Impact | Perdant | Étape |
|---|---|---|---|---|
| Rapporter des cristaux d'un portail | collecte | Dépendance + | — | inconnu |
| Relever une inscription ancienne | visite d'un lieu + énigme (fragments, jamais le savoir entier) | Respect ++, milieu Portails + | — | connu |
| Démasquer un atelier qui sabote ses portails | 🔎 + énigme de déduction | Dette ++ | Grand marchand qui le finance : Crainte + / Intérêt − | interlocuteur |

### 3.6 Grand marchand

| Interaction | Mécanique | Impact | Perdant | Étape |
|---|---|---|---|---|
| Livrer une cargaison urgente | transport (course authorée ou générée) | Confiance +, Commerce + | — | inconnu |
| Retrouver un convoi disparu | 🔎 + chasse sur la route | Dette ++ | le concurrent ou le réseau qui l'a pris | connu |
| Racheter un stock avant un rival | marchandage en boutique (acheter X au-dessous d'un prix) | Intérêt + | autre maison marchande : Intérêt − | connu |
| Financer une expédition | verser une somme ; rendement en droits d'achat (prix) | Dépendance +, Richesse | — | interlocuteur |
| Fournir ses ateliers | approvisionner un atelier de propriété du joueur vers ses boutiques | Commerce ++ | — | interlocuteur |

### 3.7 Chef religieux

| Interaction | Mécanique | Impact | Perdant | Étape |
|---|---|---|---|---|
| Rapporter une relique d'un donjon | collecte d'un objet unique | Respect +, Cultes + | — | connu |
| Escorter une procession | escorte | Confiance + | — | inconnu |
| Éprouver un faux prophète | énigme de déduction (ses « révélations exactes ») ; **choix** : démasquer ou laisser | Confiance ++ ou Intérêt − | — | interlocuteur |
| Garde partagée d'une relique | transport entre deux sanctuaires, choix du gardien | Dette + | l'autre sanctuaire | interlocuteur |

### 3.8 Chef de la garde

| Interaction | Mécanique | Impact | Perdant | Étape |
|---|---|---|---|---|
| Battue en lisière | kill sur la zone d'influence d'un lieu périphérique | Respect + | — | inconnu |
| Ramener des éclaireurs | secours | Confiance + | — | inconnu |
| Poser des pièges sur une brèche | pose de pièges (`pose_piege`) | Dépendance + | — | connu |
| Vérifier les renseignements d'une battue | 🔎 ; **choix** : rapporter la vérité (hameau sacrifié) ou se taire | Confiance ++ ou Dette de l'officier ambitieux + | officier ou dirigeant | interlocuteur |

### 3.9 Pègre (milieu clandestin : inconnu → client → obligé → initié)

| Interaction | Mécanique | Impact | Perdant | Palier |
|---|---|---|---|---|
| Écouler un objet par un receleur | vente au négociant du milieu (prix bas, sans question) | Clandestin + | — | inconnu |
| Porter un paquet sans l'ouvrir | transport (cargaison opaque, délai) ; ouvrir = parole rompue | Confiance + ; ouvert : Confiance −−, Information | — | client |
| Acheter une information | 🔎 par l'informateur du milieu | — (service) | — | client |
| Récupérer un objet compromettant | collecte / vol au coffre d'une **propriété sans gardien** (vol déjà en jeu) ; **choix** : le rendre, le garder, le vendre | Dette ++ | la personnalité compromise : Crainte + si gardé | obligé |
| Contrebande par la mer | traversée maritime avec cargaison interdite | Clandestin ++, Richesse | Templiers ou garde : Confiance − s'ils l'apprennent | obligé |
| Trêve entre deux réseaux | dialogue + transport d'un gage entre deux chefs | Respect ++ des deux | le réseau qui y perd | initié |
| Montrer qu'on tient un quartier | intimidation par dialogue (Force du groupe comptée) | Crainte ++ | — | initié |
| Entrer au Cercle des Ombres | cumul : obligé de deux personnalités + une preuve détenue | accès au cercle | — | initié |

Ce que la pègre ne propose jamais : tuer une personnalité, renverser un dirigeant, déclencher un soulèvement. Ce sont des événements des sessions du conseil, que le joueur ne commande pas.

## 4. Le choix au rendu, ressort principal

Une offre automatique devient politique quand le **résultat peut aller à quelqu'un d'autre** que le commanditaire. Une preuve, un document, une information, un fugitif :

| Le joueur… | Effet |
|---|---|
| le **remet** au commanditaire | Confiance ++ du commanditaire |
| le **remet à un autre** | Dette ++ du destinataire ; commanditaire : Confiance −− (**trahison**, qui se sait) |
| le **vend** à la pègre | Richesse, Clandestin + ; le concerné : Crainte + ; commanditaire : Confiance − |
| le **garde** | Information (un levier de **chantage** utilisable une fois dans une négociation) ; commanditaire : Confiance − (mission non rendue) |
| le **détruit** | rien ne se sait ; Dette + de la personne protégée ; commanditaire : Confiance − (mission non rendue) |

**En jeu** (22/12/2026) : bloc `rendus = {preuve, concerne, prix, autre?, pegre?}` d'une offre visite ou énigme « connu ». Remettre, garder et détruire se décident chez le commanditaire ; remettre à un autre et vendre, dans l'antichambre du preneur. Une issue suffit : l'offre ne revient plus. Une preuve gardée se monnaie une fois chez la personnalité compromise. Décisions de l'Auteur (22/12) : la vente vaut Confiance + chez le chef de la pègre tant que les milieux n'existent pas ; le silence rapporte le prix de la vente ; l'XP est toujours acquise ; vendre et détruire coûtent Confiance − chez le commanditaire, comme garder.

## 5. Ce que débloque chaque étape

| Étape | Débloque |
|---|---|
| **Inconnu** | Offres publiques, celles de l'antichambre (transport, escorte, battue) |
| **Connu** | Offres sensibles, à choix au rendu ; les prix de ses boutiques (raccord avec la relation de lieu) |
| **Interlocuteur** | Être **consulté** sur la question de la session (l'avis fait pencher un siège hésitant, plafond par siège) ; demander une **faveur** (un laissez-passer, une remise, un renseignement) |
| **Allié** | Il vote dans le sens du joueur une fois par décision ; il **soutient une candidature** à une fonction |
| **Rival** | Offres fermées ; il fait monter les prix, retarde les autorisations, finance des offres **contre** le joueur chez les autres |

Une **faveur demandée** consomme de la Dette (`++`), jusqu'à la rendre négative : le joueur doit alors un service, n'obtient plus de faveur, et chaque affaire menée pour cette personnalité en rembourse `+` ; une offre refusée ou abandonnée coûte de la Confiance (comme le renoncement actuel à une quête de Guilde).

## 6. Rythme et garde-fous

- **Pas de farm** : aucun plafond d'offres, mais un **rendement décroissant** pour la même sorte d'offre auprès de la même personnalité ; l'Intérêt ne monte jamais par la répétition, seulement par les choix.
- **Les opinions ne retombent jamais** sans contact : ce qui est acquis reste acquis, seuls les actes du joueur les font bouger.
- **Une interaction a presque toujours un perdant** : servir tout le monde n'est pas possible longtemps.
- **Aucun avantage de combat** : rien de ce qui précède ne donne équipement, stats ou PV (canon § 12).
- **Facultatif** : refuser la politique ne bloque aucune progression d'aventurier.
- **Canon** : pas de guerre, pas de coup de force, le joueur ne dirige jamais une cité décrite ; la pègre ne gouverne pas en secret.

## 7. Raccords techniques (pour plus tard)

- **Générateur** : modèle de `utils/quetes.py` (`remplir_tableau`, `purger_offres_perimees`) ; donneur = doc de personnalité au lieu d'un doc de Guilde ; types d'objectif existants (`kill`, `collect`, `chasse`, transport, escorte, secours, visite).
- **Nouveau** : doc de personnalité (6 opinions par personnage joueur), destinataires au rendu (§ 4), poids sur la prochaine session du conseil, palier de milieu.
- **Relations de lieu** : restent le marchandage et le cercle local ; une personnalité peut déléguer sa cote à son lieu (comme `relation_lieu`).

## 8. Décisions de l'Auteur (06/12/2026)

| Question | Décision |
|---|---|
| **Cité de test** | **Lutècia** |
| **Antichambre** | **Un PNJ intermédiaire par personnalité**, dans un lieu existant de la cité ; offres tirées à l'entrée (comme `pnj_present`) |
| **Visibilité** | **L'étape + un ou deux indices** (« Il vous doit une faveur », « Elle se méfie de vous ») ; les six opinions restent cachées |
| **Choix au rendu** (§ 4) | Réservé aux **offres sensibles** (étape « connu » et au-delà) qui produisent une preuve, un document ou une information ; les offres publiques se rendent au donneur |
| **Pègre de Lutècia** | **La Cour des Miracles** : on adapte le mythe parisien, un quartier où les faux infirmes « guérissent » le soir ; un chef et ses receleurs ; lieu à créer |
| **Premier lot** | **Tout le conseil + la pègre** : le prévôt, la Guilde (Maëlys de Valombre), les Templiers (Aénor de Sully), les Paladins de Montmartre, les Architectes de la Cour des Arches, les marchands, la Cour des Miracles, soit **sept intermédiaires** |
| **Chantage** | **Contre les PNJ seulement**, utilisable une fois contre la personnalité compromise (Crainte +, Confiance −−) |
| **Cadence** | **Sans plafond**, rendement décroissant pour la même sorte d'offre |
| **Usure** | **Jamais** : les opinions ne retombent pas sans contact |
| **Montants et seuils** (08/12) | `+` 1, `++` 3, `+++` 6 ; la même offre rapporte moitié moins à chaque réussite, jamais sous le quart (Auteur, 22/12 ; les pertes, elles, tombent entières) ; chaque opinion bornée à ±30 ; connu 4, interlocuteur 12, allié 25 (somme hors Crainte) ; rival à −5 ; indice dès 3 ; trois offres par passage — variables de monde `INFLUENCE_*` |

### Les intermédiaires de Lutècia (06/12/2026)

| Siège | Intermédiaire | Lieu |
|---|---|---|
| Prévôt | ?{Étienne Boileau, hobbit, clerc de la prévôté, garde du registre des métiers}? | **Maison aux Piliers**, place de Grève (lieu neuf, siège du conseil) |
| Guilde | **Éléonore de Vaugirard** (existante) | Grand Relais des Frontières |
| Templiers | **Florian Bouzereau** (existant) | Notre-Dame |
| Paladins | ?{Thibaut de Clichy, nain, chancelier du commandeur}? | Montmartre |
| Architectes | ?{Pierre de Montreuil, elfe, greffier de la Cour}? | La Cour des Arches |
| Marchands | ?{Perrenelle Marcel, ogresse, facteur de la **Hanse de l'eau**}? | Maison de négoce de la Grève |
| Pègre | ?{Ragot, humain, archisuppôt}? ; le chef, **le Grand Coësre**, n'est jamais nommé ni vu | **Cour des Miracles** (lieu neuf) |

Images : `dev/gen_images_influence_lutecia.py` (5 portraits, 3 images de lieu). Présences et dialogues de présentation : `dev/gen_intermediaires_lutecia.py` → `jsons/intermediaires_lutecia_a_importer.json` (portes : Maison aux Piliers (46,24), sur le quai de la rive droite face à Notre-Dame — la place de Grève ; Cour des Miracles (48,13), au nord des Halles ; Auteur, 08/12).

Dialogues : chaque intermédiaire a son intérêt et un secret ; le **conflit des cristaux jaunes** reçoit cinq lectures différentes (la Hanse veut les vendre au grand jour, l'Institut les ménager, les Paladins faire payer l'escorte, le clerc compte les voix et les promesses, la pègre colporte une rumeur que rien ne confirme) ; ils se citent l'un l'autre (Ragot prête au clerc un second registre, peut-être inventé) ; une réplique de **mémoire** par PNJ, conditionnée sur un acte réel (rang de guilde à Lutècia, convoi de Saint-Denis, Jumièges, Mu).

### Les intermédiaires de Reykjavik (08/12/2026)

Dix sièges (Auteur, 08/12/2026) ; noms neufs délégués, à revoir. Conflit commun : **l'Hekla** (fiche politique), lu différemment par chaque intermédiaire ; offres en opposition (cristal jaune : Templiers ↔ pègre ; cairn : gouverneur ↔ Guilde ; dragnard et Malebranche : Guilde, Templiers ↔ Ulfheðnar).

| Siège | Personnalité | Intermédiaire | Lieu |
|---|---|---|---|
| Gouverneur | **Þorkell máni** | ?{Hallgerðr, humaine, intendante de la halle}? | **Halle d'Ingólfur** (lieu neuf, (43,26)) |
| Althing | **Snorri Sturluson** | ?{Njáll, nain imberbe, conseiller de loi}? | Halle d'Ingólfur |
| Guilde | **Hallveig Fródadóttir** | **Karli** (existant) | Halle des Fumées, comptoir |
| Templiers | **Gunnarr Hámundarson** | **Þórdís Súrsdóttir** (existante) | Commanderie |
| Paladins | **Auðr**, commandeure | ?{Erpr, hobbit, chancelier}? | Hallgrímskirkja |
| Architectes | ?{Ari Þorgilsson, elfe}? | ?{Oddi « des étoiles », humain, greffier}? | Hallgrímskirkja |
| Marchands | ?{Þorfinnr Karlsefni, hobbit}? | ?{Bjarni Herjólfsson, ogre, facteur}? | Comptoir de l'Esja |
| Hof | ?{Þorgeirr, ogre, goði}? | ?{Steinvör, elfe, gyðja}? | **Hof des Sources** (lieu neuf, (52,30)) |
| Ulfheðnar | **Egill Skallagrímsson** | ?{Arinbjörn, elfe, ulfheðinn}? | **Salle des Ulfheðnar** (lieu neuf, (63,33)) |
| Pègre | ?{« le Fort », jamais vu}? | ?{Glaumr, hobbit, receleur}? | **Grottes du Hraun** (lieu neuf, hors murs, (72,33)) |

Générateur : `dev/gen_influence_reykjavik.py` → `jsons/influence_reykjavik_a_importer.json` (un seul fichier : lieux, portes, intermédiaires, personnalités ; il reprend aussi les quatre personnalités neuves de Lutècia avec leur portrait). Images : `dev/gen_images_influence_reykjavik.py` (7 portraits de personnalités et 8 d'intermédiaires de Reykjavik, 4 portraits de personnalités de Lutècia, 5 images de lieu : 24). Le portrait de la personnalité s'affiche en tête de l'antichambre.

## 9. Affaires disputées — l'opposition entre joueurs (Auteur, 08/12/2026)

Aucun combat entre joueurs, aucun coup de force (canon § 12 : les conflits passent par des procédures). Deux personnalités rivales veulent la **même** chose — une preuve, un pli, un témoin, un rapport — et chacune la confie à un aventurier.

| Question | Décision |
|---|---|
| **Forme** | **Affaire disputée** : une offre à deux camps, un joueur par camp ; le premier qui rend l'emporte, l'affaire de l'autre tombe. Asynchrone. |
| **Sans rival** | Passé **24 h** sans second joueur, un **aventurier PNJ** prend l'autre camp, avec un délai fixe : on peut perdre même seul. |
| **Visibilité** | L'adversaire est **nommé dès l'acceptation** (« Perrin a pris l'affaire pour la Hanse »). |
| **Perdant** | Affaire tombée = **Respect −** chez son commanditaire ; ni Confiance −, ni sanction d'abandon. |
| **Entre les deux joueurs** | **Course** d'abord ; plus deux leviers : **négocier à une table de taverne** et **ralentir l'autre par la Cour des Miracles**. |
| **Accords de taverne** | **Céder contre cuivre** (celui qui se retire ne perd pas de Respect) · **rendre ensemble** (chacun la moitié, Confiance − chez les deux personnalités, qui l'apprennent) · **promesse de faveur** (notée, jamais forcée : seule la réputation en pâtit). |
| **La pègre** | Étape **connu** auprès du Grand Coësre + cuivre, **une fois par affaire** : délai du rival raccourci d'un quart ; il apprend qu'on l'a gêné, et par qui. |
| **Premières paires** | **Hanse ↔ Architectes** (cristaux jaunes) · **Prévôt ↔ Grand Coësre** (un registre, un témoin) · **Guilde ↔ Templiers** (accès à un donjon riche en cristaux) · **Paladins ↔ Hanse** (prix de l'escorte des convois). |

Raccords techniques (à construire) :
- **Doc partagé `dispute:*`** (état, non du contenu) : offre, deux camps `{personnalite, joueur|pnj, accepte_at}`, `issue`. Le personnage garde son snapshot de quête ; le doc partagé seul tranche.
- **Qui rend le premier** : le rendu écrit `issue` sur le doc `dispute:*` ; CouchDB arbitre par `_rev` (le second reçoit un 409 relu ⇒ « devancé »). Rattrapage **paresseux** : l'affaire tombée est constatée au passage du perdant (`/play`, antichambre), jamais par un tick.
- **Rival PNJ** : `rival_pnj_at = accepte_at + 24 h`, puis échéance fixe ; vérifié au passage, comme une expiration de course.
- **Accords** : proposés et acceptés à une table de taverne (`utils/auberge`), écrits sur le doc `dispute:*` ; une promesse de faveur va au carnet des deux joueurs.
- **Offre écrite** : `dispute: {rivale: pnj:…, cle_rivale}` sur une offre du bloc `influence` ; les deux offres partagent l'objectif.

### Reste ouvert


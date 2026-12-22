# Résumé de la trame principale de Telluris

Relevé du 20/12/2026 : lore (`docs/lore/redige/21_le_chemin_de_l_aventurier.md`, séances de `docs/lore/`), plans (`docs/plan_hekla.md`, `docs/plan_paradis.md`), roadmap (`docs/roadmap.md` § 12) et dump `telluris-dump-20261219-180617.json`.

État : ✅ en jeu · 🟡 conçu, rien ou presque en jeu · ◻️ une ligne de trame, à cadrer.

## 1. Le fil rouge

- **Arc du personnage** : survie → compétence → réputation → richesse → exploration → renommée → influence.
- **Parcours** : fuite du village → remparts d'**Auxerre** (Guilde, vocation) → la capitale **Lutècia** → la France par les escortes de Montmartre → **le monde au rang A**, par les portails (Notre-Dame).
- **À partir du rang A**, les quêtes quittent Lutècia et deviennent le **miroir des mythologies** : chacune répond à une question et en ouvre deux.
- **Trois fils** (20/12, `docs/lore/personnages/20261220_trame_principale_trois_fils.md`) : personnel (les faits vécus sont vrais, le sens que le héros leur donne vacille), Grigori (fin ouverte, courants d'héritiers, hénochien dès D–C), mondes (fonction → mondes avant les dieux → structure plus vaste).
- **Fil caché** : les dieux jouent avec les Lignées. Plus loin encore, dieux et aventuriers sont les marionnettes des **joueurs** (Jésus était un joueur qui a fini le jeu en Révélateur). Le joueur ne doit pas l'apprendre tôt, et le jeu ne tranche jamais.

## 2. La trame, rang par rang

| Rang | Arc | Lieu | Question | État |
|---|---|---|---|---|
| F–E | Premiers pas, puis **Les bûcherons disparus** | Auxerre | survivre, être reconnu | ✅ |
| D | **Les rats de la crypte** | catacombes de Lutècia | un objet au symbole d'un portail ancien | ◻️ (le donjon des catacombes est en jeu, pas cette quête) |
| C | **Jumièges** (épreuve de rang), **La route de Saint-Denis**, **La pièce derrière le mur** | Lutècia, Normandie, route du nord | qui a ouvert ce portail ? les monstres précèdent-ils les donjons ? | ✅ |
| B | **La porte qui ne devait pas s'ouvrir**, **Les vestiges du premier passage**, épreuves B → A | Enclos du Temple, France | l'extraction des cristaux transforme un donjon | ✅ |
| A | **Partir pour Mu**, puis **Le serpent sous la cité** (Échidna) | Mu | que s'est-il passé à Mu ? | ✅ |
| A | **L'Hekla** | Reykjavik, Enfer de Lucifer | qui jette ? | ✅ |
| S | **Rome, vers le Paradis** | Rome, Saint-Pierre, cité céleste | qui prononce les sentences ? | 🟡 |
| S | **Yggdrasil** | Uppsala | les mondes précèdent-ils les récits ? | 🟡 |
| S+ | **Celui qui était avant** | hors de toute mythologie | quatre hypothèses, aucune tranchée | ◻️ |

### Auxerre (F–E) ✅
- Bastion de l'Yonne : Borin Barbe-de-Jais accueille, Gautier de Valcroix confie les missions (transports, mine du temple, chasse en forêt).
- **Les bûcherons disparus** : on les retrouve dans une grotte, assiégés par trois loups géants, avec **Aélis de Montfaucon**, jeune Architecte.
- Fin : convoi de la dernière livraison de cristaux vers Lutècia, sous l'escorte de Dame Éléonore de Rochefort (elfe) et de Frère Martin de Clairvaux (hobbit).

### Lutècia (D–B) ✅
- Grand Relais des Frontières ; **Maëlys de Valombre**, maîtresse de guilde, rencontrée au rang D. Son secret : le **même lieu** au fond de donjons différents (tour inclinée, arbre mort, porte rouge, inscription en hénochien). Mystère ouvert.
- **Rang D, Les rats de la crypte** : ouvriers disparus, crypte rouverte. ⚠️ Quête **absente** du jeu : seuls le donjon des catacombes et l'épreuve de Philibert y sont.
- **Traces des Grigori** (20/12, `dev/gen_traces_grigori.py`) : Philibert (pierre de l'ossuaire), Aélis (ligne de Jumièges, puis superposée à celle de l'arche éteinte), Villard (signe de la plaque, éludé), Maëlys (sa liasse de copies).
- **Rang C** : escorte d'Aélis au portail de **Jumièges** (trois théories, aucune réponse) ; **La route de Saint-Denis** (4ᵉ escorte de Bouchard, serpent de Marcel) ; **La pièce derrière le mur** (boîte de Maître Villard, énigmes, Aélis escortée).
- **Rang B** : **La porte qui ne devait pas s'ouvrir** (donjon des catacombes) ; **Les vestiges du premier passage** ; épreuves au choix pour passer A (Gargouille de la Seine, Gévaudan, Minotaure du puits de Chartres…).

### Mu — Le serpent sous la cité (A) ✅
- **Partir pour Mu** : par Notre-Dame, gardée par Aénor de Sully ; chaque passage se paie d'un **cristal jaune**.
- **Séjour** : trois quêtes pour gagner sa place, puis une descente en **enquête modulaire** (réseau d'eau, portail scellé, fragments de la serrure, Templiers de Mu contre Aélis).
- **Échidna** : la combattre ou lui parler, choix **définitif**.
  - Parole : Cerbère la rejoint, la porte reste close.
  - Combat : immortelle, elle s'enfuit et ne défend plus Mu.
- **Révélation** : seule Échidna dit la vérité du **sacrifice de Mu** (un continent englouti pour fermer la porte vorace des Enfers d'Hadès). Les Enfers d'Hadès sont **vides** : naissance de la **colère contre les dieux**.
- Sept quêtes facultatives, sans effet sur la trame.
- **Départ** : le relevé des seuils « demeure » d'Uanna.

### L'Hekla (A) ✅
- Copie du relevé → Notre-Dame → Reykjavik → forteresse templière du volcan ; une épreuve d'ouverture au choix (chasse d'un Malebranche ou énigme).
- **Enfer de Lucifer** : une **prison habitée et fonctionnelle**, pas une demeure. Neuf cercles de Dante déformés en fautes carcérales, trois donjons à étages enchaînés, puis le Cocyte.
- **Lucifer**, parole seule : « ceux qui étaient avant ». Il renvoie la question : « Et toi, qui t'a jeté sur la route ? »
- Aux **Limbes**, les ombres de Milo et d'Élise, s'ils sont morts.
- Les gardiens vaincus reprennent leur poste ; interrogés, chacun explique autrement son retour (20/12).
- Lucifer, à qui l'on renvoie « qui m'a jeté ? », parle d'une **Voix** d'en haut qui lit sans avoir écrit (20/12).
- Sortie à sens unique par le Cocyte ; retour par Mu.

### Rome, vers le Paradis (S) 🟡 — conçu le 11/12, rien en jeu
- **Déclencheur** : la **convocation papale**. Gizurr rend compte de l'issue oubliée du Cocyte, l'aventurier en est le seul témoin.
- **Acte I, Rome** : audience au Château Saint-Ange devant le pape **Grégoire** (elfe, n'a jamais franchi la porte), jeu politique avec **Marozia**, *senatrix*. Épreuve au choix : **Colisée** ou **antichambre**. Le mur rouge est une énigme d'association.
- **Cité céleste** : elle **juge** ce que l'Hekla applique. Près du trône, **Métatron**, la Voix de Dieu : Dieu n'est pas là, et il applique les derniers ordres gravés en lui. C'est le suspect que l'aventurier vient confronter ; il lit son histoire, il ne l'a pas écrite (20/12). On y rencontre saint Pierre, Gabriel, Raphaël, Uriel et Michel (« il est tombé »), ainsi que la trace d'un Révélateur jamais nommé.
- **Choix définitif** : **sceller l'issue du Cocyte**, c'est-à-dire croire les anges ou croire Lucifer. Refuser vaut un jugement par contumace.
- Au retour, la **malédiction de Saint-Pierre** frappe en partie : on se tait dès qu'on approche de ce que fait l'ordre.
- Aélis attend à Saint-Ange, sans entrer.
- **Manque** :
  - les lieux de Rome (Saint-Ange, Panthéon, Colisée, grotte de la Louve, Saint-Pierre et sa nécropole…) : 4 sous-lieux seulement ;
  - Marozia et le Sénat, adossés à l'influence ;
  - l'archiviste de Reykjavik ;
  - `dev/gen_quetes_du_paradis.py`, les images et deux donjons (grades 5 et 6).

### Yggdrasil (S) 🟡 — écrit le 22/12, à importer (images provisoires)
- **Déclencheur** : Métatron lit sans avoir écrit ; au nord, les **Nornes** gravent encore. L'arbre du mur rouge et le relevé de Mu donnent la direction.
- **Uppsala** (séance de lore écrite le 22/12) : la porte s'ouvre contre une offrande au puits, au choix parmi trois. Aélis la franchit, jusqu'au pied de l'arbre.
- **Trois branches libres** (Jötunheim, Hel, Asgard) ; **Odin**, croisé sous de faux noms, puis présent sur son trône : il sait qu'il ne décide pas.
- **Choix définitif** : graver sa baguette ou la laisser vierge. Une **quatrième écriture** ouvre le S+.
- **Manque** : les images et les grilles de combat définitives. L'arc : `dev/gen_quetes_d_yggdrasil.py`, la cité : `dev/gen_uppsala.py`. Conception : `docs/plan_yggdrasil.md`.

### Celui qui était avant (S+) ◻️
- Hors de toute mythologie : quatre hypothèses, et le jeu ne tranche pas.
- Les **Archives akashiques** sont une mémoire faillible du monde. On en atteint des fragments au rang S+, après le Paradis (Livre de Thot). Les joueurs y sont-ils observateurs ou auteurs ? Jamais tranché.
- **Manque** : tout. Le cadrage viendra après l'arbitrage d'Yggdrasil.

## 3. Arcs qui accompagnent la trame

- **Aélis** ✅ : de la grotte d'Auxerre à Mu, puis au seuil de l'Hekla. Elle attendra aussi à Rome 🟡. Une relation de **confiance**, jamais ambiguë. Elle porte des théories contradictoires sur le mystère.
- **Les deuils** : des morts banales.
  - **Milo**, cartographe : il meurt pour sa carte, et il reste une région vierge à finir.
  - **Élise**, herboriste : « partie chercher des herbes ».
  - Les deux PNJ et leurs ombres aux Limbes sont en base ; la quête de la région vierge de Milo n'apparaît pas dans le dump.
- **Reliques** : le sac de Manannán (rang A) est conçu (`docs/plan_sac_de_manannan.md`) mais pas en jeu. Les autres reliques et les reliques interdites (degrés B → S+) n'ont **aucune source** en jeu.
- **Lore à écrire** : le prix et les suites du passage de Cerbère.

## 4. Les trois fins
- Devenir **maître d'une guilde** : en partie, par la guilde du joueur, qui n'existe qu'à l'intérieur d'une implantation.
- Devenir **une armée à soi tout seul**.
- **Découvrir le pot aux roses** sur l'origine des monstres, des dieux, des portails et de Telluris. C'est le prolongement des rangs S et S+, non réalisés.

## 5. Mystères gardés ouverts, par décision
Nature et origine de la Vague · origine ultime des monstres · qui a ouvert Jumièges · le « même lieu » de Maëlys · qui siège au Paradis · le sens de « finir le jeu » · les limites des Révélateurs.

## 6. Ordre proposé pour la suite (roadmap § 15, à arbitrer)
1. Étoffer Rome, puis produire l'arc du Paradis.
2. Influence : les sessions du conseil (choix au rendu et faveurs, préalables à Marozia et au Sénat, sont en jeu).
3. Produire Yggdrasil (Uppsala faite, `dev/gen_uppsala.py`), en parallèle de Babylone (`docs/plan_babylone.md`).

# Rome, vers le Paradis — arc narratif de rang S

**État :** cadrage du 10/12/2026. **Quatre choix arbitrés par l'Auteur** (questionnaire du 10/12/2026) : la convocation papale comme déclencheur, un Paradis qui est une **cité céleste qui juge**, **sceller l'issue du Cocyte** comme choix définitif, et une malédiction qui frappe l'aventurier **en partie**. Tout le reste est **proposé, non tranché**, en particulier les noms, les épreuves et les figures angéliques.
**Place :** après *L'Hekla* (rang A), avant *Yggdrasil* (rang S).
**Récit canon :** `docs/lore/cites/20260820_decrire_rome_dans_telluris.md`, § La porte de Saint-Pierre.
**Arbitrage :** `docs/archives/lore/cites/20260820_decrire_rome_dans_telluris.md`, § Arbitrage de l'Auteur — l'arc du Paradis.
**Rien en jeu.** Dans le dump, Rome n'a que sa maison de guilde (`lieu:la_maison_des_sept_collines_*`).

---

## 1. Place dans la trame

| Rang | Arc | Destination |
|---|---|---|
| A | Le serpent sous la cité | Mu |
| A | L'Hekla | Reykjavik, forteresse du volcan, Enfer de Lucifer |
| **S** | **Rome, vers le Paradis** | **Rome, Saint-Pierre, cité céleste** |
| S | Yggdrasil | Uppsala |
| S+ | Celui qui était avant | au-delà des mythologies |

- **Question héritée** : « qui jette ? ». Lucifer y a répondu « ceux qui étaient avant », et lui a ajouté « Et toi, qui t'a jeté sur la route ? ».
- **Question de l'arc** : si la prison de l'Hekla **applique** une loi dont nul ne connaît l'auteur, qui **prononce** les sentences ?
- **Triade des mondes divins** : la demeure **vide** d'Hadès (Mu), la prison **qui applique** (Hekla), le tribunal **qui décide** (Paradis). Personne ne voit jamais qui siège au sommet du tribunal.

## 2. Pourquoi Rome, pourquoi Saint-Pierre

Il y a un déclencheur, **arbitré**, et quatre motivations d'appui, proposées. Chaque voie est indépendante des autres, et une seule suffit à décider le joueur.

| # | Voie | Ce qui pousse vers Rome |
|---|---|---|
| 1 | **Convocation papale** (déclencheur, arbitré) | Gizurr doit rendre compte au grand maître, le pape, de l'issue oubliée du Cocyte. L'aventurier en est le seul témoin, et Rome le convoque. |
| 2 | La parole de Lucifer | « L'ancien ange de lumière » ; le gardien aux ailes brisées dit qu'il « n'a pas toujours été prisonnier ». Pour vérifier la parole d'un prisonnier, il faut interroger ceux qui prétendent l'avoir jeté. Les Templiers le savent : l'Hekla est le **pendant** de Saint-Pierre. |
| 3 | Le registre | Minos savait pourquoi l'aventurier avait quitté les siens. Selon la tradition, saint Pierre tient les clés **et le livre des noms**. Les Limbes gardent « ceux qui n'avaient pas de juge » : où siège donc le juge ? |
| 4 | Le récit du poète | Les Templiers jugent ce récit dangereux. La copie de Reykjavik s'arrête à l'Enfer ; la suite, une remontée vers un Paradis, dormirait dans les bibliothèques que financent les familles du Sénat. |
| 5 | Aélis | Elle a mesuré le seuil de l'Hekla, une porte naturelle. Saint-Pierre est le seul autre portail naturel connu des Occidentaux. Elle veut comparer, mais elle n'y entrera jamais. |

**La malédiction se montre avant Rome, sans tuer** : à la commanderie de Reykjavik, un archiviste commence à parler de ce qu'on fait « là-bas ». Sa paume rougit, il se tait : « Pas même ici. »

**Ajouts nécessaires à l'Hekla** (déjà en jeu) : une réplique de Gizurr au retour, qui annonce le rapport et la convocation, et l'archiviste de la commanderie. Le cachet aux clés arrive dès la fin de l'Hekla (rang A) ; la porte de Saint-Pierre ne s'ouvre qu'au **rang S**.

## 3. Personnages

| Personnage | Rôle |
|---|---|
| **Le pape** (nom proposé : **Grégoire**, d'après Grégoire le Grand et l'ange du mausolée) | Grand maître des Templiers. Il convoque l'aventurier et autorise la porte. Il ne l'a **jamais franchie** lui-même : il garde un secret dont il ne connaît pas toute l'étendue. |
| **Marozia**, *senatrix* (proposé, d'après la Marozia réelle qui tint la papauté sous sa coupe) | Elle incarne le Sénat, la cité pécheresse. Tout ce qui touche aux portails se négocie entre les deux maîtres : elle veut un témoin à elle de l'autre côté. |
| **Les gardiens de la grotte** | Templiers de la garde fondée par Rémus et ses Luperques. Ils ne disent rien de ce que fait l'ordre. |
| **Saint Pierre** | Portier de la cité céleste, avec ses clés et son livre. C'est le miroir de Minos. |
| **Michel**, **Gabriel**, **Raphaël** | Figures du tribunal (§ 6). |
| **Aélis de Montfaucon** | Elle attend à Saint-Ange, ne descend pas et compare les deux seuils. Elle **vouvoie** l'aventurier. |

## 4. Acte I — Rome, les deux maîtres (fin du rang A)

- **Arrivée.** On vient par Notre-Dame, au gré du tableau des seuils, avec le cachet aux clés. La convocation mène à l'audience du **Château Saint-Ange**.
- **Audience.** Le pape entend le rapport sur l'issue du Cocyte. Il promet la porte au rang S, si le Sénat y consent.
- **Le Sénat.** L'audience de Marozia se joue dans l'antichambre du système d'influence (`utils/influence.py`).
- **Épreuve d'accès : deux épreuves, une seule suffit** (proposé, même schéma que l'Hekla, autre registre) :
  - **A — le Colisée** (combat) : la Guilde fournit les monstres de l'arène (fiche politique de Rome) ; vaincre devant le Sénat lui gagne sa voix ;
  - **B — l'antichambre** (diplomatie) : gagner Marozia par des offres d'influence.
- **Quêtes facultatives** (proposé ; ordre libre, indices indépendants, sans effet sur la trame) :
  - la fin du récit du poète, retrouvée en bibliothèque (🔎 renseignement) ;
  - la légende de l'ange du mausolée : un ange rengainant son épée au-dessus de Saint-Ange. Est-il sorti de Saint-Pierre ? Témoins contradictoires ;
  - la grotte de la Louve ;
  - la porte du Capitole vers l'Olympe, en **ouverture seulement**.

## 5. Acte II — Sous la basilique (rang S)

- **La nécropole**, d'après le vrai site sous Saint-Pierre : le mur rouge couvert de graffitis.
  - **Énigme** (famille « association ») : rattacher les traces de passage à leurs mains, à leurs époques et à leurs langues.
  - La malédiction pèse sur les gardiens : ils parlent de ce qu'ils voient, jamais de ce que fait l'ordre.
- **Saint Pierre à la porte.**
  - Il **interroge** l'aventurier, comme il interroge le poète dans le récit, sur ce qu'il a vu à Mu et dans l'Hekla, jamais sur une foi.
  - Il ouvre son **livre**, l'autre moitié du registre de Minos (§ 7).
  - La trace d'un Révélateur, en écho au reniement : « J'ai refusé trois fois d'ouvrir à quelqu'un qui n'était inscrit nulle part. La troisième, il est passé. » Personne n'est nommé. ⚠️ C'est un cercle de la trame : à valider par l'Auteur.

## 6. Acte III — La cité céleste qui juge (crise)

**Arbitré** : le Paradis est une **cité céleste qui juge**. La prison de l'Hekla exécute les sentences ; ici, on les prononce.

- **Un tribunal qu'on traverse.** Les anges trient les âmes que leur portent les messagers. Chaque instance a sa fonction : **recevoir, peser, inscrire, envoyer**. Elles fournissent l'ossature des étages (proposé).
- **Pas tous de doux agneaux.** Certaines instances refusent l'intrus non inscrit : ce sont les combats, peu nombreux.
- **La loi de la prison** : certains anges affirment l'avoir écrite, d'autres disent qu'ils la recopient. Rien ne tranche.
- **Figures** (proposé) :
  - **Michel**, dont le nom est une question (« Qui est comme Dieu ? »). À « qui jette ? », il répond : « Personne ne l'a jeté. Il est tombé. » C'est contraire à Lucifer ;
  - **Gabriel**, le messager, porte les phrases ambiguës : « Nous servons celui qui nous a donné notre existence », « Votre monde n'est pas notre monde », « Vos dieux vous ont menti » ;
  - **Raphaël**, « Dieu guérit », répond à la question des âmes (§ 7).
- **Le sommet** : un siège que personne ne voit. Les anges jurent qu'il est occupé.

### Le choix définitif (arbitré)

- Le tribunal présente l'**issue du Cocyte** comme une sentence à exécuter : il faut la **sceller**.
  - Sceller, c'est croire les anges.
  - Refuser, c'est croire Lucifer.
- Le choix est **inscrit sur le personnage** (comme la voie d'Échidna) et ne revient pas. Aucune voie n'est « bonne ».
- **Conséquences, toutes personnelles** :
  - scellée, l'issue ne s'ouvre plus pour ce personnage, et Gizurr apprend qu'une main extérieure a fermé sa porte de trop ;
  - laissée ouverte, la cité céleste refuse de recevoir de nouveau l'aventurier ;
  - dans les deux cas : des variantes de dialogue, une entrée de carnet, et rien de changé pour les autres joueurs.

## 7. Le livre de Pierre et les âmes

**Le livre** prend la suite du registre de Minos (`plan_hekla.md` § 8 bis) : le même `character.intro.raison`, sans mécanique.

| Raison à l'intro | Ce que montre le livre (proposé) |
|---|---|
| `pillage`, `famine` | La ligne existe, mais elle ne dit pas la même chose que le registre de Minos. Lequel des deux se trompe ? |
| `exil` | Une sentence y est écrite, sans le nom de celui qui l'a prononcée. |
| `secret` | Ce qu'on a tu y est **écrit**. On peut refermer le livre sans le lire. |
| aucune | Aucune ligne : « Vous n'avez jamais été jugé. » C'est le pendant du frôlement méta de Minos. |

**Les âmes** : elles passent au premier plan, sans quête de sauvetage.
- Si Milo ou Élise sont morts, Raphaël répond que leur cause n'a **jamais été portée** devant le tribunal. Ce sont donc « ceux qui n'avaient pas de juge ».
- Pourquoi ? Rien ne le dit, et l'on ne peut rien demander pour eux.
- Une entrée de carnet, et c'est tout.

## 8. Acte IV — Retour et malédiction (arbitré : en partie)

- **Devant le pape** : il demande ce qu'on a vu. On comprend alors qu'il n'a jamais franchi la porte.
- **Aélis attend à Saint-Ange.** L'aventurier lui raconte ce qu'il a vu. Mais dès qu'il approche de **ce que fait l'ordre de la porte**, une chaleur lui monte à la gorge et il se tait.
  - Aélis n'aura que des fragments.
  - L'aventurier **ne meurt jamais** de la malédiction.
  - Aélis remarque les silences sans les expliquer.
- **Ouvertures** :
  - le livre de Pierre, le registre de Minos et la Tablette des destins sont-ils une même mémoire ? Cette question mène aux fragments des Archives akashiques, au rang S+, après le Paradis ;
  - les mondes précèdent-ils les récits ? Cette question mène à Yggdrasil.

## 9. Règles de cohérence

- **Mystère** : rien ne tranche entre « ceux qui étaient avant » (Lucifer) et « il est tombé » (Michel). Personne ne voit qui siège. La malédiction n'est expliquée ni par un pacte avec les anges ni par un pacte avec les démons.
- **Aucun christianisme** : le tribunal juge selon une loi, jamais selon une foi ; aucun baptême, aucun péché religieux. Les figures gardent leur nom réel, avec une fonction tellurienne.
- **Institutions** : les Templiers et le Sénat ne sont jamais des ennemis. Leur rivalité est politique, il n'y a ni confrontation armée ni guerre.
- **Mythes adaptés** : Dante (le Paradis, l'examen par Pierre), Pseudo-Denys (les ordres angéliques), la chute de Lucifer (Isaïe), Grégoire le Grand et l'ange du mausolée, Marozia, la nécropole du Vatican.
- **Présentation** : le joueur est désigné au neutre, au « vous ». Persistance **personnelle** : aucun événement de serveur.

## 10. Continuité

| Décision | Contexte | PNJ | Conséquence immédiate | Différée |
|---|---|---|---|---|
| Épreuve A ou B | Acte I | Marozia | Voix du Sénat | Relation avec Marozia (influence) |
| Livre ouvert ou refermé (`secret`) | Acte II | Saint Pierre | Carnet | — |
| Sceller ou non l'issue du Cocyte | Acte III | Michel, Gizurr | Issue fermée, ou cité céleste fermée | Dialogues de Gizurr, d'Aélis et des anges |
| Ce qu'on tait à Aélis | Acte IV | Aélis | Fragments seulement | Yggdrasil, S+ |

## 11. À trancher avant la production

- Les noms (le pape, Marozia) et leurs Lignées.
- Les deux épreuves d'accès.
- Les instances du tribunal : nombre, donjons à étages ou salles gardées, grades.
- La trace du Révélateur à la porte.
- Le lieu exact de l'issue scellée côté Hekla : la barrière d'accès sur la sortie du Cocyte.
- La production : générateur unique `dev/gen_quetes_du_paradis.py`, qui écrit **un seul** `jsons/quetes_du_paradis_a_importer.json` ; les images en lot Gemini.

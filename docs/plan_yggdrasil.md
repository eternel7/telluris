# Yggdrasil — arc narratif de rang S

**État :** cadrage arbitré (phase A de `telluris-scenarios`, deux questionnaires de l'Auteur, 22/12/2026, § 1). **Écrit, à importer** (22/12) : `dev/gen_quetes_d_yggdrasil.py`, verrouillé par `tests/test_quetes_d_yggdrasil.py`. Images et grilles de combat **définitives** (§ 12).
**Place :** après *Rome, vers le Paradis* (S), avant *Celui qui était avant* (S+).
**Canon :** `docs/lore/monde/20261205_les_dieux_souverains.md` § Odin, `docs/lore/personnages/20261220_trame_principale_trois_fils.md`.
**En parallèle :** Babylone, `docs/plan_babylone.md`.

> Les § 1 et 2 sont décidés. Dans les autres, ce qui est marqué **(prop.)** est une proposition de conception. Le § 13 liste ce qui revient encore à l'Auteur.

---

## 1. Décisions de l'Auteur (22/12/2026)

| Sujet | Décision |
|---|---|
| Moteur | **Celles qui gravent** : Métatron ne fait que lire ; au nord, trois femmes gravent encore |
| Porte d'Uppsala | **L'offrande au puits**, à tout moment : une chose à laquelle on tient, et qui ne remonte pas. Pendant le grand blót, la porte s'ouvre sans rien demander |
| Odin | **Croisé partout sous de faux noms** (fidèle aux Eddas), puis **présent sur son trône**. Il a payé de sa personne pour en savoir un peu plus, et il fait toujours ce pour quoi il est là : un souverain présent qui **sait qu'il ne décide pas**. Parole seule |
| Mondes | **Trois branches libres** (Jötunheim, Hel, Asgard), un gardien et un témoignage chacune ; Midgard, c'est Telluris vue de l'arbre, un court passage |
| Choix définitif | Au puits d'Urd, une baguette vierge : **la graver ou la laisser vierge** |
| Aélis | **Elle franchit le seuil**, pour la première fois, jusqu'au pied de l'arbre, pas plus loin |
| Vers le S+ | **Une main de trop** : une quatrième écriture sur le bois, plus ancienne que celles des Nornes, déjà vue, jamais lue |
| Cité en parallèle | **Babylone** |
| Uppsala | Séance de lore écrite et arbitrée : `docs/lore/cites/20261222_histoire_d_uppsala.md` |
| Ce qu'on offre au puits | **Au choix parmi trois** : la copie du relevé de Mu, le cachet aux clés de Rome, la **carte d'aventurier** (objet des premiers rangs). La gardienne commente chaque choix |

## 2. Du Paradis à Yggdrasil : ce qui pousse à partir

**Déjà en jeu** (`dev/gen_quetes_du_paradis.py`) :

| Indice | Où | Ce qu'il donne |
|---|---|---|
| L'arbre mort gravé, encadré de rouge | Mur rouge, sous Saint-Pierre (`enigme:le_mur_rouge`, Acca) | Le « même lieu » de Maëlys, reconnu, jamais prouvé |
| « Un arbre du nord. » | Relevé de Mu, relu par Aélis à Saint-Ange (nœud `arbre`) | La quatrième et dernière demeure : une **destination** |
| « Je ne l'ai pas écrit. Je le dis. » | Métatron (nœud `qui`) | Une **question** sans réponse : qui a écrit ? |
| « Puis vers le nord, dès que les cols le permettront. » | Aélis (nœud `apres`) | Quelqu'un y part déjà |

**Ce qui manque** : rien ne relie la question à la destination. On sait où est l'arbre, on ignore pourquoi la réponse y serait.

**La décision comble ce trou** : à Rome, l'aventurier a trouvé la voix ; au nord, il va chercher la **main**.

**À ajouter au Paradis** dans le lot d'Yggdrasil (deux nœuds neufs) :

- **Aélis**, après `lisait` : « Dans le Nord, on ne dit pas que c'est écrit. On dit que ça s'écrit. Trois femmes, au pied d'un arbre, avec un couteau. » Elle regarde le mot du relevé. « Votre voix lit. Et si, là-haut, quelqu'un gravait encore ? »
- **Métatron**, sous « Alors qui ? » : « Mes lignes ne changent pas. » Il écoute. « Ailleurs, peut-être, on entend encore le couteau. Je ne l'entends pas d'ici. »

⚠️ Les deux restent des ouï-dire. Métatron ne nomme ni les Nornes ni Odin.

## 3. Place dans la trame

| Arc | Le souverain | Ce que dit le monde |
|---|---|---|
| Mu | Hadès, **parti** | la demeure est vide |
| Hekla | Lucifer, **captif** | la prison applique une loi sans auteur |
| Paradis | Dieu, **absent** ; Métatron lit | l'autorité survit à celui qui décidait |
| **Yggdrasil** | Odin, **présent et impuissant à décider** | même celui qui règne et répond n'a pas écrit |

- **Question héritée** : qui a écrit ?
- **Question de l'arc** : les mondes sont-ils plus anciens que les dieux qui les gouvernent ?
- **Ce que l'arc change** : après trois mondes, on pouvait croire qu'il manquait seulement quelqu'un sur le trône. Ici, il est assis, et cela ne suffit pas.

| Fil | Ce qui avance |
|---|---|
| Personnel | L'aventurier cesse de chercher un coupable : à la place de son départ, il n'y a **rien**. Que faire d'une place vide ? |
| Grigori | La quatrième main ressemble à l'hénochien et précède les Nornes. Les Veilleurs l'ont-ils tracée, ou **recopiée** ? Jamais tranché, et jamais « l'explication à tout ». |
| Mondes | Trois branches, trois ordres d'apparition inconciliables des dieux et des mondes. |

## 4. Uppsala et la porte

- **Canon** : temple d'or, arbre toujours vert dont nul ne sait l'essence, puits à son pied où l'on noie les offrandes. Grand blót tous les neuf ans (21 – 29 mars de Telluris), Disting chaque hiver (1er – 7 février).
- **Accès** : Notre-Dame, Bruges ou Reykjavik → **Nidaros** → route à travers la Scandinavie méridionale. Pas de portail transversal. Cité ouverte à tous, tertres au **rang A**, porte du puits au **rang S**.
- **Garde** : les **gardiennes du temple**, ordre propre à la cité, sans muraille autour de l'arbre. Les **Templiers**, reconnus utiles, tiennent les **trois tertres** hors les murs (donjon de draugar, ouvert à la Vague).
- **Gouvernement** : un roi des Ynglingar, et en face le **diseur de loi** au Disting.
- **Le puits** : toute la cité dit que « l'eau mène quelque part » ; seules les gardiennes ont vu quelqu'un passer.
- **Aun** et ses neuf fils : la honte ancienne qui donne son poids à l'offrande. Deux récits en parlent : `item:ouvrage_ynglingatal` ne nomme aucun dieu, `item:ouvrage_saga_des_ynglingar` nomme Odin.
- La portée du poème comprend `lieu:uppsala` (`PARTICULIERS`, `dev/gen_ouvrages_historiques.py`).

**L'offrande** :

- La gardienne ne fixe pas de prix : « Pas ce qui coûte. Ce qui manque. »
- **Trois objets au choix**, un seul suffit :
  - la **copie du relevé de Mu** (`item:copie_partielle_du_releve_des_seuils`) : la carte qui a mené jusqu'ici, jetée à sa dernière ligne. L'Hekla reste ouverte : sa porte admet aussi « épreuve faite » ;
  - le **cachet aux clés** (`item:cachet_aux_cles`) : l'autorité qui ouvrait les portes. Saint-Ange reste ouvert, une épreuve de Rome suffit ;
  - la **carte d'aventurier** (`item:carte_aventurier`) : le premier objet qui porte son nom.
- Jamais un verrou : tout comptoir de Guilde refait gratuitement une carte perdue.
- **En jeu** : service `vente` de Þóra à prix nul, l'offrande est le `trophee` ; elle rend un **galet** (un par offrande) qui ouvre l'eau, puis `lieu_visite` la garde ouverte.
- L'eau ne rend rien, et la porte reste ouverte **pour toujours** à ce personnage.
- **Pendant le grand blót**, on passe sans offrande : la foule a payé. L'aventurier n'a rien donné, et la gardienne le lui rappellera.

**Le même arbre ?** À Uppsala, il est toujours vert. Derrière la porte, vu des racines, il est rongé et paraît mort ; vu d'Asgard, il est vert. Le mur rouge montrait donc une vue, et peut-être pas un état. Rien ne confirme que ce soit le « même lieu » de Maëlys.

## 5. Odin sous ses noms

Un vieil homme borgne au large chapeau. Ces quatre noms sont dans les Eddas, à leur place :

| Lieu | Nom | Ancrage | Ce qu'il fait |
|---|---|---|---|
| Uppsala, auberge | **Gangleri** | nom qu'Odin se donne, et que prend le roi suédois Gylfi pour interroger les dieux | il **pose** des questions, n'y répond jamais |
| Jötunheim | **Gagnráðr** | la joute de savoir contre Vafþrúðnir | il attend dehors, il a déjà joué |
| Hel | **Vegtam** | descendu réveiller la voyante pour un rêve de Baldr | il n'a pas aimé la réponse |
| Asgard, cour | **Grímnir** | l'hôte masqué assis entre les feux | il décrit les demeures des dieux comme si elles n'étaient pas à lui |
| Hliðskjálf, trône | **Odin** | l'œil au puits de Mímir, neuf nuits à l'arbre | il répond |

- **Jamais annoncé** : aucun texte ne dit que c'est le même. Le joueur le voit (l'œil, le chapeau, les deux corbeaux).
- **Il écoute** : à chaque rencontre, il pose **une** question sur un arc passé (Échidna, l'issue du Cocyte, l'épreuve de l'Hekla). Sur le trône, il cite les réponses.
- **Sur le trône** :
  - il **sait** comment il finira : la voyante le lui a dit, et le loup est déjà né ;
  - il **croit** qu'il vaut mieux savoir. Il touche l'orbite ;
  - il **tait** ce que l'œil lui a montré et qu'il n'a pas compris.
  - « J'ai donné un œil pour lire. Pas pour écrire. » Puis il reprend sa place : « On s'assied ici. On nourrit les loups, on compte les morts, on attend. Un autre ferait pareil. »
  - **« Avez-vous répondu à Aun ? »** : question offerte au joueur. La saga dit oui, les gardiennes disent non. Sa réponse ne tranche pas.
- ⚠️ **Vérité pour l'Auteur seul** : il tient le rôle pour lequel il a été **conçu**, et il le sait à demi. Le mot n'apparaît dans aucun texte du jeu (« Le méta jamais confirmé tôt »).

## 6. Personnages

| Personnage | Rôle |
|---|---|
| **Odin** (§ 5) | Le pendant de Métatron. Parole seule. |
| **Þóra**, naine, gardienne du puits d'Uppsala | Elle reçoit les offrandes et se souvient de chacune, jamais de qui l'a faite. |
| **Aélis de Montfaucon** | Elle passe la porte (§ 8). |
| **Vafþrúðnir** | Géant savant de Jötunheim. Son plus ancien souvenir : Bergelmir couché dans son berceau de bois, après le Déluge de son peuple. |
| **Móðguðr** | Elle garde le pont de Hel et s'étonne : « Tu n'as pas la couleur des morts. » |
| **La voyante** | Réveillée une fois de trop. Elle se rappelle des mondes d'avant celui-ci. |
| **Heimdall** | Gardien du pont d'Asgard. Il entend l'herbe pousser, et n'a jamais entendu qui a planté l'arbre. |
| **Les trois Nornes** — Urd, Verdandi, Skuld | Elles gravent et arrosent. Ni bonnes ni cruelles : un métier. |
| **Ratatosk** | L'écureuil qui porte les insultes de l'aigle au serpent. Le seul que cela amuse. |

## 7. Déroulé

### Acte I — Uppsala
- Aélis est arrivée la première. Elle a mesuré le temple, le puits, l'arbre, et ses chiffres sont ceux d'un arbre.
- Gangleri, à l'auberge ; la gardienne ; **l'offrande** ; la porte.

### Acte II — Le pied de l'arbre, puis trois branches, dans l'ordre qu'on veut
Le **pied de l'arbre** est le carrefour. Une trouée y montre **Midgard** : Telluris, sans une seule muraille visible à cette distance. On regarde, on n'y descend pas.

| Branche | Gardien (parler, puis combattre) | Épreuve propre | Témoignage |
|---|---|---|---|
| **Jötunheim** | **Þrymr**, qui garde le col pour Vafþrúðnir | **Joute de savoir** contre Vafþrúðnir (énigme de déduction) | « Les géants d'abord. Votre ciel est un crâne ; demandez à qui. » **Un monde fait d'un corps, avant les dieux.** |
| **Hel** | **Garm**, le chien au poitrail taché | **Le pont** : dire à Móðguðr pourquoi l'on passe sans être mort (dialogue ; réponse tirée des arcs passés) | « J'en ai vu verdir d'autres. Les dieux changent. » **Des mondes avant celui-ci.** |
| **Asgard** | **Heimdall**, au bout du pont | **Le banquet des morts** : ils se battent le jour et se relèvent le soir (paroles, exploration) | « Nous avons mis les pierres. » **Les dieux d'abord.** |

- Trois récits, trois ordres, aucun ne tient avec les deux autres. Chacun a une preuve et une raison de mentir.
- **Écho de l'Hekla** : les morts d'Asgard se relèvent comme les gardiens reprennent leur poste. L'un d'eux s'en réjouit, un autre a cessé de compter.
- Les gardiens suivent la règle de l'Hekla et du Paradis : passage ouvert **pour toujours**, puis défi facultatif.

### Acte III — Le trône
Les trois témoignages entendus ouvrent la salle de **Hliðskjálf**. Quatre noms, un seul visage. Il ne départage pas les récits : « J'ai posé la question avant vous. Plusieurs fois. Sous plusieurs chapeaux. » Il indique le puits.

### Acte IV — Le puits d'Urd
- On trouve la baguette du village, celle de Milo, celle de la route. À la place du **départ**, une baguette **vierge**.
- « On ne l'a pas oubliée », dit Urd. « On n'a rien vu. » Aucune prédestination : le fait a eu lieu, personne ne l'a gravé.
- **Le choix** (§ 9), puis **la main de trop** (§ 10).

### Acte V — Retour
Aélis au pied de l'arbre, la gardienne à Uppsala, Maëlys à Lutècia (la liasse).

**Facultatives (prop.)**, ordre libre, sans effet sur la trame :
1. **Le messager du tronc** : porter les insultes de Ratatosk de la cime à la racine. On peut les adoucir. Personne ne lui en saura gré.
2. **Ce que ronge le serpent** : Níðhöggr, à la racine. Combat facultatif. Le chasser une heure, c'est tout.
3. **La marchande de sorts** : à Uppsala, une fausse Norne vend des baguettes gravées. Elles tombent juste une fois sur deux.
4. **Celui qu'on pleure** : à Hel, Baldr refuse qu'on plaide encore pour son retour.

## 8. Aélis passe la porte

- « Il faut que quelqu'un reste dehors. » Cette fois, elle a laissé sa caisse à la gardienne, avec une adresse.
- Elle s'arrête au pied de l'arbre : au-delà, ses instruments ne mesurent plus rien qu'elle sache nommer.
- **Ce qui la contredit** : au pied de l'arbre, elle lit **les mêmes valeurs qu'à Uppsala**. Selon ses instruments, ils n'ont pas bougé. Elle croyait les demeures ailleurs, et leurs maîtres partis.
- Elle recommence neuf fois. À la fin, elle ne note pas le chiffre, elle le raconte.
- Confiance, jamais ambiguïté. Elle vouvoie.

## 9. Le choix définitif

Inscrit sur le personnage, sans retour, aucune voie n'est « bonne ».

| Choix | Ce qu'il signifie | Tout de suite | Au rang S+ |
|---|---|---|---|
| **Graver** | Mon histoire a un auteur : moi. | On choisit une ligne parmi trois, propres à la **raison de départ**. Skuld la range avec les autres : elle se lira. | Quelqu'un d'autre a pu la lire. Elle a pu être **continuée**. |
| **Laisser vierge** | Personne ne l'écrit, pas même moi. | La baguette reste lisse. Urd : « Il faudra vous en souvenir vous-même. » | Une place vide se remarque. On est introuvable là où tout est inscrit, et sans preuve à montrer. |

- Les **faits vécus** ne changent dans aucun cas.
- **Échos** : Métatron n'a pas de ligne au livre de Pierre ; sans ligne ici, l'aventurier lui ressemble. Avec une ligne, il a fait ce que Métatron n'a jamais osé.
- **Moteur** : deux quêtes exclusives et un objet, comme *sceller* / *refuser* au Paradis. Pas de texte libre.

## 10. La main de trop

- Trois écritures sur le bois, une par Norne. Sous les plus vieilles entailles, une **quatrième**, serrée, angulaire.
- « Pas de nous. » Skuld continue d'arroser. « C'était là quand on a commencé. »
- L'aventurier reconnaît les signes : l'ossuaire, Jumièges, l'arche, le mur rouge, selon ce qu'il a vu.
- **Trois théories, aucune tranchée** :
  - Aélis : les Veilleurs sont venus ici ;
  - Maëlys : ils n'ont rien inventé, ils ont **recopié** ;
  - la gardienne : les Nornes mentent, et la quatrième sœur a un nom qu'on ne dit pas.
- **Ouverture du S+** : si les Nornes ont trouvé le bois déjà entamé, quelqu'un gravait avant celles qui gravent.
- ⚠️ Pas de fragment des Archives akashiques ici : on **voit** une trace, on ne la consulte pas. Les fragments restent au S+.

## 11. Règles de cohérence

- **Mystère** : ni l'ordre des dieux et des mondes, ni la quatrième main, ni l'identité de l'arbre ne sont tranchés.
- **Aucune guerre** : les géants et les Ases ne sont pas deux camps à rejoindre. La fin annoncée se raconte, elle n'a pas lieu.
- **Milo et Élise** ne sont pas à Hel. Ils ont déjà eu les Limbes ; Móðguðr ne les a pas vus passer.
- **Le grand blót** (canon : neuf de chaque espèce) ne montre aucun sacrifice d'Anthrope.
- Joueur au neutre et au « vous », persistance personnelle, aucune date terrestre.

## 12. Production

**Mécaniques** : tout existe (barrières, salles gardées, énigmes, `apport`, conditions `quete_reussie`, `intro_raison`, `event`). Aucun moteur neuf.

**Déjà en base** : `espece:hrimthurs`, `espece:troll`, `espece:draugr`, `espece:loup_geant` pour les zones ; `item:Rameau_du_Frene_d_Yggdrasil` (« trois fileuses »), récompense naturelle à étudier.

**Dans le jeu** (choix de production, 22/12) :
- le témoignage de Hel se prouve par le **clou du pont** que donne Móðguðr, celui de Jötunheim par la joute, celui d'Asgard en y étant ; `enigme:les_trois_recits` (association, cour d'Asgard) les met face à face et ouvre Hliðskjálf ;
- le vieil homme quitte les trois branches une fois le trône vu ;
- **le copeau** de Verdandi, donné après le choix et redonné s'il se perd, est la preuve rapportée à Aélis (1 600 XP) ;
- la ligne gravée n'est **pas** mémorisée, seulement le fait d'avoir gravé (à savoir pour le S+) ;
- `event:uppsala_grand_blot` : 21 mars, neuf jours, tous les neuf ans ;
- la fausse Norne s'appelle **Huld** (jet de Chance, une fois sur deux) ; Ratatosk paie d'un rameau du frêne et de 300 XP.

**À créer** :
- espèces : Þrymr, Garm, Heimdall, Níðhöggr (êtres uniques) ;
- **Uppsala** : la cité, une dizaine de lieux, le donjon des tertres ;
- lien Nidaros → Scandinavie méridionale : fait avec le lot 2 des artisans (`dev/gen_nidaros.py`, cité en (35-37, 6-7)). Uppsala posée en (55-56, 19-21) (`dev/gen_uppsala.py`) ;
- cinq espaces : pied de l'arbre, Jötunheim, Hel, Asgard, puits d'Urd ; quatre cartes de combat (Níðhöggr compris).

**Images** : `dev/gen_images_yggdrasil.py`, 34 images générées et validées le 22/12 (trois lots, ≈ 0,90 €) ; écartées gardées dans `dev/batch/yggdrasil/echecs/`. Le vieil homme a l'œil manquant à droite de l'image sur ses cinq portraits. Une carte de combat refaite exige de relever sa grille.

**Réglages** : trois gardiens au **grade 6** (l'ordre est libre, donc même niveau) ; XP de quête 1 600 au récit final, comme au Paradis.

**Ordre des lots** : 1. cité d'Uppsala · 2. arc et ajouts au Paradis (`dev/gen_quetes_d_yggdrasil.py`, un seul fichier) · 3. images en lot Gemini, coût annoncé avant.

## 13. Restent à l'Auteur

- Rien : import, puis essai au banc 🧪.

## 14. Continuité

| Décision passée | Où elle pèse ici |
|---|---|
| Échidna, parole ou combat | Question de Gangleri ; réponse à Móðguðr |
| Épreuve de l'Hekla, chasse ou ruse | Question de Gagnráðr |
| Issue du Cocyte, scellée ou refusée | Question de Vegtam ; Odin sur le trône |
| Raison de départ (`intro.raison`) | La baguette vierge et les trois lignes à graver |
| Traces hénochiennes reconnues | La main de trop |

| Décision neuve | Conséquence immédiate | Différée |
|---|---|---|
| Offrande (laquelle des trois), ou passage pendant le blót | Objet perdu ou gardé | La gardienne s'en souvient |
| Graver ou laisser vierge | Quête au carnet ; Nornes, Odin, Aélis | S+ (§ 9) |

## 15. Validation

- **Raison de venir** : la question la plus personnelle de la trame y a enfin une adresse.
- **Quelque chose à faire** : offrande, trois gardiens, une joute, un pont, un choix ; l'ordre appartient au joueur, contrairement à l'Hekla et au Paradis.
- **Le monde compris autrement après** : un souverain présent ne suffit pas, et celles qui gravent ont été précédées.
- **Risque principal** : un catalogue de figures nordiques. Garde-fou : chaque figure porte **un** témoignage ou **une** épreuve, sinon elle sort.

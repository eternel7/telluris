# Conception — Lu Ban et le Bagage

- **Créée :** 23/12/2026. **Statut :** décidé par l'Auteur (trois questionnaires, 23/12/2026) ; écrit, à importer (`jsons/bagage_a_importer.json`, `dev/gen_bagage.py`). Images faites.
- **Sources :** `docs/a trier/introduire-le-bagage-dans-telluris.md`, `docs/a trier/artisans-mythiques-telluris.md`.
- **Récit :** `docs/lore/monde/20261222_artisans_mythiques.md` § Le pays de Lu.

## 1. Décidé (Auteur, 23/12/2026)

| Sujet | Décision |
|---|---|
| Matière | **poirier savant**, sous ce nom (pas de « Poirier des Profondeurs ») |
| Hommage | évident : allusions fortes en jeu, dédicace à Terry Pratchett dans les mentions du site ; ses personnages ne sont pas nommés |
| Lu Ban | au **Shandong** seulement (*La Maison des Mille Mécanismes*) ; le mont Qingcheng est écarté |
| Nature | un **compagnon qui porte**, bâti sur les montures |
| Rareté | **un par personnage** ; ni vendu, ni donné, ni transmis |
| Fabrication | poirier savant + ferrures de Brokkr et Sindri + charnières des fils d'Ivaldi |
| Défaite | il **se ferme**, contenu inaccessible, puis revient (heures réelles) ; jamais perdu |
| Villard | il en rêve, donne la première piste, et a sa scène quand on revient avec le Bagage |
| Capacité | **2 500 kg**, fixe |
| Durée de fermeture | **1 heure réelle** (`BAGAGE_FERMETURE_H`) |
| Familles de Lu Ban | **tout ce qui est en bois**, arcs et boucliers compris (partagés avec Luchta) |
| Traditions vivantes | on rencontre **la divinité elle-même**, pas un gardien ni un élève |
| Pékin | relié à **Tokyo** (portail) et à la **Chine du Nord** (quatre portes) |
| GNU | gravé près de la serrure, et là seulement ; pas d'en-tête HTTP |
| Ordre | tout le lot **avant** l'Irlande |

## 2. Ce que les deux documents changent aux artisans

- **Gardé** : l'artisan ne vend pas, une épreuve puis une offrande ; l'ouvrage qui passe d'un artisan à l'autre (§ 11.5), pour le Bagage d'abord.
- **Ajouté** : l'**œuvre unique**, une fois par personnage, par une quête. Le comptoir ordinaire ne fabrique toujours rien de neuf.
- **Écarté, car décidé autrement le 22/12** : Brokkr et Sindri en Norvège, le portail lunaire, le portail de la cascade gelée.
- **Écarté** (Auteur, 23/12) : la règle du § 14 du document (un gardien ou un élève à la place de la divinité pour une tradition vivante).
- La liste d'artisans répète pour l'essentiel celle déjà archivée (`docs/archives/lore/monde/20261222_artisans_mythiques.md`) : l'archiver telle quelle après validation.

## 3. Pourquoi Lu Ban

Trois traditions chinoises font le travail, sans rien inventer d'essentiel :

- **La voiture de bois** de Lu Ban partit avec sa mère et ne revint jamais. Le Bagage est sa réponse : une chose de bois qui **suit**.
- **Kong Rong**, enfant du pays de Lu, prit la plus petite poire et laissa les autres à ses frères. C'est l'épreuve.
- **Nüwa** coupa les pattes d'une tortue géante pour soutenir le ciel. C'est la gravure sous le couvercle.

L'hommage tombe juste : chez Pratchett aussi, le Bagage vient d'un empire d'Orient.

## 4. Les signes de l'hommage

| Signe | Où |
|---|---|
| « le Bagage », « poirier savant », des centaines de petites jambes | partout |
| Une tortue portant quatre éléphants qui portent un disque, gravés sous le couvercle | description du Bagage |
| Un étranger à quatre yeux, qui payait en or et trouvait tout pittoresque | Villard, rumeurs |
| Un mage qui court, le mot écrit sur son chapeau, mal écrit | Villard, rumeurs |
| Il rend le linge propre, plié, sentant la lavande | réaction du Bagage |
| « GNU » gravé près de la serrure, | dame Yun, description |
| « À Terry Pratchett (1948-2015), qui a fait marcher un coffre. » | mentions du site |
| *Ce que j'ai fait de mes vacances*, carnet d'un étranger ravi de tout | livre de scriptorium |

Aucune phrase des romans n'est reprise.

## 5. Villard de Honnecourt — répliques

Entrées : un choix de plus dans `legendes` et dans `art_02`, « Et un coffre qui marcherait tout seul ? ».

**`bagage_01`**
> Le compas s'arrête au milieu du cercle. « Qui vous a parlé de lui ? » Villard regarde par-dessus son épaule, puis ouvre son carnet à la dernière page. Un coffre, dessiné vingt fois. Dessous, des jambes. Des centaines de petites jambes. « Le Bagage. »

- « Il existe ? » → `bagage_02`

**`bagage_02`**
> « Du poirier savant. Un bois qui réfléchit. Ou qui boude, ça dépend du conteur. Il suit son maître partout, il garde ce qu'on lui confie, et il mange ce qui l'agace. » Il tapote une de ses besaces. « Rien de vivant dans mes sacs, je vous l'ai dit. Lui, c'est le sac qui est vivant. »

- « Vous aimeriez le voir. » → `bagage_03`
- « D'où vient-il ? » → `bagage_04`

**`bagage_03`**
> Il pose la main à plat sur le dessin, à la place du couvercle. « Le voir. Compter les jambes. Le toucher, là. Prendre une mesure, une seule, avec ce compas. » La main reste où elle est. « S'il veut bien. »

- « D'où vient-il ? » → `bagage_04`

**`bagage_04`** (ouvre la piste)
> « Un aubergiste jurait l'avoir servi. Enfin, son maître. Un étranger à quatre yeux, qui payait en or et trouvait tout pittoresque, même l'incendie. Un mage courait devant, avec le mot écrit sur son chapeau. Mal écrit. » Villard referme le carnet. « Le coffre venait d'Orient. Au pays de Lu, les charpentiers saluent leur équerre en disant un nom. Lu Ban. Si vous y allez… » Il ne finit pas sa phrase.

**`bagage_retour_01`** (le Bagage suit le joueur)
> Le compas tombe. Villard ne le ramasse pas. Le Bagage s'est planté au milieu de la Cour, couvercle clos. Le nain s'agenouille, tend la main, s'arrête à un doigt du bois. Le couvercle s'entrouvre. Il y a des dents. Villard ne recule pas. Le Bagage avance d'un pas. De beaucoup de pas.

- (Laisser faire.) → `bagage_retour_02`

**`bagage_retour_02`**
> La paume se pose. Personne ne parle, sous les arches. Puis Villard mesure. « Trois pieds. » Il recommence. « Quatre. » Il recommence encore, et ses épaules se mettent à trembler. Il rit. Il referme le carnet sans avoir noté un chiffre. « Mon compas ? » Le Bagage mâche.

**`bagage_retour_03`** (visite suivante, une seule fois)
> Le compas est sur l'établi, astiqué, posé sur un mouchoir plié qui sent la lavande. Villard n'y a pas touché. « Il n'était pas à moi, ce mouchoir. »

## 6. Les quêtes

1. **La piste.** Villard ; Odile, servante au Lion d'Or (Lutècia) ; Halvard, calfat à Nidaros ; un livre des scriptoriums de France ; 🔎. Chacun ne donne qu'un morceau.
2. **La route.** Pékin par la route ou par Tokyo, puis le verger, case [60, 27] de la *Chine du Nord*, et l'atelier au fond.
3. **« La plus petite poire »** (Lu Ban, rang B) : une branche, que l'arbre donne. Rong tend le plateau : la plus grosse, la plus belle ou une mauvaise raison, l'arbre se tait et l'on recommence sans rien perdre. Réussie, elle ouvre le comptoir de Lu Ban.
4. **« Ce qui suit »** (dame Yun, rang B) : gabarit de papier → ferrures chez Brokkr → charnières chez le puîné d'Ivaldi → retour chez dame Yun. Chaque atelier exige sa propre épreuve ; chacun veut savoir ce que l'autre a demandé. Un gabarit perdu se redemande.
5. **L'assemblage.** Lu Ban travaille porte fermée. On entend raboter, puis quelque chose qui trottine. Le coffre l'ignore et s'arrête devant le joueur.
6. **Le retour chez Villard**, facultatif : la scène, puis un croquis raté en souvenir (`don` `une_fois`, qui marque la scène comme vue).

L'épreuve des deux frères demande une braise prise au rang B : la quête a un **rang B de fait**.

## 7. Mise en jeu

Doc `monture:*` d'espèce `espece:bagage` ; règles dans `utils/montures.py` § Le Bagage, détail dans la compétence `telluris-recrutement`.

- **Hors du lot** : absorption d'un adversaire et riposte, entretien au mana, jalousie, humeurs.
- **Provisoire, à recaler dans l'éditeur** : les quatre portes de Pékin, le seuil de Pékin [65, 27] et celui de Tokyo [30, 14].
- **Effet de bord voulu** : reliée à son pays, la guilde de Pékin peut proposer des quêtes en *Chine du Nord* dès que ce pays a des rencontres ; le portail Tokyo ↔ Pékin entre au tableau de Notre-Dame.
- **Images** : `dev/gen_images_bagage.py`, huit images faites le 23/12. Le Bagage est détouré avec `dev/detourer_image.py --dur 26 --doux 46` : les seuils par défaut mordent sur le bois.

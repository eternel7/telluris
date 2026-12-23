# Conception — Lu Ban et le Bagage

- **Créée :** 23/12/2026. **Statut :** cadre décidé par l'Auteur (deux questionnaires) ; ce qui est marqué *(proposé)* reste à valider. Rien en jeu.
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
| Ordre | tout le lot **avant** l'Irlande |

## 2. Ce que les deux documents changent aux artisans

- **Gardé** : l'artisan ne vend pas, une épreuve puis une offrande ; l'ouvrage qui passe d'un artisan à l'autre (§ 11.5), pour le Bagage d'abord.
- **Ajouté** : l'**œuvre unique**, une fois par personnage, par une quête. Le comptoir ordinaire ne fabrique toujours rien de neuf.
- **Écarté, car décidé autrement le 22/12** : Brokkr et Sindri en Norvège, le portail lunaire, le portail de la cascade gelée.
- **Règle à ajouter** *(proposé, § 14 du document)* : pour une tradition vivante (yoruba, hindoue, māorie, diné), l'artisan rencontré est un gardien ou un élève, jamais la divinité derrière un comptoir.
- **Familles de Lu Ban** *(proposé)* : arbalètes, armes d'hast et bâtons. Arcs et boucliers restent à Luchta.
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
| « GNU » gravé près de la serrure, que nul ne sait lire *(proposé)* | description |
| « À Terry Pratchett (1948-2015), qui a fait marcher un coffre. » *(texte proposé)* | mentions du site |
| En-tête HTTP `X-Clacks-Overhead: GNU Terry Pratchett` *(proposé)* | serveur |

Aucune phrase des romans n'est reprise.

## 5. Villard de Honnecourt — répliques proposées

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

## 6. La quête — « Ce qui suit » *(proposé)*

1. **La piste.** Villard, ou une rumeur : tavernes, livre de scriptorium, 🔎 Se renseigner. Chacune ne donne qu'un morceau.
2. **La route.** Le Shandong est sur la carte *Chine du Nord*, vers la case [60, 27], au pied du mont Tai.
3. **L'épreuve — « La plus petite poire ».** Dans le verger, un plateau de poires. Prendre la plus grosse, ou la plus belle : l'arbre se tait, on recommence sans rien perdre. Prendre la plus petite : une branche tombe.
4. **L'ouvrage.** Ferrures chez Brokkr et Sindri, charnières chez les fils d'Ivaldi, leurs deux épreuves réussies. Chacun veut savoir ce que l'autre a demandé.
5. **L'assemblage.** Lu Ban travaille seul, porte fermée. On entend raboter, puis quelque chose qui trottine.
6. **Le choix.** Le coffre fait le tour de la pièce, ignore Lu Ban, et s'arrête devant le joueur.
7. **Le retour à Lutècia**, facultatif : la scène de Villard.

L'épreuve des deux frères demande une braise prise au rang B : la quête a donc un **rang B de fait**.

## 7. Mise en jeu

Le Bagage est un doc `monture:*` d'espèce `espece:bagage`, avec ces exceptions :

| Point | Règle | Où |
|---|---|---|
| Obtention | récompense de quête, jamais à l'étable ; trace sur le personnage | `quetes.appliquer_recompenses`, `montures` |
| Plafond | ne compte pas dans `MONTURE_GROUPE_MAX` | `montures.peut_acquerir` |
| Capacité | fixe en kg, sans rapport avec sa Force | `montures.charge_max_monture` |
| Contenants magiques | il les refuse (règle de Villard) | ajout et transfert d'objets |
| Relâcher, écurie | refusés : il revient | `montures.relacher`, `proprietes` |
| Défaite | `statut: ferme` et date de réouverture, au lieu de `tuer` | fin de combat |
| Sac fermé | rien n'entre ni ne sort ; il suit toujours | sacs du groupe, remises, ventes |
| Harnachement | aucun | `montures.slot_admis` |

- **Absorption d'un adversaire et riposte** : hors du premier lot. Dans les répliques et la description seulement.
- **Entretien au mana, jalousie, humeurs** : écartés du premier lot ; quelques réactions écrites, tirées à l'entrée d'un lieu.
- **Ferrures et charnières** : service `apport` des deux ateliers, pas leur comptoir, qui exige une pièce apportée.

**Constat (dump du 23/12, 08:21)** : *Chine du Nord* se rejoint déjà par la route depuis Lutècia, par les steppes et la Mongolie. En revanche `lieu:pekin` n'a **aucun accès** : ni le portail de Tokyo prévu par le lore, ni une porte vers *Chine du Nord*. Le poser raccourcirait beaucoup le voyage.

**Lots** : (1) Villard, la rumeur, la dédicace ; (2) atelier, verger, épreuve, moteur, quête ; (3) images, après accord sur le coût.

## 8. À trancher

- Capacité : **500 kg** *(proposé)*, comme le sac de Manannán, sous le Coffre de retrait (1 000 kg), pour ne pas rendre les copies inutiles.
- Durée de fermeture : **6 heures réelles** *(proposé)*.
- Relier Pékin à Tokyo et à *Chine du Nord* dans ce lot : **oui** *(proposé)*.
- Familles de Lu Ban et règle des traditions vivantes (§ 2).
- « GNU » gravé et en-tête HTTP (§ 4).

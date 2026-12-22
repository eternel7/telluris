# Les artisans de légende en jeu — règles et premier lot

- **Rédigé le :** 22/12/2026, avec le récit [Les artisans mythiques](../monde/20261222_artisans_mythiques.md).
- **Statut :** **décidé** par l'Auteur (22/12/2026, questionnaires), sauf les passages `?{…}?`, proposés. Rien n'est encore en jeu.

## 1. Les règles

- Un artisan de légende intervient sur **tout objet apporté de sa famille**, même sans recette : dépouilles de gardiens, dons de personnages.
- Les limites de fabrication restent celles de tous les ateliers : trois matières par pièce, une par famille de matières, une seule issue d'un monstre.
- **Une épreuve**, réussie une fois pour toutes, ouvre l'atelier. Aucun rang n'est exigé.
- **Une offrande par pièce** : une dépouille ou une matière au moins aussi rare que l'objet confié, au choix du joueur ; elle est consommée et n'apporte rien à l'objet.
- **Le joueur apporte les matières** ; un artisan peut avoir une petite réserve à lui, qu'il facture.
- ?{Un objet marqué `non_personnalisable` le reste chez eux (massue et tunique du géant du Mont-Saint-Michel).}?

## 2. L'ordre des lots

| Lot | Artisans | Où | À créer |
|---|---|---|---|
| 1 | Brokkr et Sindri | Islande, Dimmuborgir et le Krafla | moteur, deux lieux, épreuve, rumeurs |
| 2 | les fils d'Ivaldi | Norvège, par Nidaros | la cité de Nidaros (seul son sanctuaire-portail existe, sans sortie à pied), la cascade gelée |
| 3 | Goibniu, Luchta, Credne | Irlande | une traversée vers l'île (dessinée sur la carte de l'Angleterre), trois ateliers |

## 3. Lot 1 — La Forge des Deux Frères

- **Lieux** : Dimmuborgir, au nord-est d'Akureyri, près de Mývatn ; la forge, dessous, sous le Krafla.
- **Objets** : toutes les armes, fouets compris, et les armures de métal.
- **Réserve** : ?{fer et acier d'Islande seulement.}?

### L'épreuve — « Tenir le soufflet »

1. Le feu baisse. Brokkr demande une **braise de Muspell**, prise sur une salamandre de braise ou un fils de Muspell.
2. Au retour, le joueur tient le soufflet pendant que Sindri forge. Une mouche se pose sur sa main, puis son cou, puis sa paupière. La chasser gâche la pièce : on recommence, sans autre perte. Ne pas bouger réussit.

**Point ouvert** : ces créatures ne vivent que dans *Les braises de Muspell*, derrière la porte du Nord de Reykjavik, où l'on n'entre qu'au **rang B**, avec un mandat de Hallveig. L'épreuve aurait donc un rang de fait. ?{Mettre aussi une salamandre de braise dans les galeries du Krafla, sur le chemin de la forge : l'épreuve se joue alors sur place, sans rang.}?

### Les rumeurs

Canaux décidés : clients des tavernes, artisans de Reykjavik, un livre, 🔎 Se renseigner. Chacun ne donne qu'un morceau de la piste.

- ?{Un client neuf, *Au Long Navire de la Baie* : un marteau sous la lave, près de Mývatn, les nuits sans vent.}?
- ?{Þórir, à *La Halte des Fumées* : ses cousins du nord laissent du fer devant une grotte et retrouvent leurs outils réparés.}?
- ?{L'arsenal, l'armurerie et la manufacture du cuir de Reykjavik : ils rendent la pièce et parlent de deux frères.}?
- ?{Un livre au scriptorium : le pari de Loki, la mouche, le manche trop court. C'est l'indice de l'épreuve.}?
- ?{🔎 Se renseigner, selon le jet : le nord de l'île, la région de Mývatn, Dimmuborgir.}?

### Les images

Prompts écrits et coût annoncé d'abord ; aucun lot Gemini sans l'accord de l'Auteur. Le contenu peut être livré avant elles.

## 4. Le moteur

- La base existe : pièce apportée et retouche (`commande.exemplaires_base`, `routers/commande._resoudre`). Verrou à lever : l'objet doit figurer au catalogue du lieu (`commande.catalogue_commandable`).
- Un bloc `artisan_legende` sur le lieu : familles, quête d'épreuve, réserve. Son catalogue est fait des pièces **portées par le groupe** qui entrent dans sa famille ; la pièce apportée est obligatoire.
- Offrande contrôlée au devis, retirée au paiement avec les autres matières.
- 🔎 : un sujet « artisan de légende ».

## 🗂 Échanges de travail

- **Constat (dump du 22/12/2026)** : 12 armes et armures façonnables n'ont aucune recette, dont les trois fouets des Furies ; la liste est dans `docs/roadmap.md` § 6 bis.
- **Hors du lot 1** : deux de ces douze objets, les Bracelets de terre d'Antée (tissu) et l'Écaille de mue impériale (portée au cou), n'entrent pas dans la famille des deux frères.
- **Liste complète des artisans** : `docs/archives/lore/monde/20261222_artisans_mythiques.md`.

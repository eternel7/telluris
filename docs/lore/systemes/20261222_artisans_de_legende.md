# Les artisans de légende en jeu — règles et premier lot

- **Rédigé le :** 22/12/2026, avec le récit [Les artisans mythiques](../monde/20261222_artisans_mythiques.md).
- **Statut :** **décidé** par l'Auteur (22/12/2026, questionnaires), sauf les passages `?{…}?`, proposés. Lot 1 écrit (moteur et contenu), à importer.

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
- **Réserve** : ?{fer et acier seulement.}?

### L'épreuve — « Tenir le soufflet »

1. Le feu baisse. Brokkr demande une **braise de Muspell**, prise sur une salamandre de braise ou un fils de Muspell.
2. Au retour, le joueur tient le soufflet pendant que Sindri forge. Une mouche se pose sur sa main, puis son cou, puis sa paupière. La chasser gâche la pièce : on recommence, sans autre perte. Ne pas bouger réussit.

**Décidé** (Auteur, 22/12/2026) : ces créatures ne vivent que dans *Les braises de Muspell*, derrière la porte du Nord de Reykjavik, où l'on n'entre qu'au **rang B**. L'épreuve a donc un rang de fait, et on le garde.

### Les rumeurs

Canaux décidés : clients des tavernes, artisans de Reykjavik, un livre, 🔎 Se renseigner. Chacun ne donne qu'un morceau de la piste.

- **Hrafnhildr**, qui gratte le soufre, à *La Halte des Fumées* : le marteau sous la lave de Mývatn, les nuits sans vent.
- **Eyvindr**, baleinier, *Au Long Navire de la Baie* : son harpon repris, l'offrande brûlée pour rien, le soufflet.
- **Yrsa** (l'arsenal) : ils prennent ce qu'elle ne saurait pas refaire. **Dólgr** (l'armurerie) : il leur faut le feu de derrière la porte du Nord. **Salgerðr** (le cuir) : ni cuir ni étoffe, et ne pas s'essuyer.
- *Le Manche trop court*, livre des scriptoriums d'Islande : le pari de Loki et la mouche. C'est l'indice de l'épreuve.
- 🔎 Se renseigner, selon le jet : le nord de l'île, la région de Mývatn, Dimmuborgir.

### Les images

Prompts écrits et coût annoncé d'abord ; aucun lot Gemini sans l'accord de l'Auteur. Le contenu peut être livré avant elles.

## 4. Le moteur

- `utils/artisans_legende.py` ; circuit : pièce apportée et retouche (`routers/commande._resoudre`). Détail : compétence `telluris-economie`.
- Un bloc `artisan_legende` sur le lieu : familles, quête d'épreuve, réserve. Son catalogue est fait des pièces **portées par le groupe** qui entrent dans sa famille ; la pièce apportée est obligatoire.
- Offrande contrôlée au devis, retirée au paiement avec les autres matières.
- 🔎 : un sujet « artisan de légende ».

## 🗂 Échanges de travail

- **Constat (dump du 22/12/2026)** : 12 armes et armures façonnables n'ont aucune recette, dont les trois fouets des Furies ; la liste est dans `docs/roadmap.md` § 6 bis.
- **Hors du lot 1** : deux de ces douze objets, les Bracelets de terre d'Antée (tissu) et l'Écaille de mue impériale (portée au cou), n'entrent pas dans la famille des deux frères.
- **Liste complète des artisans** : `docs/archives/lore/monde/20261222_artisans_mythiques.md`.

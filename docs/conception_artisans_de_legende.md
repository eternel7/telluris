# Artisans de légende — cadrage

Source des noms : `docs/a trier/artisans-mythiques-de-telluris.md` (propositions ChatGPT remises par l'Auteur, 22/12/2026).
**A** = décidé par l'Auteur (22/12) · **H** = hypothèse de travail, question restée sans réponse · **P** = proposition.

## 1. Principe

- **A** Il intervient sur tout objet apporté de SA famille, **même sans recette** (dépouilles de gardiens, dons de PNJ).
- **A** Mêmes limites de fabrication que partout : trois matières, une par famille, une seule issue d'un monstre.
- **A** Une **épreuve** (quête) une fois pour toutes, puis une **offrande** rare à chaque pièce.
- **A** Le joueur apporte les matières ; certains artisans vendent une petite réserve à eux.
- **P** Un objet `non_personnalisable` le reste (massue et tunique du géant du Mont-Saint-Michel).

## 2. Les lots

| Lot | Artisans | Lieu | À créer |
|---|---|---|---|
| 1 | **Brokkr et Sindri** | **Islande** (**A** : au moins un artisan sur l'île, pour ses volcans ; **H** : ces deux-là, que la liste mettait en Norvège) | moteur, atelier, épreuve, rumeurs |
| 2 | **Les fils d'Ivaldi** | **Norvège**, par **Nidaros** | la cité de Nidaros, sa sortie vers la carte, la cascade gelée |
| 3 | **Goibniu, Luchta, Credne** | **Irlande** | une traversée vers l'île, trois ateliers |

Nidaros (Trondheim) est sur la côte de Norvège, pas sur une île. En jeu, seul son sanctuaire-portail existe
(`lieu:sanctuaire_portail_de_nidaros`), entre Reykjavik et Bruges ; on n'en sort pas à pied.

## 3. Lot 1 — La Forge des Deux Frères

- **Lieu (H)** : sous le volcan **Krafla**, au nord-est d'Akureyri, par **Dimmuborgir**, les « châteaux noirs » de lave près de
  Mývatn. Deux lieux : Dimmuborgir (extérieur, l'entrée), puis la forge. Case de la carte à fixer sur l'image.
- **Famille (H)** : **toutes les armes**, fouets compris, et les **armures de métal**. Sans cela, les fouets des Furies, à
  l'origine de la demande, attendraient Arachné. Les bijoux, le bois et les bâtons iront aux fils d'Ivaldi, le tissu et le
  cuir à un artisan ultérieur.
- **Personnages (P)** : deux nains. **Sindri** parle peu et regarde le métal ; **Brokkr** tient le soufflet, parle pour deux et
  garde une paupière fendue, souvenir de la mouche qui le piqua pendant qu'on forgeait le marteau de Thor. Depuis, le
  manche est trop court, et il ne faut pas en parler.
- **Offrande (H)** : une dépouille ou une matière **au moins aussi rare que l'objet confié** ; elle est consommée et n'apporte
  rien à l'objet.
- **Réserve (P)** : fer et acier d'Islande seulement, facturés.

### L'épreuve (P) — « Tenir le soufflet »

1. Le feu de la forge baisse. Brokkr demande une **braise de Muspell**, à prendre sur une salamandre de braise ou un fils de
   Muspell, derrière la porte du Nord de Reykjavik (donjon existant).
2. Au retour, il faut tenir le soufflet pendant que Sindri forge. Une mouche se pose sur la main, puis sur le cou, puis sur la
   paupière. La chasser gâche la pièce : on recommence, sans rien perdre d'autre. Ne pas bouger réussit.
3. Conclusion : « Vous avez tenu mieux que lui. » L'atelier s'ouvre.

Rang visé : **A**, celui des dépouilles de l'Hekla.

### Les rumeurs (A pour les canaux, P pour le contenu)

Chacun ne donne qu'un morceau de la piste.

| Qui | Ce qu'il apporte |
|---|---|
| Un client d'*Au Long Navire de la Baie* (personnage neuf) | des coups de marteau sous la lave, près de Mývatn, les nuits sans vent |
| Þórir, à *La Halte des Fumées* | ses cousins nains du nord laissent du fer devant une grotte et retrouvent leurs outils réparés |
| Arsenal, armurerie et manufacture du cuir de Reykjavik | « je ne sais pas travailler ça ; deux frères sauraient » |
| Un livre au scriptorium | le pari de Loki, la mouche, le manche trop court : l'indice de l'épreuve |
| 🔎 Se renseigner | selon le jet : le nord de l'île, la région de Mývatn, Dimmuborgir |

## 4. Moteur

- La base existe : pièce apportée et retouche (`commande.exemplaires_base`, `routers/commande._resoudre`). Un seul verrou :
  l'objet doit figurer au catalogue du lieu (`catalogue_commandable`).
- Bloc `artisan_legende` sur le lieu : familles, quête d'épreuve, réserve. Son catalogue = les pièces **portées par le groupe**
  qui entrent dans sa famille ; pièce apportée obligatoire, jamais de fabrication à neuf.
- L'offrande est contrôlée au devis et retirée au paiement, avec les autres matières.
- 🔎 : nouveau sujet « artisan de légende ».

## 5. À trancher

1. Les hypothèses **H** : Brokkr et Sindri en Islande, le lieu, la famille, l'offrande.
2. L'épreuve et son rang.
3. Images (deux lieux, trois portraits) : coût annoncé avant tout lot Gemini.

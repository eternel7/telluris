# Les fêtes en jeu — calendrier de Telluris et mise en place des fêtes des cités

- **Rédigé le :** 15/12/2026, avec le récit [Le calendrier des fêtes des Cités-États](../monde/20261215_calendrier_des_fetes.md).
- **Statut :** l'horloge, le nom des mois, le rythme des fêtes rares et les quatre familles d'effets sont **décidés** (Auteur, 15/12/2026, questionnaires). Le reste est une **proposition** de mise en place, notée `?{…}?`. Rien n'est en jeu.
- **Séance complète :** archivée dans `docs/archives/lore/monde/20261215_calendrier_des_fetes.md`.

## 1. L'horloge de l'année

- **[Technique] Une année de Telluris dure un mois réel** (Auteur). ?{Soit 30 jours réels : 12 mois de 30 jours de Telluris, un jour de Telluris = **2 heures réelles**, un mois = 60 heures (2,5 jours).}?
- **[Technique] Les mois portent leur nom réel**, de janvier à décembre, sans millésime (Auteur). Le 8 mai d'Orléans tombe donc une fois par mois réel, pendant 2 heures.
- **[Technique] Une seule horloge** pour tous, comme le reste du jeu : la date de Telluris se **calcule** depuis l'heure du serveur, rien n'est stocké ni avancé par un tick.
- ?{**Origine** : une variable de monde `CALENDRIER_ORIGINE` (instant UTC où commence le 1er janvier de l'an 1 de l'horloge) et `CALENDRIER_HEURES_PAR_JOUR` (défaut 2) ; les changer décale tout le calendrier, sans migration.}?
- ?{**Module pur** `utils/calendrier.py` : `date_telluris(maintenant)` → `{annee, mois, jour, heure}` ; `fetes_en_cours(cite, maintenant, fetes)` ; `prochaines_fetes(maintenant, fetes, n)`. L'heure du serveur est injectée (`maintenant_fn`), jamais lue dans le module : les tests fixent l'instant.}?

## 2. Le document d'une fête

?{Un doc `fete:<cite>_<nom>` par fête, contenu importé (préfixe classé dans `_CACHEABLE_PREFIXES`) :}?

```json
{
  "_id": "fete:venise_carnaval",
  "nom": "Carnaval de Venise",
  "cite": "lieu:venise",
  "lieux": ["lieu:venise"],
  "categorie": "carnaval",
  "debut": {"mois": 2, "jour": 1},
  "duree_jours": 20,
  "periode_annees": 1,
  "decalage_annees": 0,
  "ambiances": ["…", "…"],
  "pnj": ["pnj:…"],
  "musique": "…",
  "images": {"lieu:venise": ["towns/venise_carnaval.webp"]},
  "marchands": {"lieu:…": {"categories": ["…"], "remise_relation": 0.1}},
  "offres": ["quete:…"],
  "annonce": "Venise est masquée : le carnaval a commencé."
}
```

- `categorie` : une des quatorze du référentiel de l'Auteur (carnaval, moissons, tournoi, pèlerinage, foire, festival, curiosités, commémoration, vendanges, printemps, lumières, unions, animaux, solstice).
- **Fêtes rares** (Auteur : rythme en années de Telluris ; périodes et dates tranchées le 15/12/2026) : `periode_annees` + `decalage_annees` — Grande Procession, Grandes Panathénées, jeux de Daphné `4` · Aix `7` · grand blót d'Uppsala `9` · Feu nouveau de Teotihuacan `52` (≈ 4 ans réels) · Atlantis alternance 5 / 6 ?{(deux docs de période 11 décalés de 5)}?. Aix tous les 7 ans de Telluris = tous les 7 mois réels.
- **Dates** : toutes tranchées (Auteur, 15/12/2026), tableau du [récit](../monde/20261215_calendrier_des_fetes.md#l-annee-des-cites). ?{Un 31 n'existe pas dans un mois de 30 jours : aucune fête retenue n'en a besoin.}?
- Une fête qui chevauche deux années (Brumalia, Makahiki) se lit par `debut` + `duree_jours`, sans cas particulier.
- `lieux` : la cité et ses sous-lieux concernés (le Lendit = la plaine de Saint-Denis, la Cour de la merveille = Camelot). ?{Absent ⇒ la cité et tous les lieux dont elle est parente.}?

## 3. Les effets décidés

L'Auteur a retenu quatre familles d'effets pour le premier lot. Toutes sont lues **à la lecture** (règle 4 : aucune migration) et **paresseusement** (règle 5 : aucun tick).

### 3.1 Ambiance et PNJ

- ?{**Textes d'ambiance** tirés au hasard à l'entrée dans un lieu en fête, chacun autonome (règle d'écriture des textes tirés au hasard), écrits en montrant plutôt qu'en disant.}?
- ?{**PNJ de fête** ajoutés au tirage de présence : `pnj.poser_pnj_present` reçoit, en plus des PNJ du lieu, ceux de `fete.pnj` ; posés à l'ENTRÉE comme aujourd'hui (champ transitoire `pnj_present`, règle 6), donc un PNJ de fête rencontré reste jusqu'à la sortie même si la fête finit entre-temps.}?
- ?{**Musique** : `musique.musique_de_page` prend la musique de la fête avant celle du lieu (taverne et intro gardent leur priorité).}?
- ?{**Image** : `images_lieu.poser_image_tiree` tire dans `fete.images[lieu]` quand la fête est en cours (liste explicite, fichier absent écarté).}?

### 3.2 Marché de foire

- ?{Pendant une fête de `categorie` foire (Lendit, foire des changes…), des **marchands étrangers** sont présents : un étal temporaire dont le stock vient des recettes d'**autres régions** (`rules:regions`), relu dans `marche` et jamais recopié.}?
- ?{La **relation de lieu** baisse les prix comme d'habitude ; la foire ajoute une remise bornée (`remise_relation`) qui ne touche ni les plafonds ni les règles de prix (convention 3 : rien n'ouvre un plafond).}?
- ?{Les ventes faites pendant la foire suivent les mêmes règles de stock que le reste du marché ; l'étal disparaît à la fin de la fête et son stock invendu n'est pas conservé.}?

### 3.3 Quêtes et épreuves de fête

- ?{Des **offres écrites** propres à la fête (`fete.offres`) : concours de costumes, curiosité à apporter aux Arches, merveille à conter à Camelot, escorte de pèlerins vers Aix ou Chartres, épreuve du Grand Tournoi ou des Jeux du Colisée.}?
- ?{Une **condition `fete`** dans les conditions de choix de dialogue (`pnj.condition_ok`) et d'offre : `{"fete": "fete:venise_carnaval"}`, vraie si la fête est en cours. ⚠️ C'est un **nouvel opérateur de condition** : il demande l'accord de l'Auteur avant d'être écrit (CLAUDE.md, règle 13).}?
- ?{Les épreuves de combat (tournoi, Colisée) sont des combats ordinaires : la défaite relève à 1 PV, comme partout. Aucun PvP n'est créé par ce lot.}?
- ?{Une quête acceptée pendant la fête reste valable après elle (péremption ordinaire du tableau) ; seule l'**offre** disparaît à la fin de la fête.}?

### 3.4 Annonce et calendrier

- ?{**Annonce** : à l'entrée dans un lieu en fête, un toast `fete.annonce` (un seul par fête et par personnage, mémorisé sur le personnage le temps de la fête).}?
- ?{**Calendrier** dans le journal : la date de Telluris du jour et les **fêtes à venir** (les N prochaines, cité, mois, jour, nom), relu de `prochaines_fetes`, renvoyé dans le payload du journal (règle 10).}?

## 4. Ce que le lot de contenu apporterait

- ?{Un générateur `dev/gen_fetes.py` → `jsons/fetes_a_importer.json` : les docs `fete:*` des fêtes **retenues** par l'Auteur (les capitales, les rendez-vous inter-cités, les cités au bout des portes, les autres cités, plus Orléans, Babylone, Tyr déjà canon), avec leurs dates ; seulement celles dont la cité existe au dump (`lieu:*`), les autres attendent la cité.}?
- ?{Les PNJ de fête, les offres et les images au fil des lots suivants : une fête peut exister en jeu avec ses seuls textes d'ambiance et son annonce.}?

## 5. Tests prévus

- ?{`tests/test_calendrier.py` : date de Telluris à un instant fixé ; bornes de mois et d'année ; fête rare (Aix active une année sur sept) ; fête à cheval sur deux années ; aucun `random` non contrôlé.}?
- ?{Le tirage de présence et l'image tirée avec et sans fête en cours ; la condition `fete` si l'Auteur l'accepte.}?

## Ce qui reste à trancher

- La durée exacte de l'année (30 jours réels) et du jour de Telluris (2 h).
- Le nom et la forme du doc `fete:*`, l'ajout de la condition `fete`.
- L'ordre des cités à équiper en premier.

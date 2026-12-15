# Les fêtes en jeu — calendrier de Telluris et événements des cités

- **Rédigé le :** 15/12/2026, avec le récit [Le calendrier des fêtes des Cités-États](../monde/20261215_calendrier_des_fetes.md).
- **Statut :** **décidé** par l'Auteur (15/12/2026, questionnaires) : l'horloge, le nom des mois, le rythme des fêtes rares, le doc `event:*`, les sous-lieux ouverts par la fête, la condition `event` partout, les épreuves par services et énigmes, les récompenses, les annonces, les PNJ qui parlent des fêtes à venir. les étals étrangers, les routes plus sûres et les auberges pleines, le premier lot (la France), le banc 🧪 et la page `/admin/evenements`. Le détail d'écriture reste en `?{…}?`. Rien n'est en jeu.
- **Séance complète :** archivée dans `docs/archives/lore/monde/20261215_calendrier_des_fetes.md`.

## 1. L'horloge de l'année

- **[Technique] Une année de Telluris dure un mois réel** (Auteur). ?{Soit 30 jours réels : 12 mois de 30 jours de Telluris, un jour de Telluris = **2 heures réelles**, un mois = 60 heures (2,5 jours).}?
- **[Technique] Les mois portent leur nom réel**, de janvier à décembre, sans millésime (Auteur). Le 8 mai d'Orléans tombe donc une fois par mois réel, pendant 2 heures.
- **[Technique] Une seule horloge** pour tous : la date de Telluris se **calcule** depuis l'heure du serveur, rien n'est stocké ni avancé par un tick (convention 5).
- ?{**Origine** : variables de monde `CALENDRIER_ORIGINE` (instant UTC du 1er janvier de l'an 1) et `CALENDRIER_HEURES_PAR_JOUR` (défaut 2) ; les changer décale tout le calendrier, sans migration.}?
- ?{**Module pur** `utils/calendrier.py` : `date_telluris(maintenant)` → `{annee, mois, jour, heure}` ; `events_en_cours(lieu_id, maintenant, events)` ; `prochains_events(lieu_id, maintenant, events, horizon_jours)` ; `jours_avant(event, maintenant)`. L'heure est injectée (`maintenant_fn`), jamais lue dans le module : les tests fixent l'instant.}?

## 2. Le document d'un événement — `event:*`

Décidé (Auteur) : un document **générique** par événement, préfixe `event:` ; la périodicité n'est qu'un champ, si bien qu'un événement **ponctuel** (un débordement annoncé, une ambassade) pourra s'écrire plus tard avec le même moteur. ?{Préfixe classé dans `_CACHEABLE_PREFIXES` (contenu importé).}?

```json
{
  "_id": "event:lutecia_lendit",
  "nom": "Foire du Lendit",
  "categorie": "foire",
  "cite": "lieu:lutecia",
  "lieux": ["lieu:lutecia", "lieu:lendit_plaine"],
  "debut": {"mois": 6, "jour": 11},
  "duree_jours": 14,
  "recurrence": {"annees": 1, "decalage": 0},
  "annonce": "La plaine de Saint-Denis se couvre de loges : le Lendit est ouvert.",
  "rumeurs": ["…", "…"],
  "ambiances": ["…", "…"],
  "musique": "…",
  "images": {"lieu:lutecia": ["towns/lutecia_lendit.webp"]},
  "recompenses": {"relation": 1, "souvenir": "item:souvenir_lendit", "carnet": "…"}
}
```

- `categorie` : une des quatorze du référentiel (carnaval, moissons, tournoi, pèlerinage, foire, festival, curiosités, commémoration, vendanges, printemps, lumières, unions, animaux, solstice).
- `recurrence` : `annees` 1 par défaut ; **fêtes rares** au rythme des années de Telluris (Auteur) — Grande Procession, Grandes Panathénées, jeux de Daphné `4` · Aix `7` · grand blót `9` · Feu nouveau `52` (≈ 4 ans réels) · Atlantis 5 / 6 ?{(deux docs de récurrence 11, décalés de 5)}?. Absente ⇒ ?{événement ponctuel, avec `debut.annee`}?.
- **Dates** : toutes tranchées (Auteur), tableau du [récit](../monde/20261215_calendrier_des_fetes.md#l-annee-des-cites). Un événement à cheval sur deux années (Brumalia, Makahiki) se lit par `debut` + `duree_jours`.
- `lieux` : où l'événement est **en cours** — la cité, ses sous-lieux, et les lieux **ouverts par la fête** (§ 3).
- PNJ, offres et accès **ne sont pas** dans le doc `event:*` : ils vivent sur les docs de lieu et de PNJ, conditionnés par `event` (§ 4). Un seul sens de lecture, aucun doublon.

## 3. Les lieux de la fête

Décidé (Auteur) : la fête se manifeste par des **sous-lieux ouverts pendant la fête**, en plus de l'habillage de la cité.

- **Sous-lieux** : de vrais docs `lieu:*` (la plaine du Lendit, les lices de Camelot, l'arène du Colisée, la salle des Curiosités aux Arches, le parvis de Notre-Dame), reliés à la cité par une connexion ordinaire, fermés hors fête par une **barrière d'accès** `{"event": "event:lutecia_lendit"}` (`utils/acces.py`, vocabulaire existant des barrières). Éditeur de carte, connexions, présence des PNJ : rien de neuf.
- **Habillage de la cité** pendant la fête :
	- ?{**image** : `images_lieu.poser_image_tiree` tire dans `event.images[lieu]` quand l'événement est en cours (liste explicite, fichier absent écarté) ;}?
	- ?{**musique** : `musique.musique_de_page` prend `event.musique` avant celle du lieu (intro et taverne gardent la priorité) ;}?
	- ?{**ambiance** : un texte de `event.ambiances` tiré à l'entrée, chacun autonome, écrit en montrant plutôt qu'en disant.}?
- **Marché de foire** (Auteur) : les foires ouvrent des **étals étrangers**, sous-lieux marchands ouverts par la fête, tenus par des PNJ d'autres régions. ?{Leur catalogue se lit dans la portée de leur région d'origine (`marche.portees_lieu` sur un champ `portee_origine` de l'étal) au lieu de la portée locale.}? Prix et stock : règles ordinaires du marché ; le stock invendu repart avec l'étal.

## 4. La condition `event`

Décidé (Auteur) : nouvel opérateur de condition **`event`**, accepté **partout** — barrières de lieu et présence des PNJ (`acces.CONDITIONS_CONNUES`) **et** choix de dialogue (`pnj.condition_ok`). Les éditeurs (`/admin/dialogues`, formulaire de lieu) le reçoivent d'office par `acces.vocabulaire_conditions()`.

- ?{Forme : `{"event": {"id": "event:lutecia_lendit"}}` — vraie si l'événement est **en cours** dans un de ses `lieux`.}?
- ?{Sous-filtres : `attendu` (la négation, comme partout : « tant que l'événement n'est PAS en cours ») ; `dans_jours` (vrai si l'événement commence dans au plus N jours de Telluris : c'est ce qui fait parler un PNJ **avant** la fête).}?
- ?{Fail-closed comme le reste : id inconnu ou mal formé ⇒ faux, signalé par le linter des dialogues et par `conditions_invalides`.}?
- ⚠️ La condition est **autoritative à la lecture** (`entrees_pnj_actives`) : un PNJ de fête tiré à l'entrée disparaît si la fête se termine pendant qu'on est dans le lieu.

## 5. Les PNJ parlent des fêtes à venir

Décidé (Auteur) : les PNJ d'une cité **parlent des fêtes à venir dans leur ville**.

- ?{**Service `evenements`** sur un doc `pnj:*` (aubergistes, réceptionnistes de guilde, crieurs) : une réplique calculée par le serveur à partir des événements de la cité du PNJ qui commencent dans l'horizon `EVENT_HORIZON_JOURS` (variable de monde, défaut ?{10 jours de Telluris, soit 20 h réelles}?) ou qui sont en cours. Elle cite le nom de la fête, l'écart en jours (« dans trois jours », « demain », « en ce moment ») et une phrase tirée de `event.rumeurs`, écrite dans la voix d'un habitant.}?
- ?{**Répliques écrites** : pour une voix propre, un auteur écrit un choix de dialogue conditionné par `{"event": {"id": …, "dans_jours": 5}}` ; le service générique sert les autres PNJ.}?
- ?{Rien ne dit les jours en heures réelles dans la bouche d'un PNJ : le temps réel n'apparaît que dans l'interface (§ 7).}?

## 6. Les épreuves et les récompenses

Décidé (Auteur) : **services existants + énigmes**.

| Épreuve | Mécanisme |
|---|---|
| Curiosités des Arches, Cour de la merveille, Grande Procession | Service **apport** : rapporter un objet ou une dépouille rare (une offre par fête, `offres` d'un PNJ juré, visible sous la condition `event`) |
| Pèlerinages d'Aix et de Chartres, Assemblée de Chartres | Service **escorte** : conduire pèlerins ou délégation |
| Grand Tournoi, Jeux du Colisée, jeu de balle de Teotihuacan | **Combat à l'arrivée** dans l'arène ouverte par la fête (`combat_arrivee`), défaite à 1 PV comme partout ; aucun PvP |
| Lanternes de Pékin, concours des fêtes | **Énigmes** (`enigme:*`, `utils/enigmes.py`) posées dans un sous-lieu de fête, avec la condition `event` ; une énigme résolue l'est pour toujours, ?{d'où une énigme différente par édition, tirée dans une liste}? |

Récompenses (Auteur, les quatre retenues) :

- **Relation de lieu** avec la cité : ?{+N par épreuve réussie, par les récompenses de quête existantes}?.
- **Souvenirs** : un objet témoin sans pouvoir (corne d'argile d'Aix, insigne de pèlerin de Chartres, masque de Venise, fleur des Jeux floraux), ?{`item:souvenir_*`, vendable}?.
- **Entrée au carnet** du journal (`journal.nouvelle_entree`) : « Vous avez couru le Corso ».
- **Bourse et objets** pour les vainqueurs, par les récompenses de quête existantes.
- ?{Une offre de fête disparaît à la fin de la fête ; une quête acceptée reste valable jusqu'à sa péremption ordinaire.}?

## 7. Ce que voit le joueur

Décidé (Auteur) :

- **Bulle à l'arrivée** : `showToast(event.annonce)` à l'entrée dans un lieu en fête, ?{une fois par édition et par personnage (`character.events_vus`, purgé à la lecture)}?.
- **Tableau des auberges** : ?{les tableaux d'information des tavernes de la région affichent les fêtes à venir dans l'horizon, comme des affiches ; messages **dérivés** à la lecture, jamais écrits en base, à côté des annonces des joueurs.}?
- **Date dans /play** : ?{la date de Telluris dans l'en-tête de /play (« 14 juin »), renvoyée dans le payload ; au survol, l'heure réelle du prochain changement de jour.}?
- Non retenu : l'onglet calendrier du journal.

## 8. Effets sur le monde, premier lot, outils d'essai

Décidé (Auteur) :

- **Routes plus sûres** : les Paladins tiennent les chemins ; ?{moins de combats de zone sur les lieux voisins de la cité en fête, par un facteur appliqué au calcul de fréquence des combats de zone (comme le bruit du groupe)}?.
- **Auberges pleines** : ?{la nuit et les services des tavernes de la cité coûtent plus cher pendant ses grandes fêtes (un coefficient borné par catégorie d'événement : foire, pèlerinage, tournoi, carnaval)}?.
- Le renseignement 🔎 n'est pas modifié.
- **Premier lot : la France entière** — Lutècia (Fête du portail, Lendit, Curiosités des Arches), Auxerre (premier convoi, vendanges), Rhemi (fête de l'Ampoule), Chartres (moissons de la Beauce, Assemblée), Orléans (fête de Jeanne), toutes complètes : sous-lieux, étals, épreuves, PNJ qui en parlent, annonces.
- **Outils d'essai** :
	- **banc 🧪** : « forcer un événement en cours » pour le seul personnage de test (`banc_test.forcer_condition`, vocabulaire de `acces`), noté au carnet ; aucun effet sur les autres joueurs ;
	- **page `/admin/evenements`** : ?{le calendrier de l'année, ce qui est en cours, ce qui vient avec son heure réelle, et les manques (cité, sous-lieu, PNJ, image, énigme absents du dump)}?.

## 9. Contenu et tests

- ?{Générateur `dev/gen_events.py` → **un seul** `jsons/events_a_importer.json` par demande (convention 18) : les docs `event:*` du lot, les sous-lieux et leurs connexions, les PNJ et offres, les souvenirs — delta seul, contre le dump le plus récent, idempotent. Premier lot : la France (§ 8) ; ensuite, seuls les événements dont la cité existe au dump (28 `lieu:*` de catégorie ville), les autres attendent leur cité.}?
- ?{`tests/test_calendrier.py` : date à un instant fixé ; bornes de mois et d'année ; récurrence rare (Aix une année sur sept) ; événement à cheval sur deux années ; `dans_jours`.}?
- ?{Condition `event` : barrière, présence (tirage et relecture), dialogue, `attendu`, fail-closed, linter ; banc 🧪 forcé.}?
- ?{Client : date de /play et bulle d'annonce dans un harnais Node si du JS bouge (`dev/test_*_client.js`).}?

## Ce qui reste à trancher

- La durée exacte : 30 jours réels pour l'année, 2 h pour le jour de Telluris.
- Les coefficients (routes, auberges) et les horizons (`dans_jours`, annonces).
- Les textes : annonces, rumeurs, ambiances de chaque fête.

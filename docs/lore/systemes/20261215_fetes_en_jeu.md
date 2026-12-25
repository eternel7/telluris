# Les fêtes en jeu — calendrier de Telluris et événements des cités

- **Rédigé le :** 15/12/2026, avec le récit [Le calendrier des fêtes des Cités-États](../monde/20261215_calendrier_des_fetes.md).
- **Statut :** **décidé** en entier par l'Auteur (15/12/2026, questionnaires) ; aucune proposition ne reste ouverte. **En jeu** depuis le 15/12/2026 : moteur (`utils/calendrier.py`, `utils/fetes.py`, `/admin/evenements`) et premier lot, la France (`dev/gen_events.py` → `jsons/events_a_importer.json`) ; écarts de mise en œuvre au § 10.
- **Séance complète :** archivée dans `docs/archives/lore/monde/20261215_calendrier_des_fetes.md`.

## 1. L'horloge de l'année

- **[Technique] Une année de Telluris dure un mois réel** : **30 jours réels**, 12 mois de 30 jours de Telluris ; **un jour de Telluris = 2 heures réelles**, un mois = 60 heures (2,5 jours).
- **[Technique] Les mois portent leur nom réel**, de janvier à décembre, sans millésime. Le 8 mai d'Orléans tombe une fois par mois réel, pendant 2 heures.
- **[Technique] Une seule horloge** pour tous : la date de Telluris se **calcule** depuis l'heure du serveur, rien n'est stocké ni avancé par un tick (convention 5).
- **Variables de monde** : `CALENDRIER_ORIGINE` (instant UTC du 1er janvier de l'an 1) et `CALENDRIER_HEURES_PAR_JOUR` (2) ; les changer décale tout le calendrier, sans migration.
- **Module pur** `utils/calendrier.py` : `date_telluris(maintenant)` → `{annee, mois, jour, heure}` ; `events_en_cours(lieu_id, maintenant, events)` ; `prochains_events(lieu_id, maintenant, events, horizon_jours)` ; `jours_avant(event, maintenant)`. L'heure est injectée (`maintenant_fn`), jamais lue dans le module : les tests fixent l'instant.

## 2. Le document d'un événement — `event:*`

Un document **générique** par événement : la périodicité n'est qu'un champ, si bien qu'un événement **ponctuel** (un débordement annoncé, une ambassade) s'écrira plus tard avec le même moteur. Préfixe `event:` classé dans `_CACHEABLE_PREFIXES` (contenu importé).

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
  "enigmes": ["enigme:…", "enigme:…"],
  "souvenir": "item:souvenir_lendit",
  "carnet": "Vous avez couru la foire du Lendit."
}
```

- `categorie` : une des quatorze du référentiel (carnaval, moissons, tournoi, pèlerinage, foire, festival, curiosités, commémoration, vendanges, printemps, lumières, unions, animaux, solstice). Les **grandes fêtes** (auberges pleines, § 8) sont les catégories foire, pèlerinage, tournoi et carnaval.
- `recurrence` :
	- `annees` (1 par défaut) + `decalage` : Grande Procession, Grandes Panathénées, jeux de Daphné `4` · Aix `7` · grand blót `9` · Feu nouveau `52` (≈ 4 ans réels) ;
	- `cycle` : une **liste d'écarts** alternés — Atlantis `{"cycle": [5, 6]}`, un seul doc ; sert à tout rythme irrégulier futur ;
	- absente : événement **ponctuel**, `debut.annee` obligatoire.
- **Dates** : tableau du [récit](../monde/20261215_calendrier_des_fetes.md#l-annee-des-cites). Un événement à cheval sur deux années (Brumalia, Makahiki) se lit par `debut` + `duree_jours`.
- `lieux` : où l'événement est **en cours** — la cité, ses sous-lieux, et les lieux ouverts par la fête (§ 3).
- PNJ, offres et accès **ne sont pas** dans le doc `event:*` : ils vivent sur les docs de lieu et de PNJ, conditionnés par `event` (§ 4). Un seul sens de lecture.

## 3. Les lieux de la fête

- **Sous-lieux ouverts par la fête** : de vrais docs `lieu:*` (la plaine du Lendit, les lices de Camelot, la salle des Curiosités aux Arches, le parvis de Notre-Dame…), reliés à la cité par une connexion ordinaire, fermés hors fête par une **barrière d'accès** `{"event": {"id": "event:…"}}`. Éditeur de carte, connexions, présence des PNJ : rien de neuf.
- **Lieux permanents** : un lieu qui existe toute l'année reste ouvert hors fête — le **Colisée** est accessible en tout temps (§ 6).
- **Image propre à l'événement** : un même lieu peut changer d'image pendant un événement. Elle s'écrit sur le doc `event:*` (`images: {lieu_id: [fichiers]}`), jamais sur le lieu ; `images_lieu.poser_image_tiree` y tire à l'entrée quand l'événement est en cours (liste explicite, fichier absent écarté), sinon l'image ordinaire du lieu.
- **Musique** : `musique.musique_de_page` prend `event.musique` avant la taverne et le lieu ; seule l'intro garde la priorité (décision du 17/12/2026 : trois fêtes ont lieu dans une auberge).
- **Ambiance** : un texte de `event.ambiances` tiré à l'entrée **dans les seuls `lieux` de l'événement** (ni la cité, ni ses autres sous-lieux ; la musique de même — Auteur, 19/12/2026), chacun autonome, écrit en montrant plutôt qu'en disant. L'annonce, elle, vaut pour toute la cité.
- **Marché de foire** : les foires ouvrent des **étals étrangers**, sous-lieux marchands ouverts par la fête, tenus par des PNJ d'autres régions ; leur catalogue se lit dans la portée de leur région d'origine (`marche.portees_lieu` sur un champ `portee_origine` de l'étal) au lieu de la portée locale. Prix et stock : règles ordinaires du marché ; le stock invendu repart avec l'étal.

## 4. La condition `event`

Nouvel opérateur de condition **`event`**, accepté **partout** — barrières de lieu et présence des PNJ (`acces.CONDITIONS_CONNUES`, `SOUS_FILTRES_CONNUS`) **et** choix de dialogue (`pnj.condition_ok`). Les éditeurs (`/admin/dialogues`, formulaire de lieu) le reçoivent d'office par `acces.vocabulaire_conditions()`.

- Forme : `{"event": {"id": "event:lutecia_lendit"}}` — vraie si l'événement est **en cours** dans un de ses `lieux`.
- Sous-filtres : `attendu` (la négation, comme partout) ; `dans_jours` (vrai si l'événement commence dans au plus N jours de Telluris : un PNJ en parle **avant** la fête).
- **Fail-closed** : id inconnu ou mal formé ⇒ faux, signalé par le linter des dialogues et par `conditions_invalides`.
- ⚠️ **Autoritative à la lecture** (`entrees_pnj_actives`) : un PNJ de fête tiré à l'entrée disparaît si la fête se termine pendant qu'on est dans le lieu.

## 5. Les PNJ parlent des fêtes à venir

- **Service `evenements`** sur un doc `pnj:*` (aubergistes, réceptionnistes de guilde, crieurs) : une réplique calculée par le serveur à partir des événements de la cité du PNJ, en cours ou qui commencent dans l'**horizon** `EVENT_HORIZON_JOURS` (variable de monde : **10 jours de Telluris**, ≈ 20 h réelles). Elle cite le nom de la fête, l'écart en jours (« dans trois jours », « demain », « en ce moment ») et une phrase tirée de `event.rumeurs`, écrite dans la voix d'un habitant.
- **Répliques écrites** : pour une voix propre, un choix de dialogue conditionné par `{"event": {"id": …, "dans_jours": 5}}` ; le service générique sert les autres PNJ.
- **Aucune heure réelle dans la bouche d'un PNJ** : le temps réel n'apparaît que dans l'interface (§ 7).

## 6. Les épreuves et les récompenses

| Épreuve | Mécanisme |
|---|---|
| Curiosités des Arches, Cour de la merveille, Grande Procession | Service **apport** : rapporter un objet ou une dépouille rare (offre d'un PNJ juré, visible sous la condition `event`) |
| Pèlerinages d'Aix et de Chartres, Assemblée de Chartres | Service **escorte** : conduire pèlerins ou délégation |
| Grand Tournoi, jeu de balle de Teotihuacan | **Combat à l'arrivée** dans l'arène ouverte par la fête (`combat_arrivee`) ; défaite à 1 PV comme partout, aucun PvP |
| Repas du sable | 3 septembre (Auteur, 25/12) : `lieu:sable_du_colisee` ouvert à la fête ET avec un jeton acheté (100 cuivres, vendu dès trois jours avant) ; rencontres, une énigme de paris par édition, fiole en souvenir ; image de la foule sur le sable |
| Jeux du Colisée | Le **Colisée est accessible hors fête** avec ses combats ordinaires ; pendant les Jeux (4 – 19 septembre), des **offres d'épreuve** sous condition `event` y mettent en scène de plus gros monstres, avec bourse, souvenir et relation de Rome, et le Colisée prend l'**image des Jeux** (§ 3) |
| Lanternes de Pékin, concours des fêtes | **Énigmes** (`enigme:*`) posées dans un lieu de fête : `event.enigmes` en liste, **une par édition**, tirée de façon **déterministe** par l'année de Telluris ; résolue pour toujours, si bien qu'un joueur qui a tout résolu n'a plus de concours à cette fête |

- Une **offre** de fête disparaît à la fin de la fête ; une quête acceptée reste valable jusqu'à sa péremption ordinaire.
- **Récompenses** :
	- **relation de lieu** avec la cité : le gain d'une **quête ordinaire du même rang**, par les récompenses de quête existantes (aucun barème neuf) ;
	- **bourse et objets** pour les vainqueurs, par les mêmes récompenses ;
	- **entrée au carnet** du journal (`journal.nouvelle_entree`, texte `event.carnet`) ;
	- **souvenir** (`event.souvenir`, `item:souvenir_*`) : **un par fête, une seule fois** (au premier succès ; les éditions suivantes rapportent relation, bourse et carnet). Deux effets :
		- **relation +1** avec la cité d'origine chez ses marchands **tant qu'il est porté** ; **non cumulatif** : un seul cran par cité, quel que soit le nombre de souvenirs. Il ne touche ni plafond ni coût d'XP (convention 3) ;
		- **reconnaissance** : certains PNJ de la cité ont une réplique d'accueil pour qui le porte (condition `item` existante).

## 7. Ce que voit le joueur

- **Bulle à l'arrivée** : `showToast(event.annonce)` à l'entrée dans un lieu en fête, une fois par édition et par personnage (`character.events_vus`, purgé à la lecture).
- **Tableau des auberges** : les tableaux d'information des tavernes de la région affichent les fêtes à venir dans l'horizon (10 jours de Telluris), comme des affiches ; messages **dérivés** à la lecture, jamais écrits en base, à côté des annonces des joueurs.
- **Date dans /play** : la date de Telluris dans l'en-tête (« 14 juin »), renvoyée dans le payload ; au survol, l'heure réelle du prochain changement de jour.

## 8. Effets sur le monde

- **Routes plus sûres** : les Paladins tiennent les chemins ; pendant une fête, les combats de zone baissent de **30 %** (`EVENT_ROUTES_FACTEUR` = 0,7) sur les lieux **à une ou deux connexions** de la cité, facteur appliqué au calcul de fréquence des combats de zone.
- **Auberges pleines** : la nuit et les services des tavernes de la cité coûtent **50 % de plus** (`EVENT_AUBERGE_FACTEUR` = 1,5) pendant ses **grandes fêtes** (foire, pèlerinage, tournoi, carnaval) ; les commémorations d'un jour ne changent rien.
- Le renseignement 🔎 n'est pas modifié.

## 9. Premier lot, outils, contenu et tests

- **Premier lot : la France entière** — Lutècia (Fête du portail, Lendit, Curiosités des Arches), Auxerre (premier convoi, vendanges), Rhemi (fête de l'Ampoule), Chartres (moissons de la Beauce, Assemblée), Orléans (fête de Jeanne), toutes complètes : sous-lieux, étals, épreuves, PNJ qui en parlent, annonces. Ensuite, seuls les événements dont la cité existe au dump ; les autres attendent leur cité.
- **Curiosités des Arches étoffées** (19/12/2026, `dev/gen_curiosites_des_arches.py`) : la salle des Curiosités ouverte pendant la fête, quatre PNJ — Athanasius Kircher, Ole Worm, Gabriel Naudé, la petite Bertille —, le jury qui tire une trouvaille parmi quatre et décerne le prix à la tête du Gévaudan, le rachat des Archives des Seuils, huit ambiances.
- **Textes** (annonces, rumeurs, ambiances, carnet) : écrits par Claude Code selon les règles d'écriture, directement dans le lot, **sans relecture préalable**.
- **Banc 🧪** : « forcer un événement en cours » pour le seul personnage de test (`banc_test.forcer_condition`, vocabulaire de `acces`), noté au carnet ; aucun effet sur les autres joueurs.
- **Page `/admin/evenements`** : le calendrier de l'année, ce qui est en cours, ce qui vient avec son heure réelle, et les manques (cité, sous-lieu, PNJ, image, énigme absents du dump).
- **Générateur** `dev/gen_events.py` → **un seul** `jsons/events_a_importer.json` par demande (convention 18) : docs `event:*`, sous-lieux et connexions, PNJ et offres, énigmes, souvenirs — delta seul contre le dump le plus récent, idempotent.
- **Tests** : `tests/test_calendrier.py` (date à un instant fixé, bornes de mois et d'année, récurrence `annees` et `cycle`, événement à cheval sur deux années, `dans_jours`, tirage déterministe de l'énigme) ; condition `event` (barrière, présence, dialogue, `attendu`, fail-closed, linter, banc 🧪) ; souvenir non cumulatif ; facteurs routes et auberges ; harnais Node si du JS bouge (date de /play, bulle d'annonce).

## 10. Mise en œuvre — ce qui s'écarte de la conception

- **Reconnaissance du souvenir** : un **flag** `souvenir_porte` (le personnage porte un souvenir de la cité du PNJ), posé par le router comme `cristal_jaune_porte`, plutôt que la condition `item` des barrières, qui n'existe pas dans les dialogues ; aucun opérateur neuf.
- **Routes plus sûres** : une carte de **pays** n'est jamais traversée par la recherche des deux connexions (elle jouxte toutes ses cités : une fête de Lutècia apaiserait toute la France), même règle que le voisinage des secours.
- **Épreuves du premier lot** : des offres d'**apport** répétables (une par fête), plus les deux **énigmes** de la Fête du portail ; aucun combat d'arène ni escorte dans ce lot (ni Colisée ni lices en France).
- **Ceux qui parlent des fêtes** : les cinq réceptionnistes de guilde de France, l'aubergiste du Coq de Lutèce et le négociant générique de toutes les cités (service `evenements`) ; les tavernes sans tenancier affichent les fêtes au tableau.
- **Images d'événement** : aucune n'est encore livrée ; la plaine du Lendit et ses étals empruntent des images existantes. La porte de la plaine (Lutècia, case (52, 4)) est **provisoire**, à recaler dans l'éditeur.

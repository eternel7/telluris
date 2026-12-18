# Le temps dans Telluris — résumé précisé et réponse à la critique

Le système de temps repose sur un principe : rien n'est stocké et rien ne tourne en arrière-plan. Le jeu recalcule la date et l'heure à chaque lecture, à partir de l'heure réelle UTC, et tous les joueurs voient la même heure. Ce qui expire est vérifié au moment où un joueur passe (convention 5 de CLAUDE.md).

---

## Partie 1 — Résumé reformulé (ce que mon premier texte laissait mal comprendre)

### 1.1 Deux unités de durée coexistent (erreur dans mon premier résumé)

J'avais écrit que « toutes les durées du jeu sont en jours de Telluris ». **C'est faux.** Cette phrase ne vaut que pour le module `calendrier` : les fêtes, la date, la limite d'une nuit par jour. La plupart des délais de jeu sont des durées en temps réel :

| Mécanisme | Unité | Où |
|---|---|---|
| Date, jour/nuit, fêtes, « une nuit par jour » | temps de Telluris (dérivé de l'heure réelle) | `utils/calendrier.py` |
| Fabrication d'une commande | secondes réelles (`COMMANDE_DELAI_SECONDES`, 600) | `utils/commande.py` (`pret_at` en epoch) |
| Course de transport | secondes réelles (`QUETE_TRANSPORT_DUREE_SECONDES`) | `utils/transport.py` |
| Secours | heures réelles (`SECOURS_DELAI_H`) | `utils/secours.py` |
| Renseignement | minutes réelles (`RENS_DELAI_MINUTES`) | `utils/renseignement.py` |
| Réapparition d'un gardien | minutes réelles (`reapparition_min`) | `utils/combat_arrivee.py` |
| Portail de Notre-Dame | tranches de 2 min réelles | `utils/portails.py` |
| Marée (Sac de Manannán) | période réelle de 12 h 25 | `utils/contenants.py` |
| Combat | PA et tours | `utils/combat.py` |

Conséquences pour les questions 2.2, 7 et 8 de la critique :
- **Les échéances déjà posées sont en epoch réel.** Modifier `CALENDRIER_HEURES_PAR_JOUR` ou `CALENDRIER_ORIGINE` ne fait expirer aucune commande, aucune course et aucune réapparition.
- **Ce qui bouge avec ces deux variables :**
  - la date ;
  - la période jour/nuit ;
  - les éditions des fêtes ;
  - la limite « une nuit par jour » : elle compare `jour_absolu`. Changer l'origine peut donc rouvrir ou bloquer la nuit du jour en cours. C'est le seul effet de bord réel.
- La notion d'« échéance calendaire » proposée par la critique n'existe pas dans le moteur. Le choix fait jusqu'ici est la durée réelle, partout, pour les délais.

### 1.2 Une heure de Telluris = 5 minutes réelles

Pour un jour de 2 h : 1 h de Telluris = 5 min réelles, la nuit dure 40 min réelles et la période de jour 1 h 20.

**L'aube et le crépuscule durent une heure de Telluris de part et d'autre de chaque transition** (`CYCLE_TRANSITION_HEURES = 1.0`, en heures de Telluris), soit 5 min réelles de chaque côté. Le crépuscule va de 19:00 à 21:00 et l'aube de 03:00 à 05:00, en heures de Telluris. Mon « une heure » était ambigu, et le nom de la variable ne porte pas non plus son unité.

### 1.3 La nuit ne coupe aucune action en cours

- **Une transaction n'est jamais « en cours »** : un achat ou une vente est une seule requête. Elle est validée ou refusée d'après la période au moment où elle arrive.
- **Ce que la nuit referme** : de nouveaux engagements au comptoir d'une boutique ordinaire (achat, vente, marchandage, et devis / passer / relancer / annuler une commande).
- **Ce qui continue** :
  - les commandes déjà payées continuent leur fabrication ;
  - stocks, ateliers et échanges avec la cité tournent ;
  - le PNJ parle toujours « à la porte » : courses, escortes, quêtes et renseignement restent possibles ;
  - aucune quête ne devient impossible et aucun délai ne court contre le joueur à cause de la nuit.
- **Retrait de nuit (corrigé le 18/12/2026)** : le retrait d'une commande terminée était refusé la nuit. Un **guichet** le permet désormais (`horaires.GESTES_GUICHET`) : chez un artisan, 🏷️ n'ouvre alors que « Vos commandes », avec « Retirer » seul.

### 1.4 Le monde partagé ne dépend pas du sommeil (je l'avais mal exprimé)

J'avais écrit que « le monde partagé n'avance qu'à la première nuit d'un jour dans une cité ». La phrase laissait croire que les étals restent figés si personne ne dort. Ce n'est pas le cas :
- **Les étals tournent à chaque visite** : `tick_atelier` est appelé au rendu de `/play` (`main.py`) et dans les routes du marché. Une cité où personne ne dort continue de produire et de vendre.
- **Les tableaux de recrues et de quêtes se purgent et se regarnissent au passage** (`purger_*`).
- **La nuit à l'auberge ajoute une passe supplémentaire** : les étals voisins avancent et les recrues sont renouvelées. Le doc `nuit_cite:*` garantit qu'**une seule nuit par jour de Telluris et par cité** déclenche ce bonus. Sans lui, douze joueurs qui dorment feraient tourner douze fois le monde partagé.
- `nuit_cite:*` est donc déjà, dans les faits, le « marqueur de traitement journalier » que la critique propose (§ 5.2).

### 1.5 Ce que fait une nuit pour le personnage

Une nuit n'avance aucune horloge. Pour le personnage :
- PV et PM remis au maximum ;
- malus dissipés ;
- effets à durée de la nuit posés : ils remplacent ceux de la nuit précédente, sans s'empiler ;
- les commandes en fabrication sont prêtes au réveil (`achever_pendant_la_nuit`).

La limite est d'une nuit par jour de Telluris, soit au plus 12 par jour réel. C'est bien un **repos du personnage**, distinct du monde (critique § 5.1).

### 1.6 Concurrence et rattrapage (déjà traités)

- **Chaque écriture CouchDB porte la `_rev` du document.** Deux requêtes qui traitent la même échéance s'excluent : la seconde reçoit un **409**, que le client affiche en douceur via `conflit.js`. C'est ainsi que `nuit_cite:*` empêche un double renouvellement : le tour du monde n'est fait que si l'écriture du doc a réussi.
- **Les rattrapages sont plafonnés** :
  - échanges des ateliers avec la cité : environ 1 passe/h, 48 h au plus ;
  - colonisation : `rattrapage_max_s`, 3 jours réels par défaut.
- **Point restant** : la concurrence est garantie **document par document**. Un traitement qui touche plusieurs documents (un personnage et un étal, par exemple) n'est pas transactionnel : le porteur principal est sauvé en premier, le reste au mieux (convention 1).

### 1.7 Cumul des effets des fêtes (déjà borné)

`facteur_routes` et `facteur_auberge` ne multiplient pas les fêtes entre elles. Si au moins une fête concernée est en cours, ils renvoient **un seul facteur** (`EVENT_ROUTES_FACTEUR`, `EVENT_AUBERGE_FACTEUR`), sinon 1. Trois fêtes simultanées donnent le même effet qu'une seule : rien ne peut s'emballer.

### 1.8 Horloge du client (la critique avait raison — corrigé le 18/12/2026)

Le client se cale désormais sur l'heure du serveur. Une horloge de PC décalée n'affiche plus une autre période que celle que le serveur applique.
- `calendrier.cycle_payload` envoie `serveur_s`, l'heure du serveur au rendu de la page.
- `scripts/cycle.js` mesure, au chargement, l'écart entre l'horloge du PC et celle du serveur (`cycleDecalage`). Il calcule ensuite heure, période, voile, aube et crépuscule sur `Date.now()` + écart.
- Les infobulles « … à HH:MM (heure locale) » retirent l'écart pour rester justes sur la montre du joueur.
- Si `serveur_s` est absent, l'écart vaut zéro : comportement d'avant (convention 4).
- **Limites** :
  - l'écart n'est mesuré qu'au chargement de `/play` et de `/combat`. Si le système corrige l'horloge du PC en cours de session, l'affichage se décale jusqu'au prochain chargement de page ;
  - la précision dépend du temps de chargement de la page, en général moins d'une seconde.
- Le serveur reste seul juge : le refus « 🌙 Volets clos » est décidé côté serveur.
- Le fuseau horaire et l'heure d'été n'ont aucun effet : le calcul se fait en UTC (verrouillé par `test_independant_du_fuseau_local`).
- Verrouillé par `dev/test_cycle_client.js` (PC en retard de 50 min réelles) et par `test_cycle_payload`.

### 1.9 La marée : déjà sur la voie d'une généralisation

Le Sac de Manannán est une **relique légendaire**. Sa marée suit la période **réelle** de 12 h 25, indépendante du calendrier accéléré.
- Le plan `docs/plan_sac_de_manannan.md` (16/12) prévoit des docs `cycle:<nom>` : `cycle:maree` deviendrait la source unique de la marée, et `cycle:nuit` serait dérivé du calendrier. Ils seraient lus par une condition partagée entre dialogues et accès.
- **Aucun texte de lore ne justifie encore explicitement** pourquoi cette marée ignore le temps accéléré.

### 1.10 Ce qui n'existe pas

- **Saisons, climat, météo** : aucun code.
- **Vieillissement des personnages** : aucun code.
- **Péremption des denrées, usure, cultures** : non liées au calendrier. Exception : les jardins et récoltes de propriété, rattrapés en temps réel.
- **Historique daté en calendrier de Telluris** : non. La chronologie du lore (`docs/lore/chronologie.json`) a sa propre échelle d'années, distincte du calendrier de jeu.

### 1.11 Tests existants (pour la grille du § 13 de la critique)

Déjà couverts par `tests/test_calendrier.py`, `test_cycle_jour_nuit.py`, `test_horaires.py`, `test_fetes.py`, `test_effets_fetes.py`, `test_auberge*.py` et `dev/test_cycle_client.js` :
- frontières 04:00 / 20:00 ;
- changement de date à minuit ;
- une année = un mois réel ;
- fête à cheval sur deux années ;
- récurrences ;
- nuit qui suit la durée du jour ;
- fraction de nuit bornée ;
- indépendance au fuseau horaire ;
- même instant, même résultat pour tous ;
- forçage du banc 🧪 ;
- concordance entre le calcul client et le calcul serveur ;
- horloge client décalée (depuis le recalage du § 1.8) ;
- deux nuits simultanées dans une même cité : un seul renouvellement (`test_auberge_endpoints`, 18/12/2026) ;
- effet d'un réglage du calendrier sur la limite de nuit (`test_auberge`, 18/12/2026).

---

## Partie 2 — Propositions de la critique jugées judicieuses

Classées de la plus utile à la moins urgente. Chacune garde le principe « calcul à la lecture, aucune tâche de fond ».

### À faire (corrige un défaut réel)

1. ✅ **Recaler l'horloge du client sur le serveur** (§ 9.1) — **fait le 18/12/2026**, voir § 1.8.
2. ✅ (règle écrite le 18/12/2026, CLAUDE.md § 5 bis ; aucun renommage) **Unités explicites dans les noms de paramètres** (§ 9.2). Par exemple : `CYCLE_TRANSITION_HEURES` → préciser « heures de Telluris » dans la variable de monde et dans la documentation, ou renommer avec un repli de lecture (convention 4). Appliquer la même règle à toute nouvelle durée (`_S`, `_MIN`, `_H`, `_JOURS_TELLURIS`).
3. **Changer `CALENDRIER_ORIGINE` ou `CALENDRIER_HEURES_PAR_JOUR` = opération majeure** (§ 2.2).
   - Afficher, dans `/admin/dev-tools`, un aperçu avant validation : date actuelle → nouvelle date, fêtes qui s'ouvrent ou se ferment, limite de nuit rouverte.
   - Les délais, eux, sont protégés par construction (epoch réel).
4. ✅ (CLAUDE.md § 5 bis, 18/12/2026) **Écrire la règle des unités de délai** (§ 2.2, § 7.3). Choisir et documenter : « délais de jeu en temps réel ; calendrier pour la date, la période et les fêtes ». C'est déjà le cas, mais ce n'est écrit nulle part, d'où mon erreur.

### À adopter comme règles de conception (peu ou pas de code)

5. ✅ (guichet de nuit, 18/12/2026) **La période décide des engagements, sans interrompre l'action en cours** (§ 2.1). Le moteur respecte déjà cette règle. L'inscrire et revoir sa seule exception : **autoriser la nuit le retrait d'une commande terminée** (un guichet de retrait). C'est aussi l'exemple de la critique en § 4.1.
6. **Disponibilité par service, et non par établissement seul** (§ 4.1), avec **deux comportements par défaut** (§ 4.2). Le code a déjà commencé : `SERVICES_COMPTOIR` sépare vente/rachat du reste. À n'étendre que pour un besoin réel (réparations de nuit, retrait).
7. ✅ (avertissement du linter, 18/12/2026) **Les répliques fonctionnelles des PNJ ne passent pas par `{moment}`** (§ 3.2). « Mon comptoir ferme à la tombée de la nuit » plutôt que « revenez demain matin ». C'est une règle d'écriture pour le lore et les dialogues ; le linter pourrait signaler un `{moment}` dans un nœud de service.
8. **Garder le jour/nuit binaire** pour les règles et les nuances pour le récit (§ 3.1). C'est déjà le cas ; à acter.
9. ✅ (CLAUDE.md § 5 bis, 18/12/2026) **Trois domaines de temps nommés** : temps du monde, temps réel, temps local (§ 7.3). À poser dans la documentation (compétence et CLAUDE.md) : cela évite d'autres confusions comme la mienne.
10. ✅ (18/12/2026) **Distinguer clairement le portail et l'heure de Telluris dans l'interface** (§ 7.1). Aénor dit `{fermeture}` en temps du monde, sans chiffre (« une vingtaine de minutes ») ; seuls les boutons gardent le compte à rebours réel.

### À prévoir dans l'architecture, sans le construire maintenant

11. **Justifier dans le lore la marée en temps réel** (§ 7.2, solution A) : une relique hors du temps du monde. C'est à écrire par l'Auteur, dans le récit du sac.
12. **Saisons locales selon l'hémisphère, et météo régionale** (§ 6.3, § 10.1). Calendrier commun, saison lue d'après la latitude de la cité. Les cartes de pays sont déjà géoréférencées (`georef:*`). Rien à coder avant une décision de l'Auteur.
13. **Date d'annonce distincte de la date de début, avec propagation géographique possible** (§ 6.1) : à garder en tête. Aujourd'hui, `EVENT_HORIZON_JOURS` est une annonce uniforme.
14. **Pas de vieillissement calé sur le calendrier accéléré** (§ 10.2) : décision à acter, aucun code.
15. ✅ (18/12/2026) **Tests de la grille § 13 qui manquent** : deux nuits simultanées dans une cité (un seul `nuit_cite:*` effectif), effet d'un changement d'origine sur `nuit_permise`. L'horloge client décalée est couverte depuis le point 1.

### Propositions déjà satisfaites (rien à faire)

- **Idempotence et concurrence** (§ 8.1–8.2) : `_rev` CouchDB et 409, `nuit_cite:*`, statut des commandes dérivé de l'horloge.
- **Rattrapage borné après longue absence** (§ 8.3) : plafonds de 48 h et de `rattrapage_max_s`. Reste à vérifier au cas par cas pour chaque futur rattrapage.
- **Découpler le renouvellement des cités du sommeil** (§ 5.2) : déjà fait, voir § 1.4.
- **Plafonner le cumul des fêtes** (§ 6.2) : déjà fait, voir § 1.7.
- **Voile de nuit indépendant des images** (§ 3.3) : le voile s'applique à tout lieu extérieur ; `images_nuit` est facultatif.

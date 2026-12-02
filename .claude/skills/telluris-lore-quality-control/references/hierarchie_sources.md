# Hiérarchie et statut des sources

Ce fichier dit **où** chercher et **qui l'emporte**, pas ce que dit le canon. Si `telluris-lore` ou le cahier des règles change l'ordre d'autorité, c'est eux qui font foi : ce fichier se met à jour, le reste de la compétence non.

## 1. Ordre d'autorité (du plus fort au plus faible)

| Rang | Source | Emplacement | Vaut pour |
|---|---|---|---|
| 1 | **Le jeu en cours** (dump le plus récent) | `jsons/telluris-dump-*.json` (grep `"_id": "pnj:…"`, `"lieu:…"`, `"rules:…"`) | Ce qui est EN JEU : nom, Lignée, vocation, lieu d'un PNJ ; chiffres (rangs, prix, poids) |
| 2 | **Messages de l'Auteur** | blocs `## ✍️ Auteur` de `docs/archives/lore/` ; leurs reports dans les récits de `docs/lore/` | Décisions explicites ; la plus récente l'emporte |
| 3 | **Réponse ChatGPT adoptée** | `docs/archives/lore/` (« je retiens », « à retenir », reprise telle quelle par l'Auteur) | Décision par adoption |
| 4 | **Proposition** | toute autre réponse ChatGPT ; `?{…}?` dans le lore | Inspiration, jamais fait établi |

Documents de synthèse (font foi **tant qu'ils ne contredisent pas** les rangs 1-2) :
- `docs/lore/redige/00_cahier_des_regles.md` — règles immuables, règles qui peuvent évoluer, libertés des concepteurs, trois niveaux [Monde]/[Jeu]/[Technique]. **Référentiel des règles fondamentales.**
- `docs/lore/redige/NN_*.md` — prose rédigée (synthèse).
- `docs/Telluris_Document_Maitre.md` — synthèse partielle : ne couvre ni cités, ni PNJ, ni quêtes ; son silence ne prouve rien.
- `.claude/skills/telluris-lore/` (SKILL.md § Qui fait foi, § Règles d'écriture, § Contradictions ouvertes ; `references/`) — condensé opérationnel.

Sources formalisées :
- `docs/lore/chronologie.json` — tout ce qui est daté (ères, bornes, autorité de l'élément ET de sa date, `contradictions` déjà connues).
- `docs/lore/entites.json` — noms canoniques, **variantes admises**, type, page principale, résumé canon.

## 2. Statut d'une information dans le texte audité

Chaque affirmation relevée reçoit un statut avant d'être jugée :

| Statut | Reconnaissance | Traitement |
|---|---|---|
| **Fait établi** | présent aux rangs 1-3 | Comparé au texte : tout écart est une anomalie potentielle |
| **Proposition** | `?{…}?`, ou absent des rangs 1-3 | Jamais une erreur de canon en soi ; erreur seulement si présenté comme fait établi |
| **Croyance / point de vue** | attribué à un personnage, un peuple, une institution (« on raconte », « selon les Templiers ») | Peut contredire le canon volontairement |
| **Légende / mythe déformé** | récit transmis, mythe terrestre adapté | Déformation attendue (règle « adapter plutôt qu'inventer ») |
| **Mystère ouvert par décision** | listé comme point ouvert (cahier, § Contradictions ouvertes de `telluris-lore`) | Ne doit **pas** être résolu ; une réponse définitive est une anomalie |
| **Création libre** | domaine des libertés des concepteurs (PNJ secondaire, enseigne, ambiance, rumeur, salle, recette) | Jugée sur la cohérence, pas sur la présence au canon |
| **Création soumise à l'Auteur** | cité-État, portail transversal, Lignée, être unique, trame, réponse à un mystère | Si non décidée : **À arbitrer**, jamais « conforme » |
| **Inconnu** | aucune source consultée ne permet de conclure | **Point à clarifier** + limite d'audit |

## 3. Trois plans du [Monde] à ne pas confondre

Vérité du monde · ce que croient les personnages · ce que découvre le joueur. Un texte qui passe d'un plan à l'autre doit le signaler. Le niveau [Technique] ne s'écrit jamais au niveau du monde (cahier, § Trois niveaux).

## 4. Couverture minimale avant un verdict canonique

- chaque **nom propre** cherché dans `entites.json` puis par grep dans `docs/lore/` ;
- chaque **date ou ère** confrontée à `chronologie.json` ;
- chaque **PNJ ou lieu en jeu** confronté au dump ;
- le texte relu contre le **cahier des règles** (règles immuables + libertés).

Ce qui n'a pas pu l'être va dans « Limites de l'audit ». Sans dump disponible, le verdict canonique est au mieux **validation partielle** pour tout ce qui touche au jeu en cours.

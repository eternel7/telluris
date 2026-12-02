# Protocole de validation

## Étape 0 — Cadrage

Noter en tête du rapport :
- **Document** : chemin ou titre, date de l'audit.
- **Type** : séance de lore · chapitre rédigé · histoire de cité · fiche PNJ · quête / arc · dialogue · description d'objet / recette · ambiance / rumeur · prompt d'image · brouillon ChatGPT.
- **Objectif et périmètre** déclarés ou déduits (si déduits : le dire).
- **Public** : lecteur du lore · joueur en jeu · concepteur.
- **Demande** : relecture de forme seule · audit canonique · audit complet. Une relecture de forme seule ne rend **pas** de verdict canonique (noté « non évalué »).

## Étape 1 — Rassembler les sources

Suivre `hierarchie_sources.md` § 4. Lister ce qui a été consulté et ce qui ne l'a pas été. Pour un texte long, extraire d'abord la liste des **entités**, **dates**, **règles invoquées** et **affirmations fortes**, puis les vérifier une à une.

## Étape 2 — Huit contrôles séparés

Dans cet ordre, chacun avec ses critères (`referentiel_qualite.md`) :

| # | Contrôle | Résultat attendu | Volet |
|---|---|---|---|
| 1 | Forme | Orthographe, syntaxe, lisibilité | rédactionnel |
| 2 | Terminologie | Vocabulaire établi respecté | rédactionnel |
| 3 | Narration | Structure et intelligibilité | rédactionnel |
| 4 | Cohérence | Aucune contradiction avec le canon | canonique |
| 5 | Chronologie | Périodes et causalités respectées | canonique |
| 6 | Crédibilité | Profondeur et vraisemblance | canonique |
| 7 | Gameplay | Compatibilité avec le MMORPG | canonique |
| 8 | Référentiel | Décisions validées respectées | canonique |

Chaque anomalie relevée porte : **passage cité** (extrait exact, ligne ou section), **contrôle**, **règle enfreinte**, **source** (fichier + section), **justification**, **nature** (rédaction / conception).

## Étape 3 — Qualifier une contradiction apparente

Avant de classer un écart avec le canon, répondre dans l'ordre :

1. **La source est-elle bien de rang 1-3 ?** Non (proposition, synthèse contredite) ⇒ pas d'anomalie de canon ; au plus « À arbitrer » si deux propositions divergent et que le texte en dépend.
2. **Le passage est-il attribué** à un personnage, un peuple, une institution, une rumeur, un livre du monde ? Oui ⇒ point de vue ou croyance : conforme si le plan est lisible ; sinon **Mineur** (rendre l'attribution explicite).
3. **Est-ce une légende ou un mythe terrestre adapté ?** Oui ⇒ la déformation est attendue ; conforme.
4. **Est-ce un mensonge, une erreur historique d'un personnage, une information volontairement cachée** (posée par l'Auteur ou servant une enquête) ? Oui ⇒ conforme si le texte le permet de le comprendre à terme ; sinon **À arbitrer** (intention à confirmer).
5. **Touche-t-il un mystère ouvert par décision ?** Si le texte le **résout** au plan de la vérité du monde ⇒ **Bloquant**.
6. **La contradiction est-elle déjà connue** (§ Contradictions ouvertes, `chronologie.json` → `contradictions`) ? Oui ⇒ **À arbitrer**, citer l'entrée existante.
7. Sinon ⇒ **erreur avérée** : la classer (étape 4) et dire si elle est de **rédaction** (mot, date, nom mal écrit) ou de **conception** (l'idée même heurte le monde).

## Étape 4 — Gravité

| Gravité | Définition | Exemples types |
|---|---|---|
| **Bloquant** | Contradiction avérée avec une **règle fondamentale** ou une **décision validée** | Guerre entre cités ; sort qui transporte entre deux lieux ; mystère résolu ; Lignée d'un PNJ contraire au dump ; création soumise à l'Auteur présentée comme canon |
| **Majeur** | Incohérence significative, défaut structurel, problème important de crédibilité | Portail transversal sans utilité ; institution sans origine ni fonction ; causalité inversée ; quête sans débouché ; plans du monde mêlés sans le dire |
| **Mineur** | Imprécision, répétition, défaut rédactionnel, manque de clarté | Faute d'accord ; variante de nom non admise ; « portail » sans préciser lequel ; attribution d'une croyance implicite |
| **Suggestion** | Amélioration facultative | Appui sur un mythe réel ; transition ; renvoi vers une séance |
| **À arbitrer** | Information insuffisante ou sources en désaccord : **décision de l'Auteur** requise | Contradiction ouverte ; intention d'un mensonge à confirmer ; création soumise à l'Auteur non décidée |

Une erreur de **rédaction** peut toucher le canon (date mal recopiée) : sa gravité suit l'effet sur le canon, sa nature reste « rédaction » — elle se corrige sans décision de l'Auteur si la source de rang 1-3 est sans ambiguïté.

## Étape 5 — Verdicts

Deux verdicts **séparés** :

| Verdict | Rédactionnel (contrôles 1-3) | Canonique (contrôles 4-8) |
|---|---|---|
| **Conforme** | aucune anomalie au-delà des Suggestions | idem, couverture des sources complète |
| **Conforme avec réserves** | Mineurs seulement | Mineurs, ou À arbitrer qui n'engagent pas le cœur du texte |
| **Non conforme** | au moins un Majeur | au moins un Bloquant, ou un Majeur au cœur du texte |
| **Validation partielle** | une partie non relue (texte tronqué, format illisible) | sources incomplètes (dump absent, entité introuvable), ou À arbitrer au cœur du texte |

Le **verdict général** est le plus sévère des deux, sauf relecture de forme seule (verdict rédactionnel seul).

Rappel obligatoire en pied de rapport : une validation **n'est pas une canonisation** ; elle constate le respect des règles et décisions connues à la date de l'audit.

## Étape 6 — Après le rapport

- « À arbitrer » ⇒ questionnaire à l'Auteur (`AskUserQuestion`).
- Corrections demandées ⇒ appliquer **seulement** ce qui est accepté, en préservant la voix ; jamais un Bloquant / Majeur de conception sans décision.
- Décision tranchée ⇒ report selon `telluris-lore` (récit réécrit sans trace de l'ancien état, `chronologie.json`, `entites.json`, cahier) ; relancer `python -m pytest tests/test_chronologie.py` si la chronologie bouge, et `-m ""` si `docs/lore/` a changé (CLAUDE.md règle 14).

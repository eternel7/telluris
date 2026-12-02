---
name: telluris-lore-quality-control
description: Proofreading, audit and validation of Telluris lore documents — checks a lore text (a séance of docs/lore/, a rédigé chapter, a city history, a PNJ sheet, a quest or arc text, a dialogue, an item or ambience description, a ChatGPT draft) on eight separate controls (form, terminology, canon consistency, chronology and causality, narrative structure, world credibility, MMORPG compatibility, respect of validated decisions), classifies every anomaly (Bloquant / Majeur / Mineur / Suggestion / À arbitrer), tells a real error from a belief, legend, lie, point of view or deliberate mystery, never invents a rule nor silently rewrites a decision, and produces a validation report with the editorial verdict and the canonical verdict kept apart. Load whenever a lore text must be reviewed, checked, corrected or validated, including French requests such as « relis ce texte », « vérifie la cohérence », « audite cette séance », « c'est conforme au canon ? », « corrige l'orthographe du lore », « valide ce chapitre », « contrôle qualité du lore », « relecture ». Pair with telluris-lore (what is true) and telluris-scenarios (how a quest is designed).
---

# Contrôle qualité du lore de Telluris

Relire, auditer et valider un document de lore **sans le réécrire en silence**. La compétence juge ; l'Auteur décide.

Fichiers :
- `references/hierarchie_sources.md` — qui fait foi, statut d'une information, où lire le canon. **À lire avant tout contrôle canonique.**
- `references/referentiel_qualite.md` — les critères des huit contrôles.
- `references/protocole_validation.md` — le déroulé pas à pas, l'arbre de décision d'une contradiction apparente, la gravité.
- `references/modele_rapport.md` — la forme du rapport rendu.

Le canon lui-même n'est **jamais recopié ici** : il vit dans `docs/lore/` (dont `redige/00_cahier_des_regles.md`), `docs/lore/chronologie.json`, `docs/lore/entites.json`, le dump et la compétence **telluris-lore**. Une décision nouvelle de l'Auteur s'y reporte ; cette compétence n'a pas à changer.

## Règles impératives

1. **Distinguer** le fait établi, la proposition (`?{…}?`, réponse ChatGPT non adoptée), la croyance d'un personnage, la légende et le mystère ouvert par décision.
2. **Consulter** les sources de référence avant tout verdict canonique (`hierarchie_sources.md`). Pas de verdict canonique de mémoire.
3. **Ne jamais inventer une règle** pour résoudre une contradiction : la signaler, en « À arbitrer » si aucune source ne tranche.
4. **Ne jamais modifier silencieusement** une décision validée, ni la présenter comme corrigée.
5. **Signaler l'information manquante** qui empêche de conclure (« Points à clarifier »).
6. **Proposer, expliquer** : chaque correction dit ce qu'elle gagne (clarté, cohérence, jouabilité).
7. **Préserver** le style, la voix et l'intention de l'Auteur ; une correction de forme ne touche pas le fond.
8. **Contradiction apparente ≠ erreur** avant d'avoir écarté point de vue, légende, mensonge, erreur historique d'un personnage, information volontairement cachée (arbre du protocole).
9. **Distinguer** erreur de **rédaction** (le texte dit mal ce qui est voulu) et erreur de **conception** (ce qui est voulu heurte le monde ou le jeu).
10. **Dire les limites** de l'audit quand le corpus consulté est incomplet (fichier non lu, cité non décrite, dump absent).

## Déroulé court

1. **Cadrer** : type de document, objectif, périmètre, public (lecteur du lore, joueur en jeu, concepteur). Le type fixe le ton attendu et les axes pertinents (un nom d'enseigne n'a pas d'axe narratif).
2. **Rassembler les sources** pertinentes (entités nommées → `entites.json`, dates → `chronologie.json`, PNJ/lieux → dump, règles → cahier) et noter ce qui n'a pas pu être lu.
3. **Passer les huit contrôles séparément** (`referentiel_qualite.md`), relever chaque anomalie avec passage cité, règle, source, justification.
4. **Qualifier** chaque contradiction par l'arbre du protocole, puis la **gravité**.
5. **Rendre le rapport** (`modele_rapport.md`) : verdict rédactionnel et verdict canonique **séparés**, bilan par axe, limites.

## Ce que la compétence ne fait pas

- Elle ne réécrit pas le document. Une version corrigée n'est produite que **sur demande**, et seulement pour les anomalies Mineures et les Suggestions acceptées ; tout Bloquant / Majeur / À arbitrer attend l'Auteur.
- Elle ne tranche pas une question soumise à l'Auteur (cité-État, portail transversal, Lignée, être unique, trame, réponse à un mystère — cahier § Libertés des concepteurs).
- Elle ne canonise rien : « conforme » = conforme aux règles et décisions **connues à la date de l'audit**.
- Elle n'écrit pas dans `docs/lore/` sans demande ; si l'Auteur tranche un « À arbitrer », la décision se reporte selon **telluris-lore** (récit réécrit, `chronologie.json`, `entites.json`).

## Questions à l'Auteur

Les « À arbitrer » se posent par **questionnaire interactif** (`AskUserQuestion`, 4 questions max par appel, option recommandée en tête, CLAUDE.md règle 13 bis), jamais en liste de prose — après le rapport, pas à sa place.

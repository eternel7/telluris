# Modèle de rapport de validation

Rendu dans la réponse (Markdown). Sections vides : écrire « Aucune ». Pour plusieurs documents : un rapport par document, puis un tableau de synthèse.

```markdown
# Rapport de validation — <titre du document>

**Document** : <chemin> · **Type** : <type> · **Demande** : <forme seule | audit canonique | audit complet> · **Date** : <AAAA-MM-JJ>
**Objectif / périmètre** : <déclaré | déduit : …>

## Verdict général : <Conforme | Conforme avec réserves | Non conforme | Validation partielle>

| Volet | Verdict | Bloquant | Majeur | Mineur | Suggestion | À arbitrer |
|---|---|---|---|---|---|---|
| Rédactionnel (forme, terminologie, narration) | … | – | n | n | n | – |
| Canonique (cohérence, chronologie, crédibilité, gameplay, référentiel) | … | n | n | n | n | n |

## Validation rédactionnelle

### Anomalies
| # | Gravité | Contrôle | Passage | Règle enfreinte | Justification | Correction proposée |
|---|---|---|---|---|---|---|
| R1 | Mineur | Forme | « … » (§ …) | accord du participe | … | « … » |

## Validation canonique

### Anomalies
| # | Gravité | Contrôle | Nature | Passage | Règle / décision | Source | Justification |
|---|---|---|---|---|---|---|---|
| C1 | Bloquant | Cohérence | conception | « … » | aucune guerre entre Anthropes | cahier § Le monde | … |

### Contradictions apparentes jugées conformes
- « … » — point de vue de <personnage> / légende / mensonge voulu : <pourquoi ce n'est pas une erreur>.

## Points à clarifier
- <information manquante> — empêche de conclure sur <C…> ; question proposée à l'Auteur : …

## Améliorations proposées (facultatives)
- <proposition> — intérêt : <clarté | cohérence | profondeur | jouabilité>.

## Bilan par axe
| Axe | Appréciation | Remarque |
|---|---|---|
| Forme | ✅ / ⚠️ / ❌ / sans objet | … |
| Terminologie | … | … |
| Narration | … | … |
| Cohérence | … | … |
| Chronologie / histoire | … | … |
| Crédibilité | … | … |
| Gameplay | … | … |
| Référentiel | … | … |

## Limites de l'audit
- Sources consultées : …
- Non consultées / introuvables : …

> Cette validation constate le respect des règles et décisions connues au <date>. Elle ne rend pas le contenu canonique.
```

Règles de remplissage :
- **Passage** = extrait exact, court, avec repère (section, ligne) ; jamais une paraphrase.
- **Correction proposée** : seulement pour les erreurs de **rédaction** ; une erreur de **conception** reçoit une piste, pas un texte de remplacement.
- Une anomalie = une ligne ; ne pas fusionner deux règles enfreintes.
- Ordre : par gravité décroissante, puis ordre d'apparition.
- Relecture de forme seule : la section « Validation canonique » porte « Non évalué (demande limitée à la forme) ».

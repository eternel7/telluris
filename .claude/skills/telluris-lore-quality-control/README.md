# telluris-lore-quality-control

Compétence Claude Code de **relecture, d'audit et de validation** des documents de lore de Telluris.

## Contenu

```
telluris-lore-quality-control/
├── SKILL.md                         instructions opérationnelles (chargées par Claude)
├── README.md                        ce fichier
└── references/
    ├── hierarchie_sources.md        ordre d'autorité, statut d'une information, couverture minimale
    ├── referentiel_qualite.md       critères des huit contrôles
    ├── protocole_validation.md      déroulé, arbre d'une contradiction apparente, gravité, verdicts
    └── modele_rapport.md            gabarit du rapport de validation
```

## Installation

1. Décompresser l'archive à la racine du dépôt `telluris`, de sorte que le dossier soit `.claude/skills/telluris-lore-quality-control/`.
2. Ouvrir (ou relancer) une session Claude Code dans le dépôt : la compétence apparaît dans la liste des compétences.

Pour un usage hors du dépôt, la copier dans `~/.claude/skills/` ; les contrôles canoniques exigent toutefois l'accès à `docs/lore/`, au dump `jsons/telluris-dump-*.json` et à la compétence `telluris-lore` — sans eux, l'audit se limite à la forme et le rapport le dit.

## Utilisation

Demandes types (la compétence se charge d'elle-même) :
- « Relis `docs/lore/cites/…md` » — audit complet.
- « Vérifie la cohérence de ce texte avec le canon » — audit canonique.
- « Corrige seulement l'orthographe » — relecture de forme, sans verdict canonique.
- « Valide ce brouillon ChatGPT avant de l'intégrer » — audit complet, statut de chaque affirmation.

Ou explicitement : `/telluris-lore-quality-control <chemin ou texte>`.

Le résultat est un **rapport** (verdict rédactionnel et verdict canonique séparés, anomalies classées Bloquant / Majeur / Mineur / Suggestion / À arbitrer, points à clarifier, bilan par axe, limites). Le document n'est **jamais réécrit sans demande** ; les « À arbitrer » sont posés à l'Auteur sous forme de questionnaire.

## Faire évoluer la compétence

La compétence ne recopie **aucun** élément du canon : elle renvoie aux sources (`docs/lore/redige/00_cahier_des_regles.md`, `docs/lore/chronologie.json`, `docs/lore/entites.json`, le dump, `telluris-lore`). Une décision nouvelle de l'Auteur se reporte là, sans toucher à cette compétence.

Modifier la compétence seulement pour :
- un nouveau **critère de qualité** → `references/referentiel_qualite.md` (dans le contrôle concerné) ;
- un changement de **l'ordre d'autorité** ou une nouvelle source formalisée → `references/hierarchie_sources.md` ;
- une nouvelle **gravité**, un nouveau verdict ou une étape → `references/protocole_validation.md` ;
- la **forme du rapport** → `references/modele_rapport.md`.

`SKILL.md` ne change que si les règles impératives ou la liste des fichiers changent.

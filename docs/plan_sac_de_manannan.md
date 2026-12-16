# Le sac de la grue — obtenir le sac de Manannán (rang A)

**État :** cadrage arbitré le 16/12/2026 (trois questionnaires de l'Auteur). **Rien en jeu** : `item:sac_de_manannan`
est en base avec sa marée, sans aucune source ; ni port sur la mer d'Irlande, ni île de Man.
**Récit canon :** `docs/lore/monde/20261102_sacs_des_legendes.md` § Le sac de Manannán.
**Mécanique du sac :** `docs/conception_contenants.md` (marée en temps réel, une relique par personnage).

---

## 1. Décisions de l'Auteur (16/12/2026)

| Sujet | Décision |
|---|---|
| Accès | **Traversée maritime** depuis un port neuf, ouverte **à marée haute** seulement |
| Port | **Nouveau port de pêcheurs**, côte nord-ouest de la carte d'Angleterre, face à l'île |
| Déclencheur | **Maître Villard de Honnecourt** (Cour des Arches, Lutècia) : il vend les copies, n'a jamais vu l'original et veut l'étudier |
| Sur l'île | **Illusions puis gardien** : une énigme de brume, puis un combat bref |
| Gardien | **Enbarr**, le cheval de Manannán qui court sur les vagues, **être unique** (espèce neuve) ; défi facultatif après la victoire, comme les gardiens de l'Hekla |
| Unicité | **Le sac revient toujours** à l'île (« de main en main, sans jamais se perdre ») : chacun ne le trouve qu'une fois. Ton mélancolique : la grue, la mémoire d'Aoife ; un PNJ doute que ce soit le vrai sac |
| Fin | **Le montrer à Villard ou le taire** : choix de dialogue, sans moteur neuf |
| Hors marée | Le passeur dit **dans combien de temps** la brume se lève (placeholder `{cycle_prochain}`) |

### Condition de cycle (moteur neuf, décidé)

- **Docs `cycle:<nom>`** (contenu) : plage horaire réelle et périodique, `{periode_s, fenetre_s, reference}` ;
  fenêtre **centrée** sur `reference` (convention de `contenants.maree_haute`).
- **Condition** : un cycle par son nom (`cycle:maree`) **ou** une plage brute écrite dans la condition ; négation
  `attendu` comme `event`.
- **Lue par** les dialogues (choix et nœuds) **et** l'accès (barrières, présences de lieu et de PNJ) : un prédicat
  partagé, comme `event` et `enigme_resolue`. Linter et banc 🧪 (forcer le cycle) compris.
- **`cycle:maree` = source unique de la marée** : le sac de Manannán le lit aussi. Doc absent ⇒ les variables
  `MAREE_*` actuelles (aucune migration, convention 4).
- **`cycle:nuit`** : ne porte que la **part de nuit**, **un tiers** du jour ; la période et la référence se lisent
  dans le calendrier (`CALENDRIER_HEURES_PAR_JOUR`, minuit de `CALENDRIER_ORIGINE`) : la nuit suit la durée du jour.
  Aujourd'hui : 40 min réelles sur un jour de 2 h, centrées sur minuit de Telluris.
- **Placeholder** `{cycle_prochain}` : temps jusqu'à la prochaine ouverture, calculé comme `prochaine_maree`.

## 2. Propositions du concepteur (à développer, sans revalidation)

### Lieux

- **Le port** (nom provisoire : *Havre-aux-Brumes*), sur la côte du Cumberland, face à l'île. Il compte trois
  sous-lieux : le quai et son **passeur** (service `traversee`, choix d'embarquement sous la condition `cycle:maree`),
  une **taverne** de pêcheurs où courent les rumeurs de brume, et une échoppe.
- **Traversées** : aller et retour, `traversee:*`, courtes, avec un danger marin léger.
- **L'île de Man** : une petite carte. Le **rivage** est l'arrivée ; la **lande des brumes** porte l'énigme ; le
  **tertre** porte le gardien et le sac.

### Séquence

1. **Villard** (rang A) raconte Aoife, la grue changée en sac, et désigne la mer d'Irlande. Aélis, à côté, n'y
   croit qu'à moitié.
2. **Le port** : on peut se renseigner à la taverne (🔎, rumeurs). Le passeur n'embarque qu'à marée haute, sinon il
   dit dans combien de temps.
3. **La traversée**, puis le **rivage**, où une grue se tient immobile (décor ; elle revient au retour).
4. **La lande des brumes** : énigme `reseau` ou `graphe` (sentiers qui se déplacent, faux rivages). Un échec ne fait
   rien perdre.
5. **Enbarr** garde le tertre. Il parle peu, ne hait pas et cède s'il est vaincu. Ensuite il revient à son poste en
   **défi facultatif** (XP et dépouille de monstre seulement).
6. **Le sac** : remis une fois par personnage, trace sur le personnage (première source de la règle « une relique
   par personnage »). Au départ de l'île, une réplique dit qu'il « attendra le suivant ».
7. **Retour chez Villard** : le montrer (réplique sur l'art des copies, trace au carnet, répliques changées de
   Villard et d'Aélis) ou le taire (le secret de l'île est gardé ; Villard est déçu).

### Chiffres

- XP : **400** à l'obtention, **200** pour le récit à Villard, quelle que soit la voie ; Enbarr donne son XP de monstre.
- Grade d'Enbarr : 4 à 5 (rang A, sous Échidna).

## 3. Production

- **Moteur** : condition `cycle` (`utils/acces.py`, `utils/pnj.py`, linter, banc 🧪) ; docs `cycle:*` au cache de
  contenu ; `utils/contenants.py` lit `cycle:maree` avec repli sur les variables ; placeholder `{cycle_prochain}` ;
  vérifier que le service `traversee` revalide la condition du choix côté serveur ; trace « relique reçue ».
- **Contenu** : un seul générateur `dev/gen_sac_de_manannan.py` → **un seul** `jsons/sac_de_manannan_a_importer.json`
  (cycles, port, traversées, île, Enbarr, énigme, PNJ et dialogues, quête de Villard).
- **Images** : lot Gemini (CLAUDE.md § 22) pour le port, l'île, Enbarr et la scène d'énigme. Le coût est annoncé avant
  de soumettre ; les grilles se relèvent une fois les images déposées.

## 4. Continuité

| Décision | Contexte | PNJ | Conséquence immédiate | Différée |
|---|---|---|---|---|
| Montrer ou taire le sac | retour à Lutècia | Villard, Aélis | réplique, carnet | répliques de Villard et d'Aélis ; savoir des copies |
| Défier de nouveau Enbarr | après la victoire | Enbarr | combat facultatif | — |

## 5. Reste ouvert

- Nom définitif du port.
- Le doute du PNJ sur l'authenticité du sac : qui le porte (marin, Villard, Aélis) ?

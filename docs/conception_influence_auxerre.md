# Influence des personnalités à Auxerre

**Statut** : structure arbitrée par l'Auteur le 10/12/2026 (un questionnaire) ; en jeu à l'import de `jsons/influence_auxerre_a_importer.json`.
**Socle** : `docs/conception_interactions_influence.md` (moteur) ; canon `docs/lore/systemes/20261201_influence_politique.md` (§ 13, fiche d'Auxerre).

## 1. Cadre (fiche politique)

| Trait canon | Conséquence |
|---|---|
| Comte héréditaire, reconnu par le conseil | Le comte est une personnalité, pas le conseil ; Josselin rappelle que « reconnaître » peut se refuser |
| Conseil : échevins, Templiers de la mine, Paladins des convois, maître de Guilde | Un siège chacun |
| Aucun portail transversal | Aucun Architecte |
| Bûcherons et charbonniers exclus, hors les murs | Pègre = les Bons Cousins charbonniers |
| Lutècia fixe le prix des cristaux | La Hanse de l'eau est **perdante** de ce qui contourne son prix |
| Conflit : le partage du produit de la mine | Une lecture par intermédiaire (taxe, parts, rythme des descentes, prix) |

## 2. Les sièges

| Siège | Personnalité | Intermédiaire | Antichambre |
|---|---|---|---|
| Comte | **Hugues de Noyers**, humain | **Josselin de Chablis**, hobbit, chambellan | **Palais comtal** (neuf, porte (42,28)) |
| Échevins | **Mahaut de Vermenton**, naine, première échevine | **Colin de Saint-Bris**, humain, clerc | Palais comtal |
| Templiers | **Aymar de Seignelay**, elfe, commandeur | George Dourdan (relu) | Temple-portail de Saint-Austrelin |
| Paladins | Dame Éléonore de Rochefort (relue) | **Gervais d'Appoigny**, ogre, garde-magasin | Cathédrale Saint-Étienne (l'entrepôt) |
| Guilde | Gautier de Valcroix (relu) | Borin Barbe-de-Jais (relu) | Comptoir du Bastion |
| Temple | Révérend Malakor (relu) | **Hersende de Courson**, elfe, sacristine | Marches de Saint-Eusèbe |
| Pègre | **le Maître de la vente**, ni nommé ni vu | **Fanchon « la Suie »**, hobbit, charbonnière | **Charbonnière des Bons Cousins** (neuve, hors les murs, porte (83,15)) |

- La garde relève du comte : pas de siège propre.
- Frère Martin et Dame Éléonore quittent la cathédrale avec le convoi (conditions de présence) : l'intermédiaire des Paladins est un garde-magasin, toujours là.
- **Bons Cousins** : adaptation des Bons Cousins Charbonniers (compagnonnage forestier) — la « vente », les cousins, l'hospitalité due au cousin, les signes de reconnaissance (coups frappés sur une souche, qui changent). Le Maître ne gouverne rien : il dit où se tient la vente et qui en est.

## 3. Offres

Vingt-trois offres (kill, collect, visite, transport) ; aucune ne rapporte d'objet. Offres « connu » toujours payées par un perdant :

| Offre | Donneur | Perdant |
|---|---|---|
| Des sacs qui pèsent trop (visite de la charbonnière) | comte | Maître de la vente |
| Le prix de Lutècia (visite de la Grève) | échevine | Hanse de l'eau |
| Un cristal rendu au temple | Templiers | Gautier |
| De la cire pour les sceaux | Paladins | Templiers |
| Les parts des aventuriers (visite du temple-portail) | Gautier | Templiers |
| Ceux qui n'ont pas de banc (remèdes à la charbonnière) | Malakor | comte |
| Un sac de charbon pour la Montagne (cristal hors taxe) | Maître de la vente | comte |

- **Souvenirs** : convoi de Lutècia → Éléonore Respect + ; bûcherons ramenés → Gautier et le Maître de la vente Confiance +.
- **Mémoire des répliques** : Dun-les-Places (Josselin), caisses de Borin (Colin), convoi (Gervais), Escolives (Hersende), bûcherons (Fanchon).
- Fanchon reçoit les livraisons (réplique « livrer »).

## 4. Réalisation

Générateur `dev/gen_influence_auxerre.py` ; images `dev/gen_images_influence_auxerre.py` (8 portraits, 2 lieux) ; verrouillé par `tests/test_influence_auxerre.py`. Dépend des champs `souvenirs` de `utils/influence.py` (extension de Mu).

Chasse, escorte et énigme : `dev/gen_influence_quetes_politiques.py` (22/12) ; aucun secours tiré (aucun lieu de péril ouvert).

Choix au rendu : même générateur (22/12).

**Pas encore** (mécanique absente) : affaires disputées (paire naturelle : Templiers ↔ Guilde sur le rythme des descentes), milieux.

---
name: telluris-tests
description: How Telluris tests are built and run — pytest collection requirements on the agent's machine, dev/check_js.js (syntax of inline template JS and templates/scripts/*.js), and the dependency-free Node harnesses dev/test_*_client.js that EXECUTE client JS — extracting pure functions from templates by name, vm.runInThisContext vs createContext realms, seeding globals (VOCAB, PORTE_* constants), what each harness locks and what is out of reach without jsdom. Load when adding or changing a test harness, writing a client JS function that deserves a test, when a Node harness or check_js fails in a puzzling way, or when pytest fails to collect locally.
---

### Lancer toute la suite (agent, Git Bash)
```bash
python -m pytest tests/ -q
for f in dev/check_js.js dev/test_*_client.js; do out=$("/c/Program Files/nodejs/node.exe" "$f" 2>&1) || { echo "ÉCHEC $f"; echo "$out"; }; done
```
Annoncer le nombre de tests passés avant de clore (CLAUDE.md §14).

### Groupe `lent` (pytest.ini : `addopts = -m "not lent"`)
- Hors défaut : vrai corpus (`test_chronologie` `test_vraie_source_*` / citations, `test_lore` corpus + liens du README) et vrais dépôts git (`test_serveur` : `pytestmark_git`, `verifier_code_du_depot`).
- `-m ""` = toute la suite ; `-m lent` = les lents seuls. Un nouveau test > ~1 s porte `@pytest.mark.lent`.
- ⚠️ `Z:` est un partage réseau : un `stat` y coûte 2-3 ms. Lister par `os.scandir`/`os.walk` (type sans stat), jamais `listdir` + `isfile` ni `rglob` + `is_file` — c'est ce qui faisait 86 s de chronologie. bcrypt de fixture : `gensalt(rounds=4)`.


### Collecte pytest en local
`tests/` importe `utils/*` → `routers/*` : il faut `pytest` + `fastapi Jinja2 couchdb2 bcrypt pyjwt[crypto] authlib httpx itsdangerous` (la ligne du `docker-compose.yml` **sans `uvicorn` ni `Pillow`**). L'exe pytest vit hors `PATH` (`~/AppData/Roaming/Python/Python314/Scripts`) → `python -m pytest`.

- CouchDB injoignable : `db/config.py` pose `server`/`db` à `None` à l'import, ses helpers renvoient `None` — les tests purs se collectent.
- ⚠️ **Pillow importé paresseusement** (`utils/grille_image.py`, `utils/lieux.py`, `routers/animations.py`) : un import en tête casserait la collecte.
- Hasard **injecté** (`rand_fn`/`des_fn`), jamais `random` direct ; une fixture de compagnon porte `caracteristiques_current`.


### Tester un générateur `dev/gen_*.py` lancé contre le dump
⛔ **RÈGLE ABSOLUE (CLAUDE.md § 14 bis) : un test de générateur passe AVANT comme APRÈS l'import de son lot.** `BASE` = le dump le plus récent, qui **peut déjà contenir le lot** : ce n'est jamais l'état « d'avant ».
- **Interdit** : comparer à `BASE` comme à l'avant (`apres[:-1] == BASE[x]["pnj"]`, `avant = BASE[pid][…]["choix"]`), affirmer `delta == X`, lire la sortie brute de `G.generer` (un doc déjà au dump n'y est plus ⇒ `KeyError`).
- **Toujours** : `DOCS = VueGeneree(BASE, G.generer(BASE))` (`tests/vue_generee.py`) et `MONDE = dict(BASE, **lot)` ; affirmer l'**état final** dans `MONDE`. Ce qui doit rester intact se compare à `BASE` **privé de ce que le lot ajoute** (filtrer l'entrée, le choix, la clé du lot). Delta : `⊆ X`, jamais `== X`.
- **Vérifier les deux états avant de livrer** : contre un dump qui n'a pas le lot (antérieur), et contre `BASE + lot` (le test d'idempotence `delta(generer(BASE + lot), BASE + lot) == []` est obligatoire).
- ⚠️ `not in BASE` sélectionne les docs neufs : après l'import, la sélection est vide et le test passe **à vide**. La remplacer par la liste des docs que le lot écrit.
- **Choix visibles d'un nœud** : `tests/choix_visibles.py` (`contexte(…)`, `visibles(doc, noeud, ctx)`), jamais un contexte de dialogue recopié dans un test.
- Un contrôle « aucune autre source de X » qui cherche l'id dans le texte des docs ne compte pas une recette qui **consomme** X (`matieres_premieres`) : seule celle qui le **produit** (`objet_final`) en est une source (`test_le_cristal_jaune_ne_vient_que_des_coffres_de_donjon`).


### `tests/test_routes.py` — routes HTTP (lecture `ast`, rien n'est importé)
- Fonction à `Depends(...)` sans décorateur de route (hors dépendances) ; route déclarée deux fois ; URL `/api/…` / `/admin/…` littérale du client qui n'est le début d'aucune route.
- ⚠️ Une URL **concaténée** (`'/api/banc/' + action`) n'est vue qu'en préfixe : seul le contrôle du décorateur la couvre. Code client mort sans route : `URLS_SANS_ROUTE`, commenté.


### `dev/check_js.js` — syntaxe
- Neutralise les expressions Jinja en **`(0)`**, pas `0` : `{{ liste | tojson }}.forEach(...)` deviendrait `0.forEach(...)`, faux positif garanti.
- Contrôle aussi **`templates/scripts/*.js`**, fichier entier = un bloc : les `<script src=…>` n'ont pas de corps dans la page, ces fichiers n'étaient couverts par rien.
- ⚠️ Ne jamais écrire une balise d'ouverture de script en toutes lettres dans un **commentaire HTML** : `check_js` la prend pour un vrai bloc et contrôle du texte français.


### Harnais d'exécution — la méthode
Aucune dépendance (ni `package.json`, ni second écosystème), code 1 en échec, helper `t(nom, fn)`.

- **Extraction** : les fonctions **pures** sont extraites du template **par nom** (accolades équilibrées, `extraire(nom)`), les constantes aussi (`extraireConst`, ex. `PORTE_*`) plutôt que recopiées — une recopie dérive en silence.
- ⚠️ **Lire le template par `dev/_template_js.js`** (`lireAvecIncludes`, `scriptsInline`), jamais `fs.readFileSync` brut : le mode Lieux vit dans `part-lieux-*.html`, un template lu sans ses `{% include %}` développés rend « fonction introuvable ».
- **Chargement direct** quand la logique vit dans `templates/scripts/` : `nav.js` → `deplacement.js` (→ `voies.js`).
- `escapeHtml` vient de `require('./_echapper')` (pose `scripts/echapper.js` en global), jamais d'une copie dans le harnais.
- ⚠️ **`vm.runInThisContext`, pas `vm.createContext`** : un contexte séparé est un autre *realm*, ses tableaux ont un autre prototype `Array` et `assert.deepStrictEqual` les refuse tous. Le realm du test permet aussi de **semer des globales** sur `globalThis` : `VOCAB` (dialogues — vocabulaire servi par le serveur), les globales de `_reappliquerPortes` (resize, pour éprouver l'idempotence).
- Une fonction testable prend ses données **en paramètres** au lieu de lire l'état de page (`dejaPris` de `_prochainLinkId`, `tenanciers` de `_lotDocs`).
- ⚠️ **Hors de portée sans jsdom** : rendu DOM/SVG/canvas, visées, clic long, ordre mobile, overlays — à vérifier à l'écran (CLAUDE.md §15). Chaque harnais le liste dans son en-tête.


### Ce que verrouille chaque harnais
| Harnais | Cible | Classe de bug fermée |
|---|---|---|
| `test_slots_client` | barre de slots (`combat_telluris.html`) | à qui appartient ce que j'affiche et ce que j'écris (`acteurCompagnonId`) |
| `test_pieges_client` | `play_town` | pièges hors combat : cases contournées par le trajet au clic, textes des toasts |
| `test_deplacement_client` | `scripts/deplacement.js` | les **seules** règles de marche du jeu — aucune n'existe côté serveur |
| `test_voies_client` | `scripts/voies.js` | régions, goulots (coin, eau, brèche de 2), Tarjan itératif, chemins, coupe |
| `test_archives_client` | `scripts/archives.js` | livre resté ouvert loin de son rayon ; id de livre dans un `onclick` ; temps de réponse compté mesure débranchée ; route appelée inexistante |
| `test_banc_client` | `scripts/banc_test.js` | corps de condition (id / lieu / rang, poser-retirer), échéance, carte de quête échappée sans `onclick`, part inclus SOUS `{% if banc_test %}` |
| `test_voies_monde_client` | `scripts/voies_monde.js` | trous isolés, `bouton:false` (piège), traversée (sans entrée), porte sur 0, portail écarté, mer/bord, chemin A→B, `navAllows` nav vide |
| `test_zones_effet_client` | `scripts/zones_effet.js` + `apercuZone` du combat | géométrie d'aperçu qui MENT sur ce qui va brûler (mêmes cas que `tests/test_zones_effet.py`, valeurs comprises) ; survol laissé armé sur un jeton réutilisé |
| `test_jetons_client` | `scripts/jetons.js` + occupation/traversée du combat | portée ou cases prises qui divergent du serveur (mêmes cas que `tests/test_jetons.py`) ; grand allié non jouable qui bloque au lieu de se traverser |
| `test_murs_client` | murs du combat (`casesDuMur`/`casesVisablesMur`/`murBarrant`), planches (`scripts/murs.js`) | aperçu qui diverge de `murs.cases_barre`/`cases_anneau` ; segment franchi ou non frappable ; vue à travers un mur plein |
| `test_saut_client` | ciblage de SAUT (`casesSaut`/`peindreCasesSaut` du combat) | le seul ciblage qui vise une CASE : cases offertes qui divergent de `_verifier_saut` (le mur doit se franchir, pas s'habiter) ; `pointer-events`/`z-index` oubliés sur `.zone-case.destination`, donc un clic jamais reçu ; cases laissées peintes après annulation |
| `test_vue_combat_client` | `syncViewSize` (`combat_telluris.html`), contre un modèle de mise en page | `--step`/`--view-width` qui varient d'un tick à l'autre sans action utilisateur (rétroaction barre de défilement ↔ largeur mesurée) ; écriture ou coupure d'animation sur une notification sans effet |
| `test_resize_client` | redimensionnement (`admin_map_editor.html`) | `nav`/zones/portes rééchantillonnés, recalage idempotent |
| `test_lieu_form_client` | formulaire de lieu | capacités ; fusion (`progeniture`, `pnj[1..]`, clés inconnues) |
| `test_donjon_form_client` | section 🏰 du formulaire de lieu | fusion donjon/salle, changement ou retrait de donjon, `_id` neuf, porte gardée simple vs personnalisée, passages ; « ouvrir puis enregistrer » sans effet |
| `test_connexions_client` | formulaire de connexion | `link:*` écrasé ; clés du doc/nœud perdues ; case posable |
| `test_portes_client` | portes de rempart | ordre des nœuds (porte qui change de côté) ; 5 `_id` ; clés perdues |
| `test_defauts_zones_client` | exclusions de défauts de zones (`admin_map_editor.html`, panneaux Rencontres/Ressources) | bascule qui retire ou rétablit un défaut dans une autre zone que celle cliquée ; « toutes zones » rouvert d'un coup |
| `test_aide_editeur_client` | visite guidée « ? » de `/admin/editor` (`AIDE_ED_ETAPES`) | appel réseau, `setMode`, clic simulé ou champ affecté dans la visite ; cible d'étape renommée ; Échap qui fermerait aussi un panneau de l'éditeur |
| `test_guilde_client` | maison de guilde | étape sautée ou maison dédoublée ; `relation_lieu` écrasé ou clés perdues des docs réécrits ; bureau avec `sous_categorie` |
| `test_lot_lieux_client` | lot de lieux | N boutiques ⇒ un seul `link:*` ⇒ boutiques sans porte |
| `test_gestion_lieux_client` | `/admin/lieux` + contrat `LIEUX_HOTE` | globale d'éditeur lue par la part (ReferenceError au clic sur l'autre page) ; clé de contrat absente ; lignes affichées envoyées aux outils ; 📍 hors région principale ; 🧾 d'une connexion hors liste |
| `test_dialogues_client` | `/admin/dialogues` | fusion doc/nœud/choix ; atteignabilité **avec** les nœuds de service |
| `test_proprietes_client` | panneaux 🏠 Propriétés et 📦 Coffre (`play_town_telluris.html`) | nom saisi ou tiré non échappé ; sections exigées confondues (type, capacités, installés/disponibles, PNJ, activités) ; geste de gestion offert à un visiteur ; dépôt/don non grisé pour un visiteur, vol présenté au bon rôle |
| `test_colonisation_client` | panneau de l'implantation (`scripts/colonisation.js`, chargé tel quel) | nom de lieu, de fondateur ou texte de demande non échappé ; geste de gestion offert à un visiteur ; décision du fondateur offerte à l'associé ; modèle présélectionné au changement de palier |
| `test_contenants_client` | fenêtre 👜 d'un contenant (`_ctnPeutRanger`/`_ctnPeutSortir`/`_contenanceTexte`/`_mareeTexte`, `play_town_telluris.html`) ; contenants DESTINATAIRES (`destinationsTransmettre` de `scripts/transmettre.js`, `_grpRentre` ; `lootContenants`/`lootCle`/`lootJauge`/`_lootEsc` de `combat_telluris.html`) | flèche active que le serveur refuse (contenant dans un autre, place ou charge dépassée) ; refus déduit d'une charge MASQUÉE hors marée ; durée de marée lue en millisecondes ; contenant oublié des destinataires ou d'un escorté proposé |
| `test_transmettre_client` | menu ⇄ Transmettre (`scripts/transmettre.js` chargé tel quel) : `destinationsTransmettre`, `trmMemeEmplacement`, `trmPosition`, `transmettreBtn` ; sites d'appel de /play | emplacement source proposé (422) ; porteur, contenant ou sol oublié ; place mal calculée ; menu hors fenêtre ; adresse injectée ; « Poser » resté dans /play |
| `test_sorties_client` | sorties de `/play` (🛡 Emblème, « ‹ Retour », menu ⚙️) et de `/embleme` (bandeau, « ‹ Accueil ») | double-clic sur « ‹ Retour » qui quitte la partie (garde `_emblemePermis`) ; « ✕ Fermer » oublié ; 🛡 appelé sans son bouton (garde perdue) ; liste des personnages rendue fixe par le `nav {}` de part-nav-css |
| `test_fiche_objet_client` | fiche objet (`_effetsChips`/`_effetsRow`/`_porteeArme`, `play_town_telluris.html`) | effet affiché que le moteur n'applique pas (+PV/+PM/buffs/⏳ d'une pièce portée) ; effet de coup d'une arme à durée présenté comme celui du porteur ; esquive/canalisation portées invisibles ; portée de jet sans le bonus de F |
| `test_sons_client` | `scripts/sons.js` (+ `SONS_JOURNAL` de `combat_telluris.html`) | route de `SONS_API` qui n'existe pas dans `routers/` (action muette sans un mot) ; fichier cité absent de `resources/sounds` ; correspondance partielle d'URL (`api/equipement` ≠ `equip`), `*` = un segment ; variante hors liste |
| `test_session_client` | `scripts/session.js` | session morte (401 ou `x-session: aucune`) qui ne renvoie pas vers `/auth` ; double navigation ; réponse normale ou d'une autre origine altérée ; enveloppe posée deux fois |
| `test_attente_client` | `scripts/attente.js` | barre ou curseur montrés avant le délai ou laissés après la dernière réponse ; bouton du clic non rendu (succès ET échec réseau) ; double clic non avalé ; fetch hors de la tâche du clic rattaché au bouton ; sondage `x-attente: non` ou autre origine compté |
| `test_conflit_client` | `scripts/conflit.js` | libellé de conflit 409 du serveur (relu dans les routeurs) non reconnu par le client ; message adouci qui garde « Erreur »/« Conflit » ; page qui ne charge pas le script |
| `test_chronologie_client` | frise `/admin/lore/chronologie` | projection t → px discontinue ou non monotone entre ères ; couloirs qui se chevauchent ; filtres ET/OU, recherche sans accents ; regroupement multi-valeurs ; contemporanéité avec incertitudes ; export du sous-ensemble (bruts, ordre de la source) ; clic / appui long / glissement ; transposition paysage ↔ portrait ; lit d'un fleuve (`chronoRiviere` : a croissant, source/embouchure effilées, paliers en rampe, ère repliée) ; colonnes des fleuves (`chronoFleuves` : une colonne par événement, cité et bandeau hors repères, filtre) |
| `test_lore_client` | `/admin/lore` + `scripts/lore_reglages.js` | filtre de l'index (titre local OU trouvé par la recherche plein texte, thèmes en union) ; statut lu / modifié / nouveau / non lu ; pliage sans accents à longueur constante et occurrences sans chevauchement (surlignage `?q=`) ; plages « canon d'abord » sous un h2 🤖 ; réglages bornés |
| `test_graphe_recettes_client` | `/admin/recettes-graphe` | voisinage (profondeur, famille gratuite, famille repliée, cycle) ; filtres seuls et combinés ; rôles ; recherche accents/métier ; rangs du réseau complet ; disposition idempotente ; état ↔ URL ; liens de fabrication (interrupteur, filtre de métier, rôles inchangés) ; orphelins (mode, exergue, colonnes par catégorie) ; filtre sur mesure (exclure/seulement, URL) |

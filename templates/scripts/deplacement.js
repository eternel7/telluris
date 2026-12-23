// deplacement.js — RÈGLES DE MARCHE et grisage des flèches, PARTAGÉS entre play_town,
// combat et le mode « test de déplacement » de l'éditeur de carte.
//
// ⚠️ IL N'Y A AUCUNE RÈGLE DE MARCHE CÔTÉ SERVEUR. La branche x/y de `move_character`
// (`routers/user.py`) ne valide QUE les bornes : ni terrain, ni `nav`. Ce fichier ne
// « double » donc pas une règle du serveur — IL EST LA RÈGLE, et `dev/test_deplacement_client.js`
// en est le seul test. (Corollaire : une requête forgée traverse les murs — à traiter avec
// les trous d'auth déjà listés, hors périmètre.)
//
// Chargé en <script> classique (pas de module), APRÈS `nav.js` dont `pasAutoriseLocal`
// dépend (`navAllows`). Ces const/function sont visibles dans le script inline de la page.
//
// TROIS règles de case coexistent dans le jeu, et elles sont VOLONTAIREMENT différentes :
//   • exploration      : `=== 1`            (ce fichier : `caseType1`)
//   • combat / guidage : `>= 1 && != 3`     (ce fichier : `caseFranchissable`)
//   • voile du mode Lieux (éditeur) : `>= 1` (`_caseAccessible`, dans le template)
// et une quatrième, d'OUTIL seulement :
//   • pays (voies du monde, /admin/cartes-monde) : 1 ou 5 (ce fichier : `casePays`) — ⚠️ PAS
//     celle des flèches de /play, qui gardent `=== 1` sur une carte de pays (choix de l'Auteur).
// Un mode test bâti sur `>= 1` validerait des chemins que le joueur ne peut pas emprunter.

// Terrain « falaise » : franchissable en combat pour un volant seulement.
const TERRAIN_FALAISE = 3;

// Sol « normal » praticable — miroir de `combat._is_type1`. C'est LA RÈGLE D'EXPLORATION
// (destination exactement 1) ET celle du placement initial d'un acteur.
function caseType1(cells, x, y) {
	if (!cells) return false;
	const row = cells[y];
	return !!row && row[x] === 1;
}

// Règle de case d'EXPLORATION d'une valeur de terrain, VOL compris — celle des flèches de
// play_town (matrice `ACCESS.access` résolue par le serveur). À pied : exactement 1
// (`caseType1`). En VOL MAGIQUE (utils/vol.py) : tout terrain praticable (>= 1) — eau,
// falaise, terrain difficile. Jamais un mur (0 / -1), et les murs `nav` restent à la charge
// de l'appelant : on survole un obstacle naturel, on ne traverse pas une maison.
function accesExploration(v, volant) {
	return volant ? v >= 1 : v === 1;
}

// Miroir de `combat._walkable` : praticable (>= 1) et, sauf vol, pas une falaise.
// C'est la règle du COMBAT et celle du flood fill de placement (`_reachable_region`).
function caseFranchissable(cells, x, y, volant) {
	if (!cells) return true;
	const row = cells[y];
	if (!row || !(row[x] >= 1)) return false;
	return !!volant || row[x] !== TERRAIN_FALAISE;
}

// L'acteur de combat (snapshot) VOLE-t-il ? Miroir de `combat._can_fly` : `volant` = ailes
// d'une espèce taguée `vol` (`_appliquer_couvert`, retirées sous couvert), `vol_magique` =
// sort de vol vivant (dérivé de ses effets par `_refresh_snapshot_stats`, insensible au
// couvert). Un acteur absent ne vole pas.
function acteurVole(a) {
	return !!(a && (a.volant || a.vol_magique));
}

// Deux acteurs peuvent-ils PERMUTER leurs cases ? Chacun doit pouvoir TENIR sur celle de
// l'autre — règle du COMBAT (`caseFranchissable`), donc symétrique par construction : un
// joueur volant posé sur une falaise n'échange pas avec une monture qui l'y suivrait mal.
// `a` / `b` : { x, y, volant }. Miroir de `combat._echange_possible` (utils/combat.py).
//
// ⚠️ Rien à vérifier du côté `nav` : `getFinalMask` est bidirectionnel, le contrôle du pas
// aller couvre déjà la direction retour.
function echangePossible(cells, a, b) {
	return caseFranchissable(cells, b.x, b.y, a.volant)
		&& caseFranchissable(cells, a.x, a.y, b.volant);
}

// Le pas (dx,dy) depuis (x,y) est-il permis EN EXPLORATION ?
//
// ⚠️ Rend un MOTIF, pas un booléen. Toute la valeur du mode test est de répondre à
// « POURQUOI cette flèche est-elle grise ? » — un booléen jette justement la seule
// information qu'on est venu chercher. play_town ignore `raison`, l'éditeur l'affiche.
function pasAutoriseLocal(cells, nav, dims, x, y, dx, dy) {
	// Bornes en `< cols` : `cells` s'indexe 0..dim-1. (⚠️ Le garde serveur, lui, teste
	// `<= dimensions.x` — borne INCLUSIVE, donc une colonne hors grille y passe. Défaut
	// connu, documenté dans `utils/chasse.py` ; on suit ici ce que le joueur peut cliquer.)
	const nx = x + dx, ny = y + dy;
	if (!dims || nx < 0 || nx >= dims.x || ny < 0 || ny >= dims.y) {
		return { ok: false, raison: 'hors carte' };
	}
	if (!caseType1(cells, nx, ny)) {
		const row = (cells || [])[ny];
		const v = row ? row[nx] : undefined;
		return { ok: false, raison: v === undefined ? 'case absente de cells' : `terrain ${v}` };
	}
	// ⚠️ `nav` est BIDIRECTIONNEL (`getFinalMask` vérifie la source ET la cible) : toujours
	// passer par `navAllows` de nav.js, jamais par un `mask & bit` maison.
	if (!navAllows(nav, x, y, dx, dy)) return { ok: false, raison: 'mur nav' };
	return { ok: true, raison: '' };
}

// Valeurs de terrain praticables d'une CARTE DE PAYS pour le tracé des voies du monde
// (`templates/scripts/voies_monde.js`) : la terre (1) et l'eau (5) ; 0 = hors pays et cadre.
const TERRAINS_PAYS = [1, 5];
function casePays(cells, x, y) {
	if (!cells) return false;
	const row = cells[y];
	return !!row && TERRAINS_PAYS.includes(row[x]);
}

// Prédicat de CASE de la règle nommée (source unique de `pasAutoriseRegle` et des nœuds du tracé
// des voies) : 'combat' → `caseFranchissable`, 'pays' → `casePays`, sinon exploration (`caseType1`).
// ⚠️ `caseFranchissable(null, …)` rend true : l'appelant passe toujours une grille.
function caseTientRegle(regle, cells, x, y) {
	if (regle === 'combat') return caseFranchissable(cells, x, y);
	if (regle === 'pays') return casePays(cells, x, y);
	return caseType1(cells, x, y);
}

// Le pas (dx,dy) est-il permis sous la RÈGLE nommée ? `'exploration'` (=== 1, les flèches de
// play_town), `'combat'` (>= 1 && != 3, combat et guidage 🧭) ou `'pays'` (1 ou 5, voies du
// monde). Toute autre valeur ⇒ exploration.
// SOURCE UNIQUE du mode test de l'éditeur ET du tracé des voies (scripts/voies.js) : ce que le
// jeton refuse et ce que les régions coloriées disent ne peuvent pas diverger.
//
// Régime COMBAT : même géométrie, seul le prédicat de CASE change. Une case type 1 dont toutes
// les sorties sont en terrain 2 est joignable en combat et INJOIGNABLE à pied — `_reachable_region`
// inonde avec `_walkable` (>= 1, le terrain difficile servant de tissu conjonctif) là où
// l'exploration exige `=== 1`.
function pasAutoriseRegle(regle, cells, nav, dims, x, y, dx, dy) {
	if (regle !== 'combat' && regle !== 'pays') return pasAutoriseLocal(cells, nav, dims, x, y, dx, dy);
	const nx = x + dx, ny = y + dy;
	if (!dims || nx < 0 || nx >= dims.x || ny < 0 || ny >= dims.y) {
		return { ok: false, raison: 'hors carte' };
	}
	if (!caseTientRegle(regle, cells, nx, ny)) {
		const v = ((cells || [])[ny] || [])[nx];
		return { ok: false, raison: v === undefined ? 'case absente de cells' : 'terrain ' + v };
	}
	if (!navAllows(nav, x, y, dx, dy)) return { ok: false, raison: 'mur nav' };
	return { ok: true, raison: '' };
}

// ── Déplacement AU CLIC de play_town (mode ⚙️ « Déplacement au clic ») ──────────────
// Même règle que les flèches de play_town, appliquée de proche en proche : case
// `accesExploration` (vol compris) et pas `navAllows`. Bornes = celles de `cells`.

// Cases joignables à pied (ou en vol) depuis (x, y) en `portee` pas au plus : BFS 8 directions.
// Rend une Map "x,y" → { d, px, py } (d = nombre de pas, px/py = case précédente ; le
// départ a d = 0 et px = py = null). `evitees` : Set de "x,y" que le trajet ne prend jamais
// (pièges repérés) — les flèches, elles, y mènent toujours.
function casesJoignablesExploration(cells, nav, x, y, portee, volant, evitees) {
	const out = new Map();
	if (!Array.isArray(cells) || !cells.length) return out;
	const rows = cells.length;
	out.set(`${x},${y}`, { d: 0, px: null, py: null });
	let front = [[x, y]];
	for (let d = 1; d <= portee && front.length; d++) {
		const suivant = [];
		for (const [cx, cy] of front) {
			for (const [, dx, dy] of VALID_MOVES) {
				const nx = cx + dx, ny = cy + dy;
				if (ny < 0 || ny >= rows || nx < 0 || nx >= (cells[ny] || []).length) continue;
				const cle = `${nx},${ny}`;
				if (out.has(cle) || (evitees && evitees.has(cle))) continue;
				if (!accesExploration(cells[ny][nx], volant)) continue;
				if (!navAllows(nav, cx, cy, dx, dy)) continue;
				out.set(cle, { d, px: cx, py: cy });
				suivant.push([nx, ny]);
			}
		}
		front = suivant;
	}
	return out;
}

// Pas successifs {dx, dy} du départ jusqu'à (cx, cy), lus dans le résultat de
// `casesJoignablesExploration` ; `null` si la case n'y est pas.
function cheminVers(joignables, cx, cy) {
	let n = joignables && joignables.get(`${cx},${cy}`);
	if (!n) return null;
	const pas = [];
	let x = cx, y = cy;
	while (n && n.px !== null) {
		pas.unshift({ dx: x - n.px, dy: y - n.py });
		x = n.px; y = n.py;
		n = joignables.get(`${x},${y}`);
	}
	return pas;
}

// Case du monde sous un point (px, py) de la vue — `cote` = côté en px de la vue carrée,
// `distView` = cases visibles par côté, `pos` = case du personnage. Miroir du `transform`
// de `img#bg-image` : la case (pos.x, pos.y) commence à `(distView/2 - 0.5) × case`.
function caseCliquee(px, py, cote, distView, pos) {
	const c = cote / distView;
	const o = distView / 2 - 0.5;
	return { x: pos.x + Math.floor(px / c - o), y: pos.y + Math.floor(py / c - o) };
}

// Grisage des flèches d'un pavé — LE SEUL JOINT partagé par les trois pages.
//
// ⚠️ Prend des PRÉDICATS, pas des données : play_town lit un masque et une matrice d'accès
// RÉSOLUS PAR LE SERVEUR (`ACCESS.access` / `ACCESS.nav`), le combat interroge son état de
// partie, l'éditeur lit `cells`/`nav` en local. Lui passer une grille obligerait play_town à
// en reconstruire une qu'il n'a pas. Ce qui est mutualisé, c'est le PARCOURS DU DOM —
// précisément ce qui était écrit deux fois dans play_town.
//
// ⚠️ `exergue` est OPTIONNEL : absent ⇒ `.btn-highlight` n'est pas touchée. Ni le combat ni
// l'éditeur n'ont de guidage, et l'éditeur ne définit même pas cette classe.
//
// ⚠️ `data-sdx`/`data-sdy` sont des directions d'ÉCRAN : on les repasse telles quelles au
// prédicat de la page, sans jamais les interpréter ici — les interpréter ferait mentir les
// flèches dès que la caméra de combat pivote.
function majFleches(racine, opts) {
	const o = opts || {};
	const scope = racine || document;
	scope.querySelectorAll('[data-sdx]').forEach(btn => {
		const dx = parseInt(btn.dataset.sdx, 10);
		const dy = parseInt(btn.dataset.sdy, 10);
		const r = o.autorise ? o.autorise(dx, dy, btn) : { ok: true };
		const ok = (r && typeof r === 'object') ? !!r.ok : !!r;
		btn.disabled = !ok;
		if (o.exergue) {
			btn.classList.toggle('btn-highlight', ok && !!o.exergue(dx, dy, btn));
		}
	});
}

// Verrouille (ou rouvre) toutes les flèches d'un pavé — le temps d'une requête en vol.
function verrouillerFleches(racine, bloque) {
	(racine || document).querySelectorAll('[data-sdx]').forEach(b => { b.disabled = !!bloque; });
}

// voies_monde.js — TRACÉ DES VOIES DU MONDE : les cartes de pays et ce qui les relie.
//
// Où circule-t-on VRAIMENT, d'une carte à l'autre ? Un graphe ORIENTÉ à l'échelle de la case :
//   • sur chaque carte, les pas de la règle MONDE_REGLE (`voiesGraphe`, `pasAutoriseRegle`) :
//     cases à 1 ET à 5 accessibles, case à 0 inaccessible, murs nav ;
//   • les CONNEXIONS (`link:*`) : un nœud sur une carte = sa case, un nœud ailleurs (ville, quai,
//     temple…) = un BLOC unique par lieu (son intérieur n'est pas jugé ici). Orientées : on ne part
//     pas d'un nœud `bouton: false` (`lieux.depart_interdit`) ;
//   • les TRAVERSÉES maritimes (`traversee:*`) : quai de départ → lieu d'arrivée.
// Une case de porte hors règle (0) reçoit quand même ses pas sortants (le serveur ne juge que
// la destination) : on en part, on n'y revient pas à pied — aller simple, signalé.
//
// ⚠️ LECTURE SEULE et PUR : aucune règle de pas recopiée (nav.js, deplacement.js, voies.js
// chargés AVANT ce fichier). Sert la page /admin/cartes-monde et `dev/verifier_voies_monde.js`.
// Testé par dev/test_voies_monde_client.js.

// Règle de pas des cartes de pays : 'combat' de deplacement.js (case >= 1 hors falaise 3, murs
// nav) — sur une carte de pays, dont les cases valent 0, 1 ou 5, cela rend 1 ET 5 accessibles
// (choix de l'Auteur, 30/11/2026), 0 inaccessible. Aucune règle recopiée ici.
const MONDE_REGLE = 'combat';

// Région de BORD : au moins MONDE_BORD_PART de ses cases à moins de MONDE_BORD cases du bord de la
// carte — le cadre décoratif laissé à 1 (souvent soudé aux navires et aux ornements dessinés sur la
// mer), pas un pays. Comptée à part, comme une mer.
const MONDE_BORD = 5;
const MONDE_BORD_PART = 0.75;

// Types de connexion écartés par défaut : le portail est une téléportation, pas un déplacement.
const MONDE_TYPES_ECARTES = ['portail'];

// Grille reçue en chaînes (« 0110… » par rangée, cf. `superposition_monde.donnees_voies`) ou
// en tableaux : rendue en tableaux de nombres.
function mondeCells(rangees) {
	return (rangees || []).map(r => typeof r === 'string' ? Array.from(r, Number) : r);
}

// Construit le monde. `donnees` = { cartes: [{id, dims:{x,y}, cells, nav, eau?}],
// liens: [{id, type, noeuds: [{lieu, pos, bouton}]}], traversees: [{id, de, vers}] } ;
// `opts.ecartes` = types de connexion ignorés (défaut MONDE_TYPES_ECARTES).
function mondeConstruire(donnees, opts) {
	const ecartes = new Set((opts && opts.ecartes) || MONDE_TYPES_ECARTES);
	const cartes = [];
	const parId = new Map();
	let total = 0;
	for (const c of (donnees && donnees.cartes) || []) {
		const dims = c.dims || {};
		if (!(dims.x > 0 && dims.y > 0)) continue;
		const cells = mondeCells(c.cells);
		const nav = c.nav || {};
		const graphe = voiesGraphe(cells, nav, dims, MONDE_REGLE);
		const carte = { id: c.id, label: c.label || c.id, dims, cells, nav, graphe,
			regions: voiesRegions(graphe), off: total, eau: c.eau ? mondeCells(c.eau) : null };
		total += graphe.N;
		cartes.push(carte);
		parId.set(c.id, carte);
	}
	// Blocs des lieux hors carte, numérotés après toutes les cases.
	const blocs = new Map();
	const blocsIds = [];
	const bloc = lieu => {
		if (!blocs.has(lieu)) { blocs.set(lieu, total + blocsIds.length); blocsIds.push(lieu); }
		return blocs.get(lieu);
	};
	const anomalies = [];
	const extra = new Map();   // gid → [{v, genre: 'lien'|'traversee'|'pas', id}]
	const ajouter = (u, v, genre, id) => {
		if (!extra.has(u)) extra.set(u, []);
		extra.get(u).push({ v, genre, id });
	};
	const ancres = new Set();   // gid des cases de porte hors règle (pas sortants posés)
	const gidNoeud = (n, lienId) => {
		const carte = parId.get(n.lieu);
		if (!carte) return bloc(n.lieu);
		const [x, y] = Array.isArray(n.pos) ? n.pos : [];
		if (!(Number.isInteger(x) && Number.isInteger(y)) || x < 0 || y < 0 || x >= carte.dims.x || y >= carte.dims.y) {
			anomalies.push({ genre: 'hors carte', lien: lienId, carte: carte.id, pos: n.pos || null });
			return null;
		}
		const i = y * carte.dims.x + x;
		if (!carte.graphe.noeud[i]) {
			const v = (carte.cells[y] || [])[x];
			anomalies.push({ genre: 'case non praticable', lien: lienId, carte: carte.id, pos: [x, y], valeur: v === undefined ? null : v });
			const gid = carte.off + i;
			if (!ancres.has(gid)) {
				ancres.add(gid);
				for (const [dx, dy] of VOIES_DIRS) {
					if (pasAutoriseRegle(MONDE_REGLE, carte.cells, carte.nav, carte.dims, x, y, dx, dy).ok) {
						ajouter(gid, carte.off + (y + dy) * carte.dims.x + (x + dx), 'pas', null);
					}
				}
			}
		}
		return carte.off + i;
	};
	let liensComptes = 0;
	for (const l of (donnees && donnees.liens) || []) {
		if (ecartes.has(l.type)) continue;
		// Un lien entre deux lieux hors carte relie leurs blocs (ville → quai…).
		const noeuds = (l.noeuds || []).filter(n => n && n.lieu);
		if (noeuds.length < 2) continue;
		const gids = noeuds.map(n => gidNoeud(n, l.id));
		liensComptes++;
		for (let a = 0; a < noeuds.length; a++) {
			for (let b = 0; b < noeuds.length; b++) {
				if (a === b || gids[a] === null || gids[b] === null || gids[a] === gids[b]) continue;
				if (noeuds[a].bouton === false) continue;
				ajouter(gids[a], gids[b], 'lien', l.id);
			}
		}
	}
	for (const t of (donnees && donnees.traversees) || []) {
		if (!t.de || !t.vers) continue;
		ajouter(bloc(t.de), bloc(t.vers), 'traversee', t.id);
	}
	const monde = { cartes, parId, blocs, blocsIds, total, N: total + blocsIds.length, extra, ancres,
		anomalies, liensComptes };
	monde.analyse = _mondeAnalyse(monde);
	return monde;
}

// gid → { carte, i } ou { lieu }.
function mondeDecoder(monde, gid) {
	if (gid >= monde.total) return { lieu: monde.blocsIds[gid - monde.total] };
	let lo = 0, hi = monde.cartes.length - 1;
	while (lo < hi) {
		const mid = (lo + hi + 1) >> 1;
		if (monde.cartes[mid].off <= gid) lo = mid; else hi = mid - 1;
	}
	const carte = monde.cartes[lo];
	return { carte, i: gid - carte.off };
}

// Voisins sortants d'un gid (pas de la carte, puis liens et traversées).
function mondeVoisins(monde, gid, fn) {
	if (gid < monde.total) {
		const { carte, i } = mondeDecoder(monde, gid);
		for (const v of carte.graphe.voisins[i]) fn(carte.off + v, 'pas', null);
	}
	const sup = monde.extra.get(gid);
	if (sup) for (const e of sup) fn(e.v, e.genre, e.id);
}

// ── Analyse : composantes FORTEMENT connexes sur le graphe condensé ──────────────────────────
// Super-nœud = une région d'une carte, une case de porte hors règle, ou un bloc de lieu.
// Composante principale = celle qui couvre le plus de cases (de TERRE quand les cartes portent leur
// masque d'eau `eau` : une mer fermée par les murs de la côte ne compte pas). Chaque région est classée :
//   principale · piege (on y entre, on n'en sort pas) · sans_entree (on en sort, on n'y entre pas)
//   · isolee (ni l'un ni l'autre).
function _mondeAnalyse(monde) {
	const sup = [];   // { genre, carte?, region?, gid?, lieu?, taille }
	const idSup = new Map();   // clé → index
	const cle = gid => {
		if (gid >= monde.total) return 'b' + gid;
		if (monde.ancres.has(gid)) return 'a' + gid;
		const { carte, i } = mondeDecoder(monde, gid);
		return 'r' + carte.off + ':' + carte.regions.region[i];
	};
	const superDe = gid => {
		const k = cle(gid);
		if (idSup.has(k)) return idSup.get(k);
		const s = { cle: k, taille: 0 };
		if (gid >= monde.total) { s.genre = 'lieu'; s.lieu = monde.blocsIds[gid - monde.total]; }
		else {
			const { carte, i } = mondeDecoder(monde, gid);
			s.carte = carte;
			if (monde.ancres.has(gid)) { s.genre = 'ancre'; s.i = i; }
			else {
				s.genre = 'region'; s.region = carte.regions.region[i]; s.taille = carte.regions.tailles[s.region];
				s.nature = carte.natures ? carte.natures[s.region] : 'terre';
			}
		}
		idSup.set(k, sup.length);
		sup.push(s);
		return sup.length - 1;
	};
	for (const carte of monde.cartes) {
		// Nature d'une région : « mer » si la majorité de ses cases est de l'eau (masque `eau`),
		// « bord » si elle tient dans la bande du bord (cadre), « terre » sinon.
		const eau = carte.regions.tailles.map(() => 0);
		if (carte.eau) {
			const W = carte.dims.x;
			carte.regions.region.forEach((r, i) => { if (r >= 0 && (carte.eau[Math.floor(i / W)] || [])[i % W] === 1) eau[r]++; });
		}
		const auBord = carte.regions.tailles.map(() => 0);
		{
			const W = carte.dims.x, H = carte.dims.y;
			carte.regions.region.forEach((r, i) => {
				const x = i % W, y = Math.floor(i / W);
				if (r >= 0 && Math.min(x, y, W - 1 - x, H - 1 - y) < MONDE_BORD) auBord[r]++;
			});
		}
		carte.natures = carte.regions.tailles.map((t, r) =>
			carte.eau && eau[r] * 2 >= t ? 'mer' : (auBord[r] >= MONDE_BORD_PART * t ? 'bord' : 'terre'));
		carte.regions.tailles.forEach((_, r) => {
			const i = carte.regions.region.indexOf(r);
			superDe(carte.off + i);
		});
	}
	const arcs = [];
	for (const [u, liste] of monde.extra) {
		for (const e of liste) {
			const a = superDe(u), b = superDe(e.v);
			if (a === b) continue;
			while (arcs.length < sup.length) arcs.push(new Set());
			arcs[a].add(b);
		}
	}
	while (arcs.length < sup.length) arcs.push(new Set());
	const n = sup.length;
	const succ = arcs.map(s => [...s]);
	const pred = sup.map(() => []);
	succ.forEach((l, u) => l.forEach(v => pred[v].push(u)));
	// Tarjan itératif.
	const index = new Int32Array(n).fill(-1), low = new Int32Array(n), surPile = new Uint8Array(n);
	const comp = new Int32Array(n).fill(-1);
	const pile = [];
	let temps = 0, nbComp = 0;
	for (let s = 0; s < n; s++) {
		if (index[s] !== -1) continue;
		const appel = [[s, 0]];
		index[s] = low[s] = temps++; pile.push(s); surPile[s] = 1;
		while (appel.length) {
			const cadre = appel[appel.length - 1];
			const u = cadre[0];
			if (cadre[1] < succ[u].length) {
				const v = succ[u][cadre[1]++];
				if (index[v] === -1) {
					index[v] = low[v] = temps++; pile.push(v); surPile[v] = 1;
					appel.push([v, 0]);
				} else if (surPile[v]) low[u] = Math.min(low[u], index[v]);
			} else {
				appel.pop();
				if (appel.length) { const p = appel[appel.length - 1][0]; low[p] = Math.min(low[p], low[u]); }
				if (low[u] === index[u]) {
					let w;
					do { w = pile.pop(); surPile[w] = 0; comp[w] = nbComp; } while (w !== u);
					nbComp++;
				}
			}
		}
	}
	// Principale = la plus grande en cases de terre ; à égalité (aucune terre), en cases tout court.
	const tailleComp = new Array(nbComp).fill(0), toutComp = new Array(nbComp).fill(0);
	sup.forEach((s, k) => {
		toutComp[comp[k]] += s.taille;
		if (s.nature !== 'mer' && s.nature !== 'bord') tailleComp[comp[k]] += s.taille;
	});
	let principale = 0;
	tailleComp.forEach((t, c) => {
		if (t > tailleComp[principale] || (t === tailleComp[principale] && toutComp[c] > toutComp[principale])) principale = c;
	});
	const atteint = (depart, voisins) => {
		const vu = new Uint8Array(n);
		const file = [];
		sup.forEach((_, k) => { if (comp[k] === depart) { vu[k] = 1; file.push(k); } });
		while (file.length) { const u = file.pop(); for (const v of voisins[u]) if (!vu[v]) { vu[v] = 1; file.push(v); } }
		return vu;
	};
	const depuis = atteint(principale, succ), vers = atteint(principale, pred);
	const statut = k => comp[k] === principale ? 'principale'
		: depuis[k] && !vers[k] ? 'piege' : !depuis[k] && vers[k] ? 'sans_entree' : depuis[k] ? 'principale' : 'isolee';
	const trous = [];
	let casesPrincipales = 0, casesTotales = 0;
	sup.forEach((s, k) => {
		s.statut = statut(k);
		s.sorties = succ[k].length;
		s.entrees = pred[k].length;
		if (s.genre !== 'region') return;
		casesTotales += s.taille;
		if (s.statut === 'principale') { casesPrincipales += s.taille; return; }
		trous.push(s);
	});
	trous.sort((a, b) => b.taille - a.taille || a.carte.off - b.carte.off || a.region - b.region);
	// Statut de chaque région, par carte (rendu).
	for (const carte of monde.cartes) carte.statuts = carte.regions.tailles.map(() => 'principale');
	sup.forEach(s => { if (s.genre === 'region') s.carte.statuts[s.region] = s.statut; });
	return { superNoeuds: sup, composantes: nbComp, principale, trous, casesPrincipales, casesTotales,
		lieuxHorsPrincipale: sup.filter(s => s.genre === 'lieu' && s.statut !== 'principale') };
}

// Case la plus proche du centre d'une région (représentant affichable).
function mondeCentreRegion(carte, region) {
	const { W } = carte.graphe;
	let sx = 0, sy = 0, n = 0;
	carte.regions.region.forEach((r, i) => { if (r === region) { sx += i % W; sy += Math.floor(i / W); n++; } });
	if (!n) return null;
	const cx = sx / n, cy = sy / n;
	let meilleur = null, d = Infinity;
	carte.regions.region.forEach((r, i) => {
		if (r !== region) return;
		const dd = (i % W - cx) ** 2 + (Math.floor(i / W) - cy) ** 2;
		if (dd < d) { d = dd; meilleur = [i % W, Math.floor(i / W)]; }
	});
	return meilleur;
}

// Case praticable la plus proche de (x, y) sur une carte (anneaux de Chebyshev) ; null si aucune.
function mondeCaseProche(carte, x, y, rayonMax) {
	const { W, H, noeud } = carte.graphe;
	const max = rayonMax == null ? Math.max(W, H) : rayonMax;
	for (let r = 0; r <= max; r++) {
		let meilleur = null, d = Infinity;
		for (let dy = -r; dy <= r; dy++) {
			for (let dx = -r; dx <= r; dx++) {
				if (Math.max(Math.abs(dx), Math.abs(dy)) !== r) continue;
				const nx = x + dx, ny = y + dy;
				if (nx < 0 || ny < 0 || nx >= W || ny >= H || !noeud[ny * W + nx]) continue;
				const dd = dx * dx + dy * dy;
				if (dd < d) { d = dd; meilleur = [nx, ny]; }
			}
		}
		if (meilleur) return meilleur;
	}
	return null;
}

// Plus court chemin (en étapes) de A à B, A et B = { carte: id, x, y } ou { lieu }.
// → { etapes: [{carte, cases:[[x,y]…]} | {lieu} | {saut:'lien'|'traversee', id}], longueur }
// ou null si B est injoignable depuis A. BFS : déterministe (ordre VOIES_DIRS puis liens).
function mondeChemin(monde, a, b) {
	const gid = p => {
		if (!p) return null;
		if (p.lieu && !p.carte) return monde.blocs.has(p.lieu) ? monde.blocs.get(p.lieu) : null;
		const carte = monde.parId.get(p.carte);
		if (!carte || p.x < 0 || p.y < 0 || p.x >= carte.dims.x || p.y >= carte.dims.y) return null;
		return carte.off + p.y * carte.dims.x + p.x;
	};
	const ga = gid(a), gb = gid(b);
	if (ga === null || gb === null) return null;
	const parent = new Int32Array(monde.N).fill(-1);
	const via = new Map();
	parent[ga] = ga;
	const file = new Int32Array(monde.N);
	let tete = 0, queue = 0;
	file[queue++] = ga;
	while (tete < queue && parent[gb] === -1) {
		const u = file[tete++];
		mondeVoisins(monde, u, (v, genre, id) => {
			if (parent[v] !== -1) return;
			parent[v] = u;
			if (genre !== 'pas') via.set(v, { genre, id });
			file[queue++] = v;
		});
	}
	if (parent[gb] === -1) return null;
	const suite = [gb];
	for (let w = gb; w !== ga; ) { w = parent[w]; suite.push(w); }
	suite.reverse();
	const etapes = [];
	suite.forEach(g => {
		const saut = via.get(g);
		if (saut && g !== ga) etapes.push({ saut: saut.genre, id: saut.id });
		const d = mondeDecoder(monde, g);
		const dernier = etapes[etapes.length - 1];
		if (d.lieu) { etapes.push({ lieu: d.lieu }); return; }
		const W = d.carte.dims.x, xy = [d.i % W, Math.floor(d.i / W)];
		if (dernier && dernier.carte === d.carte.id) dernier.cases.push(xy);
		else etapes.push({ carte: d.carte.id, cases: [xy] });
	});
	return { etapes, longueur: suite.length - 1 };
}

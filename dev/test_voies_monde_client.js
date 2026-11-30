// dev/test_voies_monde_client.js
//
// Tests d'EXÉCUTION du tracé des voies du monde (templates/scripts/voies_monde.js) — outil 🛤️ de
// /admin/cartes-monde et dev/verifier_voies_monde.py.
//
//   node dev/test_voies_monde_client.js     # sort en code 1 au premier échec
//
// POURQUOI : l'outil dit « pas de trou » ou en montre un. Faux, il ferait valider un monde où l'on
// reste coincé, ou chercher un trou qui n'existe pas. Risques : une connexion lue dans le mauvais
// sens (`bouton: false`), une porte sur une case hors règle, une traversée oubliée, un portail
// compté comme un pas.
//
// MÉTHODE : nav.js, deplacement.js, voies.js puis voies_monde.js chargés par
// `vm.runInThisContext` (même realm), sur de petits mondes écrits à la main.
//
// HORS DE PORTÉE (à vérifier à l'écran, CLAUDE.md §15) : le calque posé sur les cartes, la visée.

const fs = require('fs');
const path = require('path');
const assert = require('assert');
const vm = require('vm');

const SCRIPTS = path.join(__dirname, '..', 'templates', 'scripts');
for (const f of ['nav.js', 'deplacement.js', 'voies.js', 'voies_monde.js']) {
	const p = path.join(SCRIPTS, f);
	assert.ok(fs.existsSync(p), 'fichier introuvable : ' + p);
	vm.runInThisContext(fs.readFileSync(p, 'utf8'), { filename: p });
}

let ok = 0;
function test(nom, fn) {
	try { fn(); ok++; console.log('  ✓ ' + nom); }
	catch (e) { console.error('  ✗ ' + nom + '\n' + (e.stack || e)); process.exit(1); }
}

// Carte A (7×5) : un mur de 0 en colonne 3 la coupe en deux ; carte B (5×5) d'un seul tenant.
// Assez large pour que ni l'une ni l'autre ne soit une « bande de bord » (MONDE_BORD).
const A = { id: 'lieu:a', dims: { x: 7, y: 5 }, nav: {}, cells: ['1110111', '1110111', '1110111', '1110111', '1110111'] };
const B = { id: 'lieu:b', dims: { x: 5, y: 5 }, nav: {}, cells: ['11111', '11111', '11111', '11111', '11111'] };
const lien = (id, a, b, type) => ({ id, type: type || 'chemin', noeuds: [a, b] });
const region = (monde, carte, x, y) => {
	const c = monde.parId.get(carte);
	return c.regions.region[y * c.dims.x + x];
};
const statut = (monde, carte, x, y) => monde.parId.get(carte).statuts[region(monde, carte, x, y)];
const AB = lien('link:a_b', { lieu: 'lieu:a', pos: [0, 2] }, { lieu: 'lieu:b', pos: [0, 2] });

console.log('voies_monde.js');

test('grille en chaînes décodée en nombres', () => {
	assert.deepStrictEqual(mondeCells(['105', [1, 2]]), [[1, 0, 5], [1, 2]]);
});

test('une région sans liaison est un trou « isolée », la principale est reliée', () => {
	const m = mondeConstruire({ cartes: [A, B], liens: [AB], traversees: [] });
	assert.strictEqual(statut(m, 'lieu:a', 0, 0), 'principale');
	assert.strictEqual(statut(m, 'lieu:b', 4, 4), 'principale');
	assert.strictEqual(statut(m, 'lieu:a', 6, 0), 'isolee');
	assert.deepStrictEqual(m.analyse.trous.map(t => [t.carte.id, t.taille, t.statut]), [['lieu:a', 15, 'isolee']]);
	assert.strictEqual(m.anomalies.length, 0);
});

test('bouton:false — on arrive, on ne repart pas : la région devient un piège', () => {
	const sens = lien('link:b_a_droite', { lieu: 'lieu:a', pos: [6, 2], bouton: false }, { lieu: 'lieu:b', pos: [4, 4] });
	const m = mondeConstruire({ cartes: [A, B], liens: [AB, sens], traversees: [] });
	assert.strictEqual(statut(m, 'lieu:a', 6, 2), 'piege');
	assert.ok(mondeChemin(m, { carte: 'lieu:b', x: 4, y: 4 }, { carte: 'lieu:a', x: 5, y: 0 }));
	assert.strictEqual(mondeChemin(m, { carte: 'lieu:a', x: 5, y: 0 }, { carte: 'lieu:b', x: 4, y: 4 }), null);
});

test('chemin A → B : pas de la carte, saut par le lien, pas de l\'autre carte', () => {
	const m = mondeConstruire({ cartes: [A, B], liens: [AB], traversees: [] });
	const c = mondeChemin(m, { carte: 'lieu:a', x: 2, y: 2 }, { carte: 'lieu:b', x: 2, y: 2 });
	// Deux pas de chaque côté (le tracé exact entre plusieurs plus courts dépend de VOIES_DIRS).
	const resume = c.etapes.map(e => e.saut ? e : { carte: e.carte, de: e.cases[0], a: e.cases[e.cases.length - 1], n: e.cases.length });
	assert.deepStrictEqual(resume, [
		{ carte: 'lieu:a', de: [2, 2], a: [0, 2], n: 3 },
		{ saut: 'lien', id: 'link:a_b' },
		{ carte: 'lieu:b', de: [0, 2], a: [2, 2], n: 3 },
	]);
	assert.strictEqual(c.longueur, 5);
	assert.strictEqual(mondeChemin(m, { carte: 'lieu:a', x: 2, y: 2 }, { carte: 'lieu:a', x: 6, y: 2 }), null);
});

test('traversée maritime : quai → quai relie deux cartes par leurs blocs de lieu', () => {
	const vers = lien('link:quai_x', { lieu: 'lieu:a', pos: [6, 2] }, { lieu: 'lieu:quai_x', pos: [0, 0] });
	const retour = lien('link:quai_y', { lieu: 'lieu:quai_y', pos: [0, 0] }, { lieu: 'lieu:b', pos: [4, 0] });
	const aller = { id: 'traversee:x_y', de: 'lieu:quai_x', vers: 'lieu:quai_y' };
	let m = mondeConstruire({ cartes: [A, B], liens: [AB, vers, retour], traversees: [aller] });
	// Aller seul : on quitte la région droite par la mer, on n'y revient pas.
	assert.strictEqual(statut(m, 'lieu:a', 6, 2), 'sans_entree');
	const c = mondeChemin(m, { carte: 'lieu:a', x: 6, y: 2 }, { carte: 'lieu:b', x: 4, y: 0 });
	assert.deepStrictEqual(c.etapes.filter(e => e.saut || e.lieu), [
		{ saut: 'lien', id: 'link:quai_x' }, { lieu: 'lieu:quai_x' },
		{ saut: 'traversee', id: 'traversee:x_y' }, { lieu: 'lieu:quai_y' },
		{ saut: 'lien', id: 'link:quai_y' },
	]);
	m = mondeConstruire({ cartes: [A, B], liens: [AB, vers, retour],
		traversees: [aller, { id: 'traversee:y_x', de: 'lieu:quai_y', vers: 'lieu:quai_x' }] });
	assert.strictEqual(statut(m, 'lieu:a', 6, 2), 'principale');
	assert.strictEqual(m.analyse.trous.length, 0);
});

test('cases à 5 accessibles : une colonne de 5 ne coupe pas la carte, une porte sur 5 est dans la règle', () => {
	const E = { ...A, id: 'lieu:a', cells: A.cells.map(r => r.replace('0', '5')) };
	const sur5 = lien('link:sur5', { lieu: 'lieu:a', pos: [3, 2] }, { lieu: 'lieu:b', pos: [4, 4] });
	const m = mondeConstruire({ cartes: [E, B], liens: [AB, sur5], traversees: [] });
	assert.strictEqual(region(m, 'lieu:a', 0, 0), region(m, 'lieu:a', 6, 0));
	assert.strictEqual(statut(m, 'lieu:a', 3, 2), 'principale');
	assert.deepStrictEqual(m.anomalies, []);
	assert.strictEqual(m.analyse.trous.length, 0);
});

test('porte sur une case à 0 : signalée, on en part à pied, on n\'y revient pas', () => {
	const mur = lien('link:mur', { lieu: 'lieu:a', pos: [3, 2] }, { lieu: 'lieu:b', pos: [4, 4] });
	const m = mondeConstruire({ cartes: [A, B], liens: [AB, mur], traversees: [] });
	assert.deepStrictEqual(m.anomalies, [{ genre: 'case non praticable', lien: 'link:mur', carte: 'lieu:a', pos: [3, 2], valeur: 0 }]);
	// La porte mène aux deux côtés du mur : la région droite est joignable, mais sans retour.
	assert.strictEqual(statut(m, 'lieu:a', 6, 2), 'piege');
});

test('porte hors de la carte : signalée et ignorée', () => {
	const hors = lien('link:hors', { lieu: 'lieu:a', pos: [9, 9] }, { lieu: 'lieu:b', pos: [0, 0] });
	const m = mondeConstruire({ cartes: [A, B], liens: [AB, hors], traversees: [] });
	assert.deepStrictEqual(m.anomalies.map(a => a.genre), ['hors carte']);
});

test('portail écarté par défaut, compté sur demande', () => {
	const portail = lien('link:portail', { lieu: 'lieu:a', pos: [6, 2] }, { lieu: 'lieu:b', pos: [4, 4] }, 'portail');
	assert.strictEqual(statut(mondeConstruire({ cartes: [A, B], liens: [AB, portail] }), 'lieu:a', 6, 2), 'isolee');
	assert.strictEqual(statut(mondeConstruire({ cartes: [A, B], liens: [AB, portail] }, { ecartes: [] }), 'lieu:a', 6, 2), 'principale');
});

test('mur nav : coupe une carte comme le fait la règle des flèches', () => {
	// Murs nav entre les colonnes 1 et 2 de B (bits droite / haut-droite / bas-droite).
	const nav = {};
	for (let y = 0; y < 5; y++) nav[`1,${y}`] = 2 | 4 | 8;
	const m = mondeConstruire({ cartes: [{ ...B, nav }], liens: [], traversees: [] });
	assert.notStrictEqual(region(m, 'lieu:b', 0, 0), region(m, 'lieu:b', 4, 0));
});

test('nature : mer (masque d\'eau) et bord, hors du compte du réseau principal', () => {
	// Carte coupée en deux par une colonne de 0 ; l'est en eau ⇒ mer.
	const C = { id: 'lieu:c', dims: { x: 24, y: 24 }, nav: {},
		cells: Array.from({ length: 24 }, () => '1'.repeat(12) + '0' + '1'.repeat(11)),
		eau: Array.from({ length: 24 }, () => '0'.repeat(13) + '1'.repeat(11)) };
	const m = mondeConstruire({ cartes: [C], liens: [], traversees: [] });
	const c = m.parId.get('lieu:c');
	assert.strictEqual(c.natures[region(m, 'lieu:c', 0, 0)], 'terre');
	assert.strictEqual(c.natures[region(m, 'lieu:c', 23, 0)], 'mer');
	assert.strictEqual(statut(m, 'lieu:c', 0, 0), 'principale');
	assert.strictEqual(m.analyse.casesPrincipales, 24 * 12);
	// Bande d'une case le long du bord, séparée du reste : un cadre laissé à 1.
	const D = { id: 'lieu:d', dims: { x: 24, y: 24 }, nav: {},
		cells: ['1'.repeat(24), '0'.repeat(24), ...Array.from({ length: 22 }, () => '1'.repeat(24))] };
	const md = mondeConstruire({ cartes: [D], liens: [], traversees: [] });
	assert.strictEqual(md.parId.get('lieu:d').natures[region(md, 'lieu:d', 0, 0)], 'bord');
	assert.deepStrictEqual(md.analyse.trous.map(t => t.nature), ['bord']);
});

test('case praticable la plus proche, rayon borné', () => {
	const m = mondeConstruire({ cartes: [A], liens: [], traversees: [] });
	const a = m.parId.get('lieu:a');
	assert.deepStrictEqual(mondeCaseProche(a, 3, 2, 3), [2, 2]);
	assert.deepStrictEqual(mondeCaseProche(a, 1, 1, 3), [1, 1]);
	const vide = mondeConstruire({ cartes: [{ id: 'lieu:v', dims: { x: 3, y: 3 }, cells: ['000', '000', '000'] }] });
	assert.strictEqual(mondeCaseProche(vide.parId.get('lieu:v'), 1, 1, 3), null);
});

test('centre d\'une région : une case de la région', () => {
	const m = mondeConstruire({ cartes: [A], liens: [], traversees: [] });
	const a = m.parId.get('lieu:a');
	assert.deepStrictEqual(mondeCentreRegion(a, region(m, 'lieu:a', 6, 0)), [5, 2]);
});

test('navAllows : nav vide ⇒ tout permis, même une direction invalide (comportement d\'avant)', () => {
	assert.strictEqual(navAllows({}, 0, 0, 2, 0), true);
	assert.strictEqual(navAllows({ '5,5': 1 }, 0, 0, 2, 0), false);
	assert.strictEqual(navAllows({ '5,5': 1 }, 0, 0, 1, 0), true);
	assert.strictEqual(navAllows({ '0,0': 4 }, 0, 0, 1, 0), false);
});

console.log(`\n${ok} test(s) réussi(s).`);

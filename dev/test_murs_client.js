// dev/test_murs_client.js
//
// Tests d'EXÉCUTION des MURS dressés côté client (combat_telluris.html).
//
//   node dev/test_murs_client.js     # sort en code 1 au premier échec
//
// POURQUOI : le client refait trois calculs du serveur (utils/murs.py) — les cases qu'un mur
// occuperait, ce qu'il ferme à la marche, ce qu'il cache. S'ils divergent, la page offre une
// case que le serveur refuse, ou grise une flèche ouverte. Les cas de géométrie sont ceux de
// tests/test_murs.py, valeurs comprises.
//
// HORS DE PORTÉE (à vérifier en jeu) : le DOM des pans (`peindreMurs`) et leur barre de PV.

const fs = require('fs');
const path = require('path');
const assert = require('assert');
require('./_echapper');
const vm = require('vm');

const TEMPLATE = path.join(__dirname, '..', 'templates', 'combat_telluris.html');
const src = fs.readFileSync(TEMPLATE, 'utf8');
const js = (src.match(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/i) || [])[1];
for (const f of ['nav.js', 'deplacement.js', 'zones_effet.js', 'jetons.js', 'capacites_texte.js', 'murs.js']) {
	const p = path.join(__dirname, '..', 'templates', 'scripts', f);
	vm.runInThisContext(fs.readFileSync(p, 'utf8'), { filename: p });
}

let passes = 0, echecs = 0;
function t(nom, fn) {
	try { fn(); console.log('  OK   ' + nom); passes++; }
	catch (e) { console.error('  ÉCHEC ' + nom + '\n         ' + e.message); echecs++; }
}
function extraire(nom) {
	const debut = js.indexOf('function ' + nom + '(');
	assert.ok(debut >= 0, 'fonction ' + nom + ' introuvable dans le template');
	let prof = 0;
	for (let j = js.indexOf('{', debut); j < js.length; j++) {
		if (js[j] === '{') prof++;
		else if (js[j] === '}' && --prof === 0) return js.slice(debut, j + 1);
	}
	throw new Error('accolades déséquilibrées dans ' + nom);
}

let MOI;
globalThis.me = () => MOI;
globalThis.GRID = null;
globalThis.state = null;
globalThis.capaPortee = c => ({ portee: c.portee, ranged: false });
vm.runInThisContext(['segmentsMurs', 'murBarrant', 'corpsSurCase', '_murTient', '_murLibre',
	'casesDuMur', 'casesVisablesMur', 'cellOccupied', 'seeThroughCell', 'lineOfSight']
	.map(extraire).join('\n'), { filename: 'combat_telluris.html:murs' });

// Grille 9×7 toute praticable, sauf les cases passées à `trous`.
function scene({ trous = [], monstres = [], murs = [], moi = {} } = {}) {
	const cells = Array.from({ length: 7 }, () => Array(9).fill(1));
	trous.forEach(([x, y]) => { cells[y][x] = 0; });
	globalThis.GRID = { dims: { x: 9, y: 7 }, cells };
	MOI = Object.assign({ id: 'joueur_0', pos: { x: 1, y: 3 }, currentPV: 10 }, moi);
	globalThis.state = { joueurs: [MOI], monstres, murs };
}
const monstre = (x, y) => ({ id: 'monstre_0', vivant: true, pos: { x, y } });
const pan = (x, y, plus) => Object.assign({ id: 'mur_1_0', pos: { x, y }, lanceur_id: 'joueur_9' }, plus);
const barre = n => ({ portee: 4, mur: { forme: 'barre', cases: n } });
const tri = l => l.map(c => c.join(',')).sort();

console.log('\n── Cases occupées ──────────────────────────────────────────────────────────');
t('une barre se pose en travers de l’axe du lanceur', () => {
	scene();
	assert.deepStrictEqual(tri(casesDuMur(barre(3), 4, 3)), tri([[4, 2], [4, 3], [4, 4]]));
	scene({ moi: { pos: { x: 4, y: 6 } } });
	assert.deepStrictEqual(tri(casesDuMur(barre(3), 4, 3)), tri([[3, 3], [4, 3], [5, 3]]));
});
t('le terrain arrête un côté, la barre se reporte sur l’autre', () => {
	scene({ trous: [[4, 4]] });
	assert.deepStrictEqual(tri(casesDuMur(barre(3), 4, 3)), tri([[4, 1], [4, 2], [4, 3]]));
});
t('une case occupée est sautée ; visée au centre, rien ne se dresse', () => {
	scene({ monstres: [monstre(4, 2)] });
	assert.deepStrictEqual(tri(casesDuMur(barre(3), 4, 3)), tri([[4, 3], [4, 4]]));
	assert.deepStrictEqual(casesDuMur(barre(3), 4, 2), []);
});
t('un anneau ceint l’occupant de la case visée', () => {
	scene({ monstres: [monstre(4, 3)] });
	const c = tri(casesDuMur({ portee: 6, mur: { forme: 'anneau', cases: 8 } }, 4, 3));
	assert.strictEqual(c.length, 8);
	assert.ok(!c.includes('4,3'));
});
t('son propre mur ne gêne pas un nouveau, celui d’un autre si', () => {
	scene({ murs: [pan(4, 3, { lanceur_id: 'joueur_0' })] });
	assert.strictEqual(casesDuMur(barre(1), 4, 3).length, 1);
	scene({ murs: [pan(4, 3)] });
	assert.strictEqual(casesDuMur(barre(1), 4, 3).length, 0);
});
t('cases visables : portée, bord de carte, ligne de vue', () => {
	scene({ trous: [[2, 3]] });
	const c = tri(casesVisablesMur(barre(1)));
	assert.ok(!c.includes('3,3'), 'derrière un mur de terrain');
	assert.ok(!c.includes('1,3'), 'sa propre case');
	assert.ok(c.includes('1,1') && !c.includes('6,3'));
});

console.log('\n── Marche et vue ───────────────────────────────────────────────────────────');
t('un pan ferme la case, sauf à un volant ou `passe_allies`', () => {
	scene({ murs: [pan(2, 3)] });
	assert.strictEqual(cellOccupied(2, 3), true);
	MOI.volant = true;
	assert.strictEqual(cellOccupied(2, 3), false);
	scene({ murs: [pan(2, 3, { passe_allies: true })] });
	assert.strictEqual(cellOccupied(2, 3), false);
});
t('un pan plein coupe la vue, un pan ajouré non', () => {
	scene({ murs: [pan(3, 3)] });
	assert.strictEqual(lineOfSight(1, 3, 5, 3), false);
	scene({ murs: [pan(3, 3, { ajoure: true })] });
	assert.strictEqual(lineOfSight(1, 3, 5, 3), true);
});

console.log('\n── Libellés ────────────────────────────────────────────────────────────────');
t('le mur annonce cases, PV, PA, rounds et portée', () => {
	const s = { portee: 5, mur: { forme: 'barre', cases: 3, pv: 35, pa: 6, duree: 16, craint_feu: true } };
	const txt = _murLabel(s);
	['3 cases', '35 PV', '6 PA', '16 rounds', 'portée 5', 'craint le feu'].forEach(m => assert.ok(txt.includes(m), m));
	assert.strictEqual(_murLabel({}), '');
});
t('un défi annonce sa résistance et son malus ; une provocation ordinaire, rien', () => {
	assert.ok(_sortEffetsLabel({ provocation: 1, provocation_resistible: 1, provocation_malus: 15 }).includes('−15'));
	assert.strictEqual(_sortEffetsLabel({ provocation: 1 }), '📢 provocation');
});

console.log('\n── Planches (scripts/murs.js) ───────────────────────────────────────────────');
// Catalogue d'essai : mêmes clés que utils/murs_visuels.catalogue(), valeurs rondes.
const CAT = { montee: 4, chute: 2, montee_ms: 400, chute_ms: 200, visuels: {
	glace: { tenue: 3, cadence: 100, variantes: 3 },
	ronde: { tenue: 1, cadence: 100, variantes: 1, anneau: true },
} };
t('sans planche ou sans cadre d’anneau, le pan garde son emoji', () => {
	assert.strictEqual(visuelMur(CAT, { visuel: 'inconnu' }), null);
	assert.strictEqual(visuelMur(CAT, { visuel: 'constructor' }), null);
	assert.strictEqual(visuelMur(CAT, {}), null);
	assert.strictEqual(visuelMur(CAT, { visuel: 'ronde' }), null);
	assert.ok(visuelMur(CAT, { visuel: 'glace' }) && visuelMur(CAT, { visuel: 'ronde', cadre: [0, 0, 3, 3] }));
});
t('montée, puis boucle de tenue, puis chute qui se termine', () => {
	const col = (phase, age, h) => colonneMur(CAT, CAT.visuels.glace, phase, age, h || 0);
	assert.deepStrictEqual([0, 150, 399].map(a => col('montee', a)), [0, 1, 3]);
	assert.deepStrictEqual([0, 100, 200, 300].map(h => col('montee', 400, h)), [4, 5, 6, 4]);
	assert.strictEqual(col('tenue', 0, 0), 4);
	assert.deepStrictEqual([0, 100, 200].map(a => col('chute', a)), [7, 8, -1]);
});
t('deux cases voisines n’ont pas la même variante, coordonnées négatives comprises', () => {
	const v = CAT.visuels.glace;
	for (let x = -4; x < 4; x++) {
		assert.notStrictEqual(varianteMur(v, x, 0), varianteMur(v, x + 1, 0));
		assert.ok(varianteMur(v, x, 0) >= 0);
	}
});
t('chaque case d’un anneau découpe sa part d’une seule image', () => {
	const f = fondMur(CAT, CAT.visuels.ronde, { pos: { x: 7, y: 4 }, cadre: [5, 4, 3, 3] }, 2);
	assert.deepStrictEqual(f, { hauteur: 1, taille: [3 * 7, 3], position: [-(2 * 3 + 2), -0] });
});

console.log(`\n${passes} réussite(s), ${echecs} échec(s)`);
process.exit(echecs ? 1 : 0);

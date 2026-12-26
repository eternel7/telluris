// dev/test_matieres_client.js
//
// Logique pure du comparateur des matières de fabrication (templates/admin_matieres.html).
//
//   node dev/test_matieres_client.js     # sort en code 1 au premier échec
//
// Classes de bug verrouillées :
//   1. Tri : les matières SANS la valeur passent en tête du tri croissant (on cherche les PV
//      et on lit 400 lignes vides) ; ex æquo instables.
//   2. Grisé de famille faux : une colonne d'effets ou d'économie grisée (jamais filtrée par le
//      moteur), ou une colonne retenue par UNE des familles du tag (armure + bijou) grisée.
//   3. Chaleur : un malus qui écrase l'échelle des bonus (intensité rapportée au seul max).
//   4. Épingles : plus de MAX_EPINGLES, ou un doublon.
//   5. Nuage : étalement non déterministe (les points sautent à chaque rendu).
//
// HORS DE PORTÉE (sans jsdom) : rendu, événements, tiroir — vérifiés dans un vrai navigateur.

const path = require('path');
const fs = require('fs');
const assert = require('assert');
require('./_echapper');
const vm = require('vm');

const { scriptsInline } = require('./_template_js');
const html = fs.readFileSync(path.join(__dirname, '..', 'templates', 'admin_matieres.html'), 'utf8');
const js = scriptsInline(html);

function extraire(nom, source) {
	const debut = source.indexOf('function ' + nom + '(');
	assert.ok(debut >= 0, 'fonction ' + nom + ' introuvable');
	let prof = 0;
	for (let j = source.indexOf('{', debut); j < source.length; j++) {
		if (source[j] === '{') prof++;
		else if (source[j] === '}' && --prof === 0) return source.slice(debut, j + 1);
	}
	throw new Error('accolades déséquilibrées dans ' + nom);
}

['plier', 'valeurDe', 'trierEntrees', 'indexRecherche', 'filtrerEntrees', 'colonneIgnoree',
	'echelleColonne', 'intensite', 'couleurChaleur', 'basculerEpingle', 'graduations', 'jitter', 'csvCellule']
	.forEach(n => vm.runInThisContext(extraire(n, js)));

let ok = 0;
function test(nom, fn) {
	try { fn(); ok++; }
	catch (e) { console.error('✗ ' + nom + '\n  ' + e.message); process.exit(1); }
}

const A = { id: 'item:a', nom: 'Aile', rarete: 'rare', tags: ['fabrication_armure'], valeurs: { bonus_pv: 4, 'bonus.F': -1 } };
const B = { id: 'item:b', nom: 'Bras', rarete: 'legendaire', tags: ['fabrication_arme'], valeurs: { bonus_pv: 2, des: 5.5 } };
const C = { id: 'item:c', nom: 'Écaille', rarete: 'rare', tags: ['fabrication_arme', 'fabrication_armure'], valeurs: { des: 3.5 } };
const D = { id: 'item:d', nom: 'Dent', rarete: 'commun', tags: ['fabrication_arme'], valeurs: { bonus_pv: 2 } };
const TOUS = [A, B, C, D];
const ids = l => l.map(e => e.id.slice(5)).join('');

test('tri numérique : sans valeur à la fin dans les DEUX sens, ex æquo par nom', () => {
	assert.strictEqual(ids(trierEntrees(TOUS, 'bonus_pv', 'desc')), 'abdc');
	assert.strictEqual(ids(trierEntrees(TOUS, 'bonus_pv', 'asc')), 'bdac');
});
test('tri par nom sans casse ni accents', () => {
	assert.strictEqual(ids(trierEntrees(TOUS, 'nom', 'asc')), 'abdc');
	assert.strictEqual(ids(trierEntrees(TOUS, 'nom', 'desc')), 'cdba');
});
test('tri ne mute pas la liste reçue', () => {
	const l = TOUS.slice();
	trierEntrees(l, 'des', 'desc');
	assert.deepStrictEqual(l, TOUS);
});
test('filtres cumulés : tag, raretés, terme plié', () => {
	assert.strictEqual(ids(filtrerEntrees(TOUS, { tag: 'fabrication_arme' })), 'bcd');
	assert.strictEqual(ids(filtrerEntrees(TOUS, { tag: 'fabrication_arme', raretes: new Set(['rare']) })), 'c');
	assert.strictEqual(ids(filtrerEntrees(TOUS, { terme: 'ECAI' })), 'c');
	assert.strictEqual(ids(filtrerEntrees(TOUS, {})), 'abcd');
});

test('provenance : cumulable, combinée au tag, vide = toutes', () => {
	const l = [{ ...A, provenance: 'butin' }, { ...B, provenance: 'decoupe' }, { ...C, provenance: 'butin' }, { ...D, provenance: 'autre' }];
	assert.strictEqual(ids(filtrerEntrees(l, { provenances: new Set(['butin']) })), 'ac');
	assert.strictEqual(ids(filtrerEntrees(l, { provenances: new Set(['butin', 'decoupe']) })), 'abc');
	assert.strictEqual(ids(filtrerEntrees(l, { provenances: new Set(['butin']), tag: 'fabrication_arme' })), 'c');
	assert.strictEqual(ids(filtrerEntrees(l, { provenances: new Set() })), 'abcd');
});

test('créature unique : restreint EN PLUS de la provenance', () => {
	const l = [{ ...A, provenance: 'butin', creature_unique: true }, { ...B, provenance: 'decoupe', creature_unique: true }, { ...C, provenance: 'butin', creature_unique: false }];
	assert.strictEqual(ids(filtrerEntrees(l, { unique: true })), 'ab');
	assert.strictEqual(ids(filtrerEntrees(l, { unique: true, provenances: new Set(['butin']) })), 'a');
	assert.strictEqual(ids(filtrerEntrees(l, { unique: false })), 'abc');
});

const CPF = { arme: ['bonus_cc', 'bonus_degats_dice', 'bonus'], armure: ['bonus_pv', 'bonus_pa', 'bonus'], bijou: ['bonus_pv', 'bonus'] };
const FILT = ['bonus_cc', 'bonus_degats_dice', 'bonus_pv', 'bonus_pa', 'bonus'];
test('grisé : seulement une clé filtrée qu\'AUCUNE famille du tag ne retient', () => {
	const pv = { cle: 'bonus_pv', source: 'bonus_pv' }, des = { cle: 'des', source: 'bonus_degats_dice' };
	assert.strictEqual(colonneIgnoree(pv, ['arme'], CPF, FILT), true);
	assert.strictEqual(colonneIgnoree(des, ['arme'], CPF, FILT), false);
	assert.strictEqual(colonneIgnoree(pv, ['armure', 'bijou'], CPF, FILT), false);
	assert.strictEqual(colonneIgnoree(des, ['armure', 'bijou'], CPF, FILT), true);
	assert.strictEqual(colonneIgnoree(pv, [], CPF, FILT), false, 'sans famille choisie : rien de grisé');
	assert.strictEqual(colonneIgnoree({ cle: 'effets.duree', source: 'effets' }, ['arme'], CPF, FILT), false);
	assert.strictEqual(colonneIgnoree({ cle: 'valeur', source: null }, ['arme'], CPF, FILT), false);
});
test('chaleur : bonus au max, malus au min, zéro neutre', () => {
	const ech = echelleColonne(TOUS, 'bonus.F');
	assert.deepStrictEqual(ech, { min: -1, max: 0 });
	assert.strictEqual(intensite(-1, ech), -1);
	const pv = echelleColonne(TOUS, 'bonus_pv');
	assert.strictEqual(intensite(2, pv), 0.5);
	assert.strictEqual(intensite(null, pv), 0);
	assert.strictEqual(couleurChaleur(0), '');
	assert.ok(couleurChaleur(-1).startsWith('rgba(200,75,75'));
});
test('épingles : bascule, pas de doublon, la plus ancienne sort au-delà du max', () => {
	let p = basculerEpingle([], 'a', 2);
	p = basculerEpingle(p, 'b', 2);
	p = basculerEpingle(p, 'c', 2);
	assert.deepStrictEqual(p, ['b', 'c']);
	assert.deepStrictEqual(basculerEpingle(p, 'b', 2), ['c']);
});
test('graduations rondes qui couvrent l\'intervalle', () => {
	assert.deepStrictEqual(graduations(0, 10, 5), [0, 2, 4, 6, 8, 10]);
	assert.deepStrictEqual(graduations(3, 3, 5), [3]);
	const g = graduations(-1.3, 5.6, 6);
	assert.deepStrictEqual(g, [0, 2, 4], 'pas de 2 pour 6,9 / 6 ; −0 rendu 0');
	assert.ok(Object.is(g[0], 0));
});
test('étalement déterministe, borné à [-1, 1], distinct par graine', () => {
	assert.strictEqual(jitter('item:a', 1), jitter('item:a', 1));
	assert.notStrictEqual(jitter('item:a', 1), jitter('item:a', 2));
	['item:a', 'item:b', 'x'].forEach(id => { const j = jitter(id, 1); assert.ok(j >= -1 && j <= 1); });
});
test('CSV : séparateur et guillemets échappés', () => {
	assert.strictEqual(csvCellule('Bras d\'Avatar'), 'Bras d\'Avatar');
	assert.strictEqual(csvCellule('a;b'), '"a;b"');
	assert.strictEqual(csvCellule('dit "x"'), '"dit ""x"""');
	assert.strictEqual(csvCellule(null), '');
});

console.log(`OK — ${ok} tests du comparateur de matières.`);

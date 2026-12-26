// dev/test_renom_client.js
//
// Tests d'EXÉCUTION du renom de cité côté client (templates/play_town_telluris.html) :
//   • `relPaliersChanges` : aucune annonce à la première ouverture, une par palier franchi
//     ensuite (hausse ou baisse), idempotente ;
//   • `renderQuetesOffres` : offre verrouillée VISIBLE, bouton désactivé, palier requis écrit ;
//   • `relRenomBloc` : jauge bornée, avantages omis à « Étranger ».
//
//   node dev/test_renom_client.js     # sort en code 1 au premier échec
//
// MÉTHODE : extraction par nom, `runInThisContext`, globales semées (compétence telluris-tests).

const path = require('path');
const assert = require('assert');
require('./_echapper');
const vm = require('vm');

const TEMPLATE = path.join(__dirname, '..', 'templates', 'play_town_telluris.html');
const js = require('./_template_js').lireAvecIncludes(TEMPLATE);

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
const liste = { innerHTML: '' };
globalThis.document = { getElementById: () => liste };
globalThis.formatPrix = p => p.cuivre + ' cu';
vm.runInThisContext(['relRenomBloc', 'relPaliersChanges', '_renomLigneTableau', 'renderQuetesOffres'].map(extraire).join('\n'));

let echecs = 0;
function test(nom, fn) {
	try { fn(); console.log('  ✓ ' + nom); }
	catch (e) { echecs++; console.log('  ✗ ' + nom + '\n    ' + e.message); }
}
const g = (id, palier) => ({ id, nom: id, renom: { palier, nom: 'P' + palier } });
const offre = (id, extra) => Object.assign({ id, titre: 'T' + id, description: '', rang: 'F', source: 'genere',
	recompenses: { xp: 1, cuivre: 2 }, verrou: null, reservee: false, prime_renom: 0 }, extra);

console.log('Renom de cité (client)');
test('première ouverture : silence, paliers retenus', () => {
	const r = relPaliersChanges(null, [g('a', 2), { id: 'autres', nom: '' }]);
	assert.deepStrictEqual(r.changes, []);
	assert.deepStrictEqual(r.apres, { a: 2 });
});
test('hausse, baisse et cité nouvelle annoncées une seule fois', () => {
	const r = relPaliersChanges({ a: 1, b: 3 }, [g('a', 2), g('b', 2), g('c', 1), g('d', 0)]);
	assert.deepStrictEqual(r.changes.map(c => [c.nom, c.monte]), [['a', true], ['b', false], ['c', true]]);
	assert.deepStrictEqual(relPaliersChanges(r.apres, [g('a', 2), g('b', 2), g('c', 1), g('d', 0)]).changes, []);
});
test('offre verrouillée visible, bouton désactivé, palier écrit', () => {
	renderQuetesOffres({ offres: [offre('1'), offre('2', { verrou: 'Estimé', reservee: true })],
		renom: { nom: 'Connu', suivant: { nom: 'Estimé', manque: 4 } } });
	assert.ok(liste.innerHTML.includes('encore 4 pour « Estimé »'));
	const cartes = liste.innerHTML.split('<li class="sh-inv-item').slice(1);
	assert.strictEqual(cartes.length, 2);
	assert.ok(!/<button[^>]*\sdisabled/.test(cartes[0]) && !cartes[0].includes('🔒'));
	assert.ok(/<button[^>]*\sdisabled/.test(cartes[1]) && cartes[1].includes('Renom requis : Estimé') && cartes[1].includes('réservée'));
});
test('sans renom (non-inscrit, ancien payload) : pas de ligne', () => {
	renderQuetesOffres({ offres: [offre('1')] });
	assert.ok(!liste.innerHTML.includes('Renom'));
});
test('bandeau : palier le plus haut et avantages absents', () => {
	assert.strictEqual(relRenomBloc(null), '');
	const h = relRenomBloc({ nom: 'Étranger', valeur: 0, jauge_pct: 0, suivant: null, avantages: [] });
	assert.ok(h.includes('palier le plus haut') && !h.includes('sh-renom-avantages'));
});
if (echecs) process.exit(1);

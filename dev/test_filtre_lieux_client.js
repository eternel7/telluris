// dev/test_filtre_lieux_client.js
//
// Tests d'EXÉCUTION du filtre par pastilles du sélecteur de lieux de /admin/editor
// (templates/admin_map_editor.html, carte « 📍 Sélection du Lieu » → `lieuxFiltrage`).
//
//   node dev/test_filtre_lieux_client.js     # sort en code 1 au premier échec
//
// POURQUOI : deux rangées EN CASCADE (type de carte, tags bruts), OU dans une
// rangée, ET entre rangées ; chaque rangée et ses compteurs ne voient que le périmètre des
// rangées du dessus. Une cascade fausse viderait la liste ou laisserait un filtre fantôme actif.
//
// MÉTHODE : extraction par nom, `runInThisContext`, globale semée `LIEU_FAMILLES`
// (recopiée du template par lecture du littéral) — comme dev/test_defauts_zones_client.js.
//
// HORS DE PORTÉE (à vérifier dans la page) : le rendu des pastilles et le masquage des options.

const path = require('path');
const assert = require('assert');
require('./_echapper');
const vm = require('vm');

const TEMPLATE = path.join(__dirname, '..', 'templates', 'admin_map_editor.html');
const src = require('./_template_js').lireAvecIncludes(TEMPLATE);
const js = [...src.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/gi)].map(m => m[1]).join('\n');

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
const familles = js.match(/const LIEU_FAMILLES = (\[[\s\S]*?\]);/);
assert.ok(familles, 'LIEU_FAMILLES introuvable dans le template');

vm.runInThisContext('globalThis.LIEU_FAMILLES = ' + familles[1] + ';\n'
	+ [extraire('_lieuFamille'), extraire('lieuxFiltrage')].join('\n')
	+ '\nglobalThis.lieuxFiltrage = lieuxFiltrage;');

const LIEUX = [
	{ _id: 'lieu:france', label: 'France', categorie: 'pays' },
	{ _id: 'lieu:angleterre', label: 'Angleterre', categorie: 'pays' },
	{ _id: 'lieu:auxerre', label: 'Auxerre', categorie: 'ville', lieu_parent: 'lieu:france' },
	{ _id: 'lieu:london', label: 'London', categorie: 'ville', lieu_parent: 'lieu:angleterre' },
	{ _id: 'lieu:mine', label: 'Mine', categorie: 'battle_map', tags: ['donjon', 'mine'] },
	{ _id: 'lieu:grotte', label: 'Grotte', categorie: 'battle_map', tags: ['grotte', 'eau'] },
	{ _id: 'lieu:temple', label: 'Temple', categorie: 'temple', tags: ['donjon'], lieu_parent: 'lieu:abou_simbel' },
];
const actifs = (f = [], t = []) => ({ famille: new Set(f), tag: new Set(t) });
const ids = r => [...r.visibles].sort();

let echecs = 0;
function test(nom, fn) {
	try { fn(); console.log('  ✓ ' + nom); }
	catch (e) { echecs++; console.log('  ✗ ' + nom + '\n    ' + e.message); }
}

console.log('Filtre par pastilles du sélecteur de lieux');

test('sans filtre, tout est visible ; une catégorie inconnue tombe dans « Autres »', () => {
	const r = lieuxFiltrage(LIEUX, actifs());
	assert.strictEqual(r.visibles.size, LIEUX.length);
	const fam = Object.fromEntries(r.rangees.famille.map(([k, , n]) => [k, n]));
	assert.deepStrictEqual(fam, { pays: 2, ville: 2, battle_map: 2, autre: 1 });
});

test('OU dans une rangée', () => {
	const r = lieuxFiltrage(LIEUX, actifs(['pays', 'ville']));
	assert.deepStrictEqual(ids(r), ['lieu:angleterre', 'lieu:auxerre', 'lieu:france', 'lieu:london']);
});

test('ET entre rangées, et les tags ne comptent que le périmètre de la famille', () => {
	const r0 = lieuxFiltrage(LIEUX, actifs(['battle_map']));
	assert.deepStrictEqual(r0.rangees.tag.map(([t, , n]) => [t, n]),
		[['donjon', 1], ['eau', 1], ['grotte', 1], ['mine', 1]]);
	const r = lieuxFiltrage(LIEUX, actifs(['battle_map'], ['donjon']));
	assert.deepStrictEqual(ids(r), ['lieu:mine']);   // le temple a le tag, pas la famille
});

test('tags triés par compte décroissant', () => {
	const r = lieuxFiltrage(LIEUX, actifs());
	assert.deepStrictEqual(r.rangees.tag[0], ['donjon', 'donjon', 2]);
});

test('une valeur sortie du périmètre est purgée (pas de filtre fantôme)', () => {
	// Les pays n'ont aucun tag : le filtre `donjon` tombe au lieu de vider la liste.
	const b = actifs(['pays'], ['donjon']);
	const r = lieuxFiltrage(LIEUX, b);
	assert.deepStrictEqual([...b.tag], []);
	assert.deepStrictEqual(ids(r), ['lieu:angleterre', 'lieu:france']);
});

test('périmètres : chaque « Tout » compte ce que voient les rangées du dessus', () => {
	const r = lieuxFiltrage(LIEUX, actifs(['ville', 'battle_map'], ['donjon']));
	assert.deepStrictEqual(r.perimetres, { famille: LIEUX.length, tag: 4 });
	assert.deepStrictEqual(ids(r), ['lieu:mine']);
});

if (echecs) { console.log(`\n${echecs} échec(s)`); process.exit(1); }
console.log('\nTous les tests passent.');

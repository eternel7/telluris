// dev/test_carte_vocations_client.js
//
// Tests d'EXÉCUTION des fonctions pures de templates/admin_vocations.html : plus courts
// chemins entre deux vocations, coût des étapes, échappement.
//
//   node dev/test_carte_vocations_client.js     # sort en code 1 au premier échec
//
// MÉTHODE : fonctions extraites par nom du template, évaluées par `vm.runInThisContext`.

const fs = require('fs');
const path = require('path');
const assert = require('assert');
require('./_echapper');
const vm = require('vm');

const html = fs.readFileSync(path.join(__dirname, '..', 'templates', 'admin_vocations.html'), 'utf8');
for (const nom of ['plusCourtsChemins', 'coutsEtapes']) {
	// une fonction finit à la première ligne qui se ferme en colonne 0 (ou sur sa seule ligne)
	const m = html.match(new RegExp(`^function ${nom}\\((?:.*\\}$|[^]*?^\\}$)`, 'm'));
	assert.ok(m, `fonction ${nom} introuvable`);
	vm.runInThisContext(m[0]);
}

let echecs = 0;
function t(nom, fn) {
	try { fn(); console.log('  OK   ' + nom); }
	catch (e) { console.error('  ÉCHEC ' + nom + '\n         ' + e.message); echecs++; }
}

const G = { a: ['b', 'c'], b: ['d'], c: ['d'], d: ['a'], seul: ['a'] };

t('tous les plus courts chemins, dans le sens des flèches', () => {
	assert.deepStrictEqual(plusCourtsChemins(G, 'a', 'd'), [['a', 'b', 'd'], ['a', 'c', 'd']]);
	assert.deepStrictEqual(plusCourtsChemins(G, 'd', 'b'), [['d', 'a', 'b']]);
});
t('vocation inaccessible : aucun chemin', () => {
	assert.deepStrictEqual(plusCourtsChemins(G, 'a', 'seul'), []);
});
t('coûts : niveau quitté au départ, puis une vocation pratiquée de plus par étape', () => {
	const prix = [0, 1, 2, 3, 4, 5, 6, 7];
	assert.deepStrictEqual(coutsEtapes(prix, 3, 4, 1), [5, 2, 3]);
	assert.deepStrictEqual(coutsEtapes(prix, 1, 0, 0), [0]);
});
t('texte de la base échappé', () => {
	assert.strictEqual(escapeHtml(`<i a="1">l'&`), '&lt;i a=&quot;1&quot;&gt;l&#39;&amp;');
});

process.exit(echecs ? 1 : 0);

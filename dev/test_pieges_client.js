// dev/test_pieges_client.js
//
// Tests d'EXÉCUTION des pièges HORS COMBAT côté client (play_town_telluris.html).
//
//   node dev/test_pieges_client.js     # sort en code 1 au premier échec
//
// POURQUOI : `_casesPiegees` ferme le trajet au clic (un piège désamorcé oublié là barrerait un
// couloir pour toujours, un piège actif oublié enverrait le groupe dessus) ; les textes disent QUI
// est touché — un compagnon tiré au hasard, pas forcément le meneur.
//
// HORS DE PORTÉE (à vérifier en jeu) : `_majPieges` (DOM) et `desamorcerPiege` (fetch).

const fs = require('fs');
const path = require('path');
const assert = require('assert');
require('./_echapper');
const vm = require('vm');

const src = fs.readFileSync(path.join(__dirname, '..', 'templates', 'play_town_telluris.html'), 'utf8');

let passes = 0, echecs = 0;
function t(nom, fn) {
	try { fn(); console.log('  OK   ' + nom); passes++; }
	catch (e) { console.error('  ÉCHEC ' + nom + '\n         ' + e.message); echecs++; }
}
function extraire(nom) {
	const debut = src.indexOf('function ' + nom + '(');
	assert.ok(debut >= 0, 'fonction ' + nom + ' introuvable dans le template');
	let prof = 0;
	for (let j = src.indexOf('{', src.indexOf(')', debut)); j < src.length; j++) {
		if (src[j] === '{') prof++;
		else if (src[j] === '}' && --prof === 0) return src.slice(debut, j + 1);
	}
	throw new Error('accolades déséquilibrées dans ' + nom);
}
const actif = src.match(/const _piegeActif = [^\n]+/);
assert.ok(actif, '_piegeActif introuvable');
vm.runInThisContext([actif[0], ...['_casesPiegees', '_textesPiegesPas', '_texteDesamorcage'].map(extraire)].join('\n'));

t('_casesPiegees : les pièges repérés seulement, pas les neutralisés', () => {
	const cases = _casesPiegees({ visibles: [
		{ x: 1, y: 2, etat: 'detecte' }, { x: 3, y: 4, etat: 'desamorce' }, { x: 5, y: 6, etat: 'declenche' }] });
	assert.deepStrictEqual([...cases], ['1,2']);
	assert.strictEqual(_casesPiegees(null).size, 0);
});

t('_textesPiegesPas : le meneur est vouvoyé, un compagnon nommé, l’effet accordé', () => {
	assert.strictEqual(_textesPiegesPas(null).length, 0);
	const d = { icon: '🔥', nom: 'Nappe', degats: 7, duree: 2, victime: 'Aélis', meneur: false };
	assert.strictEqual(_textesPiegesPas({ declenche: d })[0], '🔥 Aélis déclenche un piège : Nappe (−7 PV), effet pendant 2 tours.');
	assert.strictEqual(_textesPiegesPas({ declenche: { ...d, meneur: true, duree: 0 } })[0], '🔥 Vous déclenchez un piège : Nappe (−7 PV).');
	assert.strictEqual(_textesPiegesPas({ reperes: [{ icon: '🔥', par: 'Milo', nom: 'Nappe', xp: 5 }], declenche: d }).length, 2);
});

t('_texteDesamorcage : réussite, échec, outil brisé', () => {
	const r = { par: 'Milo', jet: 12, seuil: 60, xp: 10 };
	assert.ok(_texteDesamorcage({ ...r, reussi: true }).includes('+10 XP'));
	assert.ok(!_texteDesamorcage({ ...r, reussi: false }).includes('XP'));
	assert.ok(_texteDesamorcage({ ...r, reussi: false, outil_brise: 'Crochets' }).endsWith('Crochets se brise.'));
});

console.log(`\n${passes} réussis, ${echecs} échoués`);
process.exit(echecs ? 1 : 0);

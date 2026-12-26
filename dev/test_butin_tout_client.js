// dev/test_butin_tout_client.js
//
// Tests d'EXÉCUTION de la barre « ⇈ Tout le butin vers… » de l'overlay de fin (combat_telluris.html).
//
//   node dev/test_butin_tout_client.js     # sort en code 1 au premier échec
//
// POURQUOI : la barre remplit TOUTES les lignes vers une destination, « ce qui tient, le reste
// au sol ». `planTout` décide ligne par ligne ; s'il laissait passer une surcharge, `leaveCombat`
// refuserait l'envoi et le joueur resterait bloqué sur un message d'erreur après un raccourci.
//
// MÉTHODE : extraction par NOM depuis le template puis `vm.runInThisContext` (cf. test_saut_client).
//
// HORS DE PORTÉE (à vérifier en jeu) : le rendu de la barre, l'aperçu au survol, la cascade.

const fs = require('fs');
const path = require('path');
const assert = require('assert');
require('./_echapper');
const vm = require('vm');

const TEMPLATE = path.join(__dirname, '..', 'templates', 'combat_telluris.html');
const srcTpl = fs.readFileSync(TEMPLATE, 'utf8');
const jsTpl = (srcTpl.match(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/i) || [])[1];
assert.ok(jsTpl, 'aucun bloc <script> inline dans ' + TEMPLATE);

let passes = 0, echecs = 0;
function t(nom, fn) {
	try { fn(); console.log('  OK   ' + nom); passes++; }
	catch (e) { console.error('  ÉCHEC ' + nom + '\n         ' + e.message); echecs++; }
}

function extraire(nom) {
	const debut = jsTpl.indexOf('function ' + nom + '(');
	assert.ok(debut >= 0, 'fonction ' + nom + ' introuvable dans le template');
	let prof = 0;
	for (let j = jsTpl.indexOf('{', debut); j < jsTpl.length; j++) {
		if (jsTpl[j] === '{') prof++;
		else if (jsTpl[j] === '}' && --prof === 0) return jsTpl.slice(debut, j + 1);
	}
	throw new Error('accolades déséquilibrées dans ' + nom);
}

vm.runInThisContext(extraire('planTout'));

console.log('planTout');
t('tout tient : toutes les lignes', () => {
	assert.deepStrictEqual(planTout([12, 3, 25], 0, 50, false), [true, true, true]);
});
t('ce qui tient, dans l\'ordre ; une ligne trop lourde n\'arrête pas les suivantes', () => {
	// base 5, max 30 : 12 → 17, 25 dépasse (42), 3 → 20.
	assert.deepStrictEqual(planTout([12, 25, 3], 5, 30, false), [true, false, true]);
});
t('pile au plafond : accepté (tolérance flottante, miroir de recomputeCharge)', () => {
	assert.deepStrictEqual(planTout([0.1, 0.2], 0, 0.3, false), [true, true]);
});
t('rien ne tient', () => {
	assert.deepStrictEqual(planTout([10, 20], 28, 30, false), [false, false]);
});
t('contenant à marée basse (capacité inconnue) : tout passe, le serveur tranche', () => {
	assert.deepStrictEqual(planTout([100, 200], null, null, true), [true, true]);
});
t('la charge cumulée du plan ne dépasse jamais le plafond', () => {
	const poids = [7, 9, 4, 11, 2, 6], base = 3, max = 20;
	const plan = planTout(poids, base, max, false);
	const total = base + poids.reduce((s, p, i) => s + (plan[i] ? p : 0), 0);
	assert.ok(total <= max, `total ${total} > ${max}`);
});

console.log(`\n${passes} passés, ${echecs} en échec`);
process.exit(echecs ? 1 : 0);

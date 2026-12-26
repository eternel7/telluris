// dev/test_banc_client.js
//
// Tests d'EXÉCUTION de templates/scripts/banc_test.js (panneau 🧪 Banc de quête de /play et
// bouton 🏆 de /combat) — ses fonctions pures :
//   • corps de POST /api/banc/condition (filtre par id ou par lieu, rang, poser / retirer) ;
//   • champs à saisir par condition ;
//   • libellé d'échéance d'une quête à délai ;
//   • carte de quête : ids ÉCHAPPÉS en `data-*`, jamais d'`onclick` (Convention §9).
//   Et que /play et /combat n'incluent le part QUE sous `{% if banc_test %}`.
//
//   node dev/test_banc_client.js     # sort en code 1 au premier échec
//
// MÉTHODE : script chargé tel quel (`vm.runInThisContext`) ; sans `document`, il ne s'installe
// pas. HORS DE PORTÉE : les requêtes et le rechargement de page (vérifiés en jeu, §15).

const fs = require('fs');
const path = require('path');
const assert = require('assert');
require('./_echapper');
const vm = require('vm');

const RACINE = path.join(__dirname, '..');
const SCRIPT = path.join(RACINE, 'templates', 'scripts', 'banc_test.js');
vm.runInThisContext(fs.readFileSync(SCRIPT, 'utf8'), { filename: SCRIPT });

let passes = 0, echecs = 0;
function t(nom, fn) {
	try { fn(); console.log('  OK   ' + nom); passes++; }
	catch (e) { console.error('  ÉCHEC ' + nom + '\n         ' + e.message); echecs++; }
}

t('condition par id : quête réussie et énigme', () => {
	assert.deepStrictEqual(bancCorpsCondition('quete_reussie', { ident: ' quete:a ' }),
		{ cle: 'quete_reussie', filtre: { id: 'quete:a' }, valeur: true });
	assert.deepStrictEqual(bancCorpsCondition('enigme_resolue', { ident: 'enigme:s', retirer: true }),
		{ cle: 'enigme_resolue', filtre: { id: 'enigme:s' }, valeur: false });
});

t('condition par lieu : lieu visité, combat gagné, laissez-passer', () => {
	for (const cle of ['lieu_visite', 'combat_gagne', 'laissez_passer']) {
		assert.deepStrictEqual(bancCorpsCondition(cle, { ident: 'lieu:x' }).filtre, { lieu: 'lieu:x' });
	}
});

t('rang : cité et rang, l\'identifiant est ignoré', () => {
	assert.deepStrictEqual(bancCorpsCondition('rang_min', { cite: 'lieu:cite ', rang: 'C', ident: 'zzz' }),
		{ cle: 'rang_min', filtre: { cite: 'lieu:cite', rang: 'C' }, valeur: true });
});

t('champs à saisir par condition', () => {
	assert.deepStrictEqual(bancChampsDeCondition('rang_min'), ['cite', 'rang']);
	assert.deepStrictEqual(bancChampsDeCondition('laissez_passer'), ['ident']);
	assert.deepStrictEqual(bancChampsDeCondition('inconnue'), []);
});

t('échéance : restant, minutes seules, échue, absente', () => {
	assert.strictEqual(bancEcheance(1000 + 2 * 3600 + 5 * 60, 1000), 'échéance dans 2 h 05');
	assert.strictEqual(bancEcheance(1000 + 125, 1000), 'échéance dans 2 min');
	assert.strictEqual(bancEcheance(900, 1000), 'échue');
	assert.strictEqual(bancEcheance(null, 1000), '');
});

t('carte de quête : boutons par destination, avancer seulement si avançable', () => {
	const q = { id: 'quete:1', titre: 'Loups', type: 'kill', progress_txt: 'Loup : 0/3',
		avancable: true, complete: false,
		destinations: [{ cle: 'cible', label: 'La cible : Forêt' }, { cle: 'donneur', label: 'Le donneur : Guilde' }] };
	const html = bancHtmlQuete(q, 0);
	assert.strictEqual((html.match(/data-banc="aller"/g) || []).length, 2);
	assert.strictEqual((html.match(/data-banc="avancer"/g) || []).length, 2);
	assert.ok(html.includes('data-tout="1"'));
	assert.ok(!bancHtmlQuete(Object.assign({}, q, { avancable: false }), 0).includes('data-banc="avancer"'));
	assert.ok(bancHtmlQuete(Object.assign({}, q, { complete: true }), 0).includes('prête à rendre'));
});

t('carte de quête : tout est échappé, aucun onclick', () => {
	const q = { id: 'quete:"><img src=x>', titre: '<b>T</b>', type: 'kill', progress_txt: "l'o<",
		avancable: true, destinations: [{ cle: "c'", label: '<i>L</i>' }] };
	const html = bancHtmlQuete(q, 0);
	assert.ok(!/<img|<b>|<i>/.test(html), html);
	assert.ok(html.includes('&quot;&gt;&lt;img') && html.includes('&#39;'));
	assert.ok(!/onclick/i.test(html));
});

t('/play et /combat n\'incluent le part que sous la garde banc_test', () => {
	for (const [f, mode] of [['play_town_telluris.html', 'play'], ['combat_telluris.html', 'combat']]) {
		const src = fs.readFileSync(path.join(RACINE, 'templates', f), 'utf8');
		const ligne = src.split('\n').find(l => l.includes("part-banc-test.html"));
		assert.ok(ligne, f + ' n\'inclut pas le part');
		assert.ok(/\{% if banc_test %\}/.test(ligne) && ligne.includes(`banc_mode = '${mode}'`), ligne);
	}
});

console.log(`\n${passes} test(s) OK, ${echecs} échec(s).`);
process.exit(echecs ? 1 : 0);

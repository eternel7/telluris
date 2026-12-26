// dev/test_fetes_client.js
//
// Tests d'EXÉCUTION du client des événements des cités dans /play (play_town_telluris.html) :
//   • `_notifierFete` : une bulle par annonce, puis l'ambiance — dans cet ordre, rien de plus ;
//   • `_dateTellurisTitre` : l'infobulle de la date dit l'heure RÉELLE du jour suivant, et ne
//     touche à rien sans instant lisible ;
//   • l'en-tête porte la date et l'appel des deux fonctions au chargement.
//
//   node dev/test_fetes_client.js     # sort en code 1 au premier échec
//
// MÉTHODE : fonctions extraites par nom du JS inline (`_template_js`), évaluées avec un
// `showToast` semé qui note ses appels. HORS DE PORTÉE (sans jsdom) : le rendu réel de l'en-tête.

const fs = require('fs');
const path = require('path');
const assert = require('assert');
require('./_echapper');
const vm = require('vm');

const DOSSIER = path.join(__dirname, '..', 'templates');
const { lireAvecIncludes, scriptsInline } = require('./_template_js');
const play = lireAvecIncludes(path.join(DOSSIER, 'play_town_telluris.html'));
const jsPlay = scriptsInline(play);

function extraire(nom, source) {
	const debut = source.indexOf('function ' + nom + '(');
	assert.ok(debut >= 0, 'fonction ' + nom + ' introuvable');
	let prof = 0;
	for (let j = source.indexOf('{', debut); j < source.length; j++) {
		if (source[j] === '{') prof++;
		else if (source[j] === '}' && --prof === 0) return source.slice(debut, j + 1);
	}
	throw new Error('fin de ' + nom + ' introuvable');
}

const bulles = [];
globalThis.showToast = (msg, opts) => bulles.push([msg, opts]);
// DOM minimal : assez pour `_aubDiv` / `_aubAfficheNode` (textContent, jamais innerHTML).
globalThis.document = { createElement: tag => ({ tag, className: '', textContent: '', enfants: [],
	appendChild(e) { this.enfants.push(e); return e; } }) };
vm.runInThisContext(extraire('_notifierFete', jsPlay) + '\n' + extraire('_dateTellurisTitre', jsPlay)
	+ '\n' + extraire('_aubDiv', jsPlay) + '\n' + extraire('_aubAfficheNode', jsPlay));

let passes = 0, echecs = 0;
function t(nom, fn) {
	try { fn(); console.log('  OK   ' + nom); passes++; }
	catch (e) { console.error('  ÉCHEC ' + nom + '\n         ' + e.message); echecs++; }
}

t('une bulle par annonce, puis l\'ambiance', () => {
	bulles.length = 0;
	_notifierFete(['🎉 Le Lendit est ouvert.', '🎉 Autre.'], 'Des loges partout.');
	assert.deepStrictEqual(bulles.map(b => b[0]), ['🎉 Le Lendit est ouvert.', '🎉 Autre.', 'Des loges partout.']);
	assert.ok(bulles.every(b => !b[1]), 'aucune bulle « majeure » : ce ne sont pas des moments de jeu');
});

t('rien à dire : aucune bulle', () => {
	bulles.length = 0;
	_notifierFete([], null);
	_notifierFete(null, '');
	assert.strictEqual(bulles.length, 0);
});

t('infobulle : l\'heure réelle du jour suivant', () => {
	const t0 = Math.floor(new Date(2026, 11, 15, 14, 5).getTime() / 1000);
	const el = { dataset: { jourSuivant: String(t0) }, title: '' };
	_dateTellurisTitre(el);
	assert.strictEqual(el.title, 'Jour suivant à 14:05');
});

t('infobulle : instant illisible ou élément absent, rien ne bouge', () => {
	const el = { dataset: { jourSuivant: 'x' }, title: 'avant' };
	_dateTellurisTitre(el);
	assert.strictEqual(el.title, 'avant');
	_dateTellurisTitre(null);
});

t('affiche d\'une fête : texte en textContent, sans auteur ni bouton ✕', () => {
	const n = _aubAfficheNode({ texte: '🎉 <b>Foire</b> — Lutècia, demain.' });
	assert.strictEqual(n.className, 'aub-annonce aub-affiche');
	assert.strictEqual(n.enfants.length, 1);
	assert.strictEqual(n.enfants[0].textContent, '🎉 <b>Foire</b> — Lutècia, demain.');
	assert.strictEqual(_aubAfficheNode(null).enfants[0].textContent, '');
});

t('l\'en-tête porte la date et les deux appels au chargement', () => {
	assert.ok(play.includes('id="date-telluris"'));
	assert.ok(/_notifierFete\(\{\{ annonces_fete/.test(play));
	assert.ok(play.includes("_dateTellurisTitre(document.getElementById('date-telluris'))"));
});

console.log(`\n${passes} test(s) OK, ${echecs} échec(s).`);
process.exit(echecs ? 1 : 0);

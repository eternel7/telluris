// dev/test_bulle_fiche_client.js
//
// Tests d'EXÉCUTION de templates/scripts/bulle_fiche.js (bulle d'aide de la fiche, commune
// aux caractéristiques et aux dérivées) :
//   • lignesCaract : base, max racial, sources groupées par origine, dominée dite ignorée ;
//   • lignesDerivee : note, formule (termes), objets nommés, caracts modifiées ;
//   • texteLignes : le title de survol reprend exactement les lignes de la bulle ;
//   • /play charge le script, et chaque ligne dérivée ouvre la bulle (data-drv + onclick).
//
//   node dev/test_bulle_fiche_client.js     # sort en code 1 au premier échec
//
// MÉTHODE : script chargé tel quel par `vm.runInThisContext` ; seules les fonctions PURES
// sont exercées (le composant DOM sort de la portée sans jsdom).

const fs = require('fs');
const path = require('path');
const assert = require('assert');
require('./_echapper');
const vm = require('vm');

const RACINE = path.join(__dirname, '..');
const SCRIPT = path.join(RACINE, 'templates', 'scripts', 'bulle_fiche.js');
vm.runInThisContext(fs.readFileSync(SCRIPT, 'utf8'), { filename: SCRIPT });

let passes = 0, echecs = 0;
function t(nom, fn) {
	try { fn(); console.log('  OK   ' + nom); passes++; }
	catch (e) { console.error('  ÉCHEC ' + nom + '\n         ' + e.message); echecs++; }
}

const LBL = {equipement: 'Équipement', competence: 'Compétences', effet: 'Effets', aura: 'Auras'};
const NOMS = [['F', 'Force'], ['R', 'Résistance']];

t('caract : base, max racial, sources groupées dans l\'ordre des origines', () => {
	const l = lignesCaract('Force', {base: 30, total: 35, delta: 5, sources: [
		{origine: 'effet', nom: 'Potion', icon: '🧪', delta: 4, actif: true},
		{origine: 'equipement', nom: 'Gantelets', icon: '🧤', delta: 1, actif: true},
	]}, 60, LBL);
	assert.deepStrictEqual(l.map(x => x.texte), [
		'Force : 35', 'Base : 30 · Max racial : 60', 'Modificateurs',
		'Équipement · 🧤 Gantelets +1', 'Effets · 🧪 Potion +4']);
});

t('caract sans modificateur : le dit', () => {
	const l = lignesCaract('Force', {base: 30, total: 30, delta: 0, sources: []}, 60, LBL);
	assert.strictEqual(l[l.length - 1].texte, 'Aucun modificateur');
});

t('source dominée : listée, dite ignorée, classe barrée', () => {
	const l = lignesCaract('Agilité', {base: 20, total: 25, delta: 5, sources: [
		{origine: 'effet', nom: 'Hâte', icon: '💨', delta: 3, actif: false}]}, 60, LBL);
	const s = l.find(x => x.texte.includes('Hâte'));
	assert.strictEqual(s.texte, 'Effets · 💨 Hâte +3 (ignoré)');
	assert.strictEqual(s.cls, 'ignore');
});

t('dérivée : note, calcul, objets nommés, caracts modifiées', () => {
	const l = lignesDerivee('PV max', '102', {
		note: null,
		termes: [{lib: 'R 32 × 3', val: 96}, {lib: 'F 30', val: 30}, {lib: 'Objets', val: 4}],
		sources: [{origine: 'equipement', nom: 'Casque', icon: '⛑', delta: 4, actif: true}],
		caracts: [{code: 'R', base: 30, total: 32}],
	}, LBL, NOMS);
	assert.deepStrictEqual(l.map(x => x.texte), [
		'PV max : 102', 'Calcul', 'R 32 × 3 → 96', '+ F 30 → 30', '+ Objets → 4',
		'Apporté par', 'Équipement · ⛑ Casque +4',
		'Caractéristiques modifiées', 'Résistance 32 (base 30 +2)']);
});

t('dérivée : delta textuel (dés d\'arme) rendu tel quel, malus en négatif', () => {
	const l = lignesDerivee('Dégâts CàC', '2D6+2', {termes: [], caracts: [{code: 'F', base: 30, total: 26}],
		sources: [{origine: 'equipement', nom: 'Épée', icon: '🗡', delta: '+1D6+1', actif: true}]}, LBL, NOMS);
	assert.ok(l.some(x => x.texte === 'Équipement · 🗡 Épée +1D6+1'));
	assert.ok(l.some(x => x.texte === 'Force 26 (base 30 −4)' && x.cls === 'neg'));
});

t('dérivée à plusieurs jets (deux armes) : un calcul titré par arme, précision sans valeur en note', () => {
	const l = lignesDerivee('Dégâts CàC', '1D10+1D8+2D6+8 / 2D6+5', {termes: [], sources: [], caracts: [],
		groupes: [
			{titre: 'Katana → 1D10+1D8+2D6+8', termes: [{lib: 'Dé de F 51', val: '1D10'}, {lib: 'Dés de l\'arme', val: '1D8+2D6'}]},
			{titre: 'Wakizashi → 2D6+5', termes: [{lib: 'Seconde arme : sans la part de la Force'}, {lib: 'Dés de l\'arme', val: '2D6'}]},
		]}, LBL, NOMS);
	assert.deepStrictEqual(l.map(x => [x.texte, x.cls]), [
		['Dégâts CàC : 1D10+1D8+2D6+8 / 2D6+5', 'titre'],
		['Katana → 1D10+1D8+2D6+8', 'groupe'], ['Dé de F 51 → 1D10', 'terme'], ['+ Dés de l\'arme → 1D8+2D6', 'terme'],
		['Wakizashi → 2D6+5', 'groupe'], ['Seconde arme : sans la part de la Force', 'note'], ['+ Dés de l\'arme → 2D6', 'terme']]);
});

t('dérivée sans détail (payload ancien) : le seul titre', () => {
	assert.deepStrictEqual(lignesDerivee('Initiative', '40', null, LBL, NOMS).map(x => x.texte),
		['Initiative : 40']);
});

t('texteLignes = les lignes jointes (title de survol)', () => {
	assert.strictEqual(texteLignes([{texte: 'a'}, {texte: 'b'}]), 'a\nb');
});

t('/play charge le script et chaque ligne dérivée ouvre la bulle', () => {
	const html = fs.readFileSync(path.join(RACINE, 'templates', 'play_town_telluris.html'), 'utf8');
	assert.ok(html.includes("script_url('bulle_fiche.js')"));
	assert.ok(/class="sh-derived-row"[^>]*data-drv="\{\{ key \}\}"[^>]*onclick="showDeriveeTooltip\(this\)"/.test(html));
	assert.ok(html.includes('ouvrirBulleFiche(ev.currentTarget, _caractTooltipLignes('));
});

console.log(`\n${passes} OK, ${echecs} échec(s)`);
if (echecs) process.exit(1);

// dev/test_cycle_client.js
//
// Tests d'EXÉCUTION de templates/scripts/cycle.js (cycle jour / nuit côté client) :
//   • `cycleEtat` refait le calcul de utils/calendrier.py : mêmes heures, mêmes périodes et mêmes
//     transitions semi-ouvertes que tests/test_cycle_jour_nuit.py (table de la spec § 10.1) ;
//   • date au changement de minuit, prochain changement, durée du jour et fraction réglables ;
//   • période forcée (banc 🧪) et voile d'un lieu à ciel ouvert ;
//   • `installerCycle` ne réécrit un nœud que si son contenu change (Convention §17) ;
//   • /play et /combat chargent le script et l'installent.
//
//   node dev/test_cycle_client.js     # sort en code 1 au premier échec
//
// MÉTHODE : le script est chargé tel quel par `vm.runInThisContext` ; DOM minimal semé pour
// `installerCycle`. HORS DE PORTÉE (sans jsdom) : le rendu réel du voile.

const fs = require('fs');
const path = require('path');
const assert = require('assert');
const vm = require('vm');

const RACINE = path.join(__dirname, '..');
const SCRIPT = path.join(RACINE, 'templates', 'scripts', 'cycle.js');
vm.runInThisContext(fs.readFileSync(SCRIPT, 'utf8'), { filename: SCRIPT });

let passes = 0, echecs = 0;
function t(nom, fn) {
	try { fn(); console.log('  OK   ' + nom); passes++; }
	catch (e) { console.error('  ÉCHEC ' + nom + '\n         ' + e.message); echecs++; }
}

const ORIGINE = 1000000, JOUR = 7200;
const MOIS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août',
	'septembre', 'octobre', 'novembre', 'décembre'];
const CFG = { origine: ORIGINE, secondes_par_jour: JOUR, fraction_nuit: 1 / 3, mois: MOIS,
	forcee: null, exterieur: true };
const at = (m, s = 0, jour = 10) => ORIGINE + jour * JOUR + m * 60 + s;

t('table de la spec : heure et période (miroir de calendrier.py)', () => {
	const table = [[0, 0, '00:00', 'nuit'], [10, 0, '02:00', 'nuit'], [19, 59, '03:59', 'nuit'],
		[20, 0, '04:00', 'jour'], [60, 0, '12:00', 'jour'], [99, 59, '19:59', 'jour'],
		[100, 0, '20:00', 'nuit'], [110, 0, '22:00', 'nuit'], [119, 59, '23:59', 'nuit'],
		[120, 0, '00:00', 'nuit']];
	for (const [m, s, heure, periode] of table) {
		const e = cycleEtat(at(m, s), CFG);
		assert.strictEqual(e.heure, heure, `${m}:${s}`);
		assert.strictEqual(e.periode, periode, `${m}:${s}`);
	}
});

t('minuit : la date change, la nuit continue ; prochain changement', () => {
	const avant = cycleEtat(at(119, 59), CFG), apres = cycleEtat(at(120), CFG);
	assert.strictEqual(apres.jourAbs, avant.jourAbs + 1);
	assert.strictEqual(apres.periode, 'nuit');
	assert.strictEqual(cycleEtat(at(110), CFG).changementSec, at(140));
	assert.strictEqual(cycleEtat(at(5), CFG).changementSec, at(20));
	assert.strictEqual(cycleEtat(at(90), CFG).changementSec, at(100));
	assert.strictEqual(cycleEtat(at(90), CFG).jourSuivantSec, at(120));
});

t('date : libellé « 1er » et mois, avant l\'origine compris', () => {
	assert.strictEqual(cycleLibelleDate(cycleEtat(ORIGINE, CFG), MOIS), '1er janvier');
	assert.strictEqual(cycleLibelleDate(cycleEtat(ORIGINE + 44 * JOUR, CFG), MOIS), '15 février');
	const veille = cycleEtat(ORIGINE - 60, CFG);
	assert.strictEqual(cycleLibelleDate(veille, MOIS), '30 décembre');
	assert.strictEqual(veille.heure, '23:48');
});

t('durée du jour et fraction réglables', () => {
	const cfg = Object.assign({}, CFG, { secondes_par_jour: 3600 * 3.5 });
	const spj = cfg.secondes_par_jour;
	assert.strictEqual(cycleEtat(ORIGINE + spj / 6, cfg).heure, '04:00');
	assert.strictEqual(cycleEtat(ORIGINE + spj / 6, cfg).periode, 'jour');
	assert.strictEqual(cycleEtat(ORIGINE + spj * 5 / 6, cfg).periode, 'nuit');
	const moitie = Object.assign({}, CFG, { fraction_nuit: 0.5 });
	assert.strictEqual(cycleEtat(at(30), moitie).periode, 'jour');
	assert.strictEqual(cycleEtat(at(29, 59), moitie).periode, 'nuit');
});

t('période forcée par le banc et voile d\'un lieu à ciel ouvert', () => {
	const midi = cycleEtat(at(60), CFG);
	assert.strictEqual(cycleTexteHeure(midi, CFG), '☀ 12:00');
	assert.strictEqual(cycleVoile(midi, CFG), false);
	const force = Object.assign({}, CFG, { forcee: 'nuit' });
	assert.strictEqual(cycleTexteHeure(midi, force), '🌙 12:00');
	assert.strictEqual(cycleVoile(midi, force), true);
	assert.ok(cycleTitre(midi, force).includes('banc'));
	const dedans = Object.assign({}, force, { exterieur: false });
	assert.strictEqual(cycleVoile(midi, dedans), false);
});

t('installerCycle : chaque nœud n\'est réécrit que s\'il change', () => {
	const ecritures = [];
	const noeud = nom => {
		const n = { dataset: {} };
		let texte = '', titre = '';
		Object.defineProperty(n, 'textContent', { get: () => texte, set: v => { ecritures.push(nom); texte = v; } });
		Object.defineProperty(n, 'title', { get: () => titre, set: v => { ecritures.push(nom + '.title'); titre = v; } });
		return n;
	};
	const classes = new Set();
	const voile = { classList: { contains: c => classes.has(c), toggle: (c, v) => { ecritures.push('voile'); v ? classes.add(c) : classes.delete(c); } } };
	const el = { heure: noeud('heure'), date: noeud('date'), dateLibelle: noeud('libelle'), voile };
	const minuteries = [];
	const vraiSet = globalThis.setInterval, vraiNow = Date.now;
	globalThis.setInterval = (fn, ms) => { minuteries.push(fn); return 1; };
	Date.now = () => at(110) * 1000;
	try {
		installerCycle(CFG, el);
		assert.ok(el.heure.textContent.startsWith('🌙 22:00'));
		assert.ok(classes.has('nuit'));
		const avant = ecritures.length;
		minuteries[0]();
		assert.strictEqual(ecritures.length, avant, 'aucun changement ⇒ aucune écriture');
		Date.now = () => at(140) * 1000;           // 04:00 du lendemain
		minuteries[0]();
		assert.ok(el.heure.textContent.startsWith('☀ 04:00'));
		assert.ok(!classes.has('nuit'));
	} finally {
		globalThis.setInterval = vraiSet;
		Date.now = vraiNow;
	}
	assert.strictEqual(installerCycle(null, {}), null);
});

t('/play et /combat chargent cycle.js et l\'installent', () => {
	for (const page of ['play_town_telluris.html', 'combat_telluris.html']) {
		const src = fs.readFileSync(path.join(RACINE, 'templates', page), 'utf8');
		assert.ok(src.includes("script_url('cycle.js')"), page);
		assert.ok(src.includes('installerCycle({{ cycle'), page);
		assert.ok(src.includes('id="voile-nuit"'), page);
	}
});

console.log(`\n${passes} réussi(s), ${echecs} échec(s)`);
process.exit(echecs ? 1 : 0);

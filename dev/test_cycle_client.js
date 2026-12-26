// dev/test_cycle_client.js
//
// Tests d'EXÉCUTION de templates/scripts/cycle.js (cycle jour / nuit côté client) :
//   • `cycleEtat` refait le calcul de utils/calendrier.py : mêmes heures, mêmes périodes et mêmes
//     transitions semi-ouvertes que tests/test_cycle_jour_nuit.py (table de la spec § 10.1) ;
//   • date au changement de minuit, prochain changement, durée du jour et fraction réglables ;
//   • période forcée (banc 🧪) et voile d'un lieu à ciel ouvert ;
//   • aube et crépuscule (/play) : voile progressif, lueur chaude, icônes 🌅/🌇, période inchangée ;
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
require('./_echapper');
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
	forcee: null, exterieur: true, transition_heures: 1 };
// Une heure de Telluris = JOUR / 24 s réelles (5 min sur un jour de 2 h).
const H = JOUR / 24 / 60;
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
	// Lieu tagué `interieur` : l'heure seule, même à l'aube ou au crépuscule.
	const sansIcone = Object.assign({}, CFG, { sans_icone: true });
	assert.strictEqual(cycleTexteHeure(midi, sansIcone), '12:00');
	assert.strictEqual(cycleTexteHeure(midi, sansIcone, { phase: 'aube' }), '12:00');
	assert.strictEqual(cycleTexteHeure(midi, CFG, { phase: 'aube' }), '🌅 12:00');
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
	const voile = { style: {}, classList: { contains: c => classes.has(c), toggle: (c, v) => { ecritures.push('voile'); v ? classes.add(c) : classes.delete(c); } } };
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

t('aube et crépuscule : fenêtres, voile progressif, lueur au plus fort à la transition', () => {
	const a = m => cycleAmbiance(at(m), CFG);
	assert.deepStrictEqual(a(60), { phase: 'jour', nuit: 0, chaud: 0 });              // 12:00
	assert.deepStrictEqual(a(0), { phase: 'nuit', nuit: 1, chaud: 0 });               // minuit
	assert.strictEqual(a(19 * H - 0.01).phase, 'jour');                               // juste avant 19:00
	assert.strictEqual(a(19 * H).phase, 'crepuscule');                                // 19:00
	assert.strictEqual(a(19 * H).nuit, 0);
	const pic = a(20 * H);                                                            // 20:00
	assert.strictEqual(pic.phase, 'crepuscule');
	assert.ok(Math.abs(pic.nuit - 0.5) < 1e-9 && Math.abs(pic.chaud - 1) < 1e-9);
	assert.strictEqual(a(21 * H).phase, 'nuit');                                      // 21:00
	assert.strictEqual(a(3 * H).phase, 'aube');                                       // 03:00
	assert.strictEqual(a(3 * H).nuit, 1);
	assert.ok(a(4.5 * H).nuit < 0.5 && a(4.5 * H).chaud > 0);                        // 04:30
	assert.strictEqual(a(5 * H).phase, 'jour');                                       // 05:00
	// La période des conditions reste binaire : 19:30 est le jour, 20:30 la nuit.
	assert.strictEqual(cycleEtat(at(19.5 * H), CFG).periode, 'jour');
	assert.strictEqual(cycleEtat(at(20.5 * H), CFG).periode, 'nuit');
	// Le voile monte sans à-coup à travers le crépuscule.
	let avant = -1;
	for (let m = 19 * H; m < 21 * H; m += 0.25) { const n = a(m).nuit; assert.ok(n >= avant); avant = n; }
});

t('aube / crépuscule : icônes, fenêtre nulle, période forcée', () => {
	assert.strictEqual(cycleIcone(cycleAmbiance(at(20 * H), CFG), 'nuit'), '🌇');
	assert.strictEqual(cycleIcone(cycleAmbiance(at(4 * H), CFG), 'jour'), '🌅');
	assert.strictEqual(cycleIcone(cycleAmbiance(at(60), CFG), 'jour'), '☀');
	assert.strictEqual(cycleIcone(cycleAmbiance(at(0), CFG), 'nuit'), '🌙');
	const sec = Object.assign({}, CFG, { transition_heures: 0 });
	assert.deepStrictEqual(cycleAmbiance(at(20 * H), sec), { phase: 'nuit', nuit: 1, chaud: 0 });
	const force = Object.assign({}, CFG, { forcee: 'jour' });
	assert.deepStrictEqual(cycleAmbiance(at(20 * H), force), { phase: 'jour', nuit: 0, chaud: 0 });
	// Fenêtre trop large : bornée, jamais au-delà de la nuit entière (4 h de part et d'autre de minuit).
	const large = Object.assign({}, CFG, { transition_heures: 9 });
	assert.strictEqual(cycleAmbiance(at(0), large).phase, 'aube');
	assert.strictEqual(cycleAmbiance(at(17 * H), large).phase, 'crepuscule');
	assert.strictEqual(cycleAmbiance(at(12 * H), large).phase, 'jour');
});

t('installerCycle progressif (/play) : opacités au centième, réécrites seulement si elles changent', () => {
	const style = () => ({ opacity: '', transition: '' });
	const classes = new Set();
	const ciel = { style: style(), classList: { contains: c => classes.has(c), add: c => classes.add(c), remove: (...cs) => cs.forEach(c => classes.delete(c)) } };
	const voile = { style: style(), classList: { contains: () => false, toggle: () => {} } };
	const heure = { textContent: '', title: '' };
	const minuteries = [];
	const vraiSet = globalThis.setInterval, vraiNow = Date.now;
	globalThis.setInterval = fn => { minuteries.push(fn); return 1; };
	Date.now = () => at(20 * H) * 1000;
	try {
		installerCycle(CFG, { heure, voile, ciel, progressif: true });
		assert.ok(heure.textContent.startsWith('🌇 20:00'));
		assert.strictEqual(voile.style.opacity, '0.5');
		assert.strictEqual(ciel.style.opacity, '1');
		assert.ok(classes.has('crepuscule'));
		assert.strictEqual(voile.style.transition, '', 'fondu rendu après le premier rendu');
		Date.now = () => at(4 * H) * 1000;
		minuteries[0]();
		assert.ok(heure.textContent.startsWith('🌅 04:00'));
		assert.ok(classes.has('aube') && !classes.has('crepuscule'));
		Date.now = () => at(60) * 1000;
		minuteries[0]();
		assert.strictEqual(voile.style.opacity, '0');
		assert.strictEqual(ciel.style.opacity, '0');
		// Lieu couvert : ni voile ni lueur, mais l'icône de l'en-tête dit encore l'aube.
		const dedans = Object.assign({}, CFG, { exterieur: false });
		Date.now = () => at(4 * H) * 1000;
		const h2 = { textContent: '', title: '' };
		installerCycle(dedans, { heure: h2, progressif: true });
		assert.ok(h2.textContent.startsWith('🌅'));
	} finally {
		globalThis.setInterval = vraiSet;
		Date.now = vraiNow;
	}
});

t('racine et surPeriode : classe cycle-nuit et rappel au seul changement de période', () => {
	const classes = new Set();
	const racine = { classList: { toggle: (c, v) => { v ? classes.add(c) : classes.delete(c); } } };
	const appels = [];
	const minuteries = [];
	const vraiSet = globalThis.setInterval, vraiNow = Date.now;
	globalThis.setInterval = fn => { minuteries.push(fn); return 1; };
	Date.now = () => at(60) * 1000;                     // midi
	try {
		installerCycle(CFG, { racine, surPeriode: p => appels.push(p) });
		assert.deepStrictEqual(appels, ['jour']);
		assert.ok(!classes.has('cycle-nuit'));
		minuteries[0]();
		assert.deepStrictEqual(appels, ['jour'], 'même période : aucun rappel');
		Date.now = () => at(100) * 1000;                // 20:00
		minuteries[0]();
		assert.deepStrictEqual(appels, ['jour', 'nuit']);
		assert.ok(classes.has('cycle-nuit'));
		// Période forcée (banc 🧪) : elle fait foi.
		appels.length = 0;
		installerCycle(Object.assign({}, CFG, { forcee: 'jour' }), { racine, surPeriode: p => appels.push(p) });
		assert.deepStrictEqual(appels, ['jour']);
	} finally {
		globalThis.setInterval = vraiSet;
		Date.now = vraiNow;
	}
});

t('cycleDecalage : écart serveur − PC, nul sans `serveur_s`', () => {
	assert.strictEqual(cycleDecalage({ serveur_s: 1000 }, 400), 600);
	assert.strictEqual(cycleDecalage({ serveur_s: 1000 }, 1300), -300);
	assert.strictEqual(cycleDecalage(CFG, 1300), 0);
	assert.strictEqual(cycleDecalage({ serveur_s: 'x' }, 1300), 0);
	assert.strictEqual(cycleDecalage(null, 1300), 0);
});

t('installerCycle : PC déréglé ⇒ période et heure du SERVEUR, infobulles en heure du PC', () => {
	const heure = { textContent: '', title: '' };
	const date = { dataset: {}, title: '' };
	const classes = new Set();
	const voile = { style: {}, classList: { contains: c => classes.has(c), toggle: (c, v) => { v ? classes.add(c) : classes.delete(c); } } };
	const minuteries = [];
	const vraiSet = globalThis.setInterval, vraiNow = Date.now;
	globalThis.setInterval = fn => { minuteries.push(fn); return 1; };
	// Serveur à 22:00 (nuit) ; le PC retarde de 50 min réelles : il croit être à 12:00 (jour).
	const retard = at(110) - at(60);
	Date.now = () => (at(110) - retard) * 1000;
	try {
		installerCycle(Object.assign({}, CFG, { serveur_s: at(110) }), { heure, date, voile });
		assert.ok(heure.textContent.startsWith('🌙 22:00'), heure.textContent);
		assert.ok(classes.has('nuit'));
		// Le jour se lève à at(140) côté serveur = at(140) − retard sur l'horloge du PC.
		assert.ok(heure.title.includes(cycleHeureLocale(at(140) - retard)), heure.title);
		assert.ok(date.title.endsWith(cycleHeureLocale(at(120) - retard)), date.title);
		assert.strictEqual(date.dataset.jourSuivant, String(at(120)), 'instant serveur conservé');
		// L'écart est gardé : 30 min réelles plus tard (PC), le serveur est à 04:00 du lendemain.
		Date.now = () => (at(140) - retard) * 1000;
		minuteries[0]();
		assert.ok(heure.textContent.startsWith('☀ 04:00'), heure.textContent);
		assert.ok(!classes.has('nuit'));
	} finally {
		globalThis.setInterval = vraiSet;
		Date.now = vraiNow;
	}
});

t('/play et /combat chargent cycle.js et l\'installent', () => {
	for (const page of ['play_town_telluris.html', 'combat_telluris.html']) {
		const src = fs.readFileSync(path.join(RACINE, 'templates', page), 'utf8');
		assert.ok(src.includes("script_url('cycle.js')"), page);
		assert.ok(src.includes('installerCycle({{ cycle'), page);
		assert.ok(src.includes('id="voile-nuit"'), page);
	}
	const play = fs.readFileSync(path.join(RACINE, 'templates', 'play_town_telluris.html'), 'utf8');
	assert.ok(play.includes('surPeriode: _majMarquesNuit'), 'marqueurs des boutiques fermées branchés');
	assert.ok(play.includes('.cycle-nuit .passage-marque.ferme-nuit'), 'gris des marqueurs fermés');
});

console.log(`\n${passes} réussi(s), ${echecs} échec(s)`);
process.exit(echecs ? 1 : 0);

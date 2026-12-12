// dev/test_attente_client.js
//
// Tests d'EXÉCUTION de templates/scripts/attente.js (attente du serveur) :
//   • barre + curseur seulement après ATTENTE_DELAI_MS, retirés quand la DERNIÈRE requête finit ;
//   • le bouton du clic est marqué (aria-busy), pulse après le délai, est rendu au retour —
//     réussi comme en ÉCHEC réseau ; un second clic sur lui est avalé ;
//   • un fetch hors de la tâche du clic n'est pas rattaché au bouton ;
//   • `x-attente: non` (objet ou Headers) et une autre origine ne comptent pas ;
//   • page en partance (beforeunload) : barre tout de suite, tout bouton avale le clic,
//     rendue au retour par le cache ou au plafond ATTENTE_PARTANCE_MAX_MS.
//
//   node dev/test_attente_client.js     # sort en code 1 au premier échec
//
// MÉTHODE : `window`/`document` factices (minuteries manuelles, classList, écouteur de clic)
// semés AVANT de charger le script tel quel par `vm.runInThisContext` — il s'installe à
// l'évaluation.

const fs = require('fs');
const path = require('path');
const assert = require('assert');
const vm = require('vm');

const SCRIPT = path.join(__dirname, '..', 'templates', 'scripts', 'attente.js');

// ── Minuteries manuelles ────────────────────────────────────────────────────────
let maintenant = 0, prochainId = 1;
const minuteries = new Map();
function avancer(ms) {
	const cible = maintenant + ms;
	for (;;) {
		const dues = [...minuteries.entries()].filter(([, m]) => m.t <= cible).sort((a, b) => a[1].t - b[1].t);
		if (!dues.length) break;
		const [id, m] = dues[0];
		minuteries.delete(id);
		maintenant = m.t;
		m.fn();
	}
	maintenant = cible;
}

// ── DOM factice ─────────────────────────────────────────────────────────────────
function classList() {
	const s = new Set();
	return { add: (...c) => c.forEach(x => s.add(x)), remove: (...c) => c.forEach(x => s.delete(x)),
		contains: c => s.has(c) };
}
function element(tag) {
	const attrs = {};
	return { tag, id: '', classList: classList(), children: [],
		setAttribute: (k, v) => { attrs[k] = String(v); }, getAttribute: k => attrs[k] ?? null,
		removeAttribute: k => { delete attrs[k]; }, appendChild(e) { this.children.push(e); } };
}
function bouton() {
	const b = element('button');
	b.closest = () => b;
	return b;
}
let ecouteurClic = null;
const body = element('body');
const documentFactice = {
	head: element('head'), body, documentElement: element('html'),
	createElement: element,
	getElementById: id => body.children.find(e => e.id === id) || null,
	addEventListener: (type, fn, capture) => { if (type === 'click' && capture) ecouteurClic = fn; },
};
function cliquer(el) {
	const ev = { target: el, avale: false,
		preventDefault() {}, stopImmediatePropagation() { this.avale = true; } };
	ecouteurClic(ev);
	return !ev.avale;
}

// fetch d'origine : chaque appel rend une promesse que le test règle à la main.
const reglages = [];
const ecouteursFenetre = {};
globalThis.window = {
	addEventListener: (type, fn) => { ecouteursFenetre[type] = fn; },
	location: { href: 'https://telluris.fr/play', origin: 'https://telluris.fr' },
	document: documentFactice,
	setTimeout: (fn, ms) => { const id = prochainId++; minuteries.set(id, { fn, t: maintenant + (ms || 0) }); return id; },
	clearTimeout: id => { minuteries.delete(id); },
	fetch: () => new Promise((ok, ko) => reglages.push({ ok, ko })),
};
vm.runInThisContext(fs.readFileSync(SCRIPT, 'utf8'), { filename: SCRIPT });

const html = documentFactice.documentElement;
const enAttente = () => html.classList.contains('attente-serveur');
const microtaches = () => new Promise(r => setImmediate(r));

let passes = 0, echecs = 0;
async function t(nom, fn) {
	try { await fn(); console.log('  OK   ' + nom); passes++; }
	catch (e) { console.error('  ÉCHEC ' + nom + '\n         ' + e.message); echecs++; }
}

(async () => {
	await t('installée une seule fois, feuille de style posée', () => {
		assert.ok(window.fetch._attenteApi);
		const avant = window.fetch;
		installerAttenteApi();
		assert.strictEqual(window.fetch, avant);
		assert.strictEqual(documentFactice.head.children.length, 1);
	});

	await t('réponse rapide : ni barre ni curseur', async () => {
		window.fetch('api/x');
		avancer(ATTENTE_DELAI_MS - 1);
		reglages.shift().ok({ ok: true });
		await microtaches();
		avancer(1000);
		assert.ok(!enAttente());
		assert.strictEqual(documentFactice.getElementById('attente-barre'), null);
	});

	await t('réponse lente : barre après le délai, retirée à la DERNIÈRE réponse', async () => {
		window.fetch('api/a');
		window.fetch('/api/b');
		avancer(ATTENTE_DELAI_MS);
		assert.ok(enAttente());
		assert.ok(documentFactice.getElementById('attente-barre'));
		reglages.shift().ok({ ok: true });
		await microtaches();
		assert.ok(enAttente(), 'une requête roule encore');
		reglages.shift().ko(new Error('réseau'));
		await microtaches();
		assert.ok(!enAttente());
	});

	await t('bouton du clic : marqué, pulse après le délai, double clic avalé, rendu au retour', async () => {
		const b = bouton();
		assert.ok(cliquer(b));
		window.fetch('api/equip', { method: 'POST' });
		assert.strictEqual(b.getAttribute('aria-busy'), 'true');
		assert.ok(b.classList.contains('attente-envoi'));
		assert.ok(!b.classList.contains('attente-visible'));
		avancer(ATTENTE_DELAI_MS);
		assert.ok(b.classList.contains('attente-visible'));
		assert.ok(!cliquer(b), 'le second clic doit être avalé');
		reglages.shift().ok({ ok: true });
		await microtaches();
		assert.strictEqual(b.getAttribute('aria-busy'), null);
		assert.ok(!b.classList.contains('attente-envoi') && !b.classList.contains('attente-visible'));
		assert.ok(cliquer(b), 'de nouveau cliquable');
		avancer(1);
	});

	await t('échec réseau : le bouton est rendu aussi', async () => {
		const b = bouton();
		cliquer(b);
		window.fetch('api/spend_xp', { method: 'POST' });
		reglages.shift().ko(new Error('hors ligne'));
		await microtaches();
		assert.strictEqual(b.getAttribute('aria-busy'), null);
		avancer(1);
	});

	await t('fetch hors de la tâche du clic : pas rattaché au bouton', async () => {
		const b = bouton();
		cliquer(b);
		avancer(1);   // la tâche du clic est finie (setTimeout 0 passé)
		window.fetch('api/groupe');
		assert.strictEqual(b.getAttribute('aria-busy'), null);
		reglages.shift().ok({ ok: true });
		await microtaches();
	});

	await t('`x-attente: non` (objet ou Headers) et autre origine : jamais comptés', async () => {
		const b = bouton();
		cliquer(b);
		window.fetch('api/auberge/salle', { headers: { 'X-Attente': 'non' } });
		window.fetch('api/auberge/salle', { headers: { get: k => (k === 'x-attente' ? 'non' : null) } });
		window.fetch('https://ailleurs.example/x');
		avancer(ATTENTE_DELAI_MS * 2);
		assert.ok(!enAttente());
		assert.strictEqual(b.getAttribute('aria-busy'), null);
		reglages.splice(0).forEach(r => r.ok({ ok: true }));
		await microtaches();
	});

	await t('la promesse rendue est celle du fetch d\'origine (réponse intacte)', async () => {
		const p = window.fetch('api/y');
		const rep = { ok: true, status: 200 };
		reglages.shift().ok(rep);
		assert.strictEqual(await p, rep);
	});

	await t('page en partance : barre tout de suite, tout bouton avale le clic, rendue au plafond', async () => {
		const b = bouton();
		assert.ok(cliquer(b));
		window.fetch('api/move_character', { method: 'POST' });
		reglages.shift().ok({ ok: true });
		await microtaches();
		assert.ok(cliquer(b), 'rendu au retour du fetch');
		ecouteursFenetre.beforeunload({});   // location.reload()
		assert.ok(enAttente(), 'barre sans délai');
		assert.ok(!cliquer(b), 'le clic de plus est avalé (il ressortirait du lieu)');
		assert.ok(!cliquer(bouton()), 'tout bouton');
		avancer(ATTENTE_PARTANCE_MAX_MS);
		assert.ok(!enAttente());
		assert.ok(cliquer(b), 'navigation avortée : la main revient');
		avancer(1);
	});

	await t('retour par le cache (pageshow persisté) : la page redevient cliquable', async () => {
		ecouteursFenetre.beforeunload({});
		ecouteursFenetre.pageshow({ persisted: false });
		assert.ok(!cliquer(bouton()), 'chargement ordinaire : rien à rendre');
		ecouteursFenetre.pageshow({ persisted: true });
		assert.ok(cliquer(bouton()));
		assert.ok(!enAttente());
		avancer(1);
	});

	console.log(`\n${passes} passé(s), ${echecs} échec(s)`);
	process.exit(echecs ? 1 : 0);
})();

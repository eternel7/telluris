// dev/test_vue_combat_client.js
//
// Tests d'EXÉCUTION de l'échelle du viewport de combat (`syncViewSize`, combat_telluris.html).
//
//   node dev/test_vue_combat_client.js     # sort en code 1 au premier échec
//
// POURQUOI : --step et --view-width variaient d'un tick à l'autre SANS action de l'utilisateur.
// La largeur mesurée dépend de ce que la fonction écrit (un --step plus grand allonge la carte,
// fait apparaître la barre de défilement et rétrécit la colonne) et le ResizeObserver relançait
// le calcul à chaque notification : boucle de rétroaction. Règle verrouillée ici — deux appels
// successifs sans changement de fenêtre rendent la MÊME échelle et n'écrivent plus rien.
//
// MÉTHODE : `tailleVue`, `_largeurVue`, `_appliquerVue`, `syncViewSize`, `_surRedimensionnement`
// et leurs deux `let` sont extraits PAR NOM du template (lu par `_template_js`, includes
// développés), dans UN seul script — les `let` sont des liaisons lexicales de script. Le DOM est
// remplacé par un MODÈLE DE MISE EN PAGE : la colonne perd la largeur de la barre de défilement
// dès que la page (autres blocs + carte de step×(MAX_H−1+FLOOR) px) dépasse la hauteur de fenêtre.
//
// HORS DE PORTÉE (à vérifier à l'écran) : la mise en page réelle du navigateur (grille à trois
// colonnes, largeur des panneaux latéraux, largeur effective de la barre).

const path = require('path');
const assert = require('assert');
require('./_echapper');
const vm = require('vm');
const { lireAvecIncludes, scriptsInline } = require('./_template_js');

const TEMPLATE = path.join(__dirname, '..', 'templates', 'combat_telluris.html');
const js = scriptsInline(lireAvecIncludes(TEMPLATE));

let passes = 0, echecs = 0;
function t(nom, fn) {
	try { fn(); console.log('  OK   ' + nom); passes++; }
	catch (e) { console.error('  ÉCHEC ' + nom + '\n         ' + e.message); echecs++; }
}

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
function extraireLet(nom) {
	const m = js.match(new RegExp('^let ' + nom + '\\b[^\\n]*$', 'm'));
	assert.ok(m, 'let ' + nom + ' introuvable dans le template');
	return m[0];
}

// ── Modèle de mise en page ──────────────────────────────────────────────────────
// Rangées du champ (MAX_H) et derrière le joueur (FLOOR) : RELUES du template, jamais recopiées.
const MAX_H = Number((js.match(/^const MAX_H = (\d+);/m) || [])[1]);
assert.ok(MAX_H > 0, 'const MAX_H introuvable dans le template');
const FLOOR = Number((js.match(/^const FLOOR = (\d+);/m) || [])[1]);
assert.ok(Number.isInteger(FLOOR), 'const FLOOR introuvable dans le template');
const monde = {};
const ROOT = { vars: {}, ecritures: 0,
			   style: { setProperty(k, v) { ROOT.vars[k] = v; ROOT.ecritures++; } } };
function stepPx() { return parseFloat(ROOT.vars['--step']) || 24; }   // 24px : repli CSS de :root
function barreVisible() { return monde.autresHauteurs + stepPx() * (MAX_H - 1 + FLOOR) > monde.hauteur; }
const CENTRE = {
	get clientWidth() {
		if (monde.colonneMasquee) return 0;
		return monde.largeur - monde.lateraux - (barreVisible() ? monde.barre : 0);
	},
};
let coupures = 0, rendus = 0;
globalThis.document = { documentElement: ROOT, querySelector: s => (s === '.combat-center' ? CENTRE : null) };
globalThis.window = { get innerWidth() { return monde.largeur; }, _combatReady: true };
globalThis.sansAnimationCarte = () => { coupures++; };
globalThis.renderTokens = () => { rendus++; };
globalThis.updateCamera = () => {};

// Vue portrait : `LIGNES_PORTRAIT` et `PROFONDEUR_PORTRAIT` sont RELUS du template (jamais
// recopiés) ; `VUE_PORTRAIT` (posé par matchMedia dans la page) est remplacé par le modèle.
const LIGNES = Number((js.match(/^const LIGNES_PORTRAIT = (\d+);/m) || [])[1]);
const exprProfondeur = (js.match(/^const PROFONDEUR_PORTRAIT = ([^;]+);/m) || [])[1];
assert.ok(LIGNES > 0, 'const LIGNES_PORTRAIT introuvable dans le template');
assert.ok(exprProfondeur, 'const PROFONDEUR_PORTRAIT introuvable dans le template');
const PROFONDEUR = new Function('MAX_H', 'FLOOR', 'return ' + exprProfondeur)(MAX_H, FLOOR);
vm.runInThisContext([
	'const LIGNES_PORTRAIT = ' + LIGNES + ';',
	'const PROFONDEUR_PORTRAIT = ' + PROFONDEUR + ';',
	'let VUE_PORTRAIT = false;',
	'const MAX_H = ' + MAX_H + ';', 'const FLOOR = ' + FLOOR + ';',
	// Une colonne : la colonne centrale est mesurée (le budget deux colonnes lit la grille, hors modèle).
	'function _deuxColonnes() { return false; }',
	(js.match(/^const PAS_MIN_HAUTEUR = \d+;/m) || [''])[0],
	extraireLet('_vueResolue'), extraireLet('_stepApplique'), extraireLet('_vueAppliquee'),
	extraireLet('_plafondMesure'),
	extraire('tailleVue'), extraire('plafondHauteur'), extraire('tailleVuePortrait'), extraire('_tailleCourante'),
	extraire('_largeurVue'), extraire('_appliquerVue'),
	extraire('syncViewSize'), extraire('_surRedimensionnement'),
].join('\n'), { filename: 'combat_telluris.html:syncViewSize' });

// Page neuve : état du template remis à zéro (affectation des `let` existants, pas redéclaration).
function page(opts) {
	Object.assign(monde, { largeur: 1200, hauteur: 800, lateraux: 0, autresHauteurs: 420,
						   barre: 17, colonneMasquee: false, portrait: false },
				  opts || {});
	vm.runInThisContext('_vueResolue = null; _stepApplique = null; _vueAppliquee = null;'
		+ ' _plafondMesure = ' + (monde.plafond || null) + ';'
		+ ' VUE_PORTRAIT = ' + !!monde.portrait + ';');
	ROOT.vars = {};
	ROOT.ecritures = 0;
	coupures = 0;
	rendus = 0;
}

// L'ANCIENNE formule, sans garde — seulement pour prouver que le modèle reproduit la rétroaction.
function ancienneSync() {
	const step = Math.max(8, CENTRE.clientWidth / 17) - 1;
	ROOT.style.setProperty('--step', step + 'px');
	return step;
}

console.log('\n── tailleVue (pure) ────────────────────────────────────────────────────────');

t('pas entier, plancher à 8, jamais plus large que la colonne, croissant', () => {
	let avant = 0;
	for (let w = 0; w <= 3000; w++) {
		const r = tailleVue(w);
		assert.ok(Number.isInteger(r.step) && r.step >= 8, 'w=' + w);
		assert.strictEqual(r.viewWidth, r.step * 17);
		if (w >= 170) assert.ok(r.viewWidth <= w - 17, 'déborde à w=' + w);
		assert.ok(r.step >= avant, 'décroît à w=' + w);
		avant = r.step;
	}
});

console.log('\n── Rétroaction barre de défilement ↔ largeur mesurée ───────────────────────');

// Hauteur de fenêtre du scénario d'oscillation (colonne de 1200 px, barre de 17 px) : la barre
// doit apparaître au grand pas et disparaître au petit, pour les DEUX formules — entière (69 / 68)
// et ancienne (69,59 / 68,59). 68,9 × rangées tombe dans les deux fenêtres (1040 pour 9 rangées ;
// 1109 pour 10). Rangées = MAX_H − 1 + FLOOR, relues du template.
const H_OSC = 420 + Math.floor(68.9 * (MAX_H - 1 + FLOOR));
t('le modèle REPRODUIT l’oscillation avec l’ancienne formule', () => {
	page({ hauteur: H_OSC });
	const a = ancienneSync(), b = ancienneSync(), c = ancienneSync();
	assert.notStrictEqual(a, b, 'aucune oscillation : le scénario ne teste rien');
	assert.strictEqual(a, c);
});

t('même scénario : deux appels successifs rendent la même échelle et n’écrivent plus rien', () => {
	page({ hauteur: H_OSC });
	const r1 = syncViewSize();
	const vars = Object.assign({}, ROOT.vars), ecritures = ROOT.ecritures, coupe = coupures;
	for (let i = 0; i < 10; i++) assert.deepStrictEqual(syncViewSize(), r1, 'appel ' + (i + 2));
	assert.deepStrictEqual(ROOT.vars, vars);
	assert.strictEqual(ROOT.ecritures, ecritures, 'une écriture sans action utilisateur');
	assert.strictEqual(coupures, coupe, 'une animation coupée sans action utilisateur');
	assert.strictEqual(r1.step, 68, 'le plus petit des deux pas en conflit');
	assert.strictEqual(ROOT.vars['--view-width'], (r1.step * 17) + 'px');
});

t('balayage : largeurs × hauteurs × panneaux latéraux, toujours idempotent et sans débordement', () => {
	let oscillants = 0;
	[0, 560].forEach(lateraux => [500, 700, 900, 1040, 1200].forEach(hauteur => {
		// Colonne d'au moins 320 px : `.combat-center` porte `min-width: 300px`, une colonne
		// négative n'existe pas (et n'écrit rien — cas couvert à part, colonne à 0 px).
		for (let largeur = lateraux + 320; largeur <= 2000; largeur += 3) {
			page({ largeur, hauteur, lateraux });
			const a = ancienneSync(), b = ancienneSync();
			if (a !== b) oscillants++;
			page({ largeur, hauteur, lateraux });
			const r1 = syncViewSize();
			const ecritures = ROOT.ecritures, vars = Object.assign({}, ROOT.vars);
			const ctx = `largeur=${largeur} hauteur=${hauteur} latéraux=${lateraux}`;
			assert.deepStrictEqual(syncViewSize(), r1, ctx);
			assert.deepStrictEqual(syncViewSize(), r1, ctx);
			assert.strictEqual(ROOT.ecritures, ecritures, ctx);
			assert.deepStrictEqual(ROOT.vars, vars, ctx);
			if (r1.step > 8) assert.ok(r1.viewWidth <= CENTRE.clientWidth, 'déborde : ' + ctx);
		}
	}));
	assert.ok(oscillants > 0, 'aucun cas oscillant dans le balayage : il ne prouve rien');
});

console.log('\n── Notifications du ResizeObserver / de la fenêtre ─────────────────────────');

t('un vrai redimensionnement relance le calcul, une fois, puis plus rien', () => {
	page({ largeur: 1200, hauteur: 2000 });
	assert.strictEqual(syncViewSize().step, 69);
	monde.largeur = 900;
	_surRedimensionnement();
	assert.strictEqual(syncViewSize().step, 51);
	assert.strictEqual(rendus, 1);
	const coupe = coupures;
	for (let i = 0; i < 5; i++) _surRedimensionnement();
	assert.strictEqual(rendus, 1, 'jetons replacés sans changement de pas');
	assert.strictEqual(coupures, coupe, 'animation coupée sans changement de pas');
});

t('colonne momentanément à 0 px : l’échelle en place est gardée, rien n’est écrit', () => {
	page({ hauteur: 2000 });
	const r1 = syncViewSize();
	const ecritures = ROOT.ecritures;
	monde.colonneMasquee = true;
	assert.deepStrictEqual(syncViewSize(), r1);
	assert.strictEqual(ROOT.ecritures, ecritures);
});

console.log('\n── Grand écran : pas borné par la HAUTEUR (plafondHauteur) ─────────────────');

const PAS_MIN = Number((js.match(/^const PAS_MIN_HAUTEUR = (\d+);/m) || [])[1]);
const RANGEES = MAX_H - 1 + FLOOR;
t('plafondHauteur : la carte tient dans la hauteur donnée, jamais sous le plancher', () => {
	assert.ok(PAS_MIN > 8, 'const PAS_MIN_HAUTEUR introuvable dans le template');
	for (let h = 0; h <= 2000; h++) {
		const p = plafondHauteur(h);
		assert.ok(Number.isInteger(p) && p >= PAS_MIN, 'h=' + h);
		if (p > PAS_MIN) {
			assert.ok(p * RANGEES <= h, 'déborde : h=' + h);
			assert.ok((p + 1) * RANGEES > h, 'hauteur non remplie : h=' + h);
		}
	}
});

t('tailleVue avec plafond : le plus petit des deux budgets, sans plafond = la largeur seule', () => {
	for (let w = 170; w <= 3000; w += 7) {
		const libre = tailleVue(w);
		assert.deepStrictEqual(tailleVue(w, null), libre, 'w=' + w);
		[40, 60, 90].forEach(p => {
			const r = tailleVue(w, p);
			assert.strictEqual(r.step, Math.min(libre.step, p), `w=${w} p=${p}`);
			assert.strictEqual(r.viewWidth, r.step * 17);
		});
	}
});

t('syncViewSize avec plafond : idempotente, le plafond l’emporte sur une colonne large', () => {
	page({ largeur: 1900, hauteur: 2000, plafond: 60 });
	const r1 = syncViewSize();
	assert.strictEqual(r1.step, 60);
	const ecritures = ROOT.ecritures;
	for (let i = 0; i < 5; i++) assert.deepStrictEqual(syncViewSize(), r1);
	assert.strictEqual(ROOT.ecritures, ecritures);
});

console.log('\n── Vue portrait (tailleVuePortrait) ───────────────────────────────────────');

t('la vue PAYSAGE debout : mêmes cases, tournées', () => {
	assert.strictEqual(LIGNES, 17, 'rangées de flanc ≠ colonnes du paysage (tailleVue : step × 17)');
	assert.strictEqual(PROFONDEUR, MAX_H - 1 + FLOOR, 'profondeur ≠ rangées du paysage (rangée arrière comprise)');
});

t('la LARGEUR seule fixe le pas : profondeur pleine colonne, jamais au-delà', () => {
	for (let w = 100; w <= 800; w++) {
		const r = tailleVuePortrait(w);
		assert.ok(Number.isInteger(r.step) && r.step >= 8, 'w=' + w);
		assert.strictEqual(r.viewWidth, r.step * PROFONDEUR, 'w=' + w);
		if (r.step > 8) {
			assert.ok(r.viewWidth <= w - 20, 'déborde en largeur : w=' + w);
			assert.ok(r.viewWidth + PROFONDEUR > w - 20, 'largeur non remplie : w=' + w);
		}
	}
});

// Le cas de la capture : colonne de 373 px. L'ancienne échelle y rendait 13 rangées × 16 cases
// de 22 px — une carte paysage.
t('téléphone debout (colonne 373 px) : carte plus haute que large, jetons plus gros qu’en paysage', () => {
	const paysage = tailleVue(373), portrait = tailleVuePortrait(373);
	assert.ok(portrait.step * LIGNES > portrait.viewWidth, 'carte plus large que haute');
	assert.ok(portrait.step > paysage.step, 'jetons pas plus gros qu’en paysage');
});

t('syncViewSize en portrait : idempotente, écrit la profondeur dans --view-width', () => {
	page({ portrait: true, largeur: 390, hauteur: 2000 });
	const r1 = syncViewSize();
	const ecritures = ROOT.ecritures;
	for (let i = 0; i < 5; i++) assert.deepStrictEqual(syncViewSize(), r1);
	assert.strictEqual(ROOT.ecritures, ecritures);
	assert.deepStrictEqual(r1, tailleVuePortrait(390));
	assert.strictEqual(ROOT.vars['--view-width'], r1.viewWidth + 'px');
});

// ── Œil barré des ennemis (`_groupeFurtif`) ─────────────────────────────────────
// Seul un COMBATTANT vivant et furtif l'allume : montures et escortés (`jouable === false`)
// entrent furtifs et ne frappent jamais, l'œil restait affiché tout le combat.
vm.runInThisContext(extraire('_groupeFurtif'));

t('œil barré : un combattant furtif vivant l’allume', () => {
	assert.strictEqual(_groupeFurtif([{ currentPV: 10, furtif: true }]), true);
});
t('œil barré : une escortée ou une monture furtive ne l’allume pas', () => {
	assert.strictEqual(_groupeFurtif([
		{ currentPV: 10, furtif: false },
		{ currentPV: 10, furtif: true, jouable: false },
	]), false);
});
t('œil barré : un combattant furtif à terre ne l’allume pas', () => {
	assert.strictEqual(_groupeFurtif([{ currentPV: 0, furtif: true }]), false);
	assert.strictEqual(_groupeFurtif(undefined), false);
});

// ── Marque de furtivité d'un membre (`_membreFurtif`) : jeton voilé, pastille 🥷 ──
// Monture et escorté compris (l'état du moteur) ; jamais un membre à terre.
vm.runInThisContext(extraire('_membreFurtif'));

t('marque furtive : membre vivant et furtif, monture ou escorté compris', () => {
	assert.strictEqual(_membreFurtif({ currentPV: 5, furtif: true }), true);
	assert.strictEqual(_membreFurtif({ currentPV: 5, furtif: true, jouable: false, est_protege: true }), true);
});
t('marque furtive : ni repéré, ni à terre, ni absent', () => {
	assert.strictEqual(_membreFurtif({ currentPV: 5, furtif: false }), false);
	assert.strictEqual(_membreFurtif({ currentPV: 0, furtif: true }), false);
	assert.strictEqual(_membreFurtif(null), false);
});

// ── Pastille des actions : libellé raccourci faute de place (`_choisirLibelleActions`) ──
vm.runInThisContext(extraire('_choisirLibelleActions'));
const LIBELLES = vm.runInThisContext((js.match(/^const LIBELLES_ACTIONS = (.*);/m) || [])[1]);

t('libellé des actions : Actions → Act → A → rien, le plus long qui tient', () => {
	const pour = max => _choisirLibelleActions(LIBELLES, l => l.length <= max);
	assert.deepStrictEqual([99, 5, 3, 0].map(pour), ['Actions :', 'Act :', 'A :', '']);
});
t('libellé des actions : rien ne tient ⇒ null (pips à la ligne)', () => {
	assert.strictEqual(_choisirLibelleActions(LIBELLES, () => false), null);
});

// ── Fin d'un combat d'arène (`texteFinArene`) ──
vm.runInThisContext(extraire('texteFinArene'));

t("fin d'arène : bourse et souvenir à la victoire, nettoyeurs à la défaite, rien ailleurs", () => {
	const gain = { purse: { or: 0, argent: 4, cuivre: 24 }, souvenir: 'Anneau du velum' };
	assert.strictEqual(texteFinArene({ gain }, 'victoire'), 'Bourse : 4 argent, 24 cuivre. Souvenir : Anneau du velum.');
	assert.strictEqual(texteFinArene({ gain: { purse: { or: 1 } } }, 'victoire'), 'Bourse : 1 or.');
	assert.strictEqual(texteFinArene({ texte_defaite: 'La chaîne chante.' }, 'defaite'), 'La chaîne chante.');
	assert.strictEqual(texteFinArene({ texte_defaite: 'La chaîne chante.' }, 'fuite'), '');
	assert.strictEqual(texteFinArene(undefined, 'victoire'), '');
});

console.log(`\n${passes} test(s) OK, ${echecs} échec(s).\n`);
process.exit(echecs ? 1 : 0);

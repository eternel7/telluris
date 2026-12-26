// dev/test_archives_client.js
//
// Tests d'EXÉCUTION de templates/scripts/archives.js (Archives akashiques, /play) :
//   • boutons 📖 : libellé et id échappés, jamais d'id dans un onclick, rien sans livre ;
//   • le livre ouvert se ferme dès que la travée change ;
//   • temps de réponse : nul si la mesure est débranchée ou la page quittée ;
//   • le blanc gagne sans jamais dépasser l'opacité pleine ;
//   • /play charge le script, retient le pas au bord du blanc et suit le bloc `archives` ;
//   • un repère du serveur recopié ici (« (Rien.) ») reste le même ; toute route appelée existe.
// Hors de portée (à l'écran) : <dialog>, voix, écriture au fil.
//
//   node dev/test_archives_client.js     # sort en code 1 au premier échec

const fs = require('fs');
const path = require('path');
const assert = require('assert');
require('./_echapper');
const vm = require('vm');

const RACINE = path.join(__dirname, '..');
const lire = (...p) => fs.readFileSync(path.join(RACINE, ...p), 'utf8');
const SOURCE = lire('templates', 'scripts', 'archives.js');
vm.runInThisContext(SOURCE, { filename: 'archives.js' });

let passes = 0, echecs = 0;
function t(nom, fn) {
	try { fn(); console.log('  OK   ' + nom); passes++; }
	catch (e) { console.error('  ÉCHEC ' + nom + '\n         ' + e.message); echecs++; }
}

t('boutons : échappés, marqués une fois lus, absents sans livre', () => {
	const html = archivesBoutonsHtml({ livres: [{ id: 'q:"x', libelle: '📖 <img src=x>', lu: true }, { id: 'b', libelle: 'B', lu: false }] });
	assert.ok(!html.includes('<img') && !html.includes('onclick') && !html.includes('q:"x'));
	assert.strictEqual((html.match(/✓/g) || []).length, 1);
	for (const vide of [null, undefined, {}, { livres: [] }]) assert.strictEqual(archivesBoutonsHtml(vide), '');
});

t('travée : même meuble, même étage, sinon le livre se referme', () => {
	const ici = { etage: 1, travee: 4 };
	assert.ok(archivesMemeTravee(ici, { etage: 1, travee: 4 }));
	for (const autre of [null, { etage: 1, travee: 5 }, { etage: 2, travee: 4 }, { etage: 1, travee: null }]) assert.ok(!archivesMemeTravee(ici, autre));
	assert.ok(!archivesMemeTravee(null, null));
});

t('réplique : portrait, prénom échappé, rien quand il se tait', () => {
	assert.strictEqual(archivesRepliqueHtml({ apres: [], qui: {} }), '');
	const html = archivesRepliqueHtml({ apres: [{ html: '<p>« Merci. »</p>' }], qui: { prenom: '<b>Ana', portrait: 'a b.webp' } });
	assert.ok(html.includes('ar-attente') && html.includes('/characters/a%20b.webp') && html.includes('&lt;b&gt;Ana') && html.includes('« Merci. »'));
	assert.ok(!archivesRepliqueHtml({ apres: [{ html: '<p>x</p>' }] }).includes('<img'));
});

t('temps de réponse', () => {
	assert.deepStrictEqual(blancTemps(1000, 4000, 9000.4, true, false), { ms: 8000, apres: 5000 });
	const nul = { ms: null, apres: null };
	assert.deepStrictEqual(blancTemps(1000, 4000, 9000, false, false), nul);
	assert.deepStrictEqual(blancTemps(1000, 4000, 9000, true, true), nul);
});

t('voile : croissant, borné à 1', () => {
	let avant = 0;
	for (let n = 0; n < 60; n++) { const v = blancVoile(n); assert.ok(v >= avant && v <= 1 && v >= 0.6); avant = v; }
	assert.strictEqual(blancVoile(60), 1);
});

t('/play : script, bloc, pas retenu, démarrage', () => {
	const page = lire('templates', 'play_town_telluris.html');
	for (const x of ["script_url('archives.js')", 'id="archives-bloc"', 'archivesRetient()', 'archivesDemarrer({{ archives | tojson'])
		assert.ok(page.includes(x), x);
	assert.ok(/archivesMaj\(\w+\.archives\)/.test(page), 'suivi à chaque pas');
});

t('repères partagés avec le serveur', () => {
	const rien = SOURCE.match(/BLANC_RIEN = '([^']+)'/)[1];
	assert.ok(lire('utils', 'archives_blanc.py').includes(`"${rien}"`));
	const routes = [...lire('routers', 'archives.py').matchAll(/@archives_router\.\w+\("([^"]+)"/g)].map(m => 'api' + m[1].replace(/\{\w+\}$/, ''));
	const appels = new Set([...SOURCE.matchAll(/'(api\/archives[^']*)'/g)].map(m => m[1]));
	assert.ok(appels.size >= 5);
	for (const a of appels) assert.ok(routes.includes(a), a);
});

console.log(`\n${passes} réussis, ${echecs} échec(s)`);
process.exit(echecs ? 1 : 0);

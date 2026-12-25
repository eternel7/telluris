// dev/test_fiche_objet_client.js
//
// Tests d'EXÉCUTION du JavaScript de la FICHE OBJET (templates/play_town_telluris.html).
//
//   node dev/test_fiche_objet_client.js     # sort en code 1 au premier échec
//
// POURQUOI : la fiche ne doit afficher que ce que le moteur applique vraiment
// (utils/characters.recompute_equipment_bonus, combat._weapon_attacks). Classes de bug :
//
//   1. Le bloc `effets` d'une pièce PORTÉE (armure, catalyseur, livre) : seuls régén, esquive
//      et canalisation jouent, en permanence — +PV, +PM, buffs et ⏳ durée sont inertes.
//   2. Le bloc `effets` d'une arme À DURÉE part sur la CIBLE du coup, jamais sur le porteur :
//      ligne « Au coup → ennemi|soi », pas « Effets ».
//   3. Un consommable garde toute sa lecture (effet à l'ingestion).
//   4. La portée d'une arme de JET ajoute F // JET_PORTEE_F_DIV.
//   5. Un outil de crochetage (`bonus_desamorcage`, utils/pieges.py) dit son usage et son bonus.
//
// MÉTHODE : identique à dev/test_proprietes_client.js — extraction par nom, `runInThisContext`.

const path = require('path');
const fs = require('fs');
const assert = require('assert');
const vm = require('vm');

const TEMPLATE = path.join(__dirname, '..', 'templates', 'play_town_telluris.html');
const { lireAvecIncludes, scriptsInline } = require('./_template_js');
const js = scriptsInline(lireAvecIncludes(TEMPLATE));
assert.ok(js, 'aucun bloc <script> trouvé dans ' + TEMPLATE);

function extraire(nom, source = js) {
	const debut = source.indexOf('function ' + nom + '(');
	assert.ok(debut >= 0, 'fonction ' + nom + ' introuvable');
	let prof = 0;
	for (let j = source.indexOf('{', debut); j < source.length; j++) {
		if (source[j] === '{') prof++;
		else if (source[j] === '}' && --prof === 0) return source.slice(debut, j + 1);
	}
	throw new Error('accolades déséquilibrées dans ' + nom);
}

const capacites = fs.readFileSync(path.join(__dirname, '..', 'templates', 'scripts', 'capacites_texte.js'), 'utf8');
vm.runInThisContext(extraire('regenTexte', capacites));
globalThis._sortEffetsLabel = e => e.riposte ? '↩️ riposte' : '';
globalThis.escapeHtml = t => String(t).replace(/</g, '&lt;');
for (const nom of ['_itemMode', '_weaponModeText', '_porteeArme', '_effetsLecture', '_effetsChips', '_cibleCoup', '_effetsRow',
	'_pouvoirsText', '_textRow', '_desamorcageBonus', '_desamorcageText', '_desamorcageNote']) {
	vm.runInThisContext(extraire(nom));
}
globalThis._charStats = { F: 30 };
globalThis._caractsDetail = { F: { base: 30, total: 45 } };
globalThis._JET_F_DIV = 20;

let ok = 0;
function test(nom, fn) {
	try { fn(); ok++; }
	catch (e) { console.error('✗ ' + nom + '\n  ' + e.message); process.exit(1); }
}

// Données tirées du dump (Calotte runée, Bolas, Tambour de guerre, focus magique).
const calotte = { categorie: 'armure', slots: ['tete'],
	effets: { regen_pm: 1, pv: 5, pm: 5, duree: 3 } };
const focus = { categorie: 'catalyseur', slots: ['main_gauche'],
	effets: { regen_pm: 2, pm: 8, canalisation: 1, pv: 5, duree: 3, buffs: { Vol: -1 } } };
const bolas = { categorie: 'arme', tags: ['jet'], portee: 3, cible: 'ennemi',
	effets: { buffs: { V: -2 }, duree: 2 } };
const tambour = { categorie: 'arme', cible: 'soi', effets: { buffs: { Cha: 2 }, duree: 2 } };
const baguette = { categorie: 'arme', portee: 1, effets: { regen_pm: 1 } };
const potion = { categorie: 'consommable', effets: { pv: 10, buffs: { F: 2 }, duree: 3 } };

test('pièce portée : seule la régén s\'affiche, sans durée', () => {
	assert.deepStrictEqual(_effetsChips(calotte), ['💧 +1 PM/tour']);
});
test('pièce portée : canalisation et esquive affichées, buffs/+PV/+PM/durée cachés', () => {
	const chips = _effetsChips({ ...focus, effets: { ...focus.effets, esquive: 2 } });
	assert.deepStrictEqual(chips, ['💧 +2 PM/tour', '🛡️ esquive +2', '🔮 canalisation +1 %']);
});
test('arme SANS durée : lecture portée (baguette qui régénère son porteur)', () => {
	assert.strictEqual(_effetsLecture(baguette), 'porte');
	assert.deepStrictEqual(_effetsChips(baguette), ['💧 +1 PM/tour']);
});
test('consommable : lecture complète inchangée', () => {
	assert.deepStrictEqual(_effetsChips(potion), ['❤️ +10 PV', '✨ +2 F', '⏳ 3 tours']);
});
test('arme à durée : ligne « Au coup → ennemi », jamais « Effets »', () => {
	const html = _effetsRow(bolas, null, false);
	assert.ok(html.includes('Au coup → ennemi'), html);
	assert.ok(!html.includes('>Effets<'), html);
	assert.ok(html.includes('✨ -2 V') && html.includes('⏳ 2 tours'), html);
});
test('arme à durée ciblant le porteur : « Au coup → soi »', () => {
	assert.ok(_effetsRow(tambour, null, false).includes('Au coup → soi'));
});
test('comparaison : cibles différentes → chaque cellule dit la sienne', () => {
	const html = _effetsRow(bolas, tambour, true);
	assert.ok(html.includes('>Au coup<') && html.includes('→ ennemi') && html.includes('→ soi'), html);
});
test('comparaison : pièce portée face à une arme à durée → deux lignes', () => {
	const html = _effetsRow(calotte, bolas, true);
	assert.ok(html.includes('>Effets<') && html.includes('Au coup → ennemi'), html);
});
test('aucun effet applicable → aucune ligne', () => {
	assert.strictEqual(_effetsRow({ categorie: 'armure', effets: { pv: 5, duree: 3 } }, null, false), '');
});
test('portée de jet : + F (buffs compris) // JET_PORTEE_F_DIV', () => {
	assert.strictEqual(_porteeArme(bolas), 3 + Math.floor(45 / _JET_F_DIV));
});
test('portée hors jet : celle de l\'objet ; hors arme : null', () => {
	assert.strictEqual(_porteeArme(baguette), 1);
	assert.strictEqual(_porteeArme({ categorie: 'arme', tags: ['tir'], portee: 8 }), 8);
	assert.strictEqual(_porteeArme(calotte), null);
});

// Outils de crochetage du dump : Trousse de crochetage fine (15), Crochets (10).
const trousse = { categorie: 'outil', bonus_desamorcage: 15 };
const crochets = { categorie: 'outil', bonus_desamorcage: 10 };
test('outil de crochetage : bonus et usage sur la ligne 🪤 Désamorçage', () => {
	const ligne = _textRow('🪤 Désamorçage', _desamorcageText(trousse), null, false);
	assert.ok(ligne.includes('+15 % pour désamorcer un piège'), ligne);
	assert.ok(_desamorcageNote(trousse, null).includes('compétence requise'));
	assert.ok(_desamorcageNote(trousse, null).includes('briser'));
});
test('comparaison : chaque colonne porte son bonus, une seule note', () => {
	const ligne = _textRow('🪤 Désamorçage', _desamorcageText(crochets), _desamorcageText(trousse), true);
	assert.ok(ligne.includes('+10 %') && ligne.includes('+15 %'), ligne);
	assert.strictEqual((_desamorcageNote(crochets, trousse).match(/Outil de crochetage/g) || []).length, 1);
});
test('arme : vol de vie et perce-armure affichés, hors arme tus', () => {
	const effets = { vol_vie: 20, perce_armure: 3 };
	assert.deepStrictEqual(_effetsChips({ categorie: 'arme', effets }),
		['🧛 rend 20 % des dégâts en PV', '🔩 ignore 3 PA']);
	assert.deepStrictEqual(_effetsChips({ categorie: 'armure', effets }), []);
	assert.ok(_effetsRow({ categorie: 'arme', effets: { ...effets, regen_pv: -7, duree: 3 } }, null, false)
		.includes('🔩 ignore 3 PA'));
});
test('critique d\'arme : deux lignes distinctes du toucher', () => {
	const debut = js.indexOf('const _CMP_ATTRS = [');
	const attrs = vm.runInThisContext('(' + js.slice(js.indexOf('[', debut), js.indexOf('\n];', debut) + 2) + ')');
	const lire = (label, it) => { const a = attrs.find(x => x.label === label); return a.fmt(a.get(it)); };
	const hache = { bonus_cc: 1, bonus_crit: 3, bonus_crit_degats: 50 };
	assert.strictEqual(lire('Toucher CàC', hache), '+1');
	assert.strictEqual(lire('Critique (chance)', hache), '+3 %');
	assert.strictEqual(lire('Critique (puissance)', hache), '+50 %');
});
test('mode : typologie au corps à corps seul, tir et jet touchent sous CD', () => {
	const mode = tags => _weaponModeText({ categorie: 'arme', tags });
	assert.strictEqual(mode(['cac', 'lourde']), 'Corps à corps · arme lourde');
	assert.strictEqual(mode(['jet', 'lourde']), 'Jet');
	assert.strictEqual(mode(['tir']), 'Tir');
});
test('pouvoirs : nom échappé, effet et exigence dits ; aucun pouvoir, aucune ligne', () => {
	const t = _pouvoirsText({ pouvoirs: [{ nom: 'Ergot <vif', icon: '↩️', effets: { riposte: 1 }, restriction: { F: 40 } }] });
	assert.strictEqual(t, '↩️ Ergot &lt;vif : ↩️ riposte (exige F 40)');
	assert.strictEqual(_textRow('🏆 Pouvoir', _pouvoirsText(calotte), null, false), '');
});
test('objet sans bonus de désamorçage : ni ligne ni note', () => {
	assert.strictEqual(_textRow('🪤 Désamorçage', _desamorcageText(calotte), null, false), '');
	assert.strictEqual(_desamorcageNote(calotte, null), '');
	assert.strictEqual(_desamorcageText({ bonus_desamorcage: 0 }), '');
});

console.log(`✓ ${ok} tests fiche objet`);

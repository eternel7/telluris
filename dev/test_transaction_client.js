// dev/test_transaction_client.js
//
// Tests du RETOUR D'UNE TRANSACTION du panneau marchand (play_town_telluris.html :
// sellItem / buyItem et leurs aides `_tx*`, `_bourseDeltaTexte`).
//
//   node dev/test_transaction_client.js     # sort en code 1 au premier échec
//
// POURQUOI : ces fonctions disent au joueur ce qui vient de se passer — un texte faux est pire
// que pas de texte. Classes de bug :
//
//   1. Delta de bourse au mauvais signe ou mal rendu (conversion or/argent/cuivre).
//   2. Pré-grisage d'« Acheter » à tort (prix égal à la bourse = achetable) ou manque mal chiffré.
//   3. Pastille ⚖️ absente au dépassement, ou présente sans charge max connue.
//   4. Toast : stock restant d'un autre objet, porteur annoncé pour un objet du sac principal.
//   5. Clé de ligne de vente ambiguë entre le sac principal, un compagnon et un contenant.
//
// HORS DE PORTÉE (sans jsdom) : le tampon, le fantôme replié, la secousse, le défilement de la
// bourse — vérifiés dans un vrai navigateur (CLAUDE.md §15).

const path = require('path');
const assert = require('assert');
require('./_echapper');
const vm = require('vm');

const { lireAvecIncludes, scriptsInline } = require('./_template_js');
const play = lireAvecIncludes(path.join(__dirname, '..', 'templates', 'play_town_telluris.html'));
const js = scriptsInline(play);
assert.ok(js, 'aucun bloc <script> dans play_town_telluris.html');

function extraire(nom, source) {
	const debut = source.indexOf('function ' + nom + '(');
	assert.ok(debut >= 0, 'fonction ' + nom + ' introuvable');
	let prof = 0;
	for (let j = source.indexOf('{', debut); j < source.length; j++) {
		if (source[j] === '{') prof++;
		else if (source[j] === '}' && --prof === 0) return source.slice(debut, j + 1);
	}
	throw new Error('accolades déséquilibrées dans ' + nom);
}

['_purseEnCuivre', '_prixTexte', 'formatPrix', '_fideliteSuffixe', '_bourseDeltaTexte',
 '_txCleVente', '_txGardeAchat', '_txToastAchat', '_txToastVente', '_lotAtteignable']
	.forEach(n => vm.runInThisContext(extraire(n, js)));

let ok = 0;
function test(nom, fn) {
	try { fn(); ok++; }
	catch (e) { console.error('✗ ' + nom + '\n  ' + e.message); process.exit(1); }
}

// Unités relues sur le client lui-même : 1 argent et 1 or, en cuivre.
const ARGENT = _purseEnCuivre({ argent: 1 });
const OR = _purseEnCuivre({ or: 1 });

test('delta de bourse : gain, perte, rien', () => {
	const d1 = _bourseDeltaTexte({ or: 0, argent: 1, cuivre: 0 }, { or: 0, argent: 3, cuivre: 4 });
	assert.deepStrictEqual(d1, { sens: 'gain', texte: '+2 ar 4 cu' });
	const d2 = _bourseDeltaTexte({ or: 1, argent: 0, cuivre: 0 }, { or: 0, argent: OR / ARGENT - 1, cuivre: 0 });
	assert.deepStrictEqual(d2, { sens: 'perte', texte: '−1 ar' });
	assert.strictEqual(_bourseDeltaTexte({ cuivre: 5 }, { cuivre: 5 }).sens, null);
});

test('garde d\'achat : bourse juste suffisante = achetable, sinon le manque chiffré', () => {
	const v = { prix: { argent: 2 }, poids: 1 };
	assert.strictEqual(_txGardeAchat(v, 2 * ARGENT, 0, 40).manque, '');
	assert.strictEqual(_txGardeAchat(v, 2 * ARGENT - 5, 0, 40).manque, 'Bourse insuffisante : il manque 5 cu');
});

test('garde d\'achat : ⚖️ au seul dépassement de la charge max connue', () => {
	const v = { prix: { cuivre: 1 }, poids: 3 };
	assert.strictEqual(_txGardeAchat(v, OR, 37, 40).lourd, '');            // pile la charge max
	assert.ok(_txGardeAchat(v, OR, 37.5, 40).lourd.includes('40.5 / 40 kg'));
	assert.strictEqual(_txGardeAchat(v, OR, 99, 0).lourd, '');             // charge max inconnue
});

test('toast d\'achat : charge, stock restant DE CET objet, rayon vidé', () => {
	const data = { achete: { nom: 'Épée', prix: { argent: 3 } }, charge: 12.34, charge_max: 40,
		achetables: [{ item_id: 'autre', qty: 9 }, { item_id: 'epee', qty: 2 }] };
	assert.strictEqual(_txToastAchat(data, 'epee'), 'Acheté : Épée (−3 ar) · 🎒 12.3 / 40 kg · reste 2 en rayon');
	data.achetables = [{ item_id: 'autre', qty: 9 }];
	assert.ok(_txToastAchat(data, 'epee').endsWith('plus rien en rayon'));
	assert.strictEqual(_txToastAchat({}, 'epee'), '');
});

test('achat groupé : seuls les lots que la bourse paie, cumuls du serveur lus tels quels', () => {
	const cumuls = [10, 21, 33, 46];                     // prix montant à mesure que le rayon se vide
	assert.strictEqual(_lotAtteignable(cumuls, 33), 3);   // pile le coût de 3
	assert.strictEqual(_lotAtteignable(cumuls, 32), 2);
	assert.strictEqual(_lotAtteignable(cumuls, 9), 0);
	assert.strictEqual(_lotAtteignable(cumuls, OR), cumuls.length);   // borné par le rayon (serveur)
	assert.strictEqual(_lotAtteignable(undefined, OR), 0);
});

test('toast d\'achat groupé : quantité annoncée', () => {
	const data = { achete: { nom: 'Flèche', prix: { cuivre: 30 }, quantite: 3 }, achetables: [] };
	assert.ok(_txToastAchat(data, 'fleche').startsWith('Acheté : Flèche ×3 (−'));
});

test('toast de vente : porteur annoncé pour un compagnon ou un contenant seulement', () => {
	const data = { vendu: { nom: 'Hache', prix: { argent: 2 } }, fidelite: { gain: true, relation: 42 } };
	assert.strictEqual(_txToastVente(data, { porteur_nom: 'Moi' }), 'Vendu : Hache (+2 ar) · 🤝 fidélité +1 (relation 42)');
	assert.ok(_txToastVente(data, { porteur_nom: 'Milo', compagnon_id: 'aventurier:1' }).includes(' · porté par Milo'));
	assert.ok(_txToastVente(data, { porteur_nom: 'Besace', contenant: { index: 0 } }).includes(' · tiré de Besace'));
});

test('clé de vente : sac principal, compagnon et contenant ne se confondent pas', () => {
	const cles = new Set([
		_txCleVente(0, 'x', null, null),
		_txCleVente(0, 'x', 'aventurier:1', null),
		_txCleVente(0, 'x', null, 0),
	]);
	assert.strictEqual(cles.size, 3);
	assert.strictEqual(_txCleVente(0, 'x', undefined, undefined), _txCleVente(0, 'x', null, null));
});

console.log(`✓ ${ok} tests de transaction passés`);

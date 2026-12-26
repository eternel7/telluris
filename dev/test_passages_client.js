// dev/test_passages_client.js
//
// Tests d'EXÉCUTION du halo de proximité des passages d'une carte (pays ou ville) et du
// texte de son toast (play_town_telluris.html).
//
//   node dev/test_passages_client.js     # sort en code 1 au premier échec
//
// POURQUOI : `passagesProches` décide quels marqueurs pulsent et quels toasts partent ; une
// borne fausse (`<` au lieu de `<=`, distance euclidienne au lieu de Tchebychev) ne se voit
// qu'en jeu, en marchant jusqu'au bon endroit.
//
// MÉTHODE : extraction par NOM depuis le template puis `vm.runInThisContext` (cf.
// dev/test_saut_client.js).
//
// HORS DE PORTÉE (à vérifier en jeu) : le voile (canvas), la position des marqueurs et leur
// glissement avec la carte (règle CSS partagée avec #bg-image).

const fs = require('fs');
const path = require('path');
const assert = require('assert');
require('./_echapper');
const vm = require('vm');

const TEMPLATE = path.join(__dirname, '..', 'templates', 'play_town_telluris.html');
const src = fs.readFileSync(TEMPLATE, 'utf8');

let passes = 0, echecs = 0;
function t(nom, fn) {
	try { fn(); console.log('  OK   ' + nom); passes++; }
	catch (e) { console.error('  ÉCHEC ' + nom + '\n         ' + e.message); echecs++; }
}

function extraire(nom) {
	const debut = src.indexOf('function ' + nom + '(');
	assert.ok(debut >= 0, 'fonction ' + nom + ' introuvable dans le template');
	let prof = 0;
	for (let j = src.indexOf('{', debut); j < src.length; j++) {
		if (src[j] === '{') prof++;
		else if (src[j] === '}' && --prof === 0) return src.slice(debut, j + 1);
	}
	throw new Error('accolades déséquilibrées dans ' + nom);
}

vm.runInThisContext(extraire('passagesProches'));

const P = [
	{ x: 10, y: 10, label: 'a' },
	{ x: 13, y: 7, label: 'diagonale à 3' },
	{ x: 14, y: 10, label: 'à 4' },
];

t('Tchebychev : la diagonale à 3 cases est proche', () => {
	assert.deepStrictEqual(passagesProches(P, 10, 10, 3).map(p => p.label), ['a', 'diagonale à 3']);
});
t('la borne est INCLUSE', () => {
	assert.deepStrictEqual(passagesProches(P, 11, 10, 3).map(p => p.label), ['a', 'diagonale à 3', 'à 4']);
});
t('rayon 0 : seulement la case même', () => {
	assert.deepStrictEqual(passagesProches(P, 14, 10, 0).map(p => p.label), ['à 4']);
});
t('liste vide ou absente', () => {
	assert.deepStrictEqual(passagesProches([], 0, 0, 3), []);
	assert.deepStrictEqual(passagesProches(null, 0, 0, 3), []);
});

vm.runInThisContext(extraire('passagesAAnnoncer'));

t('à côté d\'un passage : il est annoncé', () => {
	assert.deepStrictEqual(passagesAAnnoncer(P, 11, 10, 1).map(p => p.label), ['a']);
});
t('debout sur un passage (point bleu) : aucune annonce, pas même des contigus', () => {
	const C = [{ x: 10, y: 10, label: 'ici' }, { x: 11, y: 10, label: 'contigu' }];
	assert.deepStrictEqual(passagesAAnnoncer(C, 10, 10, 1), []);
	// en le quittant, les deux sont proches ; `_majHaloPassages` écarte « ici », déjà foulé
	assert.deepStrictEqual(passagesAAnnoncer(C, 10, 11, 1).map(p => p.label), ['ici', 'contigu']);
});
t('liste vide ou absente', () => {
	assert.deepStrictEqual(passagesAAnnoncer(null, 0, 0, 1), []);
});

vm.runInThisContext(extraire('directionFrontiere'));

// Voile 5×5 : colonne de droite voilée (frontière à l'est).
const EST = ['00001', '00001', '00001', '00001', '00001'];
t('frontière à l\'est → 0°', () => {
	assert.strictEqual(Math.round(directionFrontiere(EST, 2, 2, 2)), 0);
});
t('le hors-carte compte comme frontière (bord nord) → -90°', () => {
	const vide = ['00000', '00000', '00000', '00000', '00000'];
	assert.strictEqual(Math.round(directionFrontiere(vide, 2, 0, 1)), -90);
});
t('rien dans le rayon → null (passage intérieur)', () => {
	const vide = ['00000', '00000', '00000', '00000', '00000'];
	assert.strictEqual(directionFrontiere(vide, 2, 2, 2), null);
	assert.strictEqual(directionFrontiere(null, 2, 2, 2), null);
});
t('la frontière la plus proche l\'emporte', () => {
	// voilé à l'ouest tout près (x=0), à l'est plus loin (hors carte à x=5) depuis x=1
	const v = ['10000', '10000', '10000', '10000', '10000'];
	const a = directionFrontiere(v, 1, 2, 4);
	assert.ok(Math.abs(Math.abs(a) - 180) < 1, 'attendu ~180°, obtenu ' + a);
});

vm.runInThisContext(extraire('textePassageProche'));
vm.runInThisContext(extraire('clePassageAnnonce'));

t('boutique : le toast nomme le MÉTIER seul, sans l\'enseigne', () => {
	const p = { label: 'Au Bon Couteau', metier: 'une boucherie', link_id: 'link:b' };
	assert.strictEqual(textePassageProche(p), 'Une boucherie est proche.');
});
t('route : le toast garde le libellé de la destination', () => {
	assert.strictEqual(textePassageProche({ label: 'Chartres', metier: null }), 'Un passage est proche : Chartres');
	assert.strictEqual(textePassageProche({ label: '' }), 'Un passage est proche : route');
});
t('deux boucheries : même clé d\'annonce (un seul toast)', () => {
	const a = { label: 'A', metier: 'une boucherie', link_id: 'link:a' };
	const b = { label: 'B', metier: 'une boucherie', link_id: 'link:b' };
	assert.strictEqual(clePassageAnnonce(a), clePassageAnnonce(b));
});
t('deux routes : une clé par destination', () => {
	assert.notStrictEqual(clePassageAnnonce({ label: 'A', link_id: 'l' }), clePassageAnnonce({ label: 'B', link_id: 'l' }));
});

vm.runInThisContext(extraire('listeFr'));
vm.runInThisContext(extraire('textesPassagesProches'));

t('listeFr : un, deux, trois éléments', () => {
	assert.strictEqual(listeFr(['a']), 'a');
	assert.strictEqual(listeFr(['a', 'b']), 'a et b');
	assert.strictEqual(listeFr(['a', 'b', 'c']), 'a, b et c');
	assert.strictEqual(listeFr([]), '');
});
const B = (metier, label) => ({ label, metier, link_id: 'link:' + label });
t('trois boutiques : UN seul toast qui les nomme toutes', () => {
	const r = textesPassagesProches([B('une boucherie', 'A'), B('une forge', 'B'), B('une taverne', 'C')]);
	assert.deepStrictEqual(r, ['À proximité : une boucherie, une forge et une taverne.']);
});
t('trois passages : UN seul toast', () => {
	const r = textesPassagesProches([{ label: 'Chartres' }, { label: 'Auxerre' }, { label: 'Rhemi' }]);
	assert.deepStrictEqual(r, ['Des passages sont proches : Chartres, Auxerre et Rhemi.']);
});
t('boutiques ET passages : un toast par type', () => {
	const r = textesPassagesProches([B('une forge', 'F'), { label: 'Chartres' }, B('une taverne', 'T')]);
	assert.deepStrictEqual(r, ['À proximité : une forge et une taverne.', 'Un passage est proche : Chartres']);
});
t('un seul élément : texte unitaire inchangé', () => {
	assert.deepStrictEqual(textesPassagesProches([B('une boucherie', 'A')]), ['Une boucherie est proche.']);
	assert.deepStrictEqual(textesPassagesProches([]), []);
});
t('deux boutiques du même métier : le texte unitaire', () => {
	assert.deepStrictEqual(textesPassagesProches([B('une forge', 'A'), B('une forge', 'B')]), ['Une forge est proche.']);
});

console.log(`\n${passes} test(s) OK, ${echecs} échec(s).\n`);
process.exit(echecs ? 1 : 0);

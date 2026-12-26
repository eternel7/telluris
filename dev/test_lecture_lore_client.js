// dev/test_lecture_lore_client.js
//
// Tests d'EXÉCUTION de la lecture à voix haute du lore (templates/admin_lore.html),
// et de l'état des groupes en accordéon de l'index (`loreEtatGroupe`).
//
//   node dev/test_lecture_lore_client.js     # sort en code 1 au premier échec
//
// POURQUOI : la synthèse vocale du navigateur prononce tout ce qu'on lui donne — un emoji
// devient « visage souriant », un énoncé trop long est coupé net par Chrome — et le filtre
// « Auteur seulement » doit garder exactement les messages de l'Auteur d'une séance.
//
// MÉTHODE : extraction par nom (accolades équilibrées), `runInThisContext`.
//
// Audio serveur (utils/lore_audio.py) : position d'un bloc dans les tronçons, bloc entendu à un
// instant (le surlignage suit le son), silence de déverrouillage.
//
// HORS DE PORTÉE (à vérifier à l'écran, CLAUDE.md §15) : `speechSynthesis` et `<audio>` eux-mêmes,
// les voix, la lecture écran verrouillé, Media Session.

const path = require('path');
const assert = require('assert');
require('./_echapper');
const vm = require('vm');
const { lireAvecIncludes, scriptsInline } = require('./_template_js');

const fs = require('fs');
const TEMPLATE = path.join(__dirname, '..', 'templates', 'admin_lore.html');
// `lectureNettoyer` / `lectureDecouper` vivent dans scripts/lecture.js, partagé avec /play.
const LECTURE = path.join(__dirname, '..', 'templates', 'scripts', 'lecture.js');
const js = scriptsInline(lireAvecIncludes(TEMPLATE)) + '\n' + fs.readFileSync(LECTURE, 'utf8');
assert.ok(js, 'aucun bloc <script> dans ' + TEMPLATE);

function extraire(nom) {
	const debut = js.indexOf('function ' + nom + '(');
	assert.ok(debut >= 0, 'fonction ' + nom + ' introuvable');
	let prof = 0;
	for (let j = js.indexOf('{', debut); j < js.length; j++) {
		if (js[j] === '{') prof++;
		else if (js[j] === '}' && --prof === 0) return js.slice(debut, j + 1);
	}
	throw new Error('accolades déséquilibrées dans ' + nom);
}

const FONCTIONS = ['lectureNettoyer', 'lectureDecouper', 'lectureSelection', 'loreEtatGroupe',
	'loreAudioPosition', 'loreAudioBlocA', 'loreSilenceWav'];
vm.runInThisContext(FONCTIONS.map(extraire).join('\n') + '\nglobalThis.F = {' + FONCTIONS.join(',') + '};');

let echecs = 0, n = 0;
function t(nom, fn) {
	n++;
	try { fn(); console.log('  ok  ' + nom); }
	catch (e) { echecs++; console.log('  ÉCHEC ' + nom + '\n       ' + (e && e.stack || e)); }
}

t('nettoyer : pictogrammes retirés, en-têtes de séance lus en clair', () => {
	assert.strictEqual(F.lectureNettoyer('✍️ Auteur'), "L'Auteur");
	assert.strictEqual(F.lectureNettoyer('🤖 ChatGPT'), 'ChatGPT');
	assert.strictEqual(F.lectureNettoyer('🏰  Cités-États\n et lieux ⚜'), 'Cités-États et lieux');
	assert.strictEqual(F.lectureNettoyer('Lutecia → Mu'), 'Lutecia Mu');
	assert.strictEqual(F.lectureNettoyer(''), '');
});

t('nettoyer : lettres accentuées, chiffres et ponctuation gardés', () => {
	const s = "Il y a 750 ans, l'Âge des Remparts : « Néfertiti » !";
	assert.strictEqual(F.lectureNettoyer(s), s);
});

t('découper : phrases regroupées sous le plafond, aucune perte de texte', () => {
	const texte = 'Une phrase. Une autre ! Encore une ? Et la dernière.';
	assert.deepStrictEqual(F.lectureDecouper(texte, 200), [texte]);
	const parts = F.lectureDecouper(texte, 25);
	assert.ok(parts.every(p => p.length <= 25), parts);
	assert.strictEqual(parts.join(' '), texte);
});

t('découper : une phrase trop longue est coupée aux mots, jamais au milieu d\'un mot', () => {
	const mots = Array.from({ length: 80 }, (_, i) => 'mot' + i);
	const texte = mots.join(' ') + '.';
	const parts = F.lectureDecouper(texte, 60);
	assert.ok(parts.length > 1 && parts.every(p => p.length <= 60), parts);
	assert.strictEqual(parts.join(' '), texte);
	assert.deepStrictEqual(F.lectureDecouper('anticonstitutionnellement', 5), ['anticonstitutionnellement']);
	assert.deepStrictEqual(F.lectureDecouper('', 200), []);
});

t('sélection : tout, ou seulement ce qui suit un h2 de l\'Auteur', () => {
	const blocs = [
		{ h2: false }, // h1 de la séance
		{ h2: true, auteur: true }, { h2: false }, { h2: false },
		{ h2: true, auteur: false }, { h2: false },
		{ h2: true, auteur: true }, { h2: false }
	];
	assert.deepStrictEqual(F.lectureSelection(blocs, false), [0, 1, 2, 3, 4, 5, 6, 7]);
	assert.deepStrictEqual(F.lectureSelection(blocs, true), [1, 2, 3, 6, 7]);
	assert.deepStrictEqual(F.lectureSelection([{ h2: false }, { h2: true }], true), []);
});

t('accordéon : hors recherche, groupe visible, ouvert sauf fermeture mémorisée', () => {
	assert.deepStrictEqual(F.loreEtatGroupe(5, false, false), { cache: false, ouvert: true });
	assert.deepStrictEqual(F.loreEtatGroupe(5, false, true), { cache: false, ouvert: false });
	assert.deepStrictEqual(F.loreEtatGroupe(0, false, true), { cache: false, ouvert: false });
});

t('accordéon : en recherche, groupe non vide OUVERT même fermé, groupe vide caché', () => {
	assert.deepStrictEqual(F.loreEtatGroupe(2, true, true), { cache: false, ouvert: true });
	assert.deepStrictEqual(F.loreEtatGroupe(2, true, false), { cache: false, ouvert: true });
	assert.deepStrictEqual(F.loreEtatGroupe(0, true, false), { cache: true, ouvert: false });
});

// Plan de 3 tronçons : blocs [0,2) [2,5) [5,6) ; le 3ᵉ n'est pas encore généré.
const ETAT = { plan: [[0, 2], [2, 5], [5, 6]], troncons: [
	{ url: 'a.mp3', debuts: [0, 3.2], duree: 6 },
	{ url: 'b.mp3', debuts: [0, 10, 25.5], duree: 40 },
	null,
] };

t('audio : position d\'un bloc = tronçon + instant ; t null si pas encore généré ; null hors plan', () => {
	assert.deepStrictEqual(F.loreAudioPosition(ETAT, 0), { troncon: 0, t: 0 });
	assert.deepStrictEqual(F.loreAudioPosition(ETAT, 1), { troncon: 0, t: 3.2 });
	assert.deepStrictEqual(F.loreAudioPosition(ETAT, 4), { troncon: 1, t: 25.5 });
	assert.deepStrictEqual(F.loreAudioPosition(ETAT, 5), { troncon: 2, t: null });
	assert.strictEqual(F.loreAudioPosition(ETAT, 6), null);
	assert.strictEqual(F.loreAudioPosition(null, 0), null);
});

t('audio : bloc entendu à un instant (indices globaux, petite avance tolérée)', () => {
	assert.strictEqual(F.loreAudioBlocA(ETAT, 0, 0), 0);
	assert.strictEqual(F.loreAudioBlocA(ETAT, 0, 3.17), 1);
	assert.strictEqual(F.loreAudioBlocA(ETAT, 1, 9.9), 2);
	assert.strictEqual(F.loreAudioBlocA(ETAT, 1, 10), 3);
	assert.strictEqual(F.loreAudioBlocA(ETAT, 1, 39), 4);
});

t('audio : silence de déverrouillage = WAV valide (en-tête RIFF, taille cohérente)', () => {
	const uri = F.loreSilenceWav(100, 8000);
	assert.ok(uri.startsWith('data:audio/wav;base64,'));
	const o = Buffer.from(uri.split(',')[1], 'base64');
	assert.strictEqual(o.toString('ascii', 0, 4), 'RIFF');
	assert.strictEqual(o.toString('ascii', 8, 12), 'WAVE');
	assert.strictEqual(o.readUInt32LE(24), 8000);
	assert.strictEqual(o.readUInt32LE(40), 800 * 2);
	assert.strictEqual(o.length, 44 + 1600);
});

console.log(`\n${n - echecs} / ${n} tests passés`);
process.exit(echecs ? 1 : 0);

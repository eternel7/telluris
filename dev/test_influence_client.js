// dev/test_influence_client.js
//
// Tests d'EXÉCUTION de templates/scripts/influence.js (antichambre d'une personnalité, /play) :
//   • étape, indices, offres et affaires en cours sont rendus depuis le payload du serveur ;
//   • tout texte de donnée est échappé (nom, titres, indices, clés dans les data-attributs) ;
//   • une personnalité rivale ne propose plus rien, une affaire de transport ne se rend pas ici ;
//   • /play charge le script et ouvre l'antichambre sur le hook `influence` d'un choix de dialogue.
//
//   node dev/test_influence_client.js     # sort en code 1 au premier échec
//
// MÉTHODE : le script est chargé tel quel par `vm.runInThisContext` ; seules ses fonctions de rendu
// PURES sont appelées (aucun DOM).

const fs = require('fs');
const path = require('path');
const assert = require('assert');
require('./_echapper');
const vm = require('vm');

const RACINE = path.join(__dirname, '..');
const SCRIPT = path.join(RACINE, 'templates', 'scripts', 'influence.js');
vm.runInThisContext(fs.readFileSync(SCRIPT, 'utf8'), { filename: SCRIPT });

let passes = 0, echecs = 0;
function t(nom, fn) {
	try { fn(); console.log('  OK   ' + nom); passes++; }
	catch (e) { console.error('  ÉCHEC ' + nom + '\n         ' + e.message); echecs++; }
}

const PIEGE = '<img src=x onerror=alert(1)>';

function payload(extra) {
	return Object.assign({
		personnalite: { id: 'pnj:prevot_de_lutecia', nom: 'Le prévôt de Lutècia' },
		intermediaire: { nom: 'Étienne Boileau' },
		etape: 'connu', etape_libelle: 'Connu',
		indices: ['On vous doit un service.'],
		fermee: false,
		offres: [{ cle: 'pli_pour_rhemi', titre: 'Un pli pour Rhemi', description: 'Cacheté de cire.',
			type: 'transport', quantite: 1, cible_nom: 'La Maison de négoce', recompenses: { xp: 30, cuivre: 40 },
			sensible: false }],
		en_cours: [],
	}, extra || {});
}

t('étape, intermédiaire, indice et offre sont rendus', () => {
	const h = influenceHtml(payload());
	assert.ok(h.includes('Le prévôt de Lutècia'));
	assert.ok(h.includes('Reçu par Étienne Boileau'));
	assert.ok(h.includes('<strong>Connu</strong>'));
	assert.ok(h.includes('On vous doit un service.'));
	assert.ok(h.includes('data-inf-accepter="pli_pour_rhemi"'));
	assert.ok(h.includes('Livrer : La Maison de négoce'));
	assert.ok(h.includes('30 XP · 40 cuivre'));
});

t('le portrait de la personnalité est servi par /pnj, nom de fichier encodé ; aucun sans portrait', () => {
	const h = influenceHtml(payload({ personnalite: { nom: 'Þorkell máni', portrait: 'gouverneur nain"01.webp' } }));
	assert.ok(h.includes('<img class="inf-portrait" src="/pnj/gouverneur%20nain%2201.webp" alt="">'));
	assert.ok(!influenceHtml(payload()).includes('inf-portrait'));
});

t('aucune opinion chiffrée ne transparaît', () => {
	const h = influenceHtml(payload({ opinions: { confiance: 7 } }));
	assert.ok(!/confiance/i.test(h));
});

t('tout texte de donnée est échappé', () => {
	const h = influenceHtml(payload({
		personnalite: { nom: PIEGE }, intermediaire: { nom: PIEGE }, indices: [PIEGE], etape_libelle: PIEGE,
		offres: [{ cle: '"x', titre: PIEGE, description: PIEGE, type: 'kill', quantite: 3, cible_nom: PIEGE, recompenses: {} }],
		en_cours: [{ id: '"q', titre: PIEGE, progress_txt: PIEGE, rendable_ici: true }],
	}));
	assert.ok(!h.includes('<img'));
	assert.ok(h.includes('data-inf-accepter="&quot;x"'));
	assert.ok(h.includes('data-inf-rendre="&quot;q"'));
});

t('chasse, escorte, secours et énigme disent ce qui est demandé, texte échappé', () => {
	const offre = (o) => influenceHtml(payload({ offres: [Object.assign({ cle: 'x', titre: 'T', recompenses: {} }, o)] }));
	assert.ok(offre({ type: 'chasse', cible_nom: 'Ours', lieu_nom: 'France' }).includes("Traquer une bête d'exception : Ours (France)"));
	assert.ok(offre({ type: 'escorte', cible_nom: 'La Halte', qui: 'Jehanne, Guiraud' }).includes('Conduire Jehanne, Guiraud en vie : La Halte'));
	assert.ok(offre({ type: 'secours', cible_nom: null }).includes('Retrouver des disparus et les ramener ici en vie'));
	assert.ok(offre({ type: 'enigme', cible_nom: 'La fissure' }).includes('Démêler : La fissure'));
	for (const type of ['chasse', 'escorte', 'enigme']) {
		assert.ok(!offre({ type, cible_nom: PIEGE, lieu_nom: PIEGE, qui: PIEGE }).includes('<img'));
	}
});

t('choix au rendu : un bouton par issue, sans le bouton ordinaire ; tout est échappé', () => {
	const q = { id: '"q', titre: 'T', progress_txt: 'En main', rendable_ici: true, complete: true,
		issues: [{ issue: 'remettre', libelle: 'Remettre la preuve' }, { issue: 'garder', libelle: PIEGE }] };
	const h = influenceHtml(payload({ en_cours: [q], fermee: true }));
	assert.strictEqual((h.match(/data-inf-rendre=/g) || []).length, 2);
	assert.ok(h.includes('data-inf-rendre="&quot;q" data-inf-issue="remettre"'));
	assert.ok(h.includes('sans retour') && !h.includes('Rendre compte') && !h.includes('<img'));
	const simple = influenceHtml(payload({ en_cours: [Object.assign({}, q, { issues: [] })] }));
	assert.ok(simple.includes('Rendre compte') && !simple.includes('data-inf-issue'));
});

t('preuve gardée : le silence se monnaie, même chez une rivale ; offre à preuve annoncée', () => {
	const h = influenceHtml(payload({ fermee: true, preuves: [{ cle: '"c', preuve: PIEGE, prix: 120 }] }));
	assert.ok(h.includes('data-inf-silence="&quot;c"') && h.includes('120 cuivre') && !h.includes('<img'));
	const o = influenceHtml(payload({ offres: [{ cle: 'x', titre: 'T', type: 'visite', cible_nom: 'L', recompenses: {}, preuve: PIEGE }] }));
	assert.ok(o.includes('À rapporter : &lt;img') && !o.includes('<img'));
	assert.ok(!influenceHtml(payload()).includes('À rapporter'));
});

t('faveurs : bouton, quête à choisir, refus et réponse, tout échappé ; rien sans faveur ni chez une rivale', () => {
	const faveurs = [
		{ cle: '"r', titre: PIEGE, type: 'renseignement', description: PIEGE, refus: null, quetes: [{ id: '"q', titre: PIEGE }] },
		{ cle: 'p', titre: 'Le prix', type: 'remise', duree: '24 h', refus: PIEGE },
	];
	const h = influenceHtml(payload({ offres: [], faveurs, faveur: { titre: 'T', texte: PIEGE } }));
	assert.ok(!h.includes('<img'));
	assert.ok(h.includes('data-inf-faveur="&quot;r"') && h.includes('<option value="&quot;q">'));
	assert.ok(!h.includes('data-inf-faveur="p"') && h.includes('Durée : 24 h'));
	assert.ok(h.includes('class="inf-reponse"') && h.includes('class="inf-refus"'));
	assert.ok(!influenceHtml(payload({ faveurs: [] })).includes('Demander une faveur'));
	assert.ok(!influenceHtml(payload({ faveurs, fermee: true })).includes('data-inf-faveur'));
});

t('une personnalité rivale ne propose plus rien, ses affaires en cours restent', () => {
	const h = influenceHtml(payload({ fermee: true, etape: 'rival', etape_libelle: 'Rival',
		en_cours: [{ id: 'quete:a', titre: 'Battue', progress_txt: 'Loup : 1/3', rendable_ici: true, complete: false }] }));
	assert.ok(h.includes('On ne vous confie plus rien ici.'));
	assert.ok(!h.includes('data-inf-accepter'));
	assert.ok(h.includes('data-inf-rendre="quete:a"'));
});

t('une course de transport en cours n\'a pas de bouton de rapport ici', () => {
	const h = influenceHtml(payload({ en_cours: [{ id: 'quete:t', titre: 'Pli', progress_txt: 'Livraison', rendable_ici: false }] }));
	assert.ok(h.includes('Pli'));
	assert.ok(!h.includes('data-inf-rendre'));
});

t('sans offre : une invitation à repasser', () => {
	assert.ok(influenceHtml(payload({ offres: [] })).includes('Repassez plus tard'));
	assert.strictEqual(influenceHtml(null), '');
});

t('/play charge le script et ouvre l\'antichambre sur le hook `influence`', () => {
	const play = fs.readFileSync(path.join(RACINE, 'templates', 'play_town_telluris.html'), 'utf8');
	assert.ok(play.includes("script_url('influence.js')"));
	assert.ok(/if \(data\.influence\) ouvrirInfluence\(data\.influence\);/.test(play));
});

t('course d\'une personnalité soldée : le toast tait la relation (null), jamais « relation null »', () => {
	const play = fs.readFileSync(path.join(RACINE, 'templates', 'play_town_telluris.html'), 'utf8');
	const src = /function _livraisonTexte\(tr\) \{[\s\S]*?\r?\n\}/.exec(play);
	assert.ok(src, '_livraisonTexte introuvable');
	vm.runInThisContext(src[0]);
	assert.strictEqual(_livraisonTexte({ xp: 30, relation: null }), '📦 Livré ! ✨ +30 XP');
	assert.strictEqual(_livraisonTexte({ xp: 30, relation: 51 }), '📦 Livré ! ✨ +30 XP, 🤝 relation 51');
	assert.ok(play.includes('showToast(_livraisonTexte(data.transport)'));
});

console.log(`\n${passes} OK, ${echecs} échec(s)`);
process.exit(echecs ? 1 : 0);

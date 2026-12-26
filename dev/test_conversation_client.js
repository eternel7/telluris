// dev/test_conversation_client.js
//
// Tests d'EXÉCUTION de templates/scripts/conversation.js (couche commune des dialogues de /play :
// panneau 🗣 des PNJ, guide local, intro narrative) :
//   • pauses de ponctuation de l'écriture progressive, emoji entiers ;
//   • fil plafonné, entrées vides ignorées, copie (l'original ne bouge pas) ;
//   • touches 1–9 (rangée et pavé) → index ; jamais dans un champ ni avec un modificateur ;
//   • préférence ⚙️ et `prefers-reduced-motion` coupent l'écriture ;
//   • écriture : texte ENTIER posé dès le départ (rendu stable), choix tenus en attente puis
//     libérés, `fin` appelé une seule fois, achèvement anticipé ;
//   • /play charge le script et branche les trois dialogues.
//
//   node dev/test_conversation_client.js     # sort en code 1 au premier échec
//
// MÉTHODE : script chargé tel quel (`vm.runInThisContext`) AVANT de semer `document` : il
// n'installe pas ses écouteurs ; `window` / `document` sont ensuite des doublures minimales.
// HORS DE PORTÉE (à vérifier en jeu) : le rendu CSS, l'animation, le recouvrement par une modale.

const fs = require('fs');
const path = require('path');
const assert = require('assert');
require('./_echapper');
const vm = require('vm');

const RACINE = path.join(__dirname, '..');
const SCRIPT = path.join(RACINE, 'templates', 'scripts', 'conversation.js');
vm.runInThisContext(fs.readFileSync(SCRIPT, 'utf8'), { filename: SCRIPT });

let passes = 0, echecs = 0;
function t(nom, fn) {
	try { fn(); console.log('  OK   ' + nom); passes++; }
	catch (e) { console.error('  ÉCHEC ' + nom + '\n         ' + e.message); echecs++; }
}

// ── Doublures DOM ───────────────────────────────────────────────────────────────────────
function classes() {
	const s = new Set();
	return { add: c => s.add(c), remove: c => s.delete(c), contains: c => s.has(c) };
}
function noeud(tag) {
	const n = {
		tagName: (tag || 'div').toUpperCase(), classList: classes(), dataset: {}, enfants: [],
		_texte: '',
		get textContent() { return this.enfants.length ? this.enfants.map(e => e.textContent).join('') : this._texte; },
		set textContent(v) { this.enfants = []; this._texte = String(v); },
		replaceChildren(...e) { this.enfants = e; this._texte = ''; },
	};
	Object.defineProperty(n, 'className', { set(v) { v.split(' ').forEach(c => n.classList.add(c)); } });
	return n;
}
function semerDom(defilement) {
	globalThis.document = { createElement: noeud };
	globalThis.window = {
		localStorage: { getItem: () => (defilement ? null : 'off') },
		matchMedia: () => ({ matches: false }),
	};
}
// Minuteurs manuels : `vider()` exécute tout ce qui est planifié.
const minuteurs = [];
globalThis.setTimeout = (fn) => { minuteurs.push(fn); return minuteurs.length; };
globalThis.clearTimeout = () => { minuteurs.length = 0; };
function vider() { let garde = 10000; while (minuteurs.length && garde--) minuteurs.shift()(); }

// ── Fonctions pures ─────────────────────────────────────────────────────────────────────
t('pauses : fin de phrase > virgule > lettre ; point interne (1.5) sans pause', () => {
	const d = conversationDelais(Array.from('Oui, 1.5 lieue. Va'), 10);
	assert.strictEqual(d[0], 10);
	assert.strictEqual(d[3], 10 * CONVERSATION_PAUSES.virgule);      // « , » suivi d'une espace
	assert.strictEqual(d[6], 10);                                    // « . » de 1.5
	assert.strictEqual(d[14], 10 * CONVERSATION_PAUSES.fin);         // « . » de « lieue. »
	assert.strictEqual(d[d.length - 1], 10);
});

t('pauses : ponctuation finale et avant « » »', () => {
	const d = conversationDelais(Array.from('« Va ! »'), 10);
	assert.strictEqual(d[5], 10 * CONVERSATION_PAUSES.fin);
	assert.strictEqual(conversationDelais(['…'], 10)[0], 10 * CONVERSATION_PAUSES.fin);
	assert.strictEqual(conversationDelais(['\n'], 10)[0], 10 * CONVERSATION_PAUSES.ligne);
});

t('pauses : un emoji est UN caractère', () => {
	assert.strictEqual(conversationDelais(Array.from('🗣a'), 10).length, 2);
});

t('fil : ajout, plafond, entrées vides ignorées, original intact', () => {
	const fil0 = [];
	let fil = conversationFilAjouter(fil0, { qui: 'pnj', texte: '  Bonjour.  ' }, 3);
	assert.deepStrictEqual(fil, [{ qui: 'pnj', texte: 'Bonjour.' }]);
	assert.strictEqual(fil0.length, 0);
	fil = conversationFilAjouter(fil, { qui: 'joueur', texte: '' }, 3);
	fil = conversationFilAjouter(fil, { qui: 'autre', texte: 'B' }, 3);
	assert.strictEqual(fil[1].qui, 'pnj', 'qui inconnu ⇒ pnj');
	fil = conversationFilAjouter(fil, { qui: 'joueur', texte: 'C' }, 3);
	fil = conversationFilAjouter(fil, { qui: 'jet', texte: 'D' }, 3);
	assert.deepStrictEqual(fil.map(e => e.texte), ['B', 'C', 'D']);
	assert.strictEqual(fil[2].qui, 'jet', 'ligne de jet de caractéristique');
	assert.strictEqual(conversationFilAjouter(null, null, 3).length, 0);
});

t('touches : 1–9 de la rangée et du pavé', () => {
	assert.strictEqual(conversationIndexTouche({ key: '1', code: 'Digit1' }), 0);
	assert.strictEqual(conversationIndexTouche({ key: '&', code: 'Digit1' }), 0, 'clavier AZERTY sans Maj');
	assert.strictEqual(conversationIndexTouche({ key: '9', code: 'Numpad9' }), 8);
	assert.strictEqual(conversationIndexTouche({ key: '0', code: 'Digit0' }), -1);
	assert.strictEqual(conversationIndexTouche({ key: 'a', code: 'KeyA' }), -1);
});

t('touches : jamais dans un champ ni avec un modificateur', () => {
	assert.strictEqual(conversationIndexTouche({ key: '2', code: 'Digit2', target: { tagName: 'INPUT' } }), -1);
	assert.strictEqual(conversationIndexTouche({ key: '2', code: 'Digit2', target: { tagName: 'TEXTAREA' } }), -1);
	assert.strictEqual(conversationIndexTouche({ key: '2', code: 'Digit2', target: { isContentEditable: true } }), -1);
	assert.strictEqual(conversationIndexTouche({ key: '2', code: 'Digit2', ctrlKey: true }), -1);
	assert.strictEqual(conversationIndexTouche({ key: '2', code: 'Digit2', target: { tagName: 'BUTTON' } }), 1);
});

t('préférence : coupée dans ⚙️ ou animations réduites ⇒ pas d\'écriture', () => {
	const w = (pref, reduit) => ({ localStorage: { getItem: () => pref }, matchMedia: () => ({ matches: reduit }) });
	assert.strictEqual(conversationDefilementActif(w(null, false)), true);
	assert.strictEqual(conversationDefilementActif(w('off', false)), false);
	assert.strictEqual(conversationDefilementActif(w('on', true)), false);
	assert.strictEqual(conversationDefilementActif({}), true, 'sans stockage ni matchMedia');
	assert.strictEqual(conversationDefilementActif({ get localStorage() { throw new Error('refus'); } }), true);
});

t('numérotation : 1 à 9, au-delà rien', () => {
	const b = Array.from({ length: 11 }, () => ({ dataset: { dlgNum: 'x' } }));
	conversationNumeroter(b);
	assert.strictEqual(b[0].dataset.dlgNum, '1');
	assert.strictEqual(b[8].dataset.dlgNum, '9');
	assert.strictEqual(b[9].dataset.dlgNum, undefined);
});

// ── Écriture ────────────────────────────────────────────────────────────────────────────
t('écriture : texte ENTIER dès le départ, choix en attente puis libérés, fin une fois', () => {
	semerDom(true);
	const el = noeud(), choix = noeud(), portrait = noeud();
	let fins = 0;
	conversationReveler(el, 'Va, ami.', { choix, parle: portrait, fin: () => fins++ });
	assert.strictEqual(el.textContent, 'Va, ami.', 'rendu stable : dit + reste = tout');
	assert.ok(choix.classList.contains('dlg-choix-attente'));
	assert.ok(portrait.classList.contains('dlg-parle'));
	assert.ok(el.classList.contains('dlg-ecrit'));
	assert.strictEqual(el.enfants[0].textContent, 'V');
	vider();
	assert.strictEqual(el.textContent, 'Va, ami.');
	assert.strictEqual(el.enfants.length, 0, 'texte simple une fois dit');
	assert.ok(!choix.classList.contains('dlg-choix-attente'));
	assert.ok(choix.classList.contains('dlg-choix-entree'));
	assert.ok(!portrait.classList.contains('dlg-parle'));
	assert.strictEqual(fins, 1);
});

t('écriture : achèvement anticipé (clic, touche) puis plus rien ne court', () => {
	semerDom(true);
	const el = noeud();
	let fins = 0;
	conversationReveler(el, 'Une longue réplique.', { fin: () => fins++ });
	assert.strictEqual(conversationTerminer(), true);
	assert.strictEqual(el.textContent, 'Une longue réplique.');
	assert.strictEqual(fins, 1);
	assert.strictEqual(conversationTerminer(), false, 'plus aucune écriture en cours');
	vider();
	assert.strictEqual(fins, 1);
});

t('écriture : relancer sur le même élément remplace la précédente', () => {
	semerDom(true);
	const el = noeud();
	conversationReveler(el, 'Première.');
	conversationReveler(el, 'Seconde.');
	vider();
	assert.strictEqual(el.textContent, 'Seconde.');
});

t('écriture : instantanée (même nœud rafraîchi) ou préférence coupée ⇒ texte direct', () => {
	semerDom(true);
	const el = noeud(), choix = noeud();
	conversationReveler(el, 'Déjà dit.', { choix, instantane: true });
	assert.strictEqual(el.textContent, 'Déjà dit.');
	assert.ok(!choix.classList.contains('dlg-choix-attente'));
	assert.strictEqual(minuteurs.length, 0);
	semerDom(false);
	conversationReveler(el, 'Sans défilement.');
	assert.strictEqual(el.textContent, 'Sans défilement.');
	assert.strictEqual(minuteurs.length, 0);
});

// ── Branchement dans /play ─────────────────────────────────────────────────────────────
t('/play charge le script et branche PNJ, guide et intro', () => {
	const src = fs.readFileSync(path.join(RACINE, 'templates', 'play_town_telluris.html'), 'utf8');
	assert.ok(src.includes("script_url('conversation.js')"));
	for (const cle of ["conversationActiver('pnj'", "conversationActiver('guide'", "conversationActiver('intro'",
		"conversationDesactiver('pnj')", "conversationDesactiver('guide')", 'id="pnj-fil"']) {
		assert.ok(src.includes(cle), 'absent : ' + cle);
	}
});

console.log(`\n${passes} réussi(s), ${echecs} échec(s)`);
process.exit(echecs ? 1 : 0);

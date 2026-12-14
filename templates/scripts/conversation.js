// Couche d'interface COMMUNE des dialogues de /play : panneau 🗣 des PNJ (voix des escortés
// comprise), guide local, intro narrative. Rien côté serveur, rien dans les données.
//
//   • écriture progressive de la réplique (`conversationReveler`) — un clic sur le texte, Espace,
//     Entrée ou un chiffre l'achèvent ; désactivée par `prefers-reduced-motion` ou la préférence
//     locale `telluris-dialogue-defilement` = 'off' (case du menu ⚙️) ;
//     ⚠️ RENDU STABLE (CLAUDE.md §17) : le texte entier est posé dès le départ, la partie non
//     encore « dite » en `visibility:hidden` — la hauteur ne bouge pas pendant l'écriture, et les
//     choix attendent en `visibility:hidden` (place gardée, aucun clic possible) ;
//   • fil de la conversation (`conversationFilAjouter` / `conversationRendreFil`) : les dernières
//     répliques et la réponse choisie, en écho ;
//   • choix numérotés (`conversationNumeroter`) et jouables au clavier, 1 à 9
//     (`conversationActiver`) : le dialogue ACTIVÉ le plus récent reçoit les touches, et seulement
//     si aucune autre boîte modale visible ne le recouvre (énigme, influence, aide…).
//
// Texte écrit en `textContent` UNIQUEMENT : rien de ce qui passe ici n'est interprété en HTML.
// Verrouillé par dev/test_conversation_client.js.

const CONVERSATION_PREF = 'telluris-dialogue-defilement';
// Répliques gardées dans le fil (PNJ + réponses) : au-delà, le panneau défilerait sans fin.
const CONVERSATION_FIL_MAX = 6;
// Délai de base entre deux caractères (ms) : ~55 caractères/s, une réplique de 300 caractères
// s'écrit en un peu plus de 5 s ponctuation comprise — et se saute d'un clic.
const CONVERSATION_PAS_MS = 18;
// Pauses de la ponctuation, en multiples du pas : la phrase « respire ».
const CONVERSATION_PAUSES = { fin: 12, virgule: 5, ligne: 8 };

/** Délai (ms) APRÈS chaque caractère de `morceaux` (tableau de caractères, emoji entiers). */
function conversationDelais(morceaux, base) {
	const pas = base > 0 ? base : CONVERSATION_PAS_MS;
	return morceaux.map((c, i) => {
		const suivant = morceaux[i + 1];
		const coupe = suivant === undefined || /\s/.test(suivant) || suivant === '»';
		if (c === '\n') return pas * CONVERSATION_PAUSES.ligne;
		if ('.!?…'.includes(c) && coupe) return pas * CONVERSATION_PAUSES.fin;
		if (',;:'.includes(c) && coupe) return pas * CONVERSATION_PAUSES.virgule;
		return pas;
	});
}

/** Fil augmenté d'une entrée `{qui:'pnj'|'joueur'|'jet', texte}` (copie, plafonnée à `max`). Une
 *  entrée sans texte est ignorée ; un `qui` inconnu vaut 'pnj'. */
function conversationFilAjouter(fil, entree, max) {
	const base = Array.isArray(fil) ? fil.slice() : [];
	const texte = entree && typeof entree.texte === 'string' ? entree.texte.trim() : '';
	if (!texte) return base;
	base.push({ qui: entree.qui === 'joueur' || entree.qui === 'jet' ? entree.qui : 'pnj', texte });
	const plafond = max > 0 ? max : CONVERSATION_FIL_MAX;
	return base.slice(-plafond);
}

/** Index (0 à 8) du choix visé par une touche 1–9 (rangée ou pavé numérique), -1 sinon. Une
 *  touche tapée dans un champ, ou avec un modificateur, n'est jamais un choix. */
function conversationIndexTouche(ev) {
	if (!ev || ev.ctrlKey || ev.metaKey || ev.altKey) return -1;
	const cible = ev.target;
	if (cible && (cible.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(cible.tagName || ''))) return -1;
	const m = /^(?:Digit|Numpad)([1-9])$/.exec(ev.code || '') || /^([1-9])$/.exec(ev.key || '');
	return m ? +m[1] - 1 : -1;
}

/** L'écriture progressive est-elle voulue ? Non si l'utilisateur réduit les animations ou l'a
 *  coupée dans ⚙️. `win` injecté (tests). */
function conversationDefilementActif(win) {
	try {
		if (win.localStorage && win.localStorage.getItem(CONVERSATION_PREF) === 'off') return false;
	} catch (e) { /* stockage refusé : on garde le défaut */ }
	try {
		if (win.matchMedia && win.matchMedia('(prefers-reduced-motion: reduce)').matches) return false;
	} catch (e) { /* pas de matchMedia */ }
	return true;
}

function conversationRegler(actif) {
	try { localStorage.setItem(CONVERSATION_PREF, actif ? 'on' : 'off'); } catch (e) { /* ignoré */ }
}

// ── Écriture progressive ────────────────────────────────────────────────────────────────
// Une écriture par élément : la relancer sur le même élément arrête la précédente.
const _conversationEcritures = new Map();

/** Achève l'écriture en cours sur `el` (toutes si `el` absent). Rend `true` si une écriture
 *  courait. */
function conversationTerminer(el) {
	const cibles = el ? [el] : Array.from(_conversationEcritures.keys());
	let fait = false;
	for (const c of cibles) {
		const e = _conversationEcritures.get(c);
		if (e) { e.terminer(); fait = true; }
	}
	return fait;
}

/** Écrit `texte` dans `el`. Options : `choix` (élément tenu caché jusqu'à la fin), `parle`
 *  (élément qui porte `dlg-parle` pendant l'écriture — un portrait), `instantane` (pas
 *  d'écriture : rafraîchissement du même nœud), `fin()` (appelé une fois, écriture achevée). */
function conversationReveler(el, texte, opts) {
	const o = opts || {};
	conversationTerminer(el);
	const morceaux = Array.from(texte || '');
	const finir = () => {
		_conversationEcritures.delete(el);
		el.classList.remove('dlg-ecrit');
		el.textContent = texte || '';
		if (o.parle) o.parle.classList.remove('dlg-parle');
		if (o.choix) {
			o.choix.classList.remove('dlg-choix-attente');
			o.choix.classList.add('dlg-choix-entree');
		}
		if (typeof o.fin === 'function') o.fin();
	};
	if (o.choix) o.choix.classList.remove('dlg-choix-entree');
	if (o.instantane || !morceaux.length || !conversationDefilementActif(window)) { finir(); return; }
	const dit = document.createElement('span');
	const reste = document.createElement('span');
	reste.className = 'dlg-reste';
	reste.textContent = texte;
	el.replaceChildren(dit, reste);
	el.classList.add('dlg-ecrit');
	if (o.parle) o.parle.classList.add('dlg-parle');
	if (o.choix) o.choix.classList.add('dlg-choix-attente');
	const delais = conversationDelais(morceaux, CONVERSATION_PAS_MS);
	let i = 0, minuteur = null;
	const ecriture = { terminer() { clearTimeout(minuteur); finir(); } };
	_conversationEcritures.set(el, ecriture);
	const pas = () => {
		if (i >= morceaux.length) { finir(); return; }
		dit.textContent += morceaux[i];
		reste.textContent = morceaux.slice(i + 1).join('');
		minuteur = setTimeout(pas, delais[i]);
		i++;
	};
	pas();
}

// ── Fil et choix ────────────────────────────────────────────────────────────────────────
function conversationRendreFil(el, fil, nomJoueur) {
	if (!el) return;
	const lignes = (fil || []).map(e => {
		const p = document.createElement('p');
		p.className = e.qui === 'joueur' ? 'dlg-fil-joueur' : e.qui === 'jet' ? 'dlg-fil-jet' : 'dlg-fil-pnj';
		p.textContent = e.qui === 'joueur' ? '— ' + e.texte : e.texte;
		if (e.qui === 'joueur' && nomJoueur) p.title = nomJoueur;
		return p;
	});
	el.replaceChildren(...lignes);
	el.hidden = !lignes.length;
	el.scrollTop = el.scrollHeight;
}

/** Pose `data-dlg-num` (1 à 9) sur les boutons, dans l'ordre ; le CSS en fait une pastille. */
function conversationNumeroter(boutons) {
	Array.from(boutons || []).forEach((b, i) => {
		if (i < 9) b.dataset.dlgNum = String(i + 1);
		else delete b.dataset.dlgNum;
	});
}

// ── Clavier ─────────────────────────────────────────────────────────────────────────────
const _conversationPile = [];

/** `racine` : l'élément du dialogue ; `boutons()` : ses choix dans l'ordre affiché. */
function conversationActiver(cle, racine, boutons) {
	conversationDesactiver(cle);
	_conversationPile.push({ cle, racine, boutons });
}

function conversationDesactiver(cle) {
	const i = _conversationPile.findIndex(d => d.cle === cle);
	if (i >= 0) _conversationPile.splice(i, 1);
}

function _conversationVisible(el) {
	return !!el && el.getClientRects().length > 0;
}

/** Une boîte modale visible, autre que le dialogue actif, le recouvre-t-elle ? */
function _conversationRecouvert(racine) {
	return Array.from(document.querySelectorAll('[role="dialog"], [aria-modal="true"]'))
		.some(d => d !== racine && !d.contains(racine) && !racine.contains(d) && _conversationVisible(d));
}

function _conversationClavier(ev) {
	const actif = _conversationPile[_conversationPile.length - 1];
	if (!actif || !_conversationVisible(actif.racine) || _conversationRecouvert(actif.racine)) return;
	const idx = conversationIndexTouche(ev);
	const tag = (ev.target && ev.target.tagName) || '';
	const saut = (ev.key === ' ' || ev.key === 'Enter') && !/^(INPUT|TEXTAREA|SELECT|BUTTON|A)$/.test(tag);
	if (idx < 0 && !saut) return;
	// Première frappe pendant l'écriture : la réplique s'achève, rien n'est choisi.
	if (conversationTerminer()) { ev.preventDefault(); return; }
	if (idx < 0) return;
	const b = Array.from(actif.boutons() || [])[idx];
	if (b && !b.disabled && _conversationVisible(b)) { ev.preventDefault(); b.click(); }
}

if (typeof document !== 'undefined' && document.addEventListener) {
	document.addEventListener('keydown', _conversationClavier);
	// Un clic sur une réplique en cours d'écriture l'achève.
	document.addEventListener('click', ev => {
		const el = ev.target && ev.target.closest && ev.target.closest('.dlg-ecrit');
		if (el) conversationTerminer(el);
	});
}

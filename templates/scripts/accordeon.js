// templates/scripts/accordeon.js
// Accordéon PARTAGÉ des panneaux de /play (d'abord le panneau d'implantation, scripts/colonisation.js).
// Deux étages, un même état :
//   1. SECTIONS d'un onglet : `accordeoniser(racine, liste)` change, APRÈS le rendu, chaque
//      `<section class="prop-section">` dont le premier enfant est un <h3> en volet <details>
//      (<summary> = le titre). Les sections sans titre (en-tête, bandeaux) ne bougent pas.
//   2. GROUPES d'une liste longue (bâtiments par type, boutiques par famille…) :
//      `accordeonGroupesHtml(liste, groupes)`, chaîne pure, groupes triés par nom.
// Un seul volet ouvert par liste (`<details name>` : le navigateur ferme les autres). Le volet
// ouvert est mémorisé par liste (`_accOuvert`) : un redessin (action, sondage) le rouvre ; ''
// = tout fermé par le joueur. Jamais choisi : le volet en alerte (`data-alerte` sur la section),
// sinon le premier.
// Chargé AVANT les scripts qui l'emploient ; testé par dev/test_colonisation_client.js.

const _accOuvert = {};

// Tri des titres sans tenir compte des pictogrammes ni de la casse (pur).
function accordeonTexte(t) {
	return String(t || '').replace(/<[^>]*>/g, '').replace(/&[a-z#0-9]+;/gi, ' ')
		.replace(/[^\p{L}\p{N}\s'’-]/gu, '').replace(/\s+/g, ' ').trim();
}
function accordeonTri(a, b) {
	return accordeonTexte(a).localeCompare(accordeonTexte(b), 'fr', { sensitivity: 'base', numeric: true });
}
// Clé STABLE d'un volet tiré de son titre (pur) : le titre porte souvent un état qui change
// (« Moral : bon (12) », « Associés (2 · 1 place) », « Chantier : Palissade ») — on garde ce
// qui précède le premier « : », « ( » ou « — ».
function accordeonCle(titre) {
	return accordeonTexte(String(titre || '').split(/\s[:(—]|\(/)[0]).toLowerCase();
}

// Volet ouvert d'une liste (pur) : le mémorisé s'il existe encore ('' = tout fermé), sinon le
// premier en alerte, sinon le premier.
function accordeonOuvert(liste, volets) {
	const memo = _accOuvert[liste];
	if (memo === '') return '';
	if (memo !== undefined && volets.some(v => v.cle === memo)) return memo;
	const alerte = volets.find(v => v.alerte);
	return alerte ? alerte.cle : (volets[0] ? volets[0].cle : '');
}

function accordeonBascule(el) {
	const liste = el.dataset.liste;
	if (el.open) _accOuvert[liste] = el.dataset.cle;
	else if (_accOuvert[liste] === el.dataset.cle) _accOuvert[liste] = '';
}

function _accEsc(s) {
	return String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

// Groupes d'une liste (pur) : [{cle, titre (HTML échappé par l'appelant), n, alerte, html}].
// Groupes fermés par défaut (on ouvre celui qu'on cherche) ; le mémorisé est rouvert.
function accordeonGroupesHtml(liste, groupes) {
	const ouvert = _accOuvert[liste];
	return groupes.slice().sort((a, b) => accordeonTri(a.titre, b.titre)).map(g => `<details class="acc-groupe" name="acc-${_accEsc(liste)}" data-liste="${_accEsc(liste)}" data-cle="${_accEsc(g.cle)}"${ouvert === g.cle ? ' open' : ''} ontoggle="accordeonBascule(this)">
		<summary><span class="acc-titre">${g.titre}</span><span class="acc-n">${_accEsc(g.n)}</span>${g.alerte ? `<span class="acc-alerte" title="${_accEsc(g.alerte)}">⚠️ ${_accEsc(g.alerte)}</span>` : ''}</summary>
		<div class="prop-liste">${g.html}</div></details>`).join('');
}

// Regroupe `items` par `cle(item)` dans l'ordre d'apparition ; `titre(item)` nomme le groupe (pur).
function accordeonRegrouper(items, cle, titre) {
	const par = new Map();
	(items || []).forEach(x => {
		const k = cle(x);
		if (!par.has(k)) par.set(k, { cle: k, titre: titre(x), items: [] });
		par.get(k).items.push(x);
	});
	return [...par.values()];
}

// Sections d'un onglet → volets (DOM, après `innerHTML`). `liste` nomme l'onglet (état propre).
function accordeoniser(racine, liste) {
	if (!racine || !racine.querySelectorAll) return;
	const sections = [...racine.querySelectorAll('section.prop-section')]
		.filter(s => s.firstElementChild && s.firstElementChild.tagName === 'H3' && !s.closest('details.acc-section'));
	if (sections.length < 2) return;   // une seule section : rien à replier
	const volets = sections.map(s => ({ s, cle: accordeonCle(s.firstElementChild.textContent), alerte: s.hasAttribute('data-alerte') }));
	const ouvert = accordeonOuvert(liste, volets);
	volets.forEach(({ s, cle, alerte }) => {
		const d = document.createElement('details');
		d.className = 'prop-section acc-section';
		d.name = 'acc-' + liste;
		d.dataset.liste = liste;
		d.dataset.cle = cle;
		const sommaire = document.createElement('summary');
		const h3 = s.firstElementChild;
		const titre = document.createElement('span');
		titre.className = 'acc-titre';
		while (h3.firstChild) titre.appendChild(h3.firstChild);   // nœuds déplacés, jamais réécrits
		sommaire.appendChild(titre);
		if (alerte) {
			const a = document.createElement('span');
			a.className = 'acc-alerte';
			a.title = s.getAttribute('data-alerte') || '';
			a.textContent = '⚠️';
			sommaire.appendChild(a);
		}
		h3.remove();
		const corps = document.createElement('div');
		corps.className = 'acc-corps';
		while (s.firstChild) corps.appendChild(s.firstChild);
		d.append(sommaire, corps);
		d.open = cle === ouvert;
		d.addEventListener('toggle', () => accordeonBascule(d));
		s.replaceWith(d);
	});
}

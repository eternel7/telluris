// templates/scripts/bulle_fiche.js
//
// Bulle d'aide de la fiche de /play : d'où vient une CARACTÉRISTIQUE (base, max racial,
// chaque source nommée) et d'où vient une valeur DÉRIVÉE (formule chiffrée, objets,
// passives, effets, caractéristiques modifiées). Un seul composant pour les deux :
//   • lignesCaract / lignesDerivee — PURES : [{texte, cls}] (aucun HTML : tout passe par
//     textContent, les noms d'objets viennent de la base) ; texteLignes → l'attribut title ;
//   • ouvrirBulleFiche(ancre, lignes) — bulle ANCRÉE à la case touchée, ouverte jusqu'à
//     un tap ailleurs, ✕, Échap ou un défilement de la page ; hauteur bornée et défilement
//     INTERNE : une longue liste de sources reste lisible sur mobile (le toast, éphémère et
//     sans défilement, en coupait la fin).
// Testé par dev/test_bulle_fiche_client.js.

const BULLE_ORIGINES = ['equipement', 'competence', 'effet', 'aura'];

function _bulleDelta(d) {
	if (typeof d !== 'number') return String(d);
	return d > 0 ? '+' + d : '−' + Math.abs(d);
}

// Sources groupées par origine (ordre fixe), une ligne chacune ; `actif === false` = dominée
// (non-cumul) : listée, mais dite ignorée — sinon le joueur chercherait un Δ absent du total.
function _bulleSources(sources, origineLbl) {
	const out = [];
	for (const origine of BULLE_ORIGINES) {
		for (const s of (sources || []).filter(s => s.origine === origine)) {
			out.push({
				texte: `${origineLbl[origine] || origine} · ${s.icon || ''} ${s.nom} ${_bulleDelta(s.delta)}`
					+ (s.actif === false ? ' (ignoré)' : ''),
				cls: s.actif === false ? 'ignore' : (typeof s.delta === 'number' && s.delta < 0 ? 'neg' : 'pos'),
			});
		}
	}
	return out;
}

// Caractéristique : `d` = entrée de `caracts_detail` ({base, total, delta, sources}).
function lignesCaract(nom, d, raceMax, origineLbl) {
	d = d || {base: 0, total: 0, delta: 0, sources: []};
	const lignes = [
		{texte: `${nom} : ${d.total || d.base}`, cls: 'titre'},
		{texte: `Base : ${d.base} · Max racial : ${raceMax || 0}`, cls: ''},
	];
	const src = _bulleSources(d.sources, origineLbl);
	if (src.length) lignes.push({texte: 'Modificateurs', cls: 'section'}, ...src);
	else lignes.push({texte: 'Aucun modificateur', cls: 'vide'});
	return lignes;
}

// Dérivée : `det` = entrée de `derived_stats.detail` ({termes, sources, caracts, note}),
// `valeur` = le texte affiché sur la ligne, `caractNoms` = [[code, nom], …].
function lignesDerivee(lbl, valeur, det, origineLbl, caractNoms) {
	const lignes = [{texte: `${lbl} : ${valeur}`, cls: 'titre'}];
	if (!det) return lignes;
	if (det.note) lignes.push({texte: det.note, cls: 'note'});
	// Un terme sans `val` est une précision du calcul (ex. seconde arme sans la Force).
	const termes = ts => ts.forEach((t, i) => lignes.push(t.val === undefined
		? {texte: t.lib, cls: 'note'}
		: {texte: `${i ? '+ ' : ''}${t.lib} → ${t.val}`, cls: 'terme'}));
	if ((det.termes || []).length) {
		lignes.push({texte: 'Calcul', cls: 'section'});
		termes(det.termes);
	}
	// Plusieurs jets (deux armes) : un calcul par arme, titré par l'arme et son résultat.
	for (const g of det.groupes || []) {
		lignes.push({texte: g.titre, cls: 'groupe'});
		termes(g.termes || []);
	}
	const src = _bulleSources(det.sources, origineLbl);
	if (src.length) lignes.push({texte: 'Apporté par', cls: 'section'}, ...src);
	if ((det.caracts || []).length) {
		lignes.push({texte: 'Caractéristiques modifiées', cls: 'section'});
		const noms = Object.fromEntries(caractNoms || []);
		for (const c of det.caracts) {
			const delta = c.total - c.base;
			lignes.push({texte: `${noms[c.code] || c.code} ${c.total} (base ${c.base} ${_bulleDelta(delta)})`,
						 cls: delta < 0 ? 'neg' : 'pos'});
		}
	}
	return lignes;
}

// Texte brut (attribut title, au survol) : une ligne par entrée.
function texteLignes(lignes) {
	return (lignes || []).map(l => l.texte).join('\n');
}

// ── Composant DOM ─────────────────────────────────────────────────────────────

let _bulleFiche = null, _bulleAncre = null;

function fermerBulleFiche() {
	if (_bulleFiche) _bulleFiche.hidden = true;
	_bulleAncre = null;
}

function _bulleCreer() {
	const b = document.createElement('div');
	b.id = 'bulle-fiche';
	b.className = 'bulle-fiche';
	b.setAttribute('role', 'dialog');
	b.hidden = true;
	const x = document.createElement('button');
	x.type = 'button';
	x.className = 'bulle-fiche-x';
	x.setAttribute('aria-label', 'Fermer');
	x.textContent = '✕';
	x.onclick = fermerBulleFiche;
	const corps = document.createElement('div');
	corps.className = 'bulle-fiche-corps';
	b.append(x, corps);
	document.body.appendChild(b);
	// Fermetures : tap hors de la bulle ET hors de l'ancre (l'ancre rouvre/referme elle-même),
	// Échap, défilement de la page — la bulle est `fixed`, elle quitterait sa case.
	document.addEventListener('pointerdown', ev => {
		if (b.hidden || b.contains(ev.target) || (_bulleAncre && _bulleAncre.contains(ev.target))) return;
		fermerBulleFiche();
	}, true);
	document.addEventListener('keydown', ev => { if (ev.key === 'Escape') fermerBulleFiche(); });
	document.addEventListener('scroll', ev => {
		if (!b.hidden && !b.contains(ev.target)) fermerBulleFiche();
	}, true);
	// Pas `resize` : au tactile, la barre d'adresse qui se replie en émet un et fermerait
	// la bulle à peine ouverte. Une rotation, elle, la déplacerait hors de sa case.
	window.addEventListener('orientationchange', fermerBulleFiche);
	return b;
}

// Ouvre (ou referme, si on touche à nouveau la même case) la bulle près de `ancre`.
function ouvrirBulleFiche(ancre, lignes) {
	if (!_bulleFiche) _bulleFiche = _bulleCreer();
	const b = _bulleFiche;
	if (!b.hidden && _bulleAncre === ancre) { fermerBulleFiche(); return; }
	const corps = b.querySelector('.bulle-fiche-corps');
	corps.replaceChildren(...(lignes || []).map(l => {
		const p = document.createElement('div');
		p.className = 'bulle-ligne' + (l.cls ? ' ' + l.cls : '');
		p.textContent = l.texte;
		return p;
	}));
	_bulleAncre = ancre;
	b.hidden = false;
	b.style.left = '0px'; b.style.top = '0px';
	corps.scrollTop = 0;
	// Placement : sous la case si la place suffit, sinon au-dessus, sinon du côté le plus
	// grand (la hauteur, bornée par le CSS, défile alors dans la bulle) ; jamais hors écran.
	const r = ancre.getBoundingClientRect();
	const vw = window.innerWidth, vh = window.innerHeight, marge = 8;
	const w = b.offsetWidth, h = b.offsetHeight;
	const dessous = vh - r.bottom - marge, dessus = r.top - marge;
	let top = (h <= dessous || dessous >= dessus) ? r.bottom + 4 : r.top - 4 - h;
	top = Math.max(marge, Math.min(top, vh - marge - h));
	const left = Math.max(marge, Math.min(r.left + r.width / 2 - w / 2, vw - marge - w));
	b.style.left = left + 'px';
	b.style.top = top + 'px';
}

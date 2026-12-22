// templates/scripts/influence.js — antichambre d'une personnalité d'influence (/play).
// Ouverte par un choix de dialogue `"influence": "pnj:…"` (hook comme `enigme`) ; le SERVEUR
// tranche tout (routers/influence.py) : présence de l'intermédiaire, étape, offres, rapport.
// Le joueur voit l'ÉTAPE et un ou deux indices, jamais les six opinions.
// Fonctions de rendu PURES (`influenceHtml`, `_infEsc`), verrouillées par dev/test_influence_client.js.

let _influence = null;   // { personnalite } de l'antichambre ouverte

function _infEsc(s) {
	return String(s == null ? '' : s).replace(/[&<>"']/g, c => (
		{ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

const _INF_ICONES = { kill: '⚔️', collect: '🌿', visite: '🧭', transport: '📦',
	chasse: '🎯', escorte: '🛡️', secours: '🆘', enigme: '🔍' };

function _infRecompenses(r) {
	const morceaux = [];
	if (r && r.xp) morceaux.push(`${r.xp} XP`);
	if (r && r.cuivre) morceaux.push(`${r.cuivre} cuivre`);
	return morceaux.join(' · ');
}

function _infObjectif(o) {
	const qte = o.quantite > 1 ? `${_infEsc(o.quantite)} × ` : '';
	const cible = _infEsc(o.cible_nom || '');
	if (o.type === 'kill') return `Abattre ${qte}${cible}`;
	if (o.type === 'collect') return `Rapporter ${qte}${cible}`;
	if (o.type === 'visite') return `Se rendre : ${cible}`;
	if (o.type === 'transport') return `Livrer : ${cible}`;
	if (o.type === 'chasse') return `Traquer une bête d'exception : ${cible}${o.lieu_nom ? ` (${_infEsc(o.lieu_nom)})` : ''}`;
	if (o.type === 'escorte') return `Conduire ${_infEsc(o.qui || '')} en vie : ${cible}`;
	if (o.type === 'secours') return 'Retrouver des disparus et les ramener ici en vie';
	if (o.type === 'enigme') return `Démêler : ${cible}`;
	return cible;
}

const _INF_FAVEURS = { remise: '🪙', renseignement: '🗺️', laissez_passer: '🗝️' };

// « Demander une faveur » : la réponse obtenue, puis chaque faveur, son bouton ou ce qui la retient.
function _infFaveursHtml(faveurs, obtenue) {
	if (!Array.isArray(faveurs) || !faveurs.length) return '';
	let h = '<h4>Demander une faveur</h4>';
	if (obtenue && obtenue.texte) h += `<p class="inf-reponse" role="status">${_infEsc(obtenue.texte)}</p>`;
	h += '<p class="inf-choix">Une faveur use ce qu\'on vous doit, puis vous endette. Chaque affaire menée pour cette personnalité vous acquitte un peu.</p>';
	return h + faveurs.map((f, i) => {
		const quetes = Array.isArray(f.quetes) ? f.quetes : [];
		const choix = quetes.length
			? `<label class="inf-prog" for="inf-quete-${i}">Quête concernée</label>`
				+ `<select id="inf-quete-${i}" class="inf-select">` + quetes.map(q =>
					`<option value="${_infEsc(q.id)}">${_infEsc(q.titre)}</option>`).join('') + '</select>'
			: '';
		return `<div class="inf-offre"><div class="inf-titre">${_INF_FAVEURS[f.type] || ''} ${_infEsc(f.titre)}</div>`
			+ (f.description ? `<p class="inf-desc">${_infEsc(f.description)}</p>` : '')
			+ (f.duree ? `<div class="inf-prog">Durée : ${_infEsc(f.duree)}</div>` : '')
			+ (f.refus ? `<div class="inf-refus">${_infEsc(f.refus)}</div>`
				: `${choix}<button type="button" class="inf-btn" data-inf-faveur="${_infEsc(f.cle)}">Demander cette faveur</button>`)
			+ '</div>';
	}).join('');
}

// Corps du panneau depuis le payload de `GET /api/influence` (ou d'un POST, même forme).
function influenceHtml(data) {
	if (!data || !data.personnalite) return '';
	const p = data.personnalite, interm = data.intermediaire || {};
	let h = p.portrait
		? `<img class="inf-portrait" src="/pnj/${encodeURIComponent(p.portrait)}" alt="">`
		: '';
	h += `<h3>${_infEsc(p.nom)}</h3>`;
	if (interm.nom) h += `<p class="inf-interm">Reçu par ${_infEsc(interm.nom)}</p>`;
	h += `<p class="inf-etape inf-etape-${_infEsc(data.etape)}">Étape : <strong>${_infEsc(data.etape_libelle)}</strong></p>`;
	if (Array.isArray(data.indices) && data.indices.length) {
		h += '<ul class="inf-indices">' + data.indices.map(t => `<li>${_infEsc(t)}</li>`).join('') + '</ul>';
	}
	const en = Array.isArray(data.en_cours) ? data.en_cours : [];
	if (en.length) {
		h += '<h4>Affaires en cours</h4>';
		h += en.map(q => {
			// Choix au rendu : une preuve en main se remet, se vend, se garde ou se détruit, une fois pour toutes.
			const issues = Array.isArray(q.issues) ? q.issues : [];
			const bouton = issues.length
				? '<p class="inf-choix">Un seul choix, sans retour.</p>' + issues.map(i =>
					`<button type="button" class="inf-btn" data-inf-rendre="${_infEsc(q.id)}" data-inf-issue="${_infEsc(i.issue)}">${_infEsc(i.libelle)}</button>`).join(' ')
				: q.rendable_ici
				? `<button type="button" class="inf-btn" data-inf-rendre="${_infEsc(q.id)}">${q.complete ? 'Rendre compte' : 'Déposer / rendre'}</button>`
				: '';
			return `<div class="inf-offre"><div class="inf-titre">${_infEsc(q.titre)}</div>`
				+ `<div class="inf-prog">${_infEsc(q.progress_txt || '')}</div>${bouton}</div>`;
		}).join('');
	}
	const preuves = Array.isArray(data.preuves) ? data.preuves : [];
	if (preuves.length) {
		h += '<h4>Ce que vous taisez</h4>';
		h += preuves.map(p => `<div class="inf-offre inf-sensible"><div class="inf-titre">${_infEsc(p.preuve)}</div>`
			+ `<button type="button" class="inf-btn" data-inf-silence="${_infEsc(p.cle)}">Monnayer votre silence (${_infEsc(p.prix)} cuivre)</button></div>`).join('');
	}
	if (data.fermee) {
		h += '<p class="inf-ferme">On ne vous confie plus rien ici.</p>';
		return h;
	}
	h += _infFaveursHtml(data.faveurs, data.faveur);
	const offres = Array.isArray(data.offres) ? data.offres : [];
	h += '<h4>Ce qu\'on pourrait vous confier</h4>';
	if (!offres.length) {
		h += '<p class="inf-vide">Rien pour le moment. Repassez plus tard.</p>';
		return h;
	}
	h += offres.map(o => {
		const rec = _infRecompenses(o.recompenses);
		return `<div class="inf-offre${o.sensible ? ' inf-sensible' : ''}">`
			+ `<div class="inf-titre">${_INF_ICONES[o.type] || ''} ${_infEsc(o.titre)}</div>`
			+ (o.description ? `<p class="inf-desc">${_infEsc(o.description)}</p>` : '')
			+ `<div class="inf-prog">${_infObjectif(o)}${rec ? ' — ' + _infEsc(rec) : ''}</div>`
			+ (o.preuve ? `<div class="inf-prog">À rapporter : ${_infEsc(o.preuve)}. D'autres la prendraient.</div>` : '')
			+ `<button type="button" class="inf-btn" data-inf-accepter="${_infEsc(o.cle)}">Accepter</button></div>`;
	}).join('');
	return h;
}

const _INF_CSS = `
#influence-overlay { position: fixed; inset: 0; z-index: 9340; background: rgba(10, 8, 5, .8);
	display: flex; align-items: center; justify-content: center; padding: 1rem; }
#influence-overlay[hidden] { display: none; }
#influence-overlay .inf-panneau { position: relative; width: min(640px, 100%); max-height: 92vh; overflow: auto;
	background: #2a2418; color: #eadfc8; border: 1px solid #6b5a3a; border-radius: 12px;
	padding: 1.1rem 1.2rem; box-shadow: 0 10px 40px rgba(0,0,0,.6); font-family: inherit; }
#influence-overlay h3 { margin: 0 2rem .2rem 0; color: #e2c58a; }
.inf-portrait { display: block; width: calc(100% - 2rem); aspect-ratio: 16 / 7; object-fit: cover;
	object-position: center 30%; border-radius: 8px; margin: 0 0 .6rem; border: 1px solid #4d4130; }
#influence-overlay h4 { margin: .9rem 0 .35rem; font-size: .9rem; color: #c8a96e; }
.inf-fermer { position: absolute; top: .5rem; right: .6rem; background: none; border: 0; color: #eadfc8;
	font-size: 1.3rem; cursor: pointer; }
.inf-interm { margin: 0 0 .4rem; font-style: italic; opacity: .85; }
.inf-etape { margin: .2rem 0; }
.inf-etape-rival strong { color: #d98a7a; }
.inf-etape-allie strong { color: #a8d08a; }
.inf-indices { margin: .2rem 0 .4rem 1.1rem; padding: 0; font-style: italic; }
.inf-offre { border: 1px solid #4d4130; border-radius: 8px; padding: .5rem .65rem; margin: .4rem 0; background: rgba(0,0,0,.15); }
.inf-sensible { border-color: #8a6a3a; }
.inf-titre { font-weight: bold; }
.inf-desc { margin: .25rem 0; line-height: 1.4; }
.inf-prog { font-size: .9rem; opacity: .9; margin: .2rem 0 .35rem; }
.inf-btn { background: #3b3122; color: #eadfc8; border: 1px solid #6b5a3a; border-radius: 6px;
	padding: .35rem .7rem; cursor: pointer; font: inherit; min-height: 2.2rem; }
.inf-btn:hover:not(:disabled) { border-color: #e2c58a; }
.inf-btn:disabled { opacity: .55; cursor: default; }
.inf-btn[data-inf-issue] { margin: 0 .3rem .5rem 0; }
.inf-choix { margin: .2rem 0 .4rem; font-size: .85rem; opacity: .85; }
.inf-reponse { border-left: 3px solid #e2c58a; padding: .3rem .6rem; margin: .3rem 0 .5rem; line-height: 1.4; }
.inf-refus { font-size: .9rem; font-style: italic; opacity: .85; margin: .2rem 0; }
.inf-select { display: block; width: 100%; margin: .15rem 0 .5rem; min-height: 2.2rem; background: #1f1a11;
	color: #eadfc8; border: 1px solid #6b5a3a; border-radius: 6px; padding: .3rem; font: inherit; }
.inf-ferme, .inf-vide { font-style: italic; opacity: .85; }
`;

function _infPanneau() {
	let o = document.getElementById('influence-overlay');
	if (o) return o;
	const style = document.createElement('style');
	style.textContent = _INF_CSS;
	document.head.appendChild(style);
	o = document.createElement('div');
	o.id = 'influence-overlay';
	o.hidden = true;
	o.setAttribute('role', 'dialog');
	o.setAttribute('aria-modal', 'true');
	o.innerHTML = `<div class="inf-panneau">
		<button type="button" class="inf-fermer" title="Fermer" aria-label="Fermer">✕</button>
		<div id="inf-corps"></div></div>`;
	document.body.appendChild(o);
	o.addEventListener('click', ev => {
		if (ev.target === o || ev.target.closest('.inf-fermer')) { fermerInfluence(); return; }
		const acc = ev.target.closest('[data-inf-accepter]');
		if (acc) { _infEnvoyer('accepter', { cle: acc.dataset.infAccepter }, acc); return; }
		const ren = ev.target.closest('[data-inf-rendre]');
		if (ren) {
			_infEnvoyer('rendre', Object.assign({ quete_id: ren.dataset.infRendre },
				ren.dataset.infIssue ? { issue: ren.dataset.infIssue } : {}), ren);
			return;
		}
		const sil = ev.target.closest('[data-inf-silence]');
		if (sil) { _infEnvoyer('silence', { cle: sil.dataset.infSilence }, sil); return; }
		const fav = ev.target.closest('[data-inf-faveur]');
		if (fav) {
			const quete = fav.closest('.inf-offre').querySelector('select');
			_infEnvoyer('faveur', Object.assign({ cle: fav.dataset.infFaveur }, quete ? { quete_id: quete.value } : {}), fav);
		}
	});
	document.addEventListener('keydown', ev => {
		if (ev.key === 'Escape' && !o.hidden) { ev.stopPropagation(); fermerInfluence(); }
	});
	return o;
}

// Resync du reste de /play (Conventions §10) : onglet 📜, marques « ? », fiche, sac.
function _infAppliquer(data) {
	_infPanneau().querySelector('#inf-corps').innerHTML = influenceHtml(data);
	if (typeof renderFicheQuetes === 'function') renderFicheQuetes(data);
	if (data.fiche && typeof _appliquerFiche === 'function') _appliquerFiche(data.fiche);
	if (data.inventaire_payload && typeof _applyInventoryPayload === 'function') _applyInventoryPayload(data.inventaire_payload);
	if (data.journal && typeof renderFicheJournal === 'function') renderFicheJournal(data.journal);
	// Laissez-passer obtenu : la porte paraît sans rechargement.
	if (Array.isArray(data.links) && typeof _majLiens === 'function') _majLiens(data);
	// Escorte partie d'ici : lignes 🗣 et voix de la personne qui nous rejoint.
	if (data.pnjs_ici && typeof _majPnjsIci === 'function') _majPnjsIci(data.pnjs_ici);
	if (data.pnj_marques && typeof _majPnjMarques === 'function') _majPnjMarques(data.pnj_marques);
	if (data.voix_proteges && typeof _majVoixProteges === 'function') _majVoixProteges(data.voix_proteges);
}

async function ouvrirInfluence(id) {
	try {
		const res = await fetch('api/influence?personnalite=' + encodeURIComponent(id));
		const data = await res.json();
		if (!res.ok) { if (typeof showToast === 'function') showToast(data.detail || 'Personne ne vous reçoit.'); return; }
		_influence = { personnalite: id };
		_infAppliquer(data);
		_infPanneau().hidden = false;
	} catch (err) { console.error('Erreur ouverture antichambre', err); }
}

function fermerInfluence() {
	const o = document.getElementById('influence-overlay');
	if (o) o.hidden = true;
	_influence = null;
}

async function _infEnvoyer(op, extra, bouton) {
	if (!_influence) return;
	if (bouton) bouton.disabled = true;
	try {
		const res = await fetch('api/influence/' + op, {
			method: 'POST', headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify(Object.assign({ personnalite: _influence.personnalite }, extra || {})),
		});
		const data = await res.json();
		if (!res.ok) {
			if (bouton) bouton.disabled = false;
			if (typeof showToast === 'function') showToast(data.detail || 'Erreur.');
			return;
		}
		_infAppliquer(data);
		if (typeof showToast !== 'function') return;
		if (data.accepte) {
			const avec = (data.accepte.rejoint || []).join(', ');
			showToast(`Affaire acceptée : ${data.accepte.titre}${avec ? ` — sous votre protection : ${avec}` : ''}`);
		}
		if (data.termine) {
			const t = data.termine;
			const etape = t.etape && t.etape !== t.etape_avant ? ` — vous voici : ${t.etape}` : '';
			const fait = { autre: 'preuve remise ici', vendre: 'preuve vendue', garder: 'preuve gardée',
				detruire: 'preuve détruite' }[t.issue];
			showToast(`✓ ${t.titre}${fait ? ` : ${fait}` : ''}${t.xp ? ` (+${t.xp} XP)` : ''}${etape}`, { major: true });
		} else if (data.faveur) {
			showToast(`Faveur accordée : ${data.faveur.titre}.`, { major: true });
		} else if (data.silence) {
			showToast(`Silence monnayé : ${data.silence.cuivre} cuivre.`, { major: true });
		} else if (data.depose) {
			showToast(`${data.depose} pièce(s) remise(s).`);
		}
	} catch (err) {
		if (bouton) bouton.disabled = false;
		console.error('Erreur antichambre', err);
	}
}

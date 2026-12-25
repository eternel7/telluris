// templates/scripts/banc_test.js
// Banc de quête 🧪 — client du panneau de /play et du bouton 🏆 de /combat
// (serveur : routers/banc_test.py, règles : utils/banc_test.py).
//
// Inclus par part-banc-test.html, rendu SEULEMENT pour un administrateur sur un personnage de
// test (garde `banc_test.actif`, revérifiée par chaque route). Le client ne décide rien : il
// envoie la demande puis RECHARGE la page — chaque raccourci bouge position, quêtes, fiche ou
// journal, et le rechargement est le seul resync complet (Convention §10).
//
// Fonctions PURES en tête (testées par dev/test_banc_client.js), installation ensuite, seulement
// si le markup du part est présent.

// ── Fonctions pures ─────────────────────────────────────────────────────────

// Champs à saisir pour une condition forcée : `rang_min` porte une cité et un rang, les autres
// un identifiant (id de quête / d'énigme, ou id de lieu).
const BANC_CHAMPS_CONDITION = {
	rang_min: ['cite', 'rang'],
	quete_reussie: ['ident'],
	quete_echouee: ['ident'],
	quete_retard: ['ident'],
	enigme_resolue: ['ident'],
	lieu_visite: ['ident'],
	combat_gagne: ['ident'],
	laissez_passer: ['ident'],
	event: ['ident'],
	periode: ['ident'],
};
const BANC_INDICE_IDENT = {
	quete_reussie: 'quete:…',
	quete_echouee: 'quete:… (échouée pour de bon)',
	quete_retard: 'quete:… (réussie trop tard)',
	enigme_resolue: 'enigme:…',
	lieu_visite: 'lieu:…',
	combat_gagne: 'lieu:… (salle gardée)',
	laissez_passer: 'lieu:… (lieu gardé)',
	event: 'event:… (forcé en cours)',
	periode: 'jour | nuit (imposée à ce personnage)',
};

function bancChampsDeCondition(cle) {
	return BANC_CHAMPS_CONDITION[cle] || [];
}

// Corps de POST /api/banc/condition. `champs` = {ident, cite, rang, retirer}.
function bancCorpsCondition(cle, champs) {
	const c = champs || {};
	const valeur = !c.retirer;
	if (cle === 'rang_min') {
		return { cle, filtre: { cite: String(c.cite || '').trim(), rang: String(c.rang || '') }, valeur };
	}
	const ident = String(c.ident || '').trim();
	const parLieu = cle === 'lieu_visite' || cle === 'combat_gagne' || cle === 'laissez_passer';
	return { cle, filtre: parLieu ? { lieu: ident } : { id: ident }, valeur };
}

// « échéance dans 2 h 05 » / « échue » — `expireAt` et `maintenant` en secondes epoch (serveur).
function bancEcheance(expireAt, maintenant) {
	if (!expireAt) return '';
	const reste = Math.floor(expireAt - maintenant);
	if (reste <= 0) return 'échue';
	const h = Math.floor(reste / 3600), m = Math.floor((reste % 3600) / 60);
	return 'échéance dans ' + (h ? h + ' h ' + String(m).padStart(2, '0') : m + ' min');
}

function bancEchapper(s) {
	return String(s == null ? '' : s).replace(/[&<>"']/g, ch => ({
		'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
	}[ch]));
}

// Une carte de quête du panneau. Les ids partent en `data-*` (échappés), jamais dans un
// `onclick="…('${x}')"` (Convention §9).
function bancHtmlQuete(q, maintenant) {
	const e = bancEchapper;
	const echeance = bancEcheance(q.expire_at, maintenant);
	const aller = (q.destinations || []).map(d =>
		`<button type="button" class="banc-mini" data-banc="aller" data-quete="${e(q.id)}" data-cle="${e(d.cle)}">🧭 ${e(d.label)}</button>`
	).join('');
	const avancer = q.avancable
		? `<button type="button" class="banc-mini" data-banc="avancer" data-quete="${e(q.id)}">+1</button>`
		+ `<button type="button" class="banc-mini" data-banc="avancer" data-quete="${e(q.id)}" data-tout="1">✔ Objectif rempli</button>`
		: '';
	return `<div class="banc-quete${q.complete ? ' complete' : ''}">`
		+ `<div class="banc-quete-titre">${e(q.titre)} <span class="banc-type">${e(q.type || '')}</span></div>`
		+ `<div class="banc-quete-prog">${e(q.progress_txt)}${q.complete ? ' — ✅ prête à rendre' : ''}`
		+ `${echeance ? ' · ' + e(echeance) : ''}</div>`
		+ `<div class="banc-actions">${avancer}${aller}</div>`
		+ `</div>`;
}

// ── Installation ────────────────────────────────────────────────────────────

async function bancPost(url, corps) {
	const res = await fetch(url, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify(corps || {}),
	});
	const data = await res.json().catch(() => ({}));
	if (!res.ok) throw new Error(data.detail || ('HTTP ' + res.status));
	return data;
}

function installerBancTest() {
	const racine = document.getElementById('banc-test');
	if (!racine) return;
	const mode = racine.dataset.mode;
	const statut = document.getElementById('banc-statut');
	const dire = (msg, err) => { if (statut) { statut.textContent = msg; statut.className = 'banc-statut' + (err ? ' err' : ''); } };

	async function agir(url, corps, enCours) {
		dire(enCours || '…');
		try {
			await bancPost(url, corps);
			window.location.reload();
		} catch (e) {
			dire('Refusé : ' + e.message, true);
		}
	}

	if (mode === 'combat') {
		document.getElementById('banc-victoire').addEventListener('click', () => {
			const id = decodeURIComponent(window.location.pathname.split('/').pop());
			agir('/api/banc/victoire', { combat_id: id }, 'Victoire…');
		});
		return;
	}

	const panneau = document.getElementById('banc-panel');
	const liste = document.getElementById('banc-quetes');
	const selCond = document.getElementById('banc-cond-cle');
	const selRang = document.getElementById('banc-cond-rang');

	function majChampsCondition() {
		const champs = bancChampsDeCondition(selCond.value);
		racine.querySelectorAll('[data-champ]').forEach(el => {
			el.style.display = champs.includes(el.dataset.champ) ? '' : 'none';
		});
		document.getElementById('banc-cond-ident').placeholder = BANC_INDICE_IDENT[selCond.value] || '';
	}

	async function charger() {
		dire('Chargement…');
		try {
			const res = await fetch('/api/banc/etat');
			const data = await res.json().catch(() => ({}));
			if (!res.ok) throw new Error(data.detail || ('HTTP ' + res.status));
			const maintenant = Math.floor(Date.now() / 1000);
			liste.innerHTML = (data.quetes || []).length
				? data.quetes.map(q => bancHtmlQuete(q, maintenant)).join('')
				: '<div class="banc-vide">Aucune quête active. Acceptez-en une au tableau ou auprès d\'un PNJ.</div>';
			document.getElementById('banc-horloge-cumul').textContent =
				data.horloge_h ? `(déjà +${data.horloge_h} h)` : '';
			if (!selCond.options.length) {
				selCond.innerHTML = (data.conditions || []).map(c =>
					`<option value="${bancEchapper(c)}">${bancEchapper(c)}</option>`).join('');
				selRang.innerHTML = (data.rangs || []).map(r =>
					`<option value="${bancEchapper(r)}">${bancEchapper(r)}</option>`).join('');
				majChampsCondition();
			}
			const cite = document.getElementById('banc-cond-cite');
			if (!cite.value && data.cite) cite.value = data.cite;
			const ident = document.getElementById('banc-cond-ident');
			if (!ident.value && data.lieu) ident.dataset.lieu = data.lieu;
			document.getElementById('banc-restaurer').disabled = !data.instantane;
			dire(data.combat_id ? 'Un combat est en cours.' : '');
		} catch (e) {
			dire('Banc indisponible : ' + e.message, true);
		}
	}

	function ouvrir() { panneau.hidden = false; charger(); }
	function fermer() { panneau.hidden = true; }
	document.getElementById('banc-btn').addEventListener('click', () => (panneau.hidden ? ouvrir() : fermer()));
	document.getElementById('banc-fermer').addEventListener('click', fermer);
	document.addEventListener('keydown', e => { if (e.key === 'Escape' && !panneau.hidden) fermer(); });

	liste.addEventListener('click', e => {
		const b = e.target.closest('button[data-banc]');
		if (!b) return;
		if (b.dataset.banc === 'aller') {
			agir('/api/banc/aller', { quete_id: b.dataset.quete, cle: b.dataset.cle }, 'Téléportation…');
		} else if (b.dataset.banc === 'avancer') {
			agir('/api/banc/avancer', { quete_id: b.dataset.quete, tout: b.dataset.tout === '1' }, 'Progression…');
		}
	});
	document.getElementById('banc-horloge-go').addEventListener('click', () => {
		agir('/api/banc/horloge', { heures: Number(document.getElementById('banc-horloge-h').value) }, 'Le temps passe…');
	});
	selCond.addEventListener('change', majChampsCondition);
	document.getElementById('banc-cond-go').addEventListener('click', () => {
		agir('/api/banc/condition', bancCorpsCondition(selCond.value, {
			ident: document.getElementById('banc-cond-ident').value,
			cite: document.getElementById('banc-cond-cite').value,
			rang: selRang.value,
			retirer: document.getElementById('banc-cond-retirer').checked,
		}), 'Condition…');
	});
	document.getElementById('banc-cond-ici').addEventListener('click', () => {
		const ident = document.getElementById('banc-cond-ident');
		ident.value = ident.dataset.lieu || '';
	});
	document.getElementById('banc-restaurer').addEventListener('click', () => {
		if (!confirm('Remettre ce personnage de test dans l\'état de son instantané ?')) return;
		agir('/api/banc/restaurer', { character_id: racine.dataset.character }, 'Restauration…');
	});
}

if (typeof document !== 'undefined') {
	if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', installerBancTest);
	else installerBancTest();
}

// templates/scripts/archives.js — Archives akashiques (/play) : livres de la travée, lecture à voix
// haute par le personnage, échange du blanc. Le SERVEUR tranche tout (routers/archives.py).
//   • `archivesMaj(a)` : bloc `archives` de /play et de chaque pas → boutons 📖, fermeture du livre
//     quand on quitte la travée, arrêt au bord du blanc ;
//   • réflexion : la page finie, il parle — réplique écrite au fil, portrait à côté, voix qui enchaîne ;
//   • livre : <dialog> NON modal (la carte reste utilisable : un pas hors de la travée le ferme) ;
//   • blanc : <dialog> modal ; Échap ne le ferme pas, mais réglages et sortie y restent.
// Textes : HTML des livres rendu et échappé par le serveur ; tout le reste en textContent.
// Fonctions pures verrouillées par dev/test_archives_client.js.

const ARCHIVES_VOIX = 'telluris.archives.voix';       // 'off' = coupée, ne repart qu'à la demande
const ARCHIVES_MESURE = 'telluris.archives.mesure';   // 'off' = son temps de réponse n'est pas compté
const BLANC_ARRET_MS = 4000;      // sans nouvelle flèche, « Attends. » vient de lui-même
const BLANC_SILENCE_MS = 120000;  // laisser passer le temps, c'est répondre « (Rien.) »
const BLANC_RIEN = '(Rien.)';

let _archives = null;       // dernier bloc `archives`
let _archivesLivre = null;  // livre ouvert (réponse du serveur)

function _archivesPref(cle) {
	try { return localStorage.getItem(cle) !== 'off'; } catch (e) { return true; }
}
function _archivesRegler(cle, actif) {
	try { localStorage.setItem(cle, actif ? 'on' : 'off'); } catch (e) { /* stockage refusé */ }
}

// ── Pur ─────────────────────────────────────────────────────────────────────
function archivesBoutonsHtml(a) {
	if (!a || !Array.isArray(a.livres) || !a.livres.length) return '';
	return '<h3>Sur ce rayon</h3><ul class="sub-locations-list">' + a.livres.map(l =>
		`<li><button type="button" class="sub-loc-btn" data-archives-livre="${escapeHtml(l.id)}">${l.lu ? '✓ ' : ''}${escapeHtml(l.libelle)}</button></li>`
	).join('') + '</ul>';
}

/** Le livre ouvert reste-t-il sous la main après ce pas ? */
function archivesMemeTravee(avant, apres) {
	return !!avant && !!apres && avant.etage === apres.etage && avant.travee === apres.travee;
}

/** Temps à déclarer : {ms, apres}, nuls si la mesure est débranchée ou la page a été quittée. */
function blancTemps(debut, fin, maintenant, mesure, quittee) {
	if (!mesure || quittee || !debut) return { ms: null, apres: null };
	return { ms: Math.round(maintenant - debut), apres: fin ? Math.max(0, Math.round(maintenant - fin)) : 0 };
}

/** Opacité du blanc : il gagne avec l'échange, jamais au point de cacher le texte (devant lui). */
function blancVoile(n) {
	return Math.min(1, 0.6 + 0.06 * Math.max(0, n));
}

// ── Voix ────────────────────────────────────────────────────────────────────
const _archivesSon = { jeton: 0, audio: null, etat: '' };

function archivesVoixArreter() {
	_archivesSon.jeton++;
	if (_archivesSon.audio) { _archivesSon.audio.pause(); _archivesSon.audio.removeAttribute('src'); }
	if (window.speechSynthesis) window.speechSynthesis.cancel();
	if (_archivesSon.etat && typeof retablirMusique === 'function') retablirMusique(600);
	_archivesSon.etat = '';
	_archivesVoixBoutons();
}

function _archivesVoixBoutons() {
	const parle = !!_archivesSon.etat;
	document.querySelectorAll('[data-archives-voix]').forEach(b => {
		b.textContent = parle ? '■ Arrêter la voix' : '▶ Lire';
		b.setAttribute('aria-pressed', parle ? 'true' : 'false');
	});
}

/** `corps` = {livre, partie} ou {blanc:true} ; `textes` = repli sur la voix du navigateur.
 *  Rend true si tout a été dit, false si la voix a été coupée ou manque. */
async function archivesVoixLire(corps, textes) {
	archivesVoixArreter();
	const jeton = ++_archivesSon.jeton;
	const actif = () => jeton === _archivesSon.jeton;
	_archivesSon.etat = 'lit';
	_archivesVoixBoutons();
	// Le même <audio> d'un bout à l'autre : débloqué par un geste, il le reste.
	const audio = _archivesSon.audio || (_archivesSon.audio = new Audio());
	if (typeof attenuerMusique === 'function') attenuerMusique(600);
	const fini = () => { if (actif()) archivesVoixArreter(); return false; };
	const demander = async url => {
		const r = await fetch(url || 'api/archives/voix', url ? { headers: { 'x-attente': 'non' } } : {
			method: 'POST', headers: { 'Content-Type': 'application/json', 'x-attente': 'non' }, body: JSON.stringify(corps) });
		if (!r.ok) throw new Error('voix ' + r.status);
		return r.json();
	};
	try {
		let etat = await demander();
		for (let k = 0; actif() && k < etat.plan.length; k++) {
			while (actif() && !etat.troncons[k]) {
				if (etat.etat === 'erreur') throw new Error('synthèse');
				await new Promise(f => setTimeout(f, 500));
				if (actif()) etat = etat.etat === 'abandonne' ? await demander() : await demander('api/archives/voix/etat/' + encodeURIComponent(etat.cle));
			}
			if (!actif()) return false;
			await new Promise((f, rejet) => {
				audio.onended = f; audio.onpause = () => { if (!actif()) f(); }; audio.onerror = () => actif() ? rejet(new Error('lecture')) : f();
				audio.src = 'api/archives/voix/fichier/' + encodeURIComponent(etat.troncons[k].url);
				audio.play().catch(rejet);
			});
		}
		if (!actif()) return false;
		fini();
		return true;
	} catch (e) {
		if (!actif()) return false;
		const synth = window.speechSynthesis;
		if (!synth || (e && e.name === 'NotAllowedError')) return fini();
		const morceaux = (textes || []).flatMap(t => typeof lectureDecouper === 'function' ? lectureDecouper(t, 200) : [t]);
		const voix = synth.getVoices().find(v => /^fr/i.test(v.lang));
		if (!morceaux.length || !voix) return fini();
		await new Promise(f => morceaux.forEach((t, i) => {
			const u = new SpeechSynthesisUtterance(t);
			u.lang = 'fr-FR'; u.voice = voix;
			u.onerror = f;  // `cancel()` compris
			if (i === morceaux.length - 1) u.onend = f;
			synth.speak(u);
		}));
		if (!actif()) return false;
		fini();
		return true;
	}
}

// ── Livre ───────────────────────────────────────────────────────────────────
const _ARCHIVES_CSS = `
#archives-livre { position: fixed; inset: auto 0 1rem 0; margin: 0 auto; z-index: 900; width: min(44rem, calc(100vw - 1.5rem));
	max-height: min(58vh, 34rem); padding: 0; border: 1px solid #cfc6b2; border-radius: 4px; background: #f7f3e9; color: #2d271d;
	box-shadow: 0 12px 40px rgba(0,0,0,.45); }
#archives-livre[open] { display: flex; flex-direction: column; }
#archives-livre .ar-tete { display: flex; align-items: baseline; gap: .8rem; padding: .7rem 1rem .4rem; border-bottom: 1px solid #ddd4c0; }
#archives-livre h2 { flex: 1; margin: 0; font-size: 1.1rem; color: #4b3b1f; text-wrap: balance; }
#archives-livre button { font: inherit; color: #4b3b1f; background: none; border: 1px solid #b9ab8b; border-radius: 4px; padding: .3rem .7rem; min-height: 2.2rem; cursor: pointer; }
#archives-livre button:hover, #archives-livre button:focus-visible { background: #ebe3d0; }
#archives-livre .ar-corps { overflow: auto; overscroll-behavior: contain; padding: .8rem 1.2rem 1.2rem; line-height: 1.55; font-size: 1.15rem; }
#archives-livre .ar-corps, #archives-livre .ar-corps :not(button):not(.ar-nom), #blanc .bl-page, #blanc .bl-page * { font-family: 'IM Fell English', serif; }
#archives-livre .ar-corps > * { margin: 0 0 .8rem; }
#archives-livre .ar-corps li { margin: 0 0 .3rem 1.2rem; }
#archives-livre a { color: #7a4a12; text-underline-offset: .15em; }
#archives-livre table { border-collapse: collapse; } #archives-livre td, #archives-livre th { border: 1px solid #ddd4c0; padding: .25rem .5rem; }
#archives-livre .ar-replique { display: flex; gap: .9rem; align-items: flex-start; margin-top: 1.4rem; padding-top: 1rem; border-top: 1px solid #ddd4c0; }
#archives-livre .ar-replique img { flex: none; width: 3.6rem; height: 3.6rem; border: 1px solid #b9ab8b; }
#archives-livre .ar-replique .ar-nom { margin: 0 0 .2rem; font: 600 .85rem 'Cinzel', serif; color: #7a4a12; }
#archives-livre .ar-replique .ar-dit p { margin: 0 0 .5rem; font-size: 1.2rem; }
#archives-livre .ar-replique.ar-attente, #archives-livre .ar-replique .ar-tu, #archives-livre .dlg-reste { visibility: hidden; }
#archives-livre .ar-portrait { display: block; width: 9rem; aspect-ratio: 1; object-fit: cover; object-position: top; border-radius: 50%; margin: 1rem auto; }
#blanc { position: fixed; inset: 0; width: 100vw; height: 100dvh; max-width: none; max-height: none; margin: 0; padding: 0; border: 0;
	background: rgba(255,255,255, var(--voile, .6)); color: #23211d; transition: background-color 3s linear; }
#blanc::backdrop { background: none; }
#blanc[open] { display: flex; flex-direction: column; }
#blanc .bl-scene { flex: 1; min-height: 0; overflow: auto; overscroll-behavior: contain; display: flex; flex-direction: column; padding: 1.5rem 1rem; }
#blanc .bl-page { margin: auto; width: min(38rem, 100%); background: #fff; padding: 1.2rem 1.4rem; border-radius: 2px; }
#blanc .bl-page p { margin: 0 0 1rem; font-size: 1.25rem; line-height: 1.6; white-space: pre-wrap; }
#blanc .bl-choix { display: flex; flex-direction: column; gap: .5rem; margin-top: 1.4rem; }
#blanc button, #blanc textarea { font: inherit; color: inherit; background: #fff; border: 1px solid #c9c5bb; border-radius: 3px; padding: .6rem .9rem; min-height: 2.75rem; }
#blanc button { text-align: left; cursor: pointer; }
#blanc button:hover:not(:disabled), #blanc button:focus-visible { border-color: #57524a; }
#blanc .bl-choix.bl-attente { visibility: hidden; }
#blanc textarea { width: 100%; resize: vertical; }
#blanc .bl-pied { display: flex; flex-wrap: wrap; gap: .4rem 1rem; align-items: center; justify-content: center; padding: .4rem 1rem .7rem; font-size: .85rem; color: #57524a; background: #fff; }
#blanc .bl-pied button { padding: .25rem .7rem; min-height: 2.2rem; }
#blanc .dlg-reste { visibility: hidden; }
body.blanc-ouvert #controls { visibility: hidden; }
@media (prefers-reduced-motion: no-preference) {
	body.blanc-retour #controls .move_btn { animation: blanc-fleche .6s ease-out both; }
	body.blanc-retour #controls .move_btn:nth-child(2n) { animation-delay: .7s; }
	body.blanc-retour #controls .move_btn:nth-child(3n) { animation-delay: 1.4s; }
	@keyframes blanc-fleche { from { opacity: 0; } }
}
@media (prefers-reduced-motion: reduce) { #blanc { transition: none; } }
`;

function _archivesStyle() {
	if (document.getElementById('archives-css')) return;
	const s = document.createElement('style');
	s.id = 'archives-css';
	s.textContent = _ARCHIVES_CSS;
	document.head.appendChild(s);
}

function _archivesPanneau() {
	let d = document.getElementById('archives-livre');
	if (d) return d;
	_archivesStyle();
	d = document.createElement('dialog');
	d.id = 'archives-livre';
	d.setAttribute('aria-labelledby', 'archives-titre');
	d.innerHTML = '<div class="ar-tete"><h2 id="archives-titre"></h2><button type="button" data-archives-voix>▶ Lire</button>'
		+ '<button type="button" data-archives-fermer>Refermer</button></div><div class="ar-corps" tabindex="0"></div>';
	document.body.appendChild(d);
	d.addEventListener('click', ev => {
		if (ev.target.closest('[data-archives-fermer]')) { archivesFermer(); return; }
		if (ev.target.closest('[data-archives-voix]')) {
			if (_archivesSon.etat) { _archivesRegler(ARCHIVES_VOIX, false); archivesVoixArreter(); }
			else { _archivesRegler(ARCHIVES_VOIX, true); _archivesLireLivre(); }
			return;
		}
		const lien = ev.target.closest('a[href^="#livre:"]');
		if (lien) { ev.preventDefault(); archivesOuvrir(lien.getAttribute('href').slice(7)); return; }
		const garder = ev.target.closest('[data-archives-emporter]');
		if (garder) _archivesEmporter(garder);
	});
	d.addEventListener('keydown', ev => { if (ev.key === 'Escape') { ev.stopPropagation(); archivesFermer(); } });
	return d;
}

function archivesFermer() {
	archivesVoixArreter();
	_archivesLivre = null;
	const d = document.getElementById('archives-livre');
	if (d && d.open) d.close();
}

function _archivesLireLivre() {
	const l = _archivesLivre;
	if (!l || l.refus) return;
	_archivesLirePuisRepliquer(l);
}

async function archivesOuvrir(id) {
	let data;
	try {
		const res = await fetch('api/archives/lire', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ livre: id }) });
		data = await res.json();
		if (!res.ok) { showToast(data.detail || 'Ce livre ne s’ouvre pas.'); return; }
	} catch (e) { showToast('Connexion perdue — le livre est resté fermé.'); return; }
	archivesFermer();
	const l = _archivesLivre = data.livre;
	archivesMaj(data.archives);
	const d = _archivesPanneau(), corps = d.querySelector('.ar-corps');
	d.querySelector('#archives-titre').textContent = l.titre;
	d.querySelector('[data-archives-voix]').hidden = !!l.refus;
	corps.innerHTML = l.blocs.map(b => b.html).join('') + archivesRepliqueHtml(l)
		+ (l.emportable ? `<p><button type="button" data-archives-emporter>${l.emporte ? 'Le reposer' : 'Garder ce livre sous le bras'}</button></p>` : '');
	corps.scrollTop = 0;
	d.show();
	if (l.refus) { _archivesRepliquer(l); return; }
	l.ecriture = l.ecrit ? _archivesEcrire(l, corps) : Promise.resolve();
	if (_archivesPref(ARCHIVES_VOIX)) _archivesLireLivre();
	else _archivesGuetter(l);
}

// ── Sa réflexion, une fois la page finie ────────────────────────────────────
/** La réplique, posée d'emblée et invisible : la page ne bouge pas quand il se met à parler. */
function archivesRepliqueHtml(l) {
	if (!l.apres.length) return '';
	const qui = l.qui || {};
	return '<div class="ar-replique ar-attente" aria-live="polite">'
		+ (qui.portrait ? `<img class="portrait-jeton" src="/characters/${encodeURIComponent(qui.portrait)}" alt="">` : '')
		+ `<div><p class="ar-nom">${escapeHtml(qui.prenom || '')}</p><div class="ar-dit">${l.apres.map(b => b.html).join('')}</div></div></div>`;
}

/** La voix lit la page, puis il parle. Voix coupée en route : sa réplique attend qu'on arrive en bas. */
async function _archivesLirePuisRepliquer(l) {
	const page = l.muet ? [] : l.blocs.map(b => b.dit).filter(Boolean);
	const apres = l.apres.map(b => b.dit).filter(Boolean);
	// Préparée pendant qu'il lit : sa voix enchaîne sans attendre.
	if (apres.length) setTimeout(() => {
		if (_archivesLivre === l) fetch('api/archives/voix', { method: 'POST', headers: { 'Content-Type': 'application/json', 'x-attente': 'non' },
			body: JSON.stringify({ livre: l.id, partie: 'apres' }) }).catch(() => {});
	}, 1500);
	const lu = page.length ? await archivesVoixLire({ livre: l.id, partie: 'page' }, page) : await new Promise(f => setTimeout(() => f(true), 1500));
	await l.ecriture;
	if (_archivesLivre !== l) return;
	if (!lu) { _archivesGuetter(l); return; }
	if (apres.length && _archivesPref(ARCHIVES_VOIX)) archivesVoixLire({ livre: l.id, partie: 'apres' }, apres);
	_archivesRepliquer(l, true);
}

/** Sans voix : il parle un instant après que le bas de la page est à l'écran. */
async function _archivesGuetter(l) {
	await l.ecriture;
	const el = document.querySelector('#archives-livre .ar-replique.ar-attente');
	if (!el || _archivesLivre !== l || l.guette) return;
	l.guette = true;
	const oeil = new IntersectionObserver(vus => {
		if (!vus.some(v => v.isIntersecting)) return;
		oeil.disconnect();
		setTimeout(() => { l.guette = false; if (_archivesLivre === l && !_archivesSon.etat) _archivesRepliquer(l); }, 1800);
	}, { threshold: 0.5 });
	oeil.observe(el);
}

async function _archivesRepliquer(l, suivre) {
	const el = document.querySelector('#archives-livre .ar-replique.ar-attente');
	if (!el || _archivesLivre !== l) return;
	const paras = [...el.querySelectorAll('.ar-dit p')], html = paras.map(p => p.innerHTML);
	paras.forEach(p => p.classList.add('ar-tu'));
	el.classList.remove('ar-attente');
	if (suivre) el.scrollIntoView({ block: 'nearest' });
	for (let i = 0; i < paras.length && _archivesLivre === l; i++) {
		paras[i].classList.remove('ar-tu');
		await new Promise(fin => conversationReveler(paras[i], paras[i].textContent, { fin }));
		paras[i].innerHTML = html[i];  // les gestes, en italique
	}
}

// Le dernier livre s'écrit pendant qu'on le lit ; puis lui, de face, une seconde.
async function _archivesEcrire(l, corps) {
	const paras = [...corps.children].slice(0, l.blocs.length);
	const textes = paras.map(p => p.textContent);
	paras.forEach(p => { p.style.visibility = 'hidden'; });
	for (let i = 0; i < paras.length && _archivesLivre === l; i++) {
		paras[i].style.visibility = '';
		await new Promise(fin => conversationReveler(paras[i], textes[i], { fin }));
		if (i === l.blocs.length - 1 && l.qui.portrait && _archivesLivre === l) {
			const img = new Image();
			img.className = 'ar-portrait'; img.alt = '';
			img.src = '/characters/' + encodeURIComponent(l.qui.portrait);
			paras[i].after(img);
			img.scrollIntoView({ block: 'nearest' });
			await new Promise(f => setTimeout(f, 1000));
			img.style.visibility = 'hidden';  // place gardée : rien ne saute
		}
	}
}

async function _archivesEmporter(btn) {
	const l = _archivesLivre;
	if (!l) return;
	const res = await fetch('api/archives/emporter', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ livre: l.id }) });
	const data = await res.json();
	if (!res.ok) { showToast(data.detail || 'Ce livre reste là.'); return; }
	btn.textContent = data.emporte ? 'Le reposer' : 'Garder ce livre sous le bras';
}

// ── Bloc du lieu ────────────────────────────────────────────────────────────
function archivesMaj(a) {
	const avant = _archives;
	_archives = a || null;
	const bloc = document.getElementById('archives-bloc');
	if (bloc) bloc.innerHTML = archivesBoutonsHtml(_archives);
	if (_archivesLivre && !archivesMemeTravee(avant, _archives)) archivesFermer();
	if (_archives && _archives.blanc) _blancArmer();
}

// ── Le blanc ────────────────────────────────────────────────────────────────
let _blancMinuteur = null, _blancJeton = 0, _blancCourt = null;

function _blancArmer() {
	if (_blancMinuteur || (document.getElementById('blanc') || {}).open) return;
	_blancMinuteur = setTimeout(blancOuvrir, BLANC_ARRET_MS);
}

/** Appelée par `move()` : au bord du blanc, il n'avance plus. Rend true si le pas est retenu. */
function archivesRetient() {
	if (!_archives || !_archives.blanc) return false;
	blancOuvrir();
	return true;
}

function _blancScene() {
	let d = document.getElementById('blanc');
	if (d) return d;
	_archivesStyle();
	d = document.createElement('dialog');
	d.id = 'blanc';
	d.setAttribute('aria-label', 'Dans le blanc');
	d.innerHTML = '<div class="bl-scene"><div class="bl-page"><div class="bl-dit" aria-live="polite"></div><div class="bl-choix"></div></div></div>'
		+ '<div class="bl-pied"><button type="button" data-archives-voix>▶ Lire</button>'
		+ '<label><input type="checkbox" data-blanc-mesure> Tenir compte de mon temps de réponse</label>'
		+ '<button type="button" data-blanc-sortir>Quitter la partie</button></div>';
	document.body.appendChild(d);
	const mesure = d.querySelector('[data-blanc-mesure]');
	mesure.checked = _archivesPref(ARCHIVES_MESURE);
	mesure.addEventListener('change', () => _archivesRegler(ARCHIVES_MESURE, mesure.checked));
	// L'échange ne se referme pas : on le quitte par la sortie, et il reprend où il en était.
	d.addEventListener('cancel', ev => ev.preventDefault());
	d.addEventListener('close', () => { if (document.body.classList.contains('blanc-ouvert')) d.showModal(); });
	d.addEventListener('click', ev => {
		if (ev.target.closest('[data-blanc-sortir]')) { archivesVoixArreter(); allerEmbleme(); return; }
		if (ev.target.closest('[data-archives-voix]')) {
			if (_archivesSon.etat) { _archivesRegler(ARCHIVES_VOIX, false); archivesVoixArreter(); }
			else { _archivesRegler(ARCHIVES_VOIX, true); archivesVoixLire({ blanc: true }, d._textes); }
			return;
		}
		if (!ev.target.closest('button, textarea, label') && _blancCourt) _blancCourt();
	});
	d.addEventListener('keydown', ev => { if (/^Arrow/.test(ev.key) && _blancCourt) _blancCourt(); });
	return d;
}

async function blancOuvrir() {
	clearTimeout(_blancMinuteur);
	_blancMinuteur = null;
	const d = _blancScene();
	if (d.open) return;
	d.showModal();
	document.body.classList.add('blanc-ouvert');
	archivesFermer();
	conversationActiver('blanc', d, () => d.querySelectorAll('.bl-choix button'));
	await _blancAppel(null);
}

async function _blancAppel(corps, url) {
	const d = _blancScene(), choix = d.querySelector('.bl-choix');
	choix.querySelectorAll('button').forEach(b => { b.disabled = true; });
	try {
		const res = await fetch(url || 'api/archives/blanc', corps
			? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corps) } : {});
		const data = await res.json();
		if (!res.ok) throw new Error(data.detail || 'Erreur');
		if (data.etape) _blancJouer(data.etape);
		return data;
	} catch (e) {
		// Rien n'est perdu : le serveur garde les réponses, on redemande l'étape.
		choix.classList.remove('bl-attente');
		choix.replaceChildren(_blancBouton('↻ Reprendre', () => _blancAppel(null)));
		return null;
	}
}

function _blancBouton(texte, fn) {
	const b = document.createElement('button');
	b.type = 'button';
	b.textContent = texte;
	b.addEventListener('click', fn);
	return b;
}

function _blancPause(ms, ecourtable) {
	return new Promise(fin => {
		const t = setTimeout(suite, ms);
		function suite() { clearTimeout(t); _blancCourt = null; fin(); }
		if (ecourtable) _blancCourt = suite;
	});
}

async function _blancJouer(etape) {
	const jeton = ++_blancJeton, d = _blancScene();
	const dit = d.querySelector('.bl-dit'), choix = d.querySelector('.bl-choix');
	d.style.setProperty('--voile', blancVoile(etape.n));
	archivesVoixArreter();
	d._textes = etape.dit.map(b => b.t).filter(t => /[\p{L}\p{N}]/u.test(t));
	// Tout est posé d'emblée, invisible : la page ne bouge pas pendant qu'il parle.
	const paras = etape.dit.map(b => { const p = document.createElement('p'); p.textContent = b.t; p.style.visibility = 'hidden'; return p; });
	dit.replaceChildren(...paras);
	const debut = performance.now();
	let fini = 0, quittee = false, repondu = false;
	const surVue = () => { if (document.hidden) quittee = true; };
	document.addEventListener('visibilitychange', surVue);
	const repondre = (corps, silence) => {
		if (repondu) return;
		repondu = true;
		document.removeEventListener('visibilitychange', surVue);
		const t = blancTemps(debut, fini, performance.now(), !silence && _archivesPref(ARCHIVES_MESURE), quittee);
		_blancAppel(Object.assign({ n: etape.n }, t, corps));
	};
	choix.classList.add('bl-attente');
	if (etape.libre) {
		const champ = document.createElement('textarea');
		champ.rows = 2; champ.maxLength = etape.phrase_max;
		champ.setAttribute('aria-label', 'Votre phrase');
		choix.replaceChildren(champ, _blancBouton('Lui donner la feuille', () => repondre({ texte: champ.value })));
	} else choix.replaceChildren(...etape.choix.map((c, i) => _blancBouton(c, () => repondre({ c: i }))));
	conversationNumeroter(choix.querySelectorAll('button'));
	d.querySelector('.bl-scene').scrollTop = 0;
	if (_archivesPref(ARCHIVES_VOIX) && d._textes.length) archivesVoixLire({ blanc: true }, d._textes);
	for (let i = 0; i < paras.length; i++) {
		paras[i].style.visibility = '';
		paras[i].scrollIntoView({ block: 'nearest' });
		await new Promise(fin => conversationReveler(paras[i], etape.dit[i].t, { fin }));
		if (etape.dit[i].pause) await _blancPause(etape.dit[i].pause, etape.dit[i].effet === 'arret');
		if (jeton !== _blancJeton) return;
	}
	fini = performance.now();
	if (etape.fin) { document.removeEventListener('visibilitychange', surVue); await _blancPause(4000); _blancSortir(); return; }
	choix.classList.remove('bl-attente');
	const premier = choix.querySelector('textarea, button');
	if (premier) premier.focus({ preventScroll: true });
	choix.scrollIntoView({ block: 'nearest' });
	const rien = etape.choix.indexOf(BLANC_RIEN);
	if (rien >= 0) setTimeout(() => {
		if (jeton === _blancJeton && !document.hidden && _archivesPref(ARCHIVES_MESURE)) repondre({ c: rien }, true);
	}, BLANC_SILENCE_MS);
}

async function _blancSortir() {
	const data = await _blancAppel({}, 'api/archives/blanc/sortir');
	if (!data) return;
	archivesVoixArreter();
	document.body.classList.remove('blanc-ouvert');
	try { sessionStorage.setItem('telluris.blanc.retour', '1'); } catch (e) { /* ignoré */ }
	window.location.reload();
}

/** À l'ouverture de /play. */
function archivesDemarrer(a) {
	document.addEventListener('click', ev => {
		const b = ev.target.closest && ev.target.closest('[data-archives-livre]');
		if (b) archivesOuvrir(b.dataset.archivesLivre);
	});
	try {
		if (sessionStorage.getItem('telluris.blanc.retour')) {
			sessionStorage.removeItem('telluris.blanc.retour');
			_archivesStyle();
			document.body.classList.add('blanc-retour');
		}
	} catch (e) { /* ignoré */ }
	archivesMaj(a);
}

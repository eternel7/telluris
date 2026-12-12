// ── Attente du serveur : bouton cliqué, barre en haut d'écran, curseur ───────────
// Enveloppe `window.fetch` UNE fois (compose avec session.js et sons.js) : toute requête
// vers la même origine compte comme une attente, sans toucher à son gestionnaire.
//   • le bouton CLIQUÉ qui l'a lancée (même tâche que le clic) refuse tout nouveau clic
//     jusqu'au retour (`aria-busy`), puis pulse après `ATTENTE_DELAI_MS` ;
//   • tant qu'au moins une requête roule depuis `ATTENTE_DELAI_MS`, la barre `#attente-barre`
//     glisse en haut de l'écran et le curseur passe en `progress` (classe `attente-serveur`
//     sur <html>) ; rien ne clignote pour une réponse rapide.
//   • page EN PARTANCE (`beforeunload` : reload, changement de page) : barre tout de suite et
//     TOUT bouton avale le clic jusqu'au déchargement (plafond `ATTENTE_PARTANCE_MAX_MS`).
// Requête SILENCIEUSE (sondage) : en-tête `x-attente: non` — jamais comptée.
//
// ⚠️ Le bouton n'est PAS `disabled` : les gestionnaires qui gèrent déjà le leur (`busy` du
// combat, `_txLigneEnCours` du marchand) gardent la main sur cette propriété. Le refus du
// double clic passe par l'écouteur de clic en capture.
// ⚠️ Aucune taille ne bouge (pulsation d'opacité, barre `position:fixed`) : un sablier
// ajouté au libellé décalerait la barre de slots du combat.
//
// À charger dans le <head>, APRÈS session.js. Verrouillé par dev/test_attente_client.js.

const ATTENTE_DELAI_MS = 250;
// Plafond de la partance : une navigation qui n'a pas abouti (téléchargement, réseau) rend la main.
const ATTENTE_PARTANCE_MAX_MS = 15000;
const ATTENTE_ENTETE = 'x-attente';
const ATTENTE_SELECTEUR = 'button, [role="button"], input[type="submit"], input[type="button"], .btn';

const ATTENTE_CSS = `
#attente-barre { position: fixed; top: 0; left: 0; right: 0; height: 3px; z-index: 2147483000;
	pointer-events: none; overflow: hidden; opacity: 0; transition: opacity .2s; }
#attente-barre::before { content: ""; position: absolute; top: 0; bottom: 0; left: 0; width: 35%;
	background: linear-gradient(90deg, transparent, #e2c58a, #8a651a, transparent);
	animation: attente-glisse 1.1s ease-in-out infinite; }
html.attente-serveur #attente-barre { opacity: 1; }
html.attente-serveur { cursor: progress; }
.attente-envoi { cursor: progress !important; }
.attente-envoi.attente-visible { animation: attente-pulse 1s ease-in-out infinite; }
@keyframes attente-glisse { from { transform: translateX(-100%); } to { transform: translateX(290%); } }
@keyframes attente-pulse { 50% { opacity: .5; } }
@media (prefers-reduced-motion: reduce) {
	#attente-barre::before { animation: none; width: 100%; opacity: .6; }
	.attente-envoi.attente-visible { animation: none; opacity: .6; }
}`;

// `x-attente: non` dans les en-têtes de `init` (objet simple ou `Headers`).
function attenteSilencieuse(init) {
	const h = init && init.headers;
	if (!h) return false;
	let v = null;
	if (typeof h.get === 'function') v = h.get(ATTENTE_ENTETE);
	else for (const k of Object.keys(h)) if (k.toLowerCase() === ATTENTE_ENTETE) v = h[k];
	return String(v || '').toLowerCase() === 'non';
}

function _attenteMemeOrigine(url) {
	try { return new URL(url, window.location.href).origin === window.location.origin; }
	catch (e) { return false; }
}

function installerAttenteApi() {
	if (typeof window === 'undefined' || !window.fetch || window.fetch._attenteApi) return;
	const doc = window.document;
	const origine = window.fetch;
	let enCours = 0;
	let minuteurBarre = null;
	let dernierBouton = null;       // bouton du clic EN COURS de traitement (même tâche)
	const boutons = new Map();      // bouton → { n, minuteur }
	let partance = false;           // page en partance (beforeunload) : cf. plus bas
	let minuteurPartance = null;

	if (doc.head) {
		const style = doc.createElement('style');
		style.textContent = ATTENTE_CSS;
		doc.head.appendChild(style);
	}

	const montrer = () => {
		minuteurBarre = null;
		if (doc.body && !doc.getElementById('attente-barre')) {
			const barre = doc.createElement('div');
			barre.id = 'attente-barre';
			barre.setAttribute('aria-hidden', 'true');
			doc.body.appendChild(barre);
		}
		doc.documentElement.classList.add('attente-serveur');
	};

	const debut = bouton => {
		if (++enCours === 1) minuteurBarre = window.setTimeout(montrer, ATTENTE_DELAI_MS);
		if (!bouton) return;
		let e = boutons.get(bouton);
		if (!e) {
			e = { n: 0, minuteur: null };
			boutons.set(bouton, e);
			bouton.classList.add('attente-envoi');
			bouton.setAttribute('aria-busy', 'true');
			e.minuteur = window.setTimeout(() => bouton.classList.add('attente-visible'), ATTENTE_DELAI_MS);
		}
		e.n++;
	};

	const fin = bouton => {
		if (--enCours === 0) {
			if (minuteurBarre !== null) window.clearTimeout(minuteurBarre);
			minuteurBarre = null;
			if (!partance) doc.documentElement.classList.remove('attente-serveur');
		}
		const e = bouton && boutons.get(bouton);
		if (!e || --e.n > 0) return;
		window.clearTimeout(e.minuteur);
		boutons.delete(bouton);
		bouton.classList.remove('attente-envoi', 'attente-visible');
		bouton.removeAttribute('aria-busy');
	};

	// Page en partance (reload, location.href) : le fetch est fini mais la page suivante se
	// charge encore — sans quoi un clic de plus relancerait l'action (ex. ressortir de la
	// boutique où l'on vient d'entrer). Barre tout de suite, tout bouton avale le clic.
	// Retour par le cache (pageshow persisté) ou navigation qui n'aboutit pas (téléchargement) :
	// la page redevient cliquable.
	const rendre = () => {
		partance = false;
		window.clearTimeout(minuteurPartance);
		if (!enCours) doc.documentElement.classList.remove('attente-serveur');
	};
	if (window.addEventListener) {
		window.addEventListener('beforeunload', () => {
			partance = true;
			montrer();
			window.clearTimeout(minuteurPartance);
			minuteurPartance = window.setTimeout(rendre, ATTENTE_PARTANCE_MAX_MS);
		});
		window.addEventListener('pageshow', ev => { if (ev && ev.persisted) rendre(); });
	}

	// Capture : passe AVANT les `onclick` de la cible. Un bouton en attente avale le clic.
	doc.addEventListener('click', ev => {
		const cible = ev.target && ev.target.closest ? ev.target.closest(ATTENTE_SELECTEUR) : null;
		if (cible && (partance || boutons.has(cible))) {
			ev.preventDefault();
			ev.stopImmediatePropagation();
			return;
		}
		dernierBouton = cible;
		// Les microtâches du gestionnaire passent avant : un `fetch` lancé après des `await`
		// déjà résolus reste rattaché au clic ; un `fetch` après un aller-retour réseau, non.
		if (cible) window.setTimeout(() => { if (dernierBouton === cible) dernierBouton = null; }, 0);
	}, true);

	const enveloppe = function (input, init) {
		const p = origine.apply(this, arguments);
		const url = typeof input === 'string' ? input : (input && input.url) || String(input || '');
		if (!_attenteMemeOrigine(url) || attenteSilencieuse(init)) return p;
		const bouton = dernierBouton;
		debut(bouton);
		const finir = () => fin(bouton);
		p.then(finir, finir);
		return p;
	};
	enveloppe._attenteApi = true;
	window.fetch = enveloppe;
}

installerAttenteApi();

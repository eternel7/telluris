// templates/scripts/cycle.js
// Cycle jour / nuit de Telluris côté client — /play (en-tête : date · ☀/🌙 HH:MM, voile de nuit)
// et /combat (voile de nuit).
//
// Le serveur (`calendrier.cycle_payload`) envoie les PARAMÈTRES du calendrier, jamais une horloge
// propre au joueur : le client refait le calcul de `utils/calendrier.py` sur l'heure réelle,
// commune à tous (aucune requête, aucun fuseau : epoch UTC). Miroir verrouillé par
// dev/test_cycle_client.js contre les valeurs de tests/test_cycle_jour_nuit.py.
//   • HORLOGE RECALÉE : `serveur_s` (epoch du serveur au rendu) donne, à l'installation, l'écart
//     entre l'horloge du PC et celle du serveur (`cycleDecalage`) ; le calcul tourne ensuite sur
//     `Date.now() + écart` — un PC déréglé ne montre plus une autre période que celle que le
//     serveur applique. Les infobulles « à HH:MM (heure locale) » retranchent l'écart. Bloc sans
//     `serveur_s` ⇒ écart nul (comportement d'avant). Le serveur reste SEUL juge des règles.
//   • nuit = `fraction_nuit` du jour, CENTRÉE sur minuit ; jour = [début du jour, début de la nuit[ ;
//   • `forcee` (banc 🧪, personnage de test) impose la période affichée et le voile ;
//   • `exterieur` : le lieu se voile de bleu la nuit (catégories / tags lus au serveur) ;
//   • AUBE et CRÉPUSCULE (/play seulement, option `progressif`) : PUREMENT visuels — le
//     voile bleu monte / descend sur `transition_heures` de part et d'autre de 20:00 / 04:00 et une
//     lueur chaude (rose-or à l'aube, orangée au crépuscule) culmine à la transition. La période
//     des conditions et de l'en-tête reste binaire ; /combat garde le voile tout-ou-rien.
//
// Fonctions PURES en tête (testées), installation ensuite.

const CYCLE_EPS = 1e-6;
const CYCLE_MINUTES_PAR_JOUR = 24 * 60;

function cycleModulo(x, m) {
	return ((x % m) + m) % m;
}

// Écart (s) à AJOUTER à l'horloge locale pour lire celle du serveur : `serveur_s` − `localSec`.
// Bloc sans `serveur_s` (ou illisible) ⇒ 0.
function cycleDecalage(cfg, localSec) {
	const serveur = Number((cfg || {}).serveur_s);
	const local = Number(localSec);
	return (Number.isFinite(serveur) && serveur > 0 && Number.isFinite(local)) ? serveur - local : 0;
}

// État du cycle à l'instant `nowSec` (secondes epoch) : {jourAbs, heure « HH:MM », periode,
// changementSec (instant réel du prochain changement de période), jour, mois (dès 1)}.
function cycleEtat(nowSec, cfg) {
	const spj = Number(cfg.secondes_par_jour);
	const ecart = Number(nowSec) - Number(cfg.origine);
	const pos = cycleModulo(ecart, spj);
	const demi = spj * Number(cfg.fraction_nuit) / 2;
	const debutJour = demi, debutNuit = spj - demi;
	const periode = (debutJour - CYCLE_EPS <= pos && pos < debutNuit - CYCLE_EPS) ? 'jour' : 'nuit';
	let prochain;
	if (periode === 'jour') prochain = debutNuit;
	else if (pos < debutJour - CYCLE_EPS) prochain = debutJour;
	else prochain = spj + debutJour;
	let minutes = Math.floor(pos * CYCLE_MINUTES_PAR_JOUR / spj + CYCLE_EPS);
	minutes = Math.min(CYCLE_MINUTES_PAR_JOUR - 1, Math.max(0, minutes));
	const heure = String(Math.floor(minutes / 60)).padStart(2, '0') + ':' + String(minutes % 60).padStart(2, '0');
	const jourAbs = Math.floor(ecart / spj);
	const jourAn = cycleModulo(jourAbs, 360);
	return {
		jourAbs, heure, periode,
		changementSec: Number(nowSec) + (prochain - pos),
		jourSuivantSec: Number(cfg.origine) + (jourAbs + 1) * spj,
		mois: Math.floor(jourAn / 30) + 1,
		jour: jourAn % 30 + 1,
	};
}

// « 1er juin », « 14 juin » — même règle que `calendrier.libelle_date`.
function cycleLibelleDate(etat, moisNoms) {
	const noms = moisNoms || [];
	return (etat.jour === 1 ? '1er' : String(etat.jour)) + ' ' + (noms[(etat.mois - 1) % 12] || '');
}

// Période affichée : celle du banc 🧪 si elle est forcée, sinon celle du monde.
function cyclePeriodeAffichee(etat, cfg) {
	return (cfg.forcee === 'jour' || cfg.forcee === 'nuit') ? cfg.forcee : etat.periode;
}

// `sans_icone` (lieu tagué `interieur`) : l'heure seule, sans ☀ / 🌙 / 🌅 / 🌇.
function cycleTexteHeure(etat, cfg, amb) {
	if (cfg.sans_icone) return etat.heure;
	const periode = cyclePeriodeAffichee(etat, cfg);
	return (amb ? cycleIcone(amb, periode) : (periode === 'nuit' ? '🌙' : '☀')) + ' ' + etat.heure;
}

// Le voile bleuté : lieu à ciel ouvert ET nuit (affichée).
function cycleVoile(etat, cfg) {
	return !!cfg.exterieur && cyclePeriodeAffichee(etat, cfg) === 'nuit';
}

// Ambiance visuelle à l'instant `nowSec` : {phase: jour|aube|crepuscule|nuit, nuit: 0..1 (opacité
// du voile bleu), chaud: 0..1 (lueur de l'aube / du crépuscule)}. Période forcée (banc 🧪) : plein
// jour ou pleine nuit, sans lueur.
function cycleAmbiance(nowSec, cfg) {
	if (cfg.forcee === 'jour' || cfg.forcee === 'nuit') {
		return { phase: cfg.forcee, nuit: cfg.forcee === 'nuit' ? 1 : 0, chaud: 0 };
	}
	const spj = Number(cfg.secondes_par_jour);
	const h = cycleModulo(Number(nowSec) - Number(cfg.origine), spj) * 24 / spj;
	const f = Number(cfg.fraction_nuit);
	const debutJour = 24 * f / 2, debutNuit = 24 - debutJour;
	// Fenêtre bornée : elle ne déborde jamais sur la moitié du jour ou de la nuit.
	const w = Math.max(0, Math.min(Number(cfg.transition_heures) || 0, debutJour, (debutNuit - debutJour) / 2));
	const dans = centre => {
		if (!(w > 0)) return null;
		const d = cycleModulo(h - centre + 12, 24) - 12;          // écart signé à la transition
		return (d >= -w && d < w) ? (d + w) / (2 * w) : null;     // 0 → 1 à travers la fenêtre
	};
	const tc = dans(debutNuit);
	if (tc !== null) return { phase: 'crepuscule', nuit: tc, chaud: Math.sin(Math.PI * tc) };
	const ta = dans(debutJour);
	if (ta !== null) return { phase: 'aube', nuit: 1 - ta, chaud: Math.sin(Math.PI * ta) };
	const p = cycleEtat(nowSec, cfg).periode;
	return { phase: p, nuit: p === 'nuit' ? 1 : 0, chaud: 0 };
}

// Icône de l'en-tête : 🌅 à l'aube, 🌇 au crépuscule (forme seule : la période reste binaire).
function cycleIcone(amb, periode) {
	if (amb && amb.phase === 'aube') return '🌅';
	if (amb && amb.phase === 'crepuscule') return '🌇';
	return periode === 'nuit' ? '🌙' : '☀';
}

// « 21:40 » — heure LOCALE du navigateur d'un instant epoch (infobulles).
function cycleHeureLocale(sec) {
	const d = new Date(sec * 1000);
	return String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0');
}

// `decalage` : écart serveur − PC (`cycleDecalage`) ; l'instant, en heure du serveur, est ramené
// sur l'horloge du PC avant d'être dit en heure locale.
function cycleTitre(etat, cfg, decalage) {
	if (cfg.forcee === 'jour' || cfg.forcee === 'nuit') return 'Période imposée par le banc de test : ' + cfg.forcee;
	return (etat.periode === 'jour' ? 'La nuit tombe à ' : 'Le jour se lève à ')
		+ cycleHeureLocale(etat.changementSec - (Number(decalage) || 0)) + ' (heure locale)';
}

// ── Installation ────────────────────────────────────────────────────────────

// `el` : {heure, date, dateLibelle, voile, ciel, progressif, racine, surPeriode} (chacun facultatif).
// `racine` reçoit la classe `cycle-nuit` pendant la nuit AFFICHÉE ; `surPeriode(periode)` est appelé
// au premier rendu puis à chaque changement de période (marqueurs des boutiques fermées). `progressif` (/play) :
// icône 🌅/🌇, voile PROGRESSIF et lueur d'aube / de crépuscule (`ciel`) ; sinon (/combat) : voile
// tout-ou-rien (classe `nuit`).
// Rafraîchi toutes les 5 s, sans requête ; chaque nœud n'est réécrit que si son contenu CHANGE
// (rendu stable, Convention §17) — opacités arrondies au centième.
function installerCycle(cfg, el) {
	if (!cfg || !(Number(cfg.secondes_par_jour) > 0)) return null;
	const e = el || {};
	const ecrire = (noeud, prop, val) => { if (noeud && noeud[prop] !== val) noeud[prop] = val; };
	let periodeVue = null;
	// Recalage sur le serveur, mesuré UNE fois : le bloc vient du rendu de la page.
	const decalage = cycleDecalage(cfg, Date.now() / 1000);
	const maj = () => {
		const maintenant = Date.now() / 1000 + decalage;
		const etat = cycleEtat(maintenant, cfg);
		const amb = e.progressif ? cycleAmbiance(maintenant, cfg) : null;
		const periode = cyclePeriodeAffichee(etat, cfg);
		if (periode !== periodeVue) {
			periodeVue = periode;
			if (e.racine) e.racine.classList.toggle('cycle-nuit', periode === 'nuit');
			if (typeof e.surPeriode === 'function') e.surPeriode(periode);
		}
		ecrire(e.heure, 'textContent', cycleTexteHeure(etat, cfg, amb));
		ecrire(e.heure, 'title', cycleTitre(etat, cfg, decalage));
		ecrire(e.dateLibelle, 'textContent', cycleLibelleDate(etat, cfg.mois));
		if (e.date) {
			ecrire(e.date.dataset, 'jourSuivant', String(Math.floor(etat.jourSuivantSec)));
			ecrire(e.date, 'title', 'Jour suivant à ' + cycleHeureLocale(etat.jourSuivantSec - decalage));
		}
		if (amb) {
			const voile = cfg.exterieur ? Math.round(amb.nuit * 100) / 100 : 0;
			const chaud = cfg.exterieur ? Math.round(amb.chaud * 100) / 100 : 0;
			if (e.voile) ecrire(e.voile.style, 'opacity', String(voile));
			if (e.ciel) ecrire(e.ciel.style, 'opacity', String(chaud));
			const classe = amb.phase === 'aube' ? 'aube' : 'crepuscule';   // teinte gardée hors fenêtre
			if (e.ciel && chaud > 0 && !e.ciel.classList.contains(classe)) {
				e.ciel.classList.remove('aube', 'crepuscule');
				e.ciel.classList.add(classe);
			}
		} else if (e.voile) {
			const v = cycleVoile(etat, cfg);
			if (e.voile.classList.contains('nuit') !== v) e.voile.classList.toggle('nuit', v);
		}
	};
	// Premier rendu SANS fondu : la page s'ouvre sur l'ambiance du moment, pas sur un lever de rideau.
	const couches = [e.voile, e.ciel].filter(Boolean);
	couches.forEach(c => { c.style.transition = 'none'; });
	maj();
	if (couches.length) {
		void couches[0].offsetWidth;   // applique l'état initial avant de rendre le fondu
		couches.forEach(c => { c.style.transition = ''; });
	}
	return setInterval(maj, 5000);
}

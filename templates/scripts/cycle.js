// templates/scripts/cycle.js
// Cycle jour / nuit de Telluris côté client — /play (en-tête : date · ☀/🌙 HH:MM, voile de nuit)
// et /combat (voile de nuit).
//
// Le serveur (`calendrier.cycle_payload`) envoie les PARAMÈTRES du calendrier, jamais une horloge
// propre au joueur : le client refait le calcul de `utils/calendrier.py` sur l'heure réelle,
// commune à tous (aucune requête, aucun fuseau : epoch UTC). Miroir verrouillé par
// dev/test_cycle_client.js contre les valeurs de tests/test_cycle_jour_nuit.py.
//   • nuit = `fraction_nuit` du jour, CENTRÉE sur minuit ; jour = [début du jour, début de la nuit[ ;
//   • `forcee` (banc 🧪, personnage de test) impose la période affichée et le voile ;
//   • `exterieur` : le lieu se voile de bleu la nuit (catégories / tags lus au serveur).
//
// Fonctions PURES en tête (testées), installation ensuite.

const CYCLE_EPS = 1e-6;
const CYCLE_MINUTES_PAR_JOUR = 24 * 60;

function cycleModulo(x, m) {
	return ((x % m) + m) % m;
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

function cycleTexteHeure(etat, cfg) {
	return (cyclePeriodeAffichee(etat, cfg) === 'nuit' ? '🌙 ' : '☀ ') + etat.heure;
}

// Le voile bleuté : lieu à ciel ouvert ET nuit (affichée).
function cycleVoile(etat, cfg) {
	return !!cfg.exterieur && cyclePeriodeAffichee(etat, cfg) === 'nuit';
}

// « 21:40 » — heure LOCALE du navigateur d'un instant epoch (infobulles).
function cycleHeureLocale(sec) {
	const d = new Date(sec * 1000);
	return String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0');
}

function cycleTitre(etat, cfg) {
	if (cfg.forcee === 'jour' || cfg.forcee === 'nuit') return 'Période imposée par le banc de test : ' + cfg.forcee;
	return (etat.periode === 'jour' ? 'La nuit tombe à ' : 'Le jour se lève à ') + cycleHeureLocale(etat.changementSec)
		+ ' (heure locale)';
}

// ── Installation ────────────────────────────────────────────────────────────

// `el` : {heure, date, dateLibelle, voile} (chacun facultatif). Rafraîchi toutes les 5 s, sans
// requête ; chaque nœud n'est réécrit que si son contenu CHANGE (rendu stable, Convention §17).
function installerCycle(cfg, el) {
	if (!cfg || !(Number(cfg.secondes_par_jour) > 0)) return null;
	const e = el || {};
	const ecrire = (noeud, prop, val) => { if (noeud && noeud[prop] !== val) noeud[prop] = val; };
	const maj = () => {
		const etat = cycleEtat(Date.now() / 1000, cfg);
		ecrire(e.heure, 'textContent', cycleTexteHeure(etat, cfg));
		ecrire(e.heure, 'title', cycleTitre(etat, cfg));
		ecrire(e.dateLibelle, 'textContent', cycleLibelleDate(etat, cfg.mois));
		if (e.date) {
			ecrire(e.date.dataset, 'jourSuivant', String(Math.floor(etat.jourSuivantSec)));
			ecrire(e.date, 'title', 'Jour suivant à ' + cycleHeureLocale(etat.jourSuivantSec));
		}
		if (e.voile) {
			const v = cycleVoile(etat, cfg);
			if (e.voile.classList.contains('nuit') !== v) e.voile.classList.toggle('nuit', v);
		}
	};
	maj();
	return setInterval(maj, 5000);
}

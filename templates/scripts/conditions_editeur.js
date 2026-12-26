// templates/scripts/conditions_editeur.js — CONSTRUCTEUR DE CONDITIONS à menus, commun au formulaire de lieu
// (présence d'un PNJ, part-lieux-js.html) et à /admin/dialogues (condition d'un choix).
//
// Une LISTE de clauses d'une clé, en ET ; `ou` porte une sous-liste. Le vocabulaire (`acces.vocabulaire_conditions` :
// cles, sous_filtres, rangs, paliers, textes ; `flags` en plus dans un dialogue) est SERVI, jamais recopié ici.
// Rendu et gestes seulement : la page garde l'état, délègue ses événements, et redessine quand on le lui dit.
// Styles : part-conditions-css.html. Harnais : dev/test_lieu_form_client.js, dev/test_dialogues_client.js.

// Ce que dit chaque clé, pour qui lit le constructeur. Une clé servie sans aide reste
// utilisable : seule l'aide manque.
const NL_AIDE_CONDITIONS = {
	quete_active: 'une quête en cours correspond',
	quete_reussie: 'une quête nommée a été menée à bien',
	quete_echouee: 'une quête nommée a échoué, jamais réussie depuis',
	quete_retard: 'une quête nommée a été menée à bien après son échéance',
	quete_reussie_cite: 'une quête donnée dans cette cité a été menée à bien',
	item: 'le groupe possède cet objet (sacs, équipement, contenants)',
	caract_min: 'caractéristique brute minimale',
	relation_min: 'relation minimale avec l’un de ces lieux',
	rang_min: 'rang de guilde minimal dans une cité',
	renom_min: 'palier de renom minimal dans une cité (somme des cotes)',
	combat_gagne: 'combat remporté dans cette salle',
	lieu_visite: 'lieu déjà visité',
	gardien_a_son_poste: 'le gardien de cette salle tient son poste',
	enigme_resolue: 'énigme résolue',
	event: 'fête ou événement en cours (ou dans N jours)',
	periode: 'jour ou nuit de Telluris',
	intro_raison: 'raison choisie à l’introduction',
	commission_donjon: 'commission d’éradication en cours pour ce donjon',
	marque_dialogue: 'réputation unique déjà versée par un dialogue (sa clé)',
	offre: 'offre que ce PNJ tient maintenant',
	passages: 'nombre d’entrées dans un lieu, bornes incluses',
	ou: 'au moins une des clauses tient',
};

// Conditions qui nomment une quête : une LISTE de filtres y vaut un ET (`pnj._quete_nommee_ok`).
const COND_QUETES = ['quete_active', 'quete_reussie', 'quete_echouee', 'quete_retard'];

// Forme de la valeur d'une clé : 'ou' | 'periode' | 'texte' | 'flag' | 'filtre' ; '' = clé inconnue.
function condForme(cle, vocab) {
	const v = vocab || {};
	if ((v.flags || []).indexOf(cle) !== -1) return 'flag';
	if ((v.cles || []).indexOf(cle) === -1) return '';
	if (cle === 'ou' || cle === 'periode') return cle;
	return Object.prototype.hasOwnProperty.call(v.textes || {}, cle) ? 'texte' : 'filtre';
}

function condValeurNeuve(cle, vocab) {
	return { ou: [], periode: 'jour', texte: '', flag: true }[condForme(cle, vocab)] ?? {};
}


function _genreSousFiltre(sous) {
	if (sous === 'attendu' || sous === 'objectif_atteint') return 'bool';
	if (sous === 'types' || sous === 'lieux') return 'liste';
	// `caract_min` : ses sous-filtres sont les caractéristiques elles-mêmes.
	if (['min', 'max', 'seuil', 'dans_jours'].includes(sous) || /^[A-Z][a-z]{0,2}$/.test(sous)) return 'entier';
	return 'texte';
}

// Valeur du doc → texte du widget.
function _brutDepuisValeur(valeur, genre) {
	if (valeur === undefined || valeur === null) return '';
	if (genre === 'bool') return valeur === true ? 'true' : (valeur === false ? 'false' : '');
	if (genre === 'liste') return Array.isArray(valeur) ? valeur.join(', ') : '';
	return String(valeur);
}

// Texte du widget → valeur du doc. `undefined` = SUPPRIMER la clé : un filtre vide n'est
// jamais écrit (`types: []` refuse tout, ce n'est pas l'absence de filtre).
function _valeurDepuisBrut(brut, genre) {
	const s = String(brut == null ? '' : brut).trim();
	if (genre === 'bool') return s === 'true' ? true : (s === 'false' ? false : undefined);
	if (genre === 'liste') {
		const l = s.split(',').map(x => x.trim()).filter(Boolean);
		return l.length ? l : undefined;
	}
	// Un entier seulement : le moteur refuse toute autre borne (fail-closed).
	if (genre === 'entier') return /^-?\d+$/.test(s) ? parseInt(s, 10) : undefined;
	return s ? s : undefined;
}

// La clause s'affiche-t-elle en constructeur SANS rien perdre ? Une seule clé, connue ; un
// filtre objet dont chaque sous-filtre est connu et fait l'aller-retour à l'identique par son
// widget ; pour `ou`, des sous-clauses elles-mêmes représentables. Sinon elle reste une carte
// JSON, rendue telle quelle — jamais « corrigée » en silence.
// Un `ou` VIDE s'affiche (c'est l'état d'un `ou` qu'on vient de choisir) : c'est
// `_clausesFautives` qui refuse de l'écrire.
function _clauseRepresentable(clause, vocab) {
	if (!clause || typeof clause !== 'object' || Array.isArray(clause)) return false;
	const cles = Object.keys(clause);
	if (cles.length !== 1) return false;
	const cle = cles[0];
	if (!condForme(cle, vocab)) return false;
	const filtre = clause[cle];
	const forme = condForme(cle, vocab);
	if (forme === 'ou') return Array.isArray(filtre) && filtre.every(c => _clauseRepresentable(c, vocab));
	if (forme === 'flag') return typeof filtre === 'boolean';
	if (forme === 'periode' || forme === 'texte') return typeof filtre === 'string' && filtre === filtre.trim();
	if (!filtre || typeof filtre !== 'object' || Array.isArray(filtre)) return false;
	const connus = ((vocab.sous_filtres || {})[cle]) || [];
	return Object.keys(filtre).every(sous => {
		if (connus.indexOf(sous) === -1) return false;
		const genre = _genreSousFiltre(sous);
		const v = filtre[sous];
		if (genre === 'bool' && typeof v !== 'boolean') return false;
		if (genre === 'liste' && !(Array.isArray(v) && v.every(x => typeof x === 'string'))) return false;
		if (genre === 'texte' && typeof v !== 'string') return false;
		if (genre === 'entier' && !Number.isInteger(v)) return false;
		return JSON.stringify(_valeurDepuisBrut(_brutDepuisValeur(v, genre), genre)) === JSON.stringify(v);
	});
}

// Ce qui empêche d'écrire une liste de clauses, en clair — vide si rien. On n'y refuse que ce
// que le moteur (`acces._clause_remplie`) rendrait FAUX POUR TOUJOURS, donc un PNJ ou
// un choix qui ne se montre jamais : une clause à plusieurs clés, un `ou` sans sous-clause, un filtre vide (privé
// de sa cible). Seul `quete_active: {}` a un sens : « une quête quelconque en cours ».
function _clausesFautives(conditions, prefixe) {
	const out = [];
	(conditions || []).forEach((c, i) => {
		const ici = (prefixe ? prefixe + ' › ' : '') + 'clause ' + (i + 1);
		if (!c || typeof c !== 'object' || Array.isArray(c)) { out.push(`${ici} : ce n'est pas un objet`); return; }
		const cles = Object.keys(c);
		if (cles.length !== 1) { out.push(`${ici} : une clause porte exactement une clé (${cles.length})`); return; }
		const cle = cles[0], f = c[cle];
		if (cle === 'ou') {
			if (!Array.isArray(f) || !f.length) out.push(`${ici} : « ou » sans sous-clause, toujours faux`);
			else _clausesFautives(f, ici + ' (ou)').forEach(m => out.push(m));
		} else if (f === '') {
			out.push(`${ici} : « ${cle} » sans valeur`);
		} else if (cle !== 'quete_active' && f && typeof f === 'object' && !Array.isArray(f)
				&& !Object.keys(f).length) {
			out.push(`${ici} : « ${cle} » sans aucun filtre rempli`);
		} else if (cle === 'passages' && f && typeof f === 'object'
				&& !('min' in f) && !('max' in f)) {
			out.push(`${ici} : « passages » sans borne min ni max, toujours faux`);
		}
	});
	return out;
}

// ── Condition d'un CHOIX (un objet, une clé par condition) ↔ liste de clauses ──

function condEnClauses(condition) {
	return Object.entries(condition || {}).flatMap(([cle, f]) =>
		(COND_QUETES.indexOf(cle) !== -1 && Array.isArray(f) && f.length ? f : [f])
			.map(x => ({ [cle]: JSON.parse(JSON.stringify(x)) })));
}

// `{condition, erreur}` : deux clauses de même clé ne tiennent dans un objet que pour une quête nommée (liste) ;
// ailleurs, on le DIT au lieu d'en perdre une.
function condDepuisClauses(clauses) {
	const condition = {}, vues = {};
	for (const clause of clauses || []) {
		for (const [cle, f] of Object.entries(clause)) {
			vues[cle] = (vues[cle] || 0) + 1;
			if (vues[cle] === 1) condition[cle] = f;
			else if (COND_QUETES.indexOf(cle) !== -1) condition[cle] = [].concat(condition[cle], f);
			else return { condition: null, erreur: `« ${cle} » ne peut figurer qu'une fois dans un choix` };
		}
	}
	return { condition: condition, erreur: '' };
}

// ── Rendu ──
// `o` = {attrs (posés sur chaque élément actif), vocab, datalists {sous: id}, erreurs {chemin: message}}.
// `chemin` : "" = la racine, "0/ou" = la sous-liste de la 1re clause, "0/ou/2" = sa 3e clause.

function condClausesHtml(clauses, o, chemin = '', liant = 'ET') {
	const items = (clauses || []).map((c, i) =>
		_condClauseHtml(c, o, chemin ? `${chemin}/${i}` : String(i), i ? liant : (chemin ? '' : 'SI'))).join('');
	return `<div class="nlp-clauses">${items}`
		+ `<button type="button" class="btn btn-inline mini nlp-mini" data-act="ajouter-clause" ${o.attrs} data-chemin="${chemin}">`
		+ `+ clause${chemin ? ' (ou)' : ''}</button></div>`;
}

function _condOptions(valeurs, choisie) {
	return valeurs.map(v => `<option value="${escapeHtml(v)}"${v === choisie ? ' selected' : ''}>${escapeHtml(v)}</option>`).join('');
}

function _condClauseHtml(c, o, chemin, liant) {
	const attrs = `${o.attrs} data-chemin="${chemin}"`;
	const retirer = `<button type="button" class="nlp-x" data-act="retirer-clause" ${attrs} title="Retirer cette clause">✕</button>`;
	if (!_clauseRepresentable(c, o.vocab)) {
		return `<div class="nlp-clause nlp-clause-json">
			<div class="nlp-clause-tete"><span class="nlp-liant">${liant}</span>
				<span class="nlp-aide">hors constructeur — conservée telle quelle, modifiable en JSON</span>${retirer}</div>
			<textarea class="nlp-json" rows="3" data-json-clause="1" ${attrs}>${escapeHtml(JSON.stringify(c, null, 2))}</textarea>
			<div class="la-warn" data-err-clause="${chemin}" ${o.attrs}>${escapeHtml((o.erreurs || {})[chemin] || '')}</div>
		</div>`;
	}
	const cle = Object.keys(c)[0], valeur = c[cle], forme = condForme(cle, o.vocab);
	const flags = o.vocab.flags || [];
	const options = _condOptions(o.vocab.cles, cle)
		+ (flags.length ? `<optgroup label="États du dialogue">${_condOptions(flags, cle)}</optgroup>` : '');
	const champ = (libelle, html) => `<div class="nlp-sousfiltres"><label class="nlp-sf"><span>${libelle}</span>${html}</label></div>`;
	let corps;
	if (forme === 'ou') {
		corps = condClausesHtml(valeur, o, `${chemin}/ou`, 'OU');
	} else if (forme === 'periode') {
		corps = champ('période', `<select data-valeur="1" ${attrs}>${_condOptions(['jour', 'nuit'], valeur)}</select>`);
	} else if (forme === 'flag') {
		corps = champ('attendu', `<select data-valeur="1" ${attrs}>${_condOptions(['true', 'false'], String(valeur))}</select>`);
	} else if (forme === 'texte') {
		const prefixe = (o.vocab.textes || {})[cle];
		corps = champ('valeur', `<input type="text" data-valeur="1" ${attrs} value="${escapeHtml(valeur)}"`
			+ `${prefixe ? ` placeholder="${escapeHtml(prefixe)}…"` : ''}>`);
	} else {
		const connus = (o.vocab.sous_filtres || {})[cle] || [];
		// Les sous-filtres présents dans l'ORDRE DU DOC, puis les autres : rien n'est réordonné.
		const ordre = Object.keys(valeur).concat(connus.filter(s => !(s in valeur)));
		corps = `<div class="nlp-sousfiltres">${ordre.map(s => _condSousFiltreHtml(valeur[s], s, o, attrs)).join('')}</div>`;
	}
	return `<div class="nlp-clause">
		<div class="nlp-clause-tete"><span class="nlp-liant">${liant}</span>
			<select data-cle-clause="1" ${attrs}>${options}</select>
			<span class="nlp-aide">${escapeHtml(NL_AIDE_CONDITIONS[cle] || '')}</span>${retirer}</div>
		${corps}
	</div>`;
}

function _condSousFiltreHtml(valeur, sous, o, attrsClause) {
	const genre = _genreSousFiltre(sous);
	const brut = _brutDepuisValeur(valeur, genre);
	const attrs = `data-sous="${escapeHtml(sous)}" ${attrsClause}`;
	let champ;
	if (genre === 'bool') {
		champ = `<select ${attrs}><option value="">—</option>`
			+ `<option value="true"${brut === 'true' ? ' selected' : ''}>vrai</option>`
			+ `<option value="false"${brut === 'false' ? ' selected' : ''}>faux</option></select>`;
	} else if (sous === 'rang' || sous === 'palier') {
		const rangs = ((sous === 'rang' ? o.vocab.rangs : o.vocab.paliers) || []).slice();
		if (brut && rangs.indexOf(brut) === -1) rangs.push(brut);
		champ = `<select ${attrs}><option value="">—</option>${_condOptions(rangs, brut)}</select>`;
	} else {
		const dl = (o.datalists || {})[sous];
		champ = `<input type="text" ${attrs} value="${escapeHtml(brut)}"${dl ? ` list="${dl}"` : ''}`
			+ `${genre === 'liste' ? ' placeholder="séparés par des virgules"' : ''}>`;
	}
	const note = sous === 'attendu' ? ' <i>faux = la négation</i>' : '';
	return `<label class="nlp-sf"><span>${escapeHtml(sous)}${note}</span>${champ}</label>`;
}

// ── Gestes : la liste reçue est mutée en place ──

function _condListe(clauses, chemin) {
	const segs = chemin ? String(chemin).split('/') : [];
	for (let k = 0; k < segs.length; k += 2) clauses = clauses[parseInt(segs[k], 10)].ou;
	return clauses;
}

// Une clause : la liste qui la porte et son indice.
function _condA(clauses, chemin) {
	const segs = String(chemin).split('/');
	return { liste: _condListe(clauses, segs.slice(0, -1).join('/')), index: parseInt(segs[segs.length - 1], 10) };
}

function condGeste(clauses, act, chemin, vocab) {
	if (act === 'ajouter-clause') {
		const cle = vocab.cles.indexOf('quete_active') !== -1 ? 'quete_active' : (vocab.cles[0] || 'quete_active');
		_condListe(clauses, chemin).push({ [cle]: condValeurNeuve(cle, vocab) });
	} else {
		const { liste, index } = _condA(clauses, chemin);
		liste.splice(index, 1);
	}
}

// Une saisie dans un champ du constructeur. `erreurs` {chemin: message} suit les cartes JSON illisibles.
// → faut-il redessiner ? (la FORME de la carte n'a changé que si la clé a changé ; jamais sous la frappe)
function condSaisie(clauses, el, vocab, erreurs) {
	const d = el.dataset;
	const { liste, index } = _condA(clauses, d.chemin);
	if (d.cleClause) {
		liste[index] = { [el.value]: condValeurNeuve(el.value, vocab) };
		Object.keys(erreurs).forEach(k => delete erreurs[k]);
		return true;
	}
	if (d.jsonClause) {
		try {
			const v = JSON.parse(el.value);
			if (!v || typeof v !== 'object' || Array.isArray(v)) throw new Error('une clause est un objet');
			liste[index] = v;
			delete erreurs[d.chemin];
		} catch (e) {
			erreurs[d.chemin] = e.message;
		}
		return false;
	}
	const cle = Object.keys(liste[index])[0];
	if (d.valeur) {
		liste[index][cle] = condForme(cle, vocab) === 'flag' ? el.value === 'true' : el.value.trim();
		return false;
	}
	const v = _valeurDepuisBrut(el.value, _genreSousFiltre(d.sous));
	if (v === undefined) delete liste[index][cle][d.sous]; else liste[index][cle][d.sous] = v;
	return false;
}

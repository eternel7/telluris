// templates/scripts/murs.js
//
// MURS dressés : quelle image de la planche montrer, et où (combat_telluris.html).
// Pur : aucun DOM, aucune globale. Format des planches : utils/murs_visuels.py, dont le
// catalogue arrive tel quel (`MURS_VISUELS`). Harnais : dev/test_murs_client.js.

const MUR_HAUTEUR = 1.25;   // un pan fait une case de large, une case un quart de haut

// Habillage d'un segment, ou null : mur sans planche, ou combat commencé avant elles.
function visuelMur(cat, seg) {
	const v = seg && cat && cat.visuels && Object.prototype.hasOwnProperty.call(cat.visuels, seg.visuel)
		? cat.visuels[seg.visuel] : null;
	return v && (!v.anneau || Array.isArray(seg.cadre)) ? v : null;
}

// Colonne à montrer. `age` = ms depuis le début de la phase ; `horloge` = heure COMMUNE des
// boucles (tous les pans d'un mur battent ensemble). -1 : la chute est finie.
function colonneMur(cat, v, phase, age, horloge) {
	if (phase === 'chute') {
		const i = Math.floor(Math.max(0, age) / (cat.chute_ms / cat.chute));
		return i >= cat.chute ? -1 : cat.montee + v.tenue + i;
	}
	if (phase === 'montee') {
		const i = Math.floor(Math.max(0, age) / (cat.montee_ms / cat.montee));
		if (i < cat.montee) return i;
	}
	return cat.montee + Math.floor(horloge / v.cadence) % v.tenue;
}

// Variante (ligne) d'une case : fixe pour une case donnée, différente de ses voisines.
function varianteMur(v, x, y) {
	return (((x + y) % v.variantes) + v.variantes) % v.variantes;
}

// Fond CSS d'un pan, en multiples de `--step`. Un `anneau` étale sa frame sur toute la
// ceinture (`cadre` = [x, y, l, h]) : chaque case n'en découpe que sa part.
function fondMur(cat, v, seg, colonne) {
	const colonnes = cat.montee + v.tenue + cat.chute;
	const l = v.anneau ? seg.cadre[2] : 1;
	const h = v.anneau ? seg.cadre[3] : MUR_HAUTEUR;
	const ox = v.anneau ? seg.pos.x - seg.cadre[0] : 0;
	const oy = v.anneau ? seg.pos.y - seg.cadre[1] : varianteMur(v, seg.pos.x, seg.pos.y) * h;
	return {
		hauteur: v.anneau ? 1 : MUR_HAUTEUR,
		taille: [l * colonnes, h * v.variantes],
		position: [-(colonne * l + ox), -oy],
	};
}

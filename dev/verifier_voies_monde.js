// dev/verifier_voies_monde.js
//
// Analyse des VOIES DU MONDE (templates/scripts/voies_monde.js — le MÊME code que l'outil 🛤️ de
// /admin/cartes-monde) sur l'entrée projetée par `superposition_monde.donnees_voies`.
//
//   node dev/verifier_voies_monde.js entree.json [--avec-portails] > sortie.json
//
// sortie : { cartes, liens, composantes, cases, principales, trous: [{carte, region, taille,
//            statut, centre, sorties, entrees}], anomalies, lieux_hors: [{lieu, statut}] }
// Appelé par dev/verifier_voies_monde.py.

const fs = require('fs');
const path = require('path');
const vm = require('vm');

const SCRIPTS = path.join(__dirname, '..', 'templates', 'scripts');
for (const f of ['nav.js', 'deplacement.js', 'voies.js', 'voies_monde.js']) {
	const p = path.join(SCRIPTS, f);
	vm.runInThisContext(fs.readFileSync(p, 'utf8'), { filename: p });
}

const entree = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const monde = mondeConstruire(entree, { ecartes: process.argv.includes('--avec-portails') ? [] : MONDE_TYPES_ECARTES });
const a = monde.analyse;
process.stdout.write(JSON.stringify({
	cartes: monde.cartes.length,
	liens: monde.liensComptes,
	composantes: a.composantes,
	cases: a.casesTotales,
	principales: a.casesPrincipales,
	trous: a.trous.map(s => ({ carte: s.carte.id, region: s.region, taille: s.taille, statut: s.statut, nature: s.nature,
		centre: mondeCentreRegion(s.carte, s.region), sorties: s.sorties, entrees: s.entrees })),
	anomalies: monde.anomalies,
	lieux_hors: a.lieuxHorsPrincipale.map(s => ({ lieu: s.lieu, statut: s.statut })),
}));

// dev/test_proprietes_client.js
//
// Tests d'EXÉCUTION du JavaScript du panneau 🏠 PROPRIÉTÉS (templates/play_town_telluris.html).
//
//   node dev/test_proprietes_client.js     # sort en code 1 au premier échec
//
// POURQUOI : le panneau rend en `innerHTML` des chaînes venues de trois sources — le catalogue
// d'admin (`rules:proprietes`), des noms TIRÉS (personnel) et des noms SAISIS (propriétaire,
// compagnons). Classes de bug hors de portée de pytest :
//
//   1. Une chaîne non échappée (`<script>` dans un nom de compagnon ou de propriétaire).
//   2. Les sections confondues : le cahier des charges exige de distinguer type, capacités,
//      aménagements installés / disponibles, PNJ présents et activités.
//   3. Un visiteur à qui l'on montre les boutons de gestion (vendre, installer, engager).
//
// MÉTHODE : identique à dev/test_guilde_client.js — extraction par nom, `runInThisContext`,
// `document` réduit à un `getElementById` qui capture l'`innerHTML` écrit.
//
// HORS DE PORTÉE (CLAUDE.md §15, à vérifier en jeu) : les appels réseau, l'ouverture du
// panneau et Échap.

const path = require('path');
const assert = require('assert');
require('./_echapper');
const vm = require('vm');

const TEMPLATE = path.join(__dirname, '..', 'templates', 'play_town_telluris.html');
const { lireAvecIncludes, scriptsInline } = require('./_template_js');
const js = scriptsInline(lireAvecIncludes(TEMPLATE));
assert.ok(js, 'aucun bloc <script> trouvé dans ' + TEMPLATE);

function extraire(nom) {
	const debut = js.indexOf('function ' + nom + '(');
	assert.ok(debut >= 0, 'fonction ' + nom + ' introuvable dans le template');
	let prof = 0;
	for (let j = js.indexOf('{', debut); j < js.length; j++) {
		if (js[j] === '{') prof++;
		else if (js[j] === '}' && --prof === 0) return js.slice(debut, j + 1);
	}
	throw new Error('accolades déséquilibrées dans ' + nom);
}

function extraireConst(nom) {
	const m = new RegExp('^\\s*const ' + nom + ' = .*$', 'm').exec(js);
	assert.ok(m, 'constante ' + nom + ' introuvable dans le template');
	return m[0];
}

// Globales semées : le DOM se réduit à des nœuds factices PAR ID (le panneau 🏠 n'écrit que
// dans `prop-contenu` ; le coffre écrit dans ses deux colonnes, son sélecteur et ses charges).
function noeud() {
	return { innerHTML: '', textContent: '', value: '',
		classList: { toggle() {}, remove() {} }, parentElement: { classList: { toggle() {} } } };
}
const noeuds = {};
const el = id => (noeuds[id] = noeuds[id] || noeud());
const cible = el('prop-contenu');
globalThis.document = { getElementById: el };
globalThis._inventaire = [];
globalThis._pcfSel = 'coffre';
globalThis._pcfGauche = '';

vm.runInThisContext(extraireConst('_PROP_STATUTS'));
vm.runInThisContext(extraireConst('_PROP_CATEGORIES'));
vm.runInThisContext(extraireConst('INV_VISIBLE'));
vm.runInThisContext(extraireConst('_ECH_ICONES'));
for (const f of ['_propCategorie', '_purseEnCuivre', '_prixTexte', '_propCaps', '_propDate',
	'_propMesProprietes', '_propMajoration', '_propEffets', '_propQuotidien', '_propNomPnj', '_propNegoce', '_propImages', 'renderProprietesOffre', 'renderPropriete', '_majSidebarPropriete',
	'_sortedOrder', '_grpCharge', '_grpRemplirSac', '_grpRentre', '_pcfLigne', '_pcfSacGauche', '_pcfDroite', '_pcfAdresse', '_pcfAdresseDroite', '_pcfCorps', '_pcfCorpsColonie', '_pcfSourceTrm', '_majOmbreScroll', '_pcfOmbres', 'renderCoffre']) {
	vm.runInThisContext(extraire(f));
}
// Bouton « ⇄ Transmettre » de la colonne de gauche : le VRAI script partagé.
globalThis.PRINCIPAL_ID = 'character:moi';
vm.runInThisContext(require('fs').readFileSync(path.join(__dirname, '..', 'templates', 'scripts', 'transmettre.js'), 'utf8'));

let passes = 0, echecs = 0;
function t(nom, fn) {
	try { fn(); console.log('  OK   ' + nom); passes++; }
	catch (e) { console.error('  ÉCHEC ' + nom + '\n         ' + e.message); echecs++; }
}

const XSS = '<img src=x onerror=alert(1)>';

function ici(role, extra) {
	return Object.assign({
		role,
		propriete: { id: 'propriete:maison_1', label: 'Maison de ' + XSS, mode: 'achat',
			statut: 'possedee', expire_at: null, proprietaire_nom: XSS, residence: role === 'proprietaire' },
		type: { id: 'maison', label: 'Maison', rang: 3, description: 'Un foyer.' },
		capacites: { occupants_max: 5, personnel_max: 4, stockage_kg: 150, postes: {},
			occupants: 1, personnel: 1, stockage_utilise: 3 },
		installes: [{ id: 'petit_laboratoire', nom: "Petit laboratoire d'alchimie", categorie: 'activite', cout: 6000 }],
		disponibles: [{ id: 'cave', nom: 'Cave', categorie: 'vie', cout: 2500 }],
		heberges: [{ id: 'aventurier:x', nom: XSS, image: '' }],
		hebergeables: [],
		employes: [{ id: 'employe:alchimiste_1', nom: 'Jehan Ferrant', metier: 'alchimiste',
			metier_label: 'Alchimiste', poste_nom: "Petit laboratoire d'alchimie" }],
		embauches: [{ metier: 'gardien', metier_label: 'Gardien', amenagement: 'loge_gardien',
			amenagement_nom: 'Loge du gardien', cout: 600, libres: 1 }],
		activites: [{ amenagement: 'petit_laboratoire', nom: "Petit laboratoire d'alchimie",
			label: 'Alchimie', metier: 'alchimiste', exercee: true, employe: 'Jehan Ferrant' }],
		gardien: false,
		coffre: [{ item: 'item:a', nom: 'Pomme', poids: 1, idx: 0 }],
		coffre_visible: true,
		revente: { autorisee: role === 'proprietaire', raison: '', prix: 48000 },
		mes_proprietes: [],
		purse: { or: 10, argent: 0, cuivre: 0 },
	}, extra || {});
}

t('les sections exigées sont distinctes', () => {
	renderPropriete(ici('proprietaire'));
	const h = cible.innerHTML;
	for (const titre of ['Type : Maison', 'Capacités', 'Aménagements installés',
		'Aménagements disponibles', 'Occupants et PNJ', 'Activités']) {
		assert.ok(h.includes(titre), 'section absente : ' + titre);
	}
	assert.ok(h.includes('exercée par Jehan Ferrant'));
});

t('un aménagement INSTALLÉ montre sa description (échappée) et ce qu\'il ouvre', () => {
	renderPropriete(ici('visiteur', { disponibles: [], embauches: [], installes: [{ id: 'cave', nom: 'Cave',
		categorie: 'vie', cout: 2500, description: 'Un niveau voûté ' + XSS, effets: ['+600 kg de rangement'] }] }));
	const h = cible.innerHTML;
	assert.ok(h.includes('Un niveau voûté &lt;img'), 'description absente ou non échappée');
	assert.ok(h.includes('+600 kg de rangement'));
});

t('toute chaîne saisie est échappée', () => {
	renderPropriete(ici('proprietaire'));
	assert.ok(!cible.innerHTML.includes(XSS), 'nom injecté tel quel');
	assert.ok(cible.innerHTML.includes('&lt;img src=x'));
});

t('🖼️ apparence : vignettes du type, la courante pressée, noms échappés', () => {
	const images = { courante: 'maison_europe01.webp', choix: [
		{ fichier: 'maison.jpg', region: '', label: "Image d'origine" },
		{ fichier: 'maison_europe01.webp', region: 'europe', label: 'Europe 1' },
		{ fichier: 'maison_x"01.jpg', region: 'europe', label: XSS }] };
	renderPropriete(ici('proprietaire', { images }));
	const h = cible.innerHTML;
	assert.ok(h.includes('Apparence du bien'));
	assert.strictEqual((h.match(/onclick="propChoisirImage\(this\)"/g) || []).length, 3);
	assert.ok(/data-img="maison_europe01\.webp"\s+aria-pressed="true"/.test(h), 'courante non marquée');
	assert.ok(/data-img="maison\.jpg"\s+aria-pressed="false"/.test(h));
	assert.ok(!h.includes(XSS) && h.includes('maison_x&quot;01.jpg'), 'libellé ou fichier non échappé');
	// Une seule image (ou visiteur : `images` null) : rien à choisir, pas de section.
	renderPropriete(ici('proprietaire', { images: { courante: 'maison.jpg', choix: [images.choix[0]] } }));
	assert.ok(!cible.innerHTML.includes('Apparence du bien'));
	renderPropriete(ici('visiteur', { images: null }));
	assert.ok(!cible.innerHTML.includes('Apparence du bien'));
});

t('le visiteur ne voit aucun geste de gestion', () => {
	renderPropriete(ici('visiteur', { disponibles: [], embauches: [] }));
	const h = cible.innerHTML;
	for (const geste of ['propCeder', 'propInstaller', 'propEngager', 'propRenvoyer', 'propGeste',
		'Aménagements disponibles']) {
		assert.ok(!h.includes(geste), 'geste offert au visiteur : ' + geste);
	}
});

t('activité inactive sans PNJ', () => {
	renderPropriete(ici('proprietaire', { activites: [{ amenagement: 'x', nom: 'Labo',
		label: 'Alchimie', metier: 'alchimiste', exercee: false, employe: '' }] }));
	assert.ok(cible.innerHTML.includes('inactive'));
});

t('effets : textes affichés, effet de poste en attente de personnel', () => {
	renderPropriete(ici('proprietaire', {
		installes: [
			{ id: 'salon', nom: 'Salon', categorie: 'vie', effets: ['au réveil (dormeurs) : Volonté +3 pendant 20 tours'], actif: true, poste_requis: false },
			{ id: 'infirmerie', nom: 'Infirmerie', categorie: 'service', effets: ['avec un(e) Médecin : ' + XSS], actif: false, poste_requis: true },
		],
		disponibles: [{ id: 'cave', nom: 'Cave', categorie: 'vie', cout: 2500, effets: ['+60 kg'] }],
	}));
	const h = cible.innerHTML;
	assert.ok(h.includes('Volonté +3 pendant 20 tours') && h.includes('— actif'), 'effet actif non affiché');
	assert.ok(h.includes('en attente de personnel'), 'effet de poste sans employé non signalé');
	assert.ok(h.includes('✨ +60 kg'), 'effet d\'un aménagement disponible absent');
	assert.ok(!h.includes(XSS), 'texte d\'effet non échappé');
});

t('au quotidien : récolte, registre et écurie, ids en data-*', () => {
	renderPropriete(ici('proprietaire', {
		recoltes: [{ amenagement: 'petit_jardin', nom: 'Petit jardin', pret: true, pret_at: 0 },
			{ amenagement: 'terrain_prive', nom: 'Terrain privé', pret: false, pret_at: 1700000000 }],
		registre: true,
		ecurie: { places: 2, logees: [{ id: 'monture:a', nom: XSS }],
			logeables: [{ id: 'monture:b', nom: 'Mulet', charge: false }, { id: 'monture:c', nom: 'Âne', charge: true }] },
	}));
	const h = cible.innerHTML;
	assert.ok(h.includes('Au quotidien'));
	assert.ok(/data-am="petit_jardin"  onclick="propRecolter/.test(h), 'récolte prête grisée');
	assert.ok(/data-am="terrain_prive" disabled/.test(h), 'récolte en attente non grisée');
	assert.ok(h.includes('propRegistre()'));
	assert.ok(h.includes('Écurie (1/2)'));
	assert.ok(h.includes(`data-mt="monture:a" onclick="propEcurie(this, 'reprendre')"`));
	assert.ok(h.includes(`data-mt="monture:b"  onclick="propEcurie(this, 'loger')"`));
	assert.ok(/data-mt="monture:c" disabled/.test(h), 'monture chargée laissable');
	assert.ok(!h.includes(XSS));
});

t('au quotidien : écurie pleine ⇒ rien à laisser ; rien d\'ouvert ⇒ pas de section', () => {
	renderPropriete(ici('proprietaire', { ecurie: { places: 1, logees: [{ id: 'monture:a', nom: 'Rosse' }],
		logeables: [{ id: 'monture:b', nom: 'Mulet', charge: false }] } }));
	assert.ok(!cible.innerHTML.includes("'loger'"), 'écurie pleine mais monture laissable');
	renderPropriete(ici('proprietaire'));
	assert.ok(!cible.innerHTML.includes('Au quotidien'), 'section vide affichée');
	renderPropriete(ici('visiteur', { disponibles: [], registre: true, recoltes: [{ amenagement: 'x', nom: 'x', pret: true }] }));
	assert.ok(!cible.innerHTML.includes('Au quotidien'), 'gestes du quotidien offerts au visiteur');
});

t('PNJ marchand : son nom ouvre l\'option de vente à la cité, au maître seulement', () => {
	const emp = { id: 'employe:x', nom: XSS, metier: 'boucher', metier_label: 'Boucher', poste_nom: 'Salle',
		marchand: true, vente_cite: false };
	renderPropriete(ici('proprietaire', { employes: [emp] }));
	let h = cible.innerHTML;
	assert.ok(h.includes('onclick="propPnjOptions(this)"') && h.includes('data-emp="employe:x"'));
	assert.ok(/data-emp="employe:x"\s+onchange="propVenteCite\(this\)"/.test(h), 'case cochée alors que la vente est interdite');
	assert.ok(h.includes('ne vend pas à la cité') && !h.includes(XSS));
	renderPropriete(ici('visiteur', { employes: [emp] }));
	h = cible.innerHTML;
	assert.ok(!h.includes('propPnjOptions') && !h.includes('propVenteCite'), 'option offerte au visiteur');
});

t('négoce : fiche du négociant, Lettré seul aux livres, journal échappé', () => {
	const negoce = { id: 'employe:n', nom: XSS, niveau: 2, niveau_max: 5, xp: 600, xp_suivant: 2000,
		bonus_prix: 0.05, prospection: 5, lettre: false, livres_dans_s: 0, formation_dans_s: 0,
		formation_cout: 700, seance_xp: 350, achats: true };
	const journal = [{ sens: 'vente', item: XSS, lieu: XSS, qty: 3, cuivre: 57, t: 0 },
		{ sens: 'achat', item: 'Peau', lieu: 'Boucherie', qty: 2, cuivre: -12, t: 0 }];
	renderPropriete(ici('proprietaire', { negoce, journal_echanges: journal }));
	let h = cible.innerHTML;
	assert.ok(h.includes('Négoce avec la cité') && h.includes('niveau 2/5') && h.includes('600 / 2000'));
	assert.ok(!h.includes("propNegoce('livres')"), 'livres offerts à un non-Lettré');
	assert.ok(h.includes("propNegoce('former')") && h.includes('🏪 3 ×') && h.includes('🛒 2 ×'));
	assert.ok(!h.includes(XSS), 'nom non échappé');
	renderPropriete(ici('proprietaire', { negoce: Object.assign({}, negoce, { lettre: true, livres_dans_s: 7200 }) }));
	h = cible.innerHTML;
	assert.ok(/disabled onclick="propNegoce\('livres'\)">📒 Tenir les livres \(dans 2 h\)/.test(h), 'délai des livres non affiché');
	renderPropriete(ici('proprietaire', { negoce: Object.assign({}, negoce, { formation_cout: 10 ** 9 }) }));
	assert.ok(/disabled onclick="propNegoce\('former'\)"/.test(cible.innerHTML), 'formation hors budget non grisée');
	renderPropriete(ici('proprietaire'));
	assert.ok(!cible.innerHTML.includes('Négoce avec la cité'), 'section vide affichée');
	renderPropriete(ici('visiteur', { negoce, journal_echanges: journal }));
	assert.ok(!cible.innerHTML.includes('Négoce avec la cité'), 'négoce montré au visiteur');
});

t('offre : types de la zone et chambre à louer', () => {
	renderProprietesOffre({
		types: [{ id: 'maison', label: 'Maison', description: '', prix: 80000,
			capacites: { occupants_max: 5, personnel_max: 4, stockage_kg: 150 }, amenagements: ['Cave'] }],
		location: { type: { description: '' }, prix: 150, duree_s: 7 * 86400, chambre: null },
		mes_proprietes: [{ id: 'p', label: XSS, type: 'Chambre', mode: 'location', statut: 'louee',
			expire_at: 0, residence: false }],
		purse: { or: 1, argent: 0, cuivre: 0 },
	});
	const h = cible.innerHTML;
	assert.ok(h.includes('data-type="maison"'));
	assert.ok(/data-type="maison" disabled/.test(h), 'achat hors budget non grisé');
	assert.ok(h.includes('Louer') && h.includes('Mes propriétés'));
	assert.ok(!h.includes(XSS));
});

t('offre : majoration expliquée seulement au-dessus de la base', () => {
	const offre = t => renderProprietesOffre({ types: [Object.assign({ id: 'maison', label: 'Maison',
		description: '', capacites: {}, amenagements: [] }, t)], location: null, mes_proprietes: [],
		purse: { or: 0, argent: 0, cuivre: 0 } });
	offre({ prix: 1000, prix_base: 1000, majoration: { voisinage_pct: 0, occupation_facteur: 1, proprietes_case: 0 } });
	assert.ok(!cible.innerHTML.includes('Base '), 'ligne de majoration au prix de base');
	offre({ prix: 2600, prix_base: 1000, majoration: { voisinage_pct: 30, occupation_facteur: 2, proprietes_case: 1 } });
	const h = cible.innerHTML;
	assert.ok(h.includes('quartier marchand +30 %') && h.includes('1 bien déjà ici ×2'), h);
});

// ── Coffre (présenté comme l'inventaire du groupe) ─────────────────────────────────
function coffre(role, extra) {
	return Object.assign({
		role, gardien: false,
		principal: { charge: 1, charge_max: 50, inventaire: [{ _id: 'item:a', item: 'item:a', nom: 'Pomme', poids: 1 }] },
		coffre: { visible: true, depot: role === 'proprietaire', charge: 2, charge_max: 20,
			inventaire: [{ _id: 'item:b', item: 'item:b', nom: XSS, poids: 2, idx: 0 }] },
		ateliers: [{ id: 'employe:x', nom: 'Jehan', metier_label: 'Alchimiste', grande: true,
			produits: [{ item_id: 'item:elixir', nom: 'Élixir', qty: 2 }],
			matieres: [{ cle: 'herbe', qty: 3 }], caisse: 40 }],
	}, extra || {});
}

t('coffre : sac à gauche, coffre à droite, noms échappés', () => {
	globalThis._pcfSel = 'coffre';
	renderCoffre(coffre('proprietaire'));
	assert.ok(noeuds['pcf-principal'].innerHTML.includes('coffreDeposer'));
	const d = noeuds['pcf-droite'].innerHTML;
	assert.ok(d.includes('coffrePrendre') && d.includes('Prendre'));
	assert.ok(!d.includes(XSS) && d.includes('&lt;img'));
	assert.ok(noeuds['pcf-select'].innerHTML.includes('employe:x'));
});

t('coffre : le visiteur dérobe mais ne dépose pas', () => {
	globalThis._pcfSel = 'coffre';
	renderCoffre(coffre('visiteur'));
	assert.ok(noeuds['pcf-droite'].innerHTML.includes('Dérober'));
	assert.ok(/coffreDeposer/.test(noeuds['pcf-principal'].innerHTML));
	assert.ok(/disabled[\s\S]*coffreDeposer/.test(noeuds['pcf-principal'].innerHTML), 'dépôt non grisé');
});

// Porteurs : un compagnon et une monture, sacs distincts du vôtre.
const PORTEURS = [
	{ id: 'aventurier:x', prenom: XSS, nom: '', monture: false, charge: 0, charge_max: 30,
		inventaire: [{ _id: 'item:c', item: 'item:c', nom: 'Corde', poids: 1 }] },
	{ id: 'monture:y', prenom: 'Brume', nom: '', monture: true, charge: 99, charge_max: 100,
		inventaire: [] },
];

t('coffre : sélecteur de gauche — vous, compagnons, puis montures (échappés)', () => {
	globalThis._pcfSel = 'coffre'; globalThis._pcfGauche = '';
	renderCoffre(coffre('proprietaire', { porteurs: PORTEURS }));
	const h = noeuds['pcf-select-gauche'].innerHTML;
	assert.ok(h.indexOf('Vous') < h.indexOf('aventurier:x') && h.indexOf('aventurier:x') < h.indexOf('🐴'));
	assert.ok(!h.includes(XSS) && h.includes('&lt;img'));
	assert.strictEqual(noeuds['pcf-select-gauche'].disabled, false);
	assert.ok(noeuds['pcf-principal'].innerHTML.includes('Pomme'), 'sans choix : votre sac');
});

t('coffre : le sac du compagnon choisi remplace le vôtre', () => {
	globalThis._pcfSel = 'coffre'; globalThis._pcfGauche = 'aventurier:x';
	renderCoffre(coffre('proprietaire', { porteurs: PORTEURS }));
	const g = noeuds['pcf-principal'].innerHTML;
	assert.ok(g.includes('Corde') && !g.includes('Pomme'));
	assert.strictEqual(_pcfSacGauche(coffre('proprietaire', { porteurs: PORTEURS })).id, 'aventurier:x');
});

t('coffre : prise grisée si le porteur choisi est à sa charge max', () => {
	globalThis._pcfSel = 'coffre'; globalThis._pcfGauche = 'monture:y';
	renderCoffre(coffre('proprietaire', { porteurs: PORTEURS }));
	assert.ok(/disabled[\s\S]*coffrePrendre/.test(noeuds['pcf-droite'].innerHTML), 'prise non grisée');
});

t('coffre : un porteur disparu retombe sur votre sac', () => {
	globalThis._pcfSel = 'coffre'; globalThis._pcfGauche = 'aventurier:parti';
	renderCoffre(coffre('proprietaire', { porteurs: PORTEURS }));
	assert.strictEqual(_pcfGauche, '');
	assert.ok(noeuds['pcf-principal'].innerHTML.includes('Pomme'));
});

t('atelier : on confie depuis le sac du compagnon choisi', () => {
	globalThis._pcfSel = 'employe:x'; globalThis._pcfGauche = 'aventurier:x';
	renderCoffre(coffre('proprietaire', { porteurs: PORTEURS }));
	assert.strictEqual(noeuds['pcf-select-gauche'].disabled, false);
	const g = noeuds['pcf-principal'].innerHTML;
	assert.ok(g.includes('Corde') && !g.includes('Pomme') && g.includes('atelierDonner'));
	globalThis._pcfGauche = '';
});

t('atelier : rayon repris, matières confiées, sur-mesure annoncé', () => {
	globalThis._pcfSel = 'employe:x';
	renderCoffre(coffre('proprietaire'));
	const d = noeuds['pcf-droite'].innerHTML;
	assert.ok(d.includes('atelierReprendre') && d.includes('Élixir') && d.includes('herbe'));
	assert.ok(d.includes('Grande maison'));
	assert.ok(noeuds['pcf-principal'].innerHTML.includes('atelierDonner'));
});

t('atelier : le contenu d\'un contenant ouvert se confie, adressé par data-ctn (échappé)', () => {
	globalThis._pcfSel = 'employe:x'; globalThis._pcfGauche = '';
	renderCoffre(coffre('proprietaire', { contenants: { '': [{ index: 3, item_id: 'item:besace', nom: XSS, icon: '👜',
		contenu: [{ _id: 'item:herbe', item: 'item:herbe', nom: 'Herbe', poids: 1, idx: 0 }] }] } }));
	const g = noeuds['pcf-principal'].innerHTML;
	assert.ok(g.includes('Pomme') && g.includes('Herbe'), g);
	assert.ok(/data-idx="0" data-item="item:herbe" data-ctn="3" data-ctn-item="item:besace"/.test(g), g);
	assert.ok(!g.includes(XSS) && g.includes('&lt;img'));
	globalThis._pcfGauche = 'aventurier:x';   // un autre sac : ses contenants à lui seulement
	renderCoffre(coffre('proprietaire', { porteurs: PORTEURS, contenants: { '': [{ index: 3, item_id: 'item:besace', nom: 'B',
		contenu: [{ _id: 'item:herbe', item: 'item:herbe', nom: 'Herbe', poids: 1, idx: 0 }] }] } }));
	assert.ok(!noeuds['pcf-principal'].innerHTML.includes('Herbe'));
	globalThis._pcfGauche = '';
});

// Contenants de vos sacs comme sac de gauche (`sacs_contenants`, routers/proprietes._sacs_contenants).
const BESACE = { cle: 'aventurier:x#2', porteur_id: 'aventurier:x', porteur_nom: 'Ulf', index: 2, item_id: 'item:besace',
	nom: XSS, icon: '👜', capacite_kg: 10, accessible: true, charge: 9.5, charge_max: 10,
	inventaire: [{ _id: 'item:herbe', item: 'item:herbe', nom: 'Herbe', poids: 1, idx: 4 }] };

t('coffre : un contenant au sélecteur de gauche, dépôt et prise adressés au contenant', () => {
	globalThis._pcfSel = 'coffre'; globalThis._pcfGauche = 'aventurier:x#2';
	const data = coffre('proprietaire', { porteurs: PORTEURS, sacs_contenants: [BESACE] });
	globalThis._pcfEtat = data;
	renderCoffre(data);
	const sel = noeuds['pcf-select-gauche'].innerHTML;
	assert.ok(sel.includes('👜 Contenants') && sel.includes('aventurier:x#2') && !sel.includes(XSS));
	const g = noeuds['pcf-principal'].innerHTML;
	assert.ok(g.includes('Herbe') && !g.includes('Pomme'), g);
	assert.ok(/data-idx="4" data-item="item:herbe"[\s\S]*coffreDeposer/.test(g), 'idx réel du contenu');
	assert.strictEqual(noeuds['pcf-charge-principal'].textContent, '9.5 / 10 kg');
	// Pomme (1 kg) ne tient plus dans 0,5 kg libre : prise grisée.
	assert.ok(/disabled[\s\S]*le contenant est plein[\s\S]*coffrePrendre/.test(noeuds['pcf-droite'].innerHTML));
	assert.deepStrictEqual(_pcfAdresse(), { compagnon_id: 'aventurier:x', index_contenant: 2, item_id_contenant: 'item:besace' });
	globalThis._pcfGauche = '';
	assert.deepStrictEqual(_pcfAdresse(), {});
	globalThis._pcfGauche = 'aventurier:x';
	assert.deepStrictEqual(_pcfAdresse(), { compagnon_id: 'aventurier:x' });
	globalThis._pcfGauche = '';
});

// Rangements d'une implantation (`colonie`) : même panneau, droite = entrepôt / petit coffre.
function colonieRang(extra) {
	return Object.assign({ colonie: true, role: 'associe', associes: null,
		principal: { inventaire: [{ _id: 'item:p', nom: 'Pomme', poids: 1 }], charge: 1, charge_max: 50 },
		porteurs: PORTEURS, sacs_contenants: [],
		rangements: {
			entrepot: { label: '📦 Entrepôt commun', visible: true, depot: true, retrait: false, charge: 1, charge_max: 300,
				note: 'Dépôt seulement : le fondateur autorise le retrait.', inventaire: [{ _id: 'item:b', idx: 0, nom: XSS, poids: 1 }] },
			coffre: { label: '🔒 Votre petit coffre', visible: true, depot: true, retrait: true, charge: 0, charge_max: 0.5,
				note: '', inventaire: [] },
		} }, extra || {});
}

t('rangements de colonie : sélecteur entrepôt / coffre, retrait non autorisé grisé, note affichée', () => {
	globalThis._pcfSel = 'coffre'; globalThis._pcfGauche = '';
	globalThis.colRangementsExtraHtml = () => '';
	renderCoffre(colonieRang());
	assert.strictEqual(_pcfSel, 'coffre', 'le petit coffre existe : gardé');
	globalThis._pcfSel = 'atelier';
	renderCoffre(colonieRang());
	assert.strictEqual(_pcfSel, 'entrepot', 'une cible inconnue retombe sur l\'entrepôt');
	const sel = noeuds['pcf-select'].innerHTML;
	assert.ok(sel.includes('value="entrepot"') && sel.includes('value="coffre"') && !sel.includes('Rangement<'));
	const d = noeuds['pcf-droite'].innerHTML;
	assert.ok(!d.includes(XSS) && /disabled[^>]*Dépôt seulement[\s\S]*coffrePrendre/.test(d), 'prise grisée sans autorisation');
	assert.ok(noeuds['pcf-principal'].innerHTML.includes('Ranger ici'));
	assert.strictEqual(noeuds['pcf-etat'].textContent, 'Dépôt seulement : le fondateur autorise le retrait.');
	assert.ok(noeuds['pcf-select-gauche'].innerHTML.includes('aventurier:x'), 'sacs du groupe à gauche');
	globalThis._pcfSel = 'coffre';
	renderCoffre(colonieRang());
	assert.ok(/disabled[^>]*Trop lourd/.test(noeuds['pcf-principal'].innerHTML), 'coffre trop petit : dépôt grisé');
	renderCoffre(colonieRang({ rangements: { entrepot: colonieRang().rangements.entrepot } }));
	assert.strictEqual(noeuds['pcf-select'].disabled, true, 'une seule cible : sélecteur figé');
});

t('coffre : contenant à marée basse — charge inconnue, prise laissée au serveur', () => {
	globalThis._pcfSel = 'coffre'; globalThis._pcfGauche = 'aventurier:x#2';
	const basse = Object.assign({}, BESACE, { accessible: false, charge: 0, inventaire: [] });
	renderCoffre(coffre('proprietaire', { porteurs: PORTEURS, sacs_contenants: [basse] }));
	assert.strictEqual(noeuds['pcf-charge-principal'].textContent, '? / 10 kg');
	assert.ok(noeuds['pcf-principal'].innerHTML.includes('semble vide'));
	assert.ok(!/disabled[\s\S]*coffrePrendre/.test(noeuds['pcf-droite'].innerHTML), 'prise grisée à tort');
	globalThis._pcfGauche = '';
});

// Contenants RANGÉS dans le rangement (`contenants`) : ouvrables à droite, comme à gauche ceux des sacs.
const COFFRET = { cle: '#3', index: 3, item_id: 'item:coffret', nom: XSS, icon: '🧰', capacite_kg: 10, accessible: true,
	charge: 9.5, charge_max: 10, inventaire: [{ _id: 'item:sel', item: 'item:sel', nom: 'Sel', poids: 1, idx: 2 }] };

t('coffre : un contenant rangé s\'ouvre à droite, dépôt et prise adressés au contenant', () => {
	globalThis._pcfSel = 'coffre#3'; globalThis._pcfGauche = '';
	const data = coffre('proprietaire');
	data.coffre.contenants = [COFFRET];
	globalThis._pcfEtat = data;
	renderCoffre(data);
	const sel = noeuds['pcf-select'].innerHTML;
	assert.ok(sel.includes('👜 Contenants') && sel.includes('value="coffre#3"') && !sel.includes(XSS), sel);
	assert.ok(/data-idx="2" data-item="item:sel"[\s\S]*coffrePrendre/.test(noeuds['pcf-droite'].innerHTML), 'idx réel du contenu');
	assert.strictEqual(noeuds['pcf-charge-droite'].textContent, '9.5 / 10 kg');
	assert.ok(/disabled[\s\S]*le contenant est plein[\s\S]*coffreDeposer/.test(noeuds['pcf-principal'].innerHTML));
	const corps = _pcfCorps('vers_principal', { dataset: { idx: '2', item: 'item:sel' } });
	assert.deepStrictEqual(corps, { sens: 'vers_principal', index: 2, item_id: 'item:sel', index_rangement: 3, item_id_rangement: 'item:coffret' });
	data.coffre.contenants = [Object.assign({}, COFFRET, { accessible: false, charge: 0, inventaire: [] })];
	renderCoffre(data);
	assert.strictEqual(noeuds['pcf-charge-droite'].textContent, '? / 10 kg');
	assert.ok(noeuds['pcf-droite'].innerHTML.includes('semble vide'));
	assert.ok(!/disabled/.test(noeuds['pcf-principal'].innerHTML), 'marée basse : le serveur tranche');
	data.coffre.contenants = [];
	renderCoffre(data);
	assert.strictEqual(_pcfSel, 'coffre', 'contenant parti : retour au rangement');
	assert.deepStrictEqual(_pcfAdresseDroite(), {});
});

t('rangements de colonie : contenant de l\'entrepôt, droits de l\'entrepôt, cible sans index', () => {
	globalThis._pcfSel = 'entrepot#3'; globalThis._pcfGauche = '';
	const data = colonieRang();
	data.rangements.entrepot.contenants = [COFFRET];
	globalThis._pcfEtat = data;
	renderCoffre(data);
	assert.ok(/Sel/.test(noeuds['pcf-droite'].innerHTML) && /disabled[^>]*Dépôt seulement/.test(noeuds['pcf-droite'].innerHTML));
	const corps = _pcfCorpsColonie({ dataset: { idx: '0', item: 'item:p' } });
	assert.strictEqual(corps.cible, 'entrepot');
	assert.strictEqual(corps.index_rangement, 3);
	globalThis._pcfSel = 'coffre';
});

t('atelier disparu : retour au rangement, rendu comme tel', () => {
	globalThis._pcfSel = 'employe:parti'; globalThis._pcfGauche = '';
	renderCoffre(coffre('proprietaire'));
	assert.strictEqual(_pcfSel, 'coffre');
	assert.ok(noeuds['pcf-droite'].innerHTML.includes('coffrePrendre'));
});

t('atelier : contenant à gauche — on en confie le contenu (data-ctn)', () => {
	globalThis._pcfSel = 'employe:x'; globalThis._pcfGauche = 'aventurier:x#2';
	renderCoffre(coffre('proprietaire', { porteurs: PORTEURS, sacs_contenants: [BESACE] }));
	const g = noeuds['pcf-principal'].innerHTML;
	assert.ok(/data-idx="4" data-item="item:herbe" data-ctn="2" data-ctn-item="item:besace"/.test(g), g);
	globalThis._pcfGauche = '';
});

t('atelier : un visiteur ne confie rien', () => {
	globalThis._pcfSel = 'employe:x';
	renderCoffre(coffre('visiteur'));
	assert.ok(/disabled[\s\S]*atelierDonner/.test(noeuds['pcf-principal'].innerHTML), 'don non grisé');
});

// ── Panneau Achat-Vente d'un marchand employé : sections masquées au maître ──────────
// Nœuds propres (DOM factice isolé) : chaque en-tête `acc-head-<s>` a une `.acc-section`
// parente dont on lit `style.display` et la classe `open`.
function sectionsMarchand() {
	const dom = {};
	for (const s of ['vente', 'achat', 'commande', 'mes-commandes']) {
		const section = { style: { display: '' }, ouverte: false, dataset: {} };
		section.classList = { toggle(_c, on) { section.ouverte = !!on; } };
		dom['acc-head-' + s] = { closest: () => section, parentElement: section };
	}
	return dom;
}
vm.runInThisContext(extraireConst('SELL_SECTIONS'));
for (const f of ['_sellSectionsVisibles', '_sellSectionsPresentes', '_sellRestaurerSection',
	'_accAppliquer', '_accRestaurer', '_sellGuichetNuit']) {
	vm.runInThisContext(extraire(f));
}

function avecSections(memo, fn) {
	const dom = sectionsMarchand();
	const docAvant = globalThis.document;
	globalThis.document = { getElementById: id => dom[id] || null };
	globalThis._accLsGet = () => memo;
	globalThis._sellOmbres = () => {};
	globalThis.SELL_SECTION_KEY = 'k';
	try { fn(dom); } finally { globalThis.document = docAvant; }
}
const ouverte = dom => Object.keys(dom).filter(k => dom[k].parentElement.ouverte).map(k => k.slice(9));

t('marchand employé : le maître ne voit ni Vente ni Achat, les commandes s\'ouvrent', () => {
	avecSections('vente', dom => {
		_sellSectionsVisibles({ vente: false, achat: false, commande: true });
		assert.deepStrictEqual(_sellSectionsPresentes(), ['commande', 'mes-commandes']);
		_sellRestaurerSection();
		assert.deepStrictEqual(ouverte(dom), ['commande'], 'section mémorisée masquée rouverte');
	});
});

t('marchand employé : un visiteur garde Vente et Achat, et sa section mémorisée', () => {
	avecSections('achat', dom => {
		_sellSectionsVisibles({ vente: true, achat: true, commande: false });
		assert.deepStrictEqual(_sellSectionsPresentes(), ['vente', 'achat']);
		_sellRestaurerSection();
		assert.deepStrictEqual(ouverte(dom), ['achat']);
	});
});

t('guichet de nuit : « Vos commandes » seule, puis l\'affichage d\'avant restauré', () => {
	avecSections(null, () => {
		_sellSectionsVisibles({ vente: false, achat: false, commande: true });   // marchand employé
		_sellGuichetNuit(true);
		_sellGuichetNuit(true);                       // deux fois : l'état d'avant n'est pas écrasé
		assert.deepStrictEqual(_sellSectionsPresentes(), ['mes-commandes']);
		_sellGuichetNuit(false);
		assert.deepStrictEqual(_sellSectionsPresentes(), ['commande', 'mes-commandes'],
			'le masquage du marchand employé survit au guichet');
		_sellGuichetNuit(false);                      // sans guichet ouvert : rien ne bouge
		assert.deepStrictEqual(_sellSectionsPresentes(), ['commande', 'mes-commandes']);
	});
});

t('marchand employé : rien d\'offert ⇒ aucune section présente', () => {
	avecSections(null, () => {
		_sellSectionsVisibles({ vente: false, achat: false, commande: false });
		assert.deepStrictEqual(_sellSectionsPresentes(), []);
	});
});

// Sidebar d'une propriété : resync des lignes 🏷️/💰 après embauche/renvoi (plus de F5). DOM
// factice minimal : une liste de <li> où `before` insère et `remove` retire.
t('sidebar : lignes d\'atelier reconstruites, caisse basculée, noms en texte', () => {
	const liste = [];
	const li = () => ({ className: '', children: [], dataset: {},
		appendChild(c) { this.children.push(c); }, remove() { liste.splice(liste.indexOf(this), 1); },
		addEventListener() {} });
	const coffre = { before(x) { liste.splice(liste.indexOf(coffre), 0, x); } };
	const caisse = { hidden: true, style: { display: 'none' } };
	const ancien = li(); ancien.className = 'prop-atelier-li';
	liste.push(ancien, coffre);
	const avant = globalThis.document;
	globalThis.document = {
		getElementById: id => ({ 'prop-coffre-li': coffre, 'prop-caisse-li': caisse })[id] || null,
		querySelectorAll: sel => sel === '.prop-atelier-li' ? liste.filter(x => x.className === 'prop-atelier-li') : [],
		createElement: () => li(),
	};
	try {
		_majSidebarPropriete({ ateliers: [{ id: 'employe:a', nom: '<b>Jehan</b>', metier: 'Forgeron', grande: true }],
			caisse_accessible: true });
		assert.strictEqual(liste.length, 2, 'ancienne ligne retirée, une nouvelle avant le coffre');
		assert.strictEqual(liste[1], coffre);
		const b = liste[0].children[0];
		assert.strictEqual(b.dataset.id, 'employe:a');
		assert.strictEqual(b.textContent, '🏷️ <b>Jehan</b> — Forgeron ✦', 'texte brut, jamais interprété');
		assert.strictEqual(caisse.hidden, false);
		_majSidebarPropriete({ ateliers: [], caisse_accessible: false });
		assert.deepStrictEqual(liste, [coffre]);
		assert.strictEqual(caisse.hidden, true);
	} finally { globalThis.document = avant; }
});

console.log(`\n${passes} OK, ${echecs} échec(s)`);
process.exit(echecs ? 1 : 0);

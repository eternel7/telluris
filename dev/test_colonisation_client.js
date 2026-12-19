// dev/test_colonisation_client.js
//
// Tests d'EXÉCUTION du panneau de la VOIE DE COLONISATION (templates/scripts/colonisation.js).
//
//   node dev/test_colonisation_client.js     # sort en code 1 au premier échec
//
// POURQUOI : le panneau rend en `innerHTML` des chaînes SAISIES par des joueurs (nom du lieu,
// nom du fondateur, texte d'une demande d'association) et venues du catalogue d'admin. Hors
// de portée de pytest :
//   1. une chaîne non échappée ;
//   2. un visiteur à qui l'on montre un bouton de gestion (§ 10 : il lit et donne) ;
//   3. un associé à qui l'on offre ce qui est réservé au fondateur (§ 12.8).
//
// MÉTHODE : le script est un fichier à part — chargé tel quel par `runInThisContext`, globales
// de la page semées. HORS DE PORTÉE : réseau, ouverture du panneau, rechargement après pose.

const fs = require('fs');
const path = require('path');
const assert = require('assert');
const vm = require('vm');

globalThis.escapeHtml = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
	.replace(/"/g, '&quot;').replace(/'/g, '&#39;');
globalThis._prixTexte = c => `${c} cu`;
globalThis._purseEnCuivre = p => (p || {}).cuivre || 0;
const toasts = [];
globalThis.showToast = t => toasts.push(t);
globalThis.updatePurse = () => {};
globalThis.document = { getElementById: () => ({}), querySelector: () => null };

vm.runInThisContext(fs.readFileSync(path.join(__dirname, '..', 'templates', 'scripts', 'accordeon.js'), 'utf8'),
	{ filename: 'accordeon.js' });
vm.runInThisContext(fs.readFileSync(path.join(__dirname, '..', 'templates', 'scripts', 'colonisation.js'), 'utf8'),
	{ filename: 'colonisation.js' });

const MECHANT = '<script>alert(1)</script>';
let n = 0;
function test(nom, fn) {
	try { fn(); n++; } catch (e) { console.error('✗ ' + nom + '\n  ' + e.message); process.exit(1); }
}

const SITE_MOTS = { eau: { mots: 'un point d\'eau' }, danger: { mots: MECHANT } };
const SITE_CHIFFRES = { eau: { note: 2, mots: 'de l\'eau', details: ['riviere', MECHANT] } };

function visiteur(extra) {
	return Object.assign({
		role: 'visiteur', label: MECHANT, fondateur_nom: MECHANT, feu: 'grand',
		palier: { id: 'campement', label: 'Campement', menace: 'danger permanent' },
		securite: { mot: 'précaire' }, moral: { mot: 'stable' }, site: SITE_MOTS,
		besoins: [{ stock: 'bois', label: 'Bois' }],
		dons_possibles: [{ index: 0, item_id: 'item:pain', nom: MECHANT, icon: '🍞', stock: 'nourriture', stock_label: 'Nourriture', unites: 2 }],
		peut_demander: true, demande_en_attente: false, places_associes: 1, position: { x: 1, y: 2 }, purse: { cuivre: 0 },
	}, extra || {});
}

function gerant(role, extra) {
	return Object.assign(visiteur(), {
		role, site: SITE_CHIFFRES,
		securite: { mot: 'précaire', valeur: 30, facteurs: [{ id: 'defense_physique', valeur: 4, max: 20 }] },
		moral: { mot: 'stable', valeur: 55, facteurs: [{ id: 'feu', valeur: 5 }, { id: 'morts', valeur: -8 }] },
		stocks: [{ stock: 'bois', label: 'Bois', quantite: 1, capacite: 60, seuil: 18 }],
		population: 3, nommes: 1, logements: 7, souffrants: 0,
		batiments: [
			{ id: 'b_1', type: 'habitation', label: 'Habitation', icone: '🏠', pos: [3, 3], endommage: true, postes: [] },
			{ id: 'b_2', type: 'entrepot', label: 'Entrepôt', icone: '📦', pos: null, endommage: false,
				postes: [{ metier: 'intendant', label: 'Intendant', places: 1, tenus: [{ id: 'employe:x', nom: MECHANT }] }] }],
		catalogue: [{ id: 'ferme', label: 'Ferme', icone: '🌾', description: '', prix: 100, bois: 20, materiaux: 5, refus: 'Ce bâtiment s\'ouvre au palier Hameau.' }],
		fortifications: [{ id: 'palissade', label: 'Palissade', prix: 20000, bois: 40, materiaux: 5, defense: 4, en_place: false, requis_pour: 'Hameau', refus: '' }],
		chantier: null,
		palier_suivant: { palier: { id: 'hameau', label: 'Hameau' }, prix: 160000, pret: false,
			conditions: [{ label: 'Population', valeur: 3, cible: 5, ok: false }, { label: 'Palissade', valeur: null, cible: null, ok: true }] },
		menace: { etape: 2, mot: 'la bête a remarqué le lieu' },
		associes: [{ id: 'character:b', nom: MECHANT, apports: { bois: 4 } }],
		// Le carnet n'est servi qu'au fondateur (`vue`).
		journal: role === 'fondateur' ? [{ at: 1, texte: MECHANT, genre: 'don' }, { at: 2, texte: 'Grand feu.' }] : undefined, demandes: [{ id: 'character:c', nom: 'Cy', texte: MECHANT }], soutiens: [],
	}, extra || {});
}

const tout = (d) => ['site', 'population', 'batiments', 'defense', 'carnet'].map(o => colImplantationHtml(d, o)).join('');

test('aucune chaîne saisie ne sort sans échappement', () => {
	for (const html of [tout(visiteur()), tout(gerant('fondateur')), tout(gerant('associe')),
		colFonderHtml({ site: SITE_CHIFFRES, charte: { cite: 'c', label: MECHANT }, cites: [{ id: 'c', label: MECHANT }], peut_fonder: false, refus: MECHANT,
			palier: { label: 'Campement' }, modeles: [], mes_implantations: [{ label: MECHANT, palier: MECHANT }], purse: {} }),
		colModelesHtml([{ id: MECHANT, label: MECHANT, image: 'a b.png', route: 'maps', partages: [MECHANT] }]),
		colEmbaucheHtml({ candidats: [{ id: MECHANT, prenom: MECHANT, nom: MECHANT, metier_label: MECHANT, poste_nom: MECHANT, cout: 1 }],
			employes: [{ id: MECHANT, nom: MECHANT, metier_label: MECHANT }], purse: {} })]) {
		assert.ok(!html.includes('<script>'), 'balise script non échappée');
	}
});

test('le visiteur lit le site en mots, les besoins, peut donner et demander — rien d\'autre', () => {
	const html = tout(visiteur());
	assert.ok(html.includes('un point d&#39;eau') && html.includes('Tableau des besoins') && html.includes('colDonner(this)'));
	assert.ok(html.includes('colDemander()'));
	assert.ok(!html.includes('/3)'), 'la note chiffrée du site reste au fondateur');
	for (const interdit of ['colConstruire', 'colPoser', 'colChantier', 'colFeu', 'colOuvrirEmbauche', 'colExclure',
		'colRepondre', 'colFinancer', 'colReparer', 'col-onglets', 'Carnet'])
		assert.ok(!html.includes(interdit), 'le visiteur voit ' + interdit);
});

test('une demande en attente remplace le champ de demande', () => {
	const html = tout(visiteur({ demande_en_attente: true, peut_demander: false }));
	assert.ok(html.includes('attend la réponse') && !html.includes('colDemander()'));
});

test('le fondateur a tous les onglets, les chiffres et toutes les décisions', () => {
	const d = gerant('fondateur');
	const fondable = Object.assign({}, d, { guilde: { existe: false, suivant: { label: 'Auberge', prix: 1, palier: 'Village', refus: '' } } });
	assert.strictEqual((colImplantationHtml(fondable, 'site').match(/<button class="sheet-tab-btn[^"]*" data-onglet=/g) || []).length, COL_ONGLETS.length);
	// seul le corps de l'onglet défile : il porte l'onglet (position gardée au redessin)
	assert.ok(colImplantationHtml(fondable, 'batiments').includes('<div class="col-corps" data-onglet="batiments">'));
	assert.ok(colImplantationHtml(visiteur(), 'site').includes('<div class="col-corps">'), 'visiteur : corps défilant aussi');
	// guilde ni fondée ni fondable au palier courant : pas d'onglet, et l'onglet demandé retombe sur le Site
	const sansGuilde = Object.assign({}, d, { guilde: { existe: false, suivant: null } });
	assert.ok(!colImplantationHtml(sansGuilde, 'site').includes('data-onglet="guilde"'));
	assert.strictEqual(colImplantationHtml(sansGuilde, 'guilde'), colImplantationHtml(sansGuilde, 'site'));
	const html = tout(d);
	for (const attendu of ['colConstruire', 'colPoser', 'colChantier', 'colFeu', 'colOuvrirEmbauche', 'colExclure',
		'colRepondre', 'colReparer', 'Carnet', '(2/3)', 'Défense physique : 4/20', 'Morts récentes : -8', 'Feu : +5'])
		assert.ok(html.includes(attendu), 'le fondateur ne voit pas ' + attendu);
	assert.ok(colOngletBatimentsHtml(d).includes('Déplacer ici') && colOngletBatimentsHtml(d).includes('Poser ici'));
	assert.ok(colOngletBatimentsHtml(d).includes('⚠️ à poser'));
});

test('l\'associé pose et finance, sans rien décider', () => {
	const d = gerant('associe', { chantier: { genre: 'fortification', label: 'Palissade', cout: 100, verse: 40, reste: 60 } });
	const html = tout(d);
	assert.ok(html.includes('colPoser') && html.includes('colFinancer') && html.includes('colQuitter()'));
	for (const interdit of ['colConstruire', 'colChantier(', 'colFeu', 'colOuvrirEmbauche', 'colExclure', 'colRepondre', 'colReparer', 'Carnet'])
		assert.ok(!html.includes(interdit), 'l\'associé voit ' + interdit);
});

test('un chantier ouvert ferme les autres ; un statut payé repropose les modèles au fondateur', () => {
	const ouvert = gerant('fondateur', { chantier: { genre: 'fortification', label: 'Palissade', cout: 100, verse: 0, reste: 100 } });
	assert.ok(/data-objet="palissade" disabled/.test(colOngletDefenseHtml(ouvert)));
	assert.ok(!colOngletPopulationHtml(ouvert).includes('data-genre="statut"'));
	const paye = gerant('fondateur', { chantier: { genre: 'statut', label: 'Statut de Hameau', cout: 100, verse: 100, reste: 0 },
		modeles: [{ id: 'lieu:m1', label: 'Hameau', image: 'h.png', route: 'maps', partages: [], generique: true },
			{ id: 'lieu:m2', label: 'Hameau des bois', image: 'b.png', route: 'towns', partages: ['foret'], generique: false }] });
	const html = colOngletPopulationHtml(paye);
	assert.ok(html.includes('colPalier()') && !html.includes('colFinancer'));
	assert.strictEqual((html.match(/checked/g) || []).length, 1, 'le premier modèle seul est présélectionné');
	assert.ok(html.indexOf('lieu:m1') < html.indexOf('lieu:m2') && html.includes('src="/towns/b.png"'));
	assert.ok(!colOngletPopulationHtml(gerant('associe', { chantier: paye.chantier, modeles: paye.modeles })).includes('colPalier()'));
});

test('fonder : le refus se dit, le bouton attend un modèle', () => {
	const base = { site: SITE_CHIFFRES, charte: { cite: 'c', label: 'Auxerre' }, cites: [{ id: 'c', label: 'Auxerre' }, { id: 'd', label: 'Sens' }],
		palier: { label: 'Campement' }, mes_implantations: [],
		modeles: [{ id: 'lieu:m1', label: 'Campement', image: 'c.jpg', route: 'battle_maps', partages: [], generique: true }] };
	const refuse = colFonderHtml(Object.assign({}, base, { peut_fonder: false, refus: 'Trop près d\'une Cité-État', purse: { cuivre: 99999 } }));
	assert.ok(refuse.includes('Trop près') && !refuse.includes('colFonder()') && refuse.includes('Auxerre ou Sens'));
	const riche = colFonderHtml(Object.assign({}, base, { peut_fonder: true, purse: { cuivre: 40000 } }));
	assert.ok(riche.includes('colFonder()') && !/<button class="sh-drop-btn" disabled/.test(riche) && riche.includes('id="col-nom"'));
});

test('charte : prix, règles, bouton fermé sans les fonds ou avec une charte en main', () => {
	const base = { cite: MECHANT, maitre: MECHANT, prix: 40000, peut_acheter: true, refus: '', charte: null,
		reglages: { rang_min: 'C', distance_cite_min: 1, distance_implantation_min: 4, implantations_par_pays: 1 } };
	const ok = colCharteHtml(Object.assign({}, base, { purse: { cuivre: 40000 } }));
	assert.ok(!ok.includes('<script>') && ok.includes('colAcheterCharte()') && !/disabled/.test(ok) && ok.includes('Rang C'));
	assert.ok(ok.includes('point de connexion') && !ok.includes('Cité-État'));
	assert.ok(colCharteHtml(Object.assign({}, base, { purse: { cuivre: 40000 }, reglages: Object.assign({}, base.reglages, { distance_cite_min: 3 }) })).includes('3 cases de toute Cité-État'));
	assert.ok(/disabled/.test(colCharteHtml(Object.assign({}, base, { purse: { cuivre: 1 } }))));
	const tenue = colCharteHtml(Object.assign({}, base, { peut_acheter: false, refus: 'déjà', charte: { label: 'Sens' }, purse: { cuivre: 99999 } }));
	assert.ok(/disabled/.test(tenue) && tenue.includes('signée à Sens'));
});

test('guilde : le visiteur la rejoint, le maître ouvre l\'échelon, seuls les retours se reçoivent', () => {
	const g = { existe: true, nom: MECHANT, echelon: 'Auberge', fonctions: ['recrutement', 'expeditions', 'coffre'], titre: null,
		membres: [{ nom: MECHANT, titre: 'maitre' }], missions: [], compagnons: [], expeditions: [], coffre: null, suivant: null };
	const vis = colGuildeHtml(g, 'visiteur', {});
	assert.ok(!vis.includes('<script>') && vis.includes("colGuilde('rejoindre')") && !vis.includes('colOuvrirGuilde'));
	const maitre = colGuildeHtml(Object.assign({}, g, { titre: 'maitre', suivant: { label: 'Maison', prix: 1, refus: '' },
		missions: [{ id: 'patrouille', label: MECHANT, duree_s: 3600, difficulte: 5, recompense: 10 }],
		compagnons: [{ id: 'aventurier:1', nom: MECHANT, niveau: 2 }],
		expeditions: [{ id: 'x1', mission: MECHANT, par: MECHANT, retour: 1, revenue: true, chance: 0.5, mienne: true },
			{ id: 'x2', mission: 'm', par: 'p', retour: 1, revenue: false, chance: 0.5, mienne: true }],
		coffre: [{ index: 0, nom: MECHANT, icon: '' }], peut_retirer: true, sac: [{ index: 0, item_id: 'item:a', nom: MECHANT, icon: '' }] }), 'fondateur', {});
	assert.ok(!maitre.includes('<script>') && maitre.includes('colOuvrirGuilde()') && !maitre.includes("colGuilde('quitter')"));
	assert.strictEqual((maitre.match(/colAccueillir/g) || []).length, 1, 'seul le groupe revenu se reçoit');
	assert.ok(maitre.includes('colEnvoyer(this)') && maitre.includes('colCoffreRetirer') && maitre.includes('colCoffreDeposer'));
	const avant = colGuildeHtml({ existe: false, suivant: { label: 'Auberge', prix: 1, palier: 'Village', refus: 'palier' } }, 'associe', {});
	assert.ok(avant.includes('Fonder la guilde') && !avant.includes('colOuvrirGuilde'));
});

test('rangements : autorisations et mouvements au fondateur, flèche « réserves » des seuls objets acceptés', () => {
	// Le reste est le panneau du coffre d'une propriété (`renderCoffre` de /play), hors de ce harnais.
	assert.strictEqual(colRangementsExtraHtml({ associes: null, mouvements: null }), '', 'associé : rien de plus');
	const fondateur = colRangementsExtraHtml({ associes: [{ id: 'character:b', nom: MECHANT, retrait: false },
		{ id: 'character:c', nom: 'Milo', retrait: true }], mouvements: [{ at: 1, texte: MECHANT, genre: 'entrepot' }] });
	assert.ok(!fondateur.includes('<script>') && (fondateur.match(/colAutoriser\(this\)/g) || []).length === 2);
	assert.ok(fondateur.includes('data-retrait="1"') && fondateur.includes('Retirer l\'autorisation'));
	assert.ok(fondateur.includes('Mouvements de l\'entrepôt') && fondateur.includes('&lt;script&gt;'));
	assert.ok(colRangementsExtraHtml({ associes: [], mouvements: [] }).includes('Aucun mouvement'));
	const btn = colVerserBtn({ _id: 'item:pain' }, 'aventurier:1#0', 2, { 'item:pain': MECHANT });
	assert.ok(btn.includes('data-sac="aventurier:1#0"') && btn.includes('data-idx="2"') && btn.includes('colVerserReserves(this)'));
	assert.ok(!btn.includes('<script>'));
	assert.strictEqual(colVerserBtn({ _id: 'item:epee' }, '', 0, { 'item:pain': 'Nourriture' }), '', 'objet sans usage : pas de flèche');
	const colons = colColonsHtml({ cite: MECHANT, convoi: { nombre: 3, label: MECHANT }, offres: [{ id: 'i', label: MECHANT, nombre: 0, refus: MECHANT }] });
	assert.ok(!colons.includes('<script>') && /disabled/.test(colons) && colons.includes('3 colon'));
});

test('boutiques : une ligne « Acheter » par métier, sans bois ni matériaux, à part des bâtiments', () => {
	const d = gerant('fondateur', { catalogue: [
		{ id: 'habitation', nature: 'repere', label: 'Habitation', icone: '🏠', description: '', prix: 5000, bois: 10, materiaux: 2, refus: '', categorie: null },
		{ id: 'boutique', nature: 'sous_lieu', label: MECHANT, icone: '🍞', description: '', prix: 20000, bois: 0, materiaux: 0, refus: '', categorie: 'boulangerie', grande: false },
		{ id: 'boutique', nature: 'sous_lieu', label: 'Grande boulangerie', icone: '🍞', description: '', prix: 200000, bois: 0, materiaux: 0, refus: 'palier', categorie: 'grande_boulangerie', grande: true }],
		purse: { cuivre: 999999 } });
	const html = colOngletBatimentsHtml(d);
	assert.ok(!html.includes('<script>') && html.includes('<h3>🏪 Boutiques</h3>'));
	assert.strictEqual((html.match(/>Acheter</g) || []).length, 2);
	assert.ok(html.includes('data-categorie="boulangerie"') && html.includes('grande maison'));
	assert.ok(/data-categorie="grande_boulangerie" disabled/.test(html), 'la grande maison attend son palier');
	assert.ok(!html.includes('col-categorie'), 'plus de sélecteur de métier');
});

test('🏷️ icône de carte : au fondateur seul, « Aucune » tant qu’elle n’est pas imposée', () => {
	const choix = [{ fichier: 'hameau_icon.webp', label: 'Générique', generique: true },
		{ fichier: 'hameau_icon_x".webp', label: MECHANT, generique: false }];
	const libre = colOngletSiteHtml(gerant('fondateur', { icone_carte: { courante: null, choix, obligatoire: false } }));
	assert.ok(libre.includes('Icône sur la carte du pays') && !libre.includes('<script>'));
	assert.ok(/data-fichier="" aria-pressed="true"/.test(libre), '« Aucune » cochée sans icône');
	assert.ok(libre.includes('data-fichier="hameau_icon_x&quot;.webp"'), 'nom de fichier échappé');
	const imposee = colOngletSiteHtml(gerant('fondateur', { icone_carte: { courante: 'hameau_icon.webp', choix, obligatoire: true } }));
	assert.ok(!imposee.includes('data-fichier=""') && /data-fichier="hameau_icon.webp" aria-pressed="true"/.test(imposee));
	const vide = colIconeHtml({ courante: null, choix: [], obligatoire: true });
	assert.ok(vide.includes("Aucune icône n'existe encore"));
	for (const role of ['associe', 'visiteur'])
		assert.ok(!colOngletSiteHtml(gerant(role, { icone_carte: { courante: null, choix, obligatoire: false } })).includes('Icône sur la carte'));
});

test('don depuis le sac d’un compagnon : son sac est resynchronisé, après celui du principal', () => {
	const appels = [];
	globalThis._applyInventoryPayload = p => appels.push(['principal', p]);
	globalThis._resyncSacPorteur = (id, p) => appels.push([id, p]);
	const principal = { inventaire: [] }, sacBo = { inventaire: [], charge: 0 };
	colRendre(visiteur({ inventaire_payload: principal, compagnon_id: 'aventurier:1', compagnon: sacBo }));
	assert.deepStrictEqual(appels, [['principal', principal], ['aventurier:1', sacBo]]);
	appels.length = 0;
	colRendre(visiteur({ inventaire_payload: principal }));
	assert.deepStrictEqual(appels, [['principal', principal]], 'don du principal : aucun sac de porteur');
});

test('approvisionnement : consignes au fondateur seul, lecture pour l\'associé, rien au visiteur', () => {
	const appro = {
		intendant: true, charretier: true, metiers: { materiaux: 3.75 }, autonome: { bois: 0.6 },
		consignes: [{ stock: 'bois', label: MECHANT, acheter: true, plafond_jour: 300 }],
		livraisons: [{ stock: 'bois', label: 'Bois', unites: 12, cite: MECHANT, arrivee: Date.now() / 1000 + 3600 }],
	};
	const f = colOngletSiteHtml(gerant('fondateur', { approvisionnement: appro }));
	assert.ok(f.includes('colConsigne(this)') && f.includes('class="col-consigne-plafond" data-stock="bois"'));
	assert.ok(!f.includes(MECHANT) && f.includes('Bois +0.6 / jour') && f.includes('de &lt;script&gt;'));
	assert.ok(f.includes('Métiers au poste') && f.includes('materiaux +3.75 / jour') && f.indexOf('materiaux +3.75 / jour') < f.indexOf('Sans métier'), 'production des métiers, avant le glanage');
	const a = colOngletSiteHtml(gerant('associe', { approvisionnement: appro }));
	assert.ok(a.includes('🧺 Approvisionnement') && !a.includes('colConsigne') && !a.includes(MECHANT));
	assert.ok(!colOngletSiteHtml(gerant('fondateur')).includes('🧺'), 'sans bloc, aucune section');
	assert.ok(!colOngletPopulationHtml(gerant('fondateur', { approvisionnement: appro })).includes('🧺'), 'plus sur l\'onglet Population');
	assert.ok(!tout(visiteur()).includes('🧺'));
});

test('onglet Site : réserves puis approvisionnement, AVANT le tableau des besoins', () => {
	const d = gerant('fondateur', { stocks: [{ stock: 'bois', label: MECHANT, quantite: 1, seuil: 5, capacite: 50 }],
		approvisionnement: { intendant: false, autonome: {}, consignes: [], livraisons: [] }, besoins: [{ label: 'Bois' }] });
	const site = colOngletSiteHtml(d);
	const r = site.indexOf('📦 Réserves'), a = site.indexOf('🧺 Approvisionnement'), b = site.indexOf('📋 Tableau des besoins');
	assert.ok(r >= 0 && r < a && a < b, 'ordre : Réserves, Approvisionnement, Besoins');
	assert.ok(!site.includes('<script>') && site.includes('⚠️ &lt;script&gt;'));
	assert.ok(!colOngletPopulationHtml(d).includes('📦 Réserves'), 'plus sur l\'onglet Population');
	assert.ok(!tout(visiteur()).includes('📦 Réserves'));
});

test('réserves en jauges : seuil, solde par jour, autonomie', () => {
	const d = gerant('fondateur', { stocks: [
		{ stock: 'bois', label: 'Bois', quantite: 6, capacite: 60, seuil: 18, par_jour: -3, jours: 2 },
		{ stock: 'nourriture', label: MECHANT, quantite: 30, capacite: 60, seuil: 10, par_jour: 1.5, jours: null },
		{ stock: 'medicaments', label: 'Médicaments', quantite: 0, capacite: 60, seuil: 0, par_jour: 0, jours: null }] });
	const r = colReservesHtml(d);
	assert.ok(!r.includes('<script>'));
	assert.ok(r.includes('width:10.0%') && r.includes('left:30.0%'), 'remplissage et repère du seuil en %');
	assert.ok(r.includes('col-barre bas') && r.includes('⚠️ Bois'), 'sous le seuil : barre basse');
	assert.ok(r.includes('−3 / jour · ≈ 2 jours') && r.includes('+1.5 / jour · se remplit') && r.includes('±0 / jour · stable'));
	assert.ok(colReservesHtml(gerant('fondateur')).includes('Bois : 1 / 60') && !colReservesHtml(gerant('fondateur')).includes('/ jour'),
		'payload sans solde : jauge seule');
	assert.strictEqual(_colJours(0.4), 'moins d\'un jour');
	assert.strictEqual(_colJours(90), 'plus de 60 jours');
});

test('dons groupés par sac et objet, « Tout donner », pastilles par réserve', () => {
	const pain = { sac: 'character:v', item_id: 'item:pain', nom: MECHANT, icon: '🍞', stock: 'nourriture', stock_label: 'Nourriture', unites: 2 };
	const d = visiteur({ stocks_ouverts: [{ stock: 'nourriture', label: 'Nourriture' }, { stock: 'bois', label: 'Bois' }],
		dons_possibles: [Object.assign({}, pain, { index: 0 }), Object.assign({}, pain, { index: 3 }),
			Object.assign({}, pain, { index: 0, sac: 'aventurier:1', porteur: 'Bo' }),
			{ sac: 'character:v', index: 1, item_id: 'item:buche', nom: 'Bûche', icon: '🪵', stock: 'bois', stock_label: 'Bois', unites: 1.5 }] });
	_colDonsFiltre = '';
	const h = colDonsHtml(d);
	assert.strictEqual((h.match(/onclick="colDonner\(this\)"/g) || []).length, 4, '3 lignes, une seule avec « Tout donner »');
	assert.ok(h.includes('× 2') && h.includes('(tout : +4)') && h.includes('data-tout="1"'));
	assert.ok(h.includes('col-filtre bas') && h.includes('⚠️ Bois'), 'le bois manque (besoins) : pastille en avant');
	_colDonsFiltre = 'bois';
	const b = colDonsHtml(d);
	assert.ok(b.includes('Bûche') && !b.includes('Nourriture +'), 'filtre sur le bois');
	_colDonsFiltre = 'medicaments';
	assert.ok(colDonsHtml(d).includes('Bûche') && _colDonsFiltre === '', 'filtre sans objet : retombe sur tout');
	assert.ok(!colDonsHtml(visiteur()).includes('col-filtres'), 'une seule réserve : pas de pastilles');
});

test('pastilles d\'alerte des onglets ; onglet mémorisé par implantation', () => {
	assert.deepStrictEqual(Object.keys(colAlertes(gerant('fondateur'))), ['site'], 'besoins ⇒ Site');
	const attaque = colAlertes(gerant('fondateur', { besoins: [], attaque_en_cours: true }));
	assert.deepStrictEqual(Object.keys(attaque), ['defense']);
	const pret = gerant('fondateur', { besoins: [], palier_suivant: Object.assign({}, gerant('fondateur').palier_suivant, { pret: true }) });
	assert.ok(colAlertes(pret).population && !colAlertes(Object.assign({}, pret, { role: 'associe' })).population, 'décision du fondateur seul');
	assert.ok(colAlertes(gerant('fondateur', { chantier: { genre: 'statut', reste: 0, cout: 1, verse: 1, label: 'x' } })).population);
	const html = colImplantationHtml(gerant('fondateur', { attaque_en_cours: true }), 'site');
	assert.ok(/data-onglet="defense"[^>]*title="Le lieu est attaqué">[^<]*<span class="col-alerte"/.test(html));
	const memo = {};
	globalThis.localStorage = { getItem: k => memo[k] || null, setItem: (k, v) => { memo[k] = v; } };
	assert.strictEqual(_colOngletLu('implantation:a'), 'site');
	_colOngletEcrit('implantation:a', 'batiments');
	assert.strictEqual(_colOngletLu('implantation:a'), 'batiments');
	assert.strictEqual(_colOngletLu('implantation:b'), 'site', 'par implantation');
	globalThis.localStorage = { getItem: () => { throw new Error('bloqué'); }, setItem: () => { throw new Error('bloqué'); } };
	assert.strictEqual(_colOngletLu('implantation:a'), 'site', 'stockage bloqué : Site');
	_colOngletEcrit('implantation:a', 'defense');
	assert.strictEqual(colImplantationHtml(gerant('fondateur'), 'inconnu'), colImplantationHtml(gerant('fondateur'), 'site'));
});

test('carnet : onglet du fondateur, filtré par genre, lignes anciennes en « divers »', () => {
	const d = gerant('fondateur');
	assert.ok(!colOngletSiteHtml(d).includes('📓 Carnet'), 'plus sur l\'onglet Site');
	_colCarnetFiltre = '';
	const c = colCarnetHtml(d);
	assert.ok(!c.includes('<script>') && c.includes('data-genre="don"') && c.includes('data-genre="divers"'));
	_colCarnetFiltre = 'divers';
	const f = colCarnetHtml(d);
	assert.ok(f.includes('Grand feu.') && !f.includes('&lt;script&gt;'));
	assert.ok(!colImplantationHtml(gerant('associe'), 'site').includes('data-onglet="carnet"'));
	assert.strictEqual(colImplantationHtml(gerant('associe'), 'carnet'), colImplantationHtml(gerant('associe'), 'site'));
	_colCarnetFiltre = '';
});

test('bâtiments : état, postes vacants (« Engager » au fondateur), mini-plan, barre de chantier', () => {
	const d = gerant('fondateur', { batiments: [
		{ id: 'b_1', label: 'Forge', icone: '⚒️', pos: [3, 4], endommage: false,
			postes: [{ metier: 'forgeron', label: 'Forgeron', places: 2, tenus: [{ id: 'employe:x', nom: 'Jehan' }] }] },
		{ id: 'b_2', label: MECHANT, icone: '🏠', pos: [1, 1], endommage: true, postes: [] }],
		plan: { image: '/towns/colonie a.jpg', dimensions: { x: 40, y: 20 }, entrees: [[19, 19]] } });
	const h = colOngletBatimentsHtml(d);
	assert.ok(!h.includes('<script>'));
	assert.ok(h.includes('🟢 en service') && h.includes('1 poste vacant') && h.includes('⬜ Forgeron 1/2'));
	assert.ok(h.includes('🔴 endommagé'));
	assert.strictEqual((h.match(/>Engager</g) || []).length, 1);
	assert.ok(!colOngletBatimentsHtml(Object.assign({}, d, { role: 'associe' })).includes('>Engager<'));
	assert.ok(h.includes('viewBox="0 0 40 20"') && h.includes('aspect-ratio:40 / 20') && h.includes('colonie%20a.jpg'));
	assert.ok(h.includes('cx="3.5" cy="4.5"') && h.includes('cx="19.5" cy="19.5"') && h.includes('cx="1.5" cy="2.5"'), 'bâtiment, entrée, vous');
	assert.strictEqual(colPlanHtml(gerant('fondateur')), '', 'sans plan : rien');
	const ch = colChantierHtml(gerant('fondateur', { chantier: { genre: 'fortification', label: 'Palissade', cout: 200, verse: 50, reste: 150 } }));
	assert.ok(ch.includes('width:25.0%') && ch.includes('(25 %)'));
});

test('en-tête : 📦 Rangements aux gérants seulement', () => {
	assert.ok(colEnteteHtml(gerant('fondateur')).includes('openColonieRangements()'));
	assert.ok(colEnteteHtml(gerant('associe')).includes('petit coffre'));
	assert.ok(!colEnteteHtml(visiteur()).includes('openColonieRangements'));
	assert.ok(!colOngletSiteHtml(gerant('fondateur')).includes('openColonieRangements'), 'plus en bas du Site');
});

test('vente du surplus : un interrupteur au libellé fixe, au fondateur seul', () => {
	const poste = vend => ({ metier: 'bucheron', label: 'Bûcheron', places: 1, tenus: [{ id: 'employe:x', nom: MECHANT, vend }] });
	const d = vend => gerant('fondateur', { batiments: [{ id: 'b', label: 'Entrepôt', icone: '📦', pos: [1, 1], postes: [poste(vend)] }] });
	const oui = colOngletBatimentsHtml(d(true)), non = colOngletBatimentsHtml(d(false));
	for (const h of [oui, non]) {
		assert.ok(h.includes('role="switch"') && h.includes('Vend son surplus aux boutiques') && h.includes('onchange="colVente(this)"'));
		assert.ok(!h.includes('💰 vend') && !h.includes('🔒 garde') && !h.includes('<script>'));
	}
	assert.ok(/type="checkbox" role="switch" data-id="employe:x" checked/.test(oui) && !/data-id="employe:x" checked/.test(non));
	assert.ok(!colOngletBatimentsHtml(Object.assign({}, d(true), { role: 'associe' })).includes('role="switch"'), 'associé : lecture');
	assert.ok(!colOngletBatimentsHtml(gerant('fondateur')).includes('role="switch"'), 'PNJ non producteur (vend absent) : rien');
});

test('bâtiments : un groupe accordéon par type (boutiques par famille), tri automatique, groupe ouvert gardé', () => {
	const b = (id, type, groupe, label, extra) => Object.assign({ id, type, groupe, label, icone: '🏠', pos: [1, 1], postes: [] }, extra);
	const d = gerant('fondateur', { purse: { cuivre: 100 }, batiments: [
		b('e2', 'entrepot', 'Entrepôt', 'Entrepôt', { pos: [5, 2] }),
		b('g1', 'poste_garde', 'Poste de garde', 'Poste de garde'),
		b('e1', 'entrepot', 'Entrepôt', 'Entrepôt', { pos: null }),
		b('e3', 'entrepot', 'Entrepôt', 'Entrepôt', { endommage: true }),
		b('s1', 'boutique', 'Boutique', 'Boutique — Boucherie', { famille: 'vivres' }),
		b('s2', 'boutique', 'Boutique', 'Boutique — Forge', { famille: 'armes' }),
		b('s3', 'boutique', 'Boutique', 'Boutique — Auberge', { famille: 'vivres' })],
		catalogue: [
			{ id: 'boutique', nature: 'sous_lieu', categorie: 'tannerie', famille: 'artisanat', label: 'Tannerie', prix: 10 },
			{ id: 'boutique', nature: 'sous_lieu', categorie: 'boulangerie', famille: 'vivres', label: 'Boulangerie', prix: 10 },
			{ id: 'boutique', nature: 'sous_lieu', categorie: 'boucherie', famille: 'vivres', label: 'Boucherie', prix: 10, refus: 'déjà là' },
			{ id: 'tour', nature: 'batiment', label: 'Tour', prix: 10 },
			{ id: 'abri', nature: 'batiment', label: 'Abri', prix: 10 }] });
	const h = colOngletBatimentsHtml(d);
	const groupes = [...h.matchAll(/<details class="acc-groupe" name="acc-batiments" data-liste="batiments" data-cle="([^"]+)"/g)].map(m => m[1]);
	assert.deepStrictEqual(groupes, ['boutique:armes', 'boutique:vivres', 'type:entrepot', 'type:poste_garde'], 'un groupe par type, triés par titre');
	const entrepots = h.slice(h.indexOf('data-cle="type:entrepot"'), h.indexOf('data-cle="type:poste_garde"'));
	assert.ok(entrepots.includes('<span class="acc-n">3</span>') && entrepots.includes('1 à poser · 1 endommagé'));
	const ordre = [...entrepots.matchAll(/data-batiment="(e\d)" onclick="colPoser/g)].map(m => m[1]);
	assert.deepStrictEqual(ordre, ['e1', 'e3', 'e2'], 'à poser, endommagé, puis en service');
	const vivres = h.slice(h.indexOf('data-cle="boutique:vivres"'));
	assert.ok(vivres.indexOf('Auberge') < vivres.indexOf('Boucherie'), 'boutiques triées par nom');
	assert.ok(!/ open ontoggle/.test(h), 'tout fermé au départ');
	// Catalogue : construire trié (payable d'abord, puis nom) ; boutiques en groupes par famille.
	assert.ok(h.indexOf('🏠 Abri') < h.indexOf('🏠 Tour') || h.indexOf('> Abri') < h.indexOf('> Tour'));
	const cat = [...h.matchAll(/name="acc-boutiques" data-liste="boutiques" data-cle="([^"]+)"/g)].map(m => m[1]);
	assert.deepStrictEqual(cat, ['artisanat', 'vivres']);
	const cv = h.slice(h.indexOf('data-cle="vivres"'));
	assert.ok(cv.indexOf('Boulangerie') < cv.indexOf('Boucherie'), 'achetable avant refusé');
	// Le groupe ouvert est gardé au redessin.
	accordeonBascule({ open: true, dataset: { liste: 'batiments', cle: 'type:entrepot' } });
	assert.ok(colOngletBatimentsHtml(d).includes('data-cle="type:entrepot" open ontoggle'));
	accordeonBascule({ open: false, dataset: { liste: 'batiments', cle: 'type:poste_garde' } });
	assert.ok(colOngletBatimentsHtml(d).includes('data-cle="type:entrepot" open ontoggle'), 'la fermeture d’un autre groupe ne touche pas l’ouvert');
	accordeonBascule({ open: false, dataset: { liste: 'batiments', cle: 'type:entrepot' } });
	assert.ok(!/ open ontoggle/.test(colOngletBatimentsHtml(d)));
	assert.ok(!h.includes('<script>'));
});

console.log(`OK — ${n} tests du panneau de colonisation.`);

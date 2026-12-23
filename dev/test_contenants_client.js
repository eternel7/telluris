// dev/test_contenants_client.js
//
// Tests d'EXÉCUTION du JavaScript des CONTENANTS (templates/play_town_telluris.html).
//
//   node dev/test_contenants_client.js     # sort en code 1 au premier échec
//
// POURQUOI : la fenêtre 👜 grise les flèches que le serveur refuserait (utils/contenants.py,
// routers/contenants.py) et annonce la marée du Sac de Manannán. Classes de bug :
//
//   1. Un contenant proposé au rangement dans un autre (le serveur répond 409).
//   2. Un objet trop lourd pour la place restante, ou pour la charge du porteur à la sortie.
//   3. Hors marée, la charge est MASQUÉE (0) : le client ne doit pas en déduire « vide, tout
//      rentre » ni « plein » — il laisse le serveur trancher.
//   4. Le texte de marée lit des epochs en SECONDES (Date.now() / 1000).
//
// MÉTHODE : identique à dev/test_fiche_objet_client.js — extraction par nom, `runInThisContext`.

const path = require('path');
const assert = require('assert');
const vm = require('vm');

const TEMPLATE = path.join(__dirname, '..', 'templates', 'play_town_telluris.html');
const { lireAvecIncludes, scriptsInline } = require('./_template_js');
const js = scriptsInline(lireAvecIncludes(TEMPLATE));
assert.ok(js, 'aucun bloc <script> trouvé dans ' + TEMPLATE);

function extraire(nom, source = js) {
	const debut = source.indexOf('function ' + nom + '(');
	assert.ok(debut >= 0, 'fonction ' + nom + ' introuvable');
	let prof = 0;
	for (let j = source.indexOf('{', debut); j < source.length; j++) {
		if (source[j] === '{') prof++;
		else if (source[j] === '}' && --prof === 0) return source.slice(debut, j + 1);
	}
	throw new Error('accolades déséquilibrées dans ' + nom);
}

for (const nom of ['_dureeCourte', '_mareeTexte', '_contenanceTexte', '_ctnPeutRanger', '_ctnPeutSortir']) {
	vm.runInThisContext(extraire(nom));
}

let ok = 0;
function test(nom, fn) {
	try { fn(); ok++; }
	catch (e) { console.error('✗ ' + nom + '\n  ' + e.message); process.exit(1); }
}

const besace = { capacite_kg: 100, accessible: true, charge_kg: 95, nb: 3, maree: false };
const pierre = { nom: 'Pierre', poids: 4 };
const lingot = { nom: 'Lingot', poids: 6 };

test('un contenant ne se range pas dans un autre', () => {
	const r = _ctnPeutRanger({ nom: 'Urne', poids: 8, contenant: { capacite_kg: 300 } }, besace);
	assert.strictEqual(r.ok, false);
	assert.ok(/autre/.test(r.titre));
});

test('place restante : 4 kg rentrent dans 5, 6 kg non', () => {
	assert.strictEqual(_ctnPeutRanger(pierre, besace).ok, true);
	assert.strictEqual(_ctnPeutRanger(lingot, besace).ok, false);
});

test('hors marée la charge est masquée : le client ne refuse pas sur la place', () => {
	const sac = { capacite_kg: 5, accessible: false, charge_kg: 0, nb: 0, maree: true };
	assert.strictEqual(_ctnPeutRanger(lingot, sac).ok, true);
	assert.strictEqual(_contenanceTexte(sac), '? / 5 kg');
});

test('sortir est borné par la charge du porteur (égalité admise, comme le serveur)', () => {
	assert.strictEqual(_ctnPeutSortir(pierre, 16, 20).ok, true);
	assert.strictEqual(_ctnPeutSortir(pierre, 16.5, 20).ok, false);
});

test('texte de contenance', () => {
	assert.strictEqual(_contenanceTexte(besace), '95.0 / 100 kg — 3 objets');
	assert.strictEqual(_contenanceTexte({ capacite_kg: 100, accessible: true, charge_kg: 0, nb: 0 }), '0.0 / 100 kg');
	assert.strictEqual(_contenanceTexte({ capacite_kg: 100, accessible: true, charge_kg: 0.2, nb: 1 }), '0.2 / 100 kg — 1 objet');
});

test('marée : rien pour un contenant ordinaire, durées en secondes epoch', () => {
	assert.strictEqual(_mareeTexte(besace, 1000), '');
	const basse = { maree: true, accessible: false, prochaine_maree_at: 1000 + 4 * 3600 + 12 * 60 };
	assert.ok(_mareeTexte(basse, 1000).includes('dans 4 h 12'));
	const haute = { maree: true, accessible: true, fin_maree_at: 1000 + 25 * 60 };
	assert.ok(_mareeTexte(haute, 1000).includes('dans 25 min'));
});

test('durée courte : jamais « 0 min » ni négatif', () => {
	assert.strictEqual(_dureeCourte(10), '1 min');
	assert.strictEqual(_dureeCourte(-5), '1 min');
	assert.strictEqual(_dureeCourte(3600), '1 h 00');
});

// ── Transmettre depuis le contenu (⇄) : aucune garde de charge du sac côté client ──
// Classe de bug : le bouton greffé hors de la ligne, ou adressé au sac au lieu du contenant.
globalThis.escapeHtml = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
vm.runInThisContext(extraire('_pcfLigne'));
vm.runInThisContext(require('fs').readFileSync(path.join(__dirname, '..', 'templates', 'scripts', 'transmettre.js'), 'utf8'));
for (const nom of ['_grpRentre']) vm.runInThisContext(extraire(nom));

test('ligne du contenu : ← sortir ET ⇄ transmettre, dans la même ligne, adressé au contenant', () => {
	const it = { idx: 2, _id: 'item:pierre', nom: 'Pierre', poids: 40 };
	const src = { porteur_id: 'character:moi', contenant_index: 1, contenant_item_id: 'item:besace' };
	const trm = transmettreBtn(src, it.idx, it, { compact: true });
	const html = _pcfLigne(it, it.idx, '←', '_ctnSortir', false, 'Trop lourd', 'gauche', null, null, null, trm);
	assert.ok(/^<div class="sh-inv-item">[\s\S]*_ctnSortir[\s\S]*ouvrirTransmettre\(event, this\)">⇄<\/button><\/div>$/.test(html));
	assert.ok(!/disabled/.test(trm), 'trop lourd pour le sac ne bloque pas le menu');
	assert.ok(/data-idx="2"/.test(trm) && /data-item="item:pierre"/.test(trm));
	const lu = JSON.parse(trm.match(/data-trm-src="([^"]*)"/)[1].replace(/&#34;/g, '"'));
	assert.deepStrictEqual(lu, src);
});

// ── Contenants comme DESTINATAIRES (menu ⇄, panneau 👥, butin de combat) ─────────
// Classes de bug : un contenant oublié de la liste (celui du porteur de la fiche compris),
// un contenant proposé comme destination d'un autre contenant, une place masquée (marée
// basse) prise pour « plein » ou « vide ».
const GRP = {
	principal: { id: 'character:moi', prenom: 'Moi', nom: '', charge: 10, charge_max: 20 },
	groupe: [], montures: [], sacs: {},
	contenants: [
		{ cle: 'character:moi#2', porteur_id: 'character:moi', porteur_nom: 'Moi', index: 2,
		  item_id: 'item:besace', nom: 'Besace', libre: 3, accessible: true },
		{ cle: 'monture:ane#0', porteur_id: 'monture:ane', porteur_nom: 'Grison', index: 0,
		  item_id: 'item:sac_maree', nom: 'Sac de Manannán', libre: null, accessible: false },
	],
};

test('menu ⇄ depuis le sol : les contenants du groupe, celui de la fiche ouverte compris', () => {
	const out = destinationsTransmettre(GRP, { sol: true }, { poids: 4 }).filter(d => d.cible.contenant_index != null);
	assert.deepStrictEqual(out.map(p => p.cle), ['character:moi#2', 'monture:ane#0']);
	assert.strictEqual(out[0].rentre, false, 'besace : 3 kg libres pour 4 kg');
	assert.strictEqual(out[1].rentre, true, 'marée basse : place inconnue, le serveur tranche');
	assert.strictEqual(out[1].cible.porteur_id, 'monture:ane');
});

test('menu ⇄ : un contenant ne va jamais dans un autre', () => {
	const out = destinationsTransmettre(GRP, { sol: true }, { poids: 0.5, contenant: {} });
	assert.ok(out.filter(d => d.cible.contenant_index != null).every(p => !p.rentre));
});

test('panneau 👥 : _grpRentre vers un contenant', () => {
	const dest = { charge: 7, charge_max: 10, contenant: { accessible: true } };
	assert.strictEqual(_grpRentre({ poids: 3 }, dest), true);
	assert.strictEqual(_grpRentre({ poids: 3.5 }, dest), false);
	assert.strictEqual(_grpRentre({ poids: 1, contenant: {} }, dest), false);
	assert.strictEqual(_grpRentre({ poids: 999 }, { charge: 0, charge_max: 5, contenant: { accessible: false } }), true);
	// Sac ordinaire : arithmétique inchangée.
	assert.strictEqual(_grpRentre({ poids: 10 }, { charge: 10, charge_max: 20 }), true);
});

// Combat : clés d'attribution et jauges (templates/combat_telluris.html).
const COMBAT = path.join(__dirname, '..', 'templates', 'combat_telluris.html');
const jsCombat = scriptsInline(lireAvecIncludes(COMBAT));
for (const nom of ['lootMembers', 'lootContenants', 'lootCle', 'lootJauge', '_lootEsc']) {
	vm.runInThisContext(extraire(nom, jsCombat));
}
globalThis.state = {
	joueurs: [{ id: 'joueur_0', character_id: 'character:moi', nom: 'Moi', charge: 5, charge_max: 50 },
			  { id: 'joueur_1', character_id: 'protege:x', est_protege: true }],
	contenants_butin: [
		{ character_id: 'character:moi', index: 1, nom: 'Besace', charge_kg: 2, capacite_kg: 10, libre: 8 },
		{ character_id: 'protege:x', index: 0, nom: 'Sac', charge_kg: 0, capacite_kg: 10, libre: 10 },
	],
};

test('butin : un contenant d\'un non-bénéficiaire (escorté) n\'est pas proposé', () => {
	assert.deepStrictEqual(lootContenants().map(c => c.character_id), ['character:moi']);
});

test('butin : clé membre vs contenant, jauge du contenant', () => {
	assert.strictEqual(lootCle('character:moi', ''), 'character:moi');
	assert.strictEqual(lootCle('character:moi', '1'), 'character:moi#1');
	assert.strictEqual(lootCle('', '1'), '');
	const g = lootJauge('character:moi#1');
	assert.strictEqual(g.base, 2); assert.strictEqual(g.max, 10); assert.strictEqual(g.inconnu, false);
	assert.strictEqual(lootJauge('character:moi').max, 50);
});

test('butin : le nom d\'un contenant est échappé', () => {
	assert.strictEqual(_lootEsc('<b>"Fonte" d\'Ané</b>'), '&lt;b&gt;&quot;Fonte&quot; d&#39;Ané&lt;/b&gt;');
});

// ── Fenêtre 👜 : tri par nom et fiche au clic, comme le coffre et le panneau 👥 ──────
// Classes de bug : un ordre d'affichage qui change l'ADRESSE serveur (index d'origine perdu),
// un nom non cliquable, une fiche qui lit la position affichée au lieu de l'`idx` réel.
for (const nom of ['_sortedOrder', 'renderContenant', 'openItemDetail']) vm.runInThisContext(extraire(nom));
test('fenêtre 👜 : colonnes triées par nom, index d\'origine et fiche conservés', () => {
	const els = {};
	globalThis.document = { getElementById: id => (els[id] = els[id] || { id, textContent: '', innerHTML: '', classList: { remove() {} } }) };
	Object.assign(globalThis, {
		_currentCharge: () => 1, _chargeMax: 50, porteurActifId: () => 'character:moi',
		_GRP_SENS: {}, SLOT_LABELS: {}, _slots: {}, _renderItemDetail() {},
	});
	globalThis._inventaire = [{ _id: 'item:z', nom: 'Zinc', poids: 1 }, { _id: 'item:b', nom: 'Besace', poids: 1, contenant: {} },
		{ _id: 'item:a', nom: 'Ambre', poids: 1 }];
	globalThis._ctnEtat = { index: 1, item_id: 'item:b', contenant: { nom: 'Besace', accessible: true, capacite_kg: 10, charge_kg: 2,
		contenu: [{ idx: 0, _id: 'item:p', nom: 'Pierre', poids: 1 }, { idx: 1, _id: 'item:c', nom: 'Corde', poids: 1 }] } };
	renderContenant();
	const sac = els['ctn-sac'].innerHTML, dedans = els['ctn-contenu'].innerHTML;
	assert.ok(sac.indexOf('Ambre') < sac.indexOf('Zinc') && !/Besace/.test(sac), 'sac trié, contenant ouvert absent');
	const ambre = sac.split('<div class="sh-inv-item">').find(l => /Ambre/.test(l));
	assert.ok(/data-idx="2"/.test(ambre) && /openItemDetail\('ctn_sac',2\)/.test(ambre), 'Ambre garde son index 2');
	assert.ok(dedans.indexOf('Corde') < dedans.indexOf('Pierre'), 'contenu trié');
	assert.ok(/openItemDetail\('ctn_contenu',1\)/.test(dedans), 'Corde ouvre sa fiche par son idx réel');
	openItemDetail('ctn_contenu', 1);
	assert.strictEqual(_itemDetailState.item.nom, 'Corde');
	openItemDetail('ctn_sac', 2);
	assert.strictEqual(_itemDetailState.item.nom, 'Ambre');
	assert.strictEqual(_itemDetailState.mode, 'mono', 'lecture seule : le transfert reste sur la flèche');
});

// ── ✏️ Renommer un contenant : même fiche, même formulaire que l'équipement ──────────
// Classes de bug : bouton absent (la fiche d'un contenant est en mode 'mono'), nom courant non
// pré-rempli, mauvais exemplaire adressé parmi plusieurs coffres identiques.
for (const nom of ['escapeHtml', '_titreObjet', '_renommerBtn', '_ouvrirRenommage', '_renderMono']) vm.runInThisContext(extraire(nom));
vm.runInThisContext('async ' + extraire('_validerRenommage'));
(async () => {
	const coffre = { _id: 'item:coffre', nom: 'Herbes', nom_origine: 'Coffre', slots: [], contenant: { capacite_kg: 100, accessible: true } };
	const input = { value: '', focus() {} };
	let envoye = null, rouvert = null;
	Object.assign(globalThis, {
		document: { getElementById: () => input }, _renderItemDetail() {}, _renderCmpTable: () => '', livreImagesHtml: () => '',
		_carteBtn: () => '', _livreLireBtn: () => '', _estConsommable: () => false, _estCoupable: () => false,
		_estDecoupable: () => false, transmettreBtn: () => '', _actionBody: x => x, _applyInventoryPayload() {}, showToast() {},
		openItemDetail: (source, idx) => { rouvert = [source, idx]; },
		fetch: async (url, o) => { envoye = [url, JSON.parse(o.body)]; return { ok: true, json: async () => ({}) }; },
	});
	const fiche = (source, item) => (globalThis._itemDetailState = { mode: 'mono', source, idx: 2, item });
	test('✏️ Renommer : contenant du sac seulement', () => {
		assert.ok(/_ouvrirRenommage/.test(_renderMono(fiche('sac', coffre))));
		assert.ok(!/_ouvrirRenommage/.test(_renderMono(fiche('sol', coffre))));
		assert.ok(!/_ouvrirRenommage/.test(_renderMono(fiche('sac', { _id: 'item:pain', nom: 'Pain', slots: [] }))));
	});
	fiche('sac', coffre);
	_ouvrirRenommage();
	const prerempli = input.value, form = _renderMono(_itemDetailState);
	input.value = ' Minerais ';
	await _validerRenommage(false);
	test('✏️ Renommer : formulaire pré-rempli, exemplaire adressé par son index', () => {
		assert.strictEqual(prerempli, 'Herbes');
		assert.ok(/item-rename-input/.test(form) && /Nom d’origine/.test(form) && !/_ouvrirRenommage/.test(form));
		assert.deepStrictEqual(envoye, ['api/renommer_objet', { index: 2, item_id: 'item:coffre', nom: 'Minerais' }]);
		assert.deepStrictEqual(rouvert, ['sac', 2]);
	});
	// Dans un rangement : bouton pour qui peut y déposer, route du rangement ouvert.
	const droite = { depot: true };
	Object.assign(globalThis, { _pcfDroite: () => droite, _pcfEtat: {}, _pcfSel: 'coffre',
		_pcfPost: async (url, corps) => { envoye = [url, corps]; return {}; } });
	const bouton = /_ouvrirRenommage/.test(_renderMono(fiche('pcf_coffre', coffre)));
	droite.depot = false;
	const visiteur = /_ouvrirRenommage/.test(_renderMono(fiche('pcf_coffre', coffre)));
	await _validerRenommage(false);
	const propriete = envoye;
	Object.assign(globalThis, { _pcfEtat: { colonie: true }, _pcfSel: 'entrepot' });
	fiche('pcf_coffre', coffre);
	await _validerRenommage(true);
	test('✏️ Renommer dans un rangement : droits, routes propriété et implantation', () => {
		assert.ok(bouton && !visiteur);
		assert.deepStrictEqual(propriete, ['api/proprietes/coffre/renommer', { index: 2, item_id: 'item:coffre', nom: 'Minerais' }]);
		assert.deepStrictEqual(envoye, ['api/colonisation/rangements/renommer', { cible: 'entrepot', index: 2, item_id: 'item:coffre', nom: '' }]);
		assert.deepStrictEqual(rouvert, ['pcf_coffre', 2]);
	});
	console.log(`OK — ${ok} tests contenants (client).`);
})().catch(e => { console.error(e); process.exit(1); });

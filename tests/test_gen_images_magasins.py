"""dev/gen_images_magasins.py — portraits des tenanciers, façades de boutique et d'auberge
(Gemini, repli ComfyUI).

Partie pure seulement. Verrouille ce qui ferait passer le lot à vide ou le rendrait faux en
silence : une catégorie ou un toponyme sans traduction (KeyError au milieu du lot, ou rue
générique), un nom propre dans le prompt (peint en enseigne), une base d'image qui écraserait
une image générique partagée, une façade soumise avant le portrait qu'elle joint.
"""

import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dev.gen_images_magasins import (AGES, ALLURES, CHEVEUX, CORPS, LIGNEES, LIGNEES_EN, METIERS,
	METIERS_EN, QUARTIERS_AUBERGES, QUARTIERS_EN, RATIO, TRAITS_EN, base_image, entrees_a_refaire, entrees_de_cite, entrees_doublons, lieux_du_lot, lignee_du_tenancier, noms_manquants,
	image_de_reponse, image_degeneree, prompt_auberge, prompt_magasin, prompt_tenancier, quartier_de,
	requete_gemini, requetes_faisables, tirage_tenancier, traits_en)
from utils.enseignes import TOPONYMES_PAR_LIEU


def test_chaque_metier_du_portrait_a_sa_boutique():
	assert set(METIERS_EN) == set(METIERS)


def test_chaque_lignee_du_portrait_a_sa_traduction():
	assert set(LIGNEES_EN) == set(LIGNEES)


def test_chaque_toponyme_de_reims_a_son_decor():
	# Relu dans enseignes : un toponyme ajouté sans décor casserait ce test, pas le lot.
	for cite in ("lieu:rhemi", "lieu:chartres", "lieu:auxerre", "lieu:reykjavik"):
		assert set(QUARTIERS_EN[cite]) == set(TOPONYMES_PAR_LIEU[cite]), cite
	# Orléans : enseignes authorées (dev/gen_orleans_magasins.py) ⇒ des décors EN PLUS des toponymes.
	assert set(TOPONYMES_PAR_LIEU["lieu:orleans"]) <= set(QUARTIERS_EN["lieu:orleans"])


def test_chaque_trait_tire_a_sa_traduction():
	for liste in (AGES, CORPS, CHEVEUX, ALLURES):
		for gabarit in liste:
			assert gabarit in TRAITS_EN, gabarit


def test_portrait_au_style_et_aux_regles_des_facades():
	# Consignes de l'auteur (09/10) : style d'Auxerre, foule variée, ogres jamais verts, pas de nom.
	prompt = prompt_tenancier("ogre", "M", "boulangerie", "Reims", tirage_tenancier(random.Random(0)))
	assert "pas une photographie" in prompt
	assert "photoréaliste" not in prompt
	assert "Telluris" not in prompt
	assert "jamais verts" in prompt  # la foule
	assert "jamais verte" in prompt  # le tenancier ogre
	assert "Des ogres, des nains, des hobbits, des elfes et des humains vaquent à leur occupation" in prompt


def test_portrait_accorde_au_sexe():
	tirage = ["âgé{e}", "bedonnant{e}", "aux cheveux gris", "l'air rusé"]
	assert "Une naine âgée, bedonnante, aux cheveux gris, l'air rusé" in prompt_tenancier("nain", "F", "etable", "Chartres", tirage)
	assert "Un nain âgé, bedonnant, aux cheveux gris, l'air rusé" in prompt_tenancier("nain", "M", "etable", "Chartres", tirage)


def test_traits_inconnus_ignores():
	assert traits_en(["jeune", "trait inventé"]) == ["young"]
	assert traits_en(None) == []


def test_aucun_nom_propre_dans_le_prompt():
	label = "L'Arc Vert des Coteaux"
	prompt = prompt_magasin("fletcher", "hobbit", "M", ["young"], "lieu:rhemi", "Reims", label)
	assert "Arc Vert" not in prompt
	assert "Fastolf" not in prompt
	assert "Telluris" not in prompt  # peint en enseigne à l'essai du 08/10
	assert "vineyard" in prompt
	assert "barefoot" in prompt
	# Pas de prompt négatif avec Z-Image Turbo : l'interdiction du texte est dans le prompt.
	assert "No text" in prompt
	# Le portrait vend face à nous ; la boutique le montre au travail (consigne du 09/10).
	assert "NOT the same pose" in prompt
	assert "not looking at the camera" in prompt


def test_quartier_par_suffixe_du_label():
	assert quartier_de("Le Livre des Morts de la Vesle", "lieu:rhemi") == "de la Vesle"
	assert quartier_de("L'Enclume de la Porte de Mars", "lieu:rhemi") == "de la Porte de Mars"
	assert quartier_de("La Coupe aux Herbes du Vieux Cloître", "lieu:rhemi") == "du Vieux Cloître"
	assert quartier_de("Boutique sans quartier", "lieu:rhemi") is None
	prompt = prompt_magasin("cuisine", "elfe", "F", [], "lieu:rhemi", "Reims", "Boutique sans quartier")
	assert "walled city of Reims" in prompt


def test_image_ratee_par_le_gpu_rejetee():
	# Mesures relevées le 08/10 sur de vraies images (cf. étalonnage dans le module).
	assert image_degeneree(4.5, 0.0) == "uniforme"
	assert image_degeneree(59.5, 45.7) == "bruit"
	assert image_degeneree(67.2, 6.1) is None
	assert image_degeneree(50.4, 10.0) is None  # cuisine_europe01.jpg, déjà en jeu


def test_base_image_propre_a_la_cite():
	assert base_image("archerie_europe01.png", "lieu:rhemi") == "archerie_europe_rhemi"
	assert base_image("negoce_europe01.jpg", "lieu:rhemi") == "negoce_europe_rhemi"
	assert base_image("armurerie_europe05.png", "lieu:rhemi") == "armurerie_europe_rhemi"
	assert base_image("cabinet_alchimie_europe02.png", "lieu:rhemi") == "cabinet_alchimie_europe_rhemi"


def test_requete_gemini_portrait_avant_le_texte():
	# Le prompt désigne le tenancier comme « image 1 » : l'image doit précéder le texte.
	r = requete_gemini("prompt", "QUJD")
	parts = r["contents"][0]["parts"]
	assert parts[0] == {"inlineData": {"mimeType": "image/jpeg", "data": "QUJD"}}
	assert parts[1] == {"text": "prompt"}
	assert r["generationConfig"]["responseModalities"] == ["IMAGE"]
	assert r["generationConfig"]["imageConfig"]["aspectRatio"] == RATIO


def test_requete_gemini_sans_image_pour_une_auberge():
	assert requete_gemini("prompt")["contents"][0]["parts"] == [{"text": "prompt"}]


def test_auberge_sans_nom_propre_et_dans_son_quartier():
	prompt = prompt_auberge("lieu:rhemi", "Reims", QUARTIERS_AUBERGES["lieu:la_crayere"])
	assert "Crayère" not in prompt
	assert "Telluris" not in prompt
	assert QUARTIERS_EN["lieu:rhemi"]["des Crayères"] in prompt
	assert "No text" in prompt
	assert "walled city of Reims" in prompt_auberge("lieu:rhemi", "Reims", None)


def test_quartiers_d_auberge_connus():
	toponymes = {t for q in QUARTIERS_EN.values() for t in q}
	for q in QUARTIERS_AUBERGES.values():
		assert q in toponymes, q
	assert quartier_de("Auberge du Sacre", "lieu:rhemi") == "du Sacre"


def test_image_lue_dans_une_reponse_gemini():
	part = {"inlineData": {"mimeType": "image/jpeg", "data": "QUJD"}}
	rep = {"candidates": [{"content": {"parts": [{"text": "voici"}, part]}}]}
	assert image_de_reponse(rep) is part
	assert image_de_reponse({"candidates": [{"finishReason": "SAFETY"}]}) is None
	assert image_de_reponse(None) is None


def _lieux():
	return {
		"lieu:la_lame_du_tertre": {"lieu_parent": "lieu:chartres", "categorie": "armurerie",
			"label": "La Lame du Tertre", "image": "armurerie_europe01.jpg",
			"pnj": [{"nom": "Gorm", "portrait": "marchand_humain_m_armurerie.png"}]},
		"lieu:aux_deux_fleches": {"lieu_parent": "lieu:chartres", "categorie": "auberge",
			"label": "Aux Deux Flèches", "image": "auberge_europe01.png"},
		"lieu:portrait_fait_main": {"lieu_parent": "lieu:chartres", "categorie": "armurerie",
			"label": "X", "image": "a.png", "pnj": [{"portrait": "Elise.jpg"}]},
		"lieu:ailleurs": {"lieu_parent": "lieu:rhemi", "categorie": "auberge", "image": "a.png"},
	}


def test_entrees_portrait_et_facade_de_la_meme_personne():
	entrees, ignores = entrees_de_cite(_lieux(), "lieu:chartres", "Chartres")
	assert [e["key"] for e in entrees] == ["lieu:aux_deux_fleches", "lieu:la_lame_du_tertre"]
	assert len(ignores) == 1 and "portrait_fait_main" in ignores[0]
	auberge, boutique = entrees
	assert auberge["portrait"] is None
	assert auberge["image"]["base"] == "auberge_europe_chartres"
	assert QUARTIERS_EN["lieu:chartres"]["du Cloître"] in auberge["image"]["prompt"]
	assert boutique["portrait"]["base"] == "marchand_humain_m_armurerie"
	assert boutique["image"]["base"] == "armurerie_europe_chartres"
	# Les traits tirés pour le portrait sont ceux que la façade redit.
	assert ", ".join(boutique["tirage"]).replace("{e}", "").replace("{he}", "") in boutique["portrait"]["prompt"]
	assert ", ".join(traits_en(boutique["tirage"])) in boutique["image"]["prompt"]
	assert "Gorm" not in boutique["portrait"]["prompt"] + boutique["image"]["prompt"]
	# Graine propre au lieu : re-préparer, même avec une cité autrement peuplée, redonne le même tirage.
	seul = {"lieu:la_lame_du_tertre": _lieux()["lieu:la_lame_du_tertre"]}
	assert entrees_de_cite(seul, "lieu:chartres", "Chartres")[0][0]["tirage"] == boutique["tirage"]


def test_facade_d_une_boutique_attend_son_portrait():
	entrees, _ = entrees_de_cite(_lieux(), "lieu:chartres", "Chartres")
	man = {"entrees": entrees, "portraits": {}, "images": {}}
	assert [c for c, _, _ in requetes_faisables(man)] == [
		"image|lieu:aux_deux_fleches", "portrait|lieu:la_lame_du_tertre"]
	man["images"]["lieu:aux_deux_fleches"] = "auberge_europe_chartres01.jpg"
	man["portraits"]["lieu:la_lame_du_tertre"] = "marchand_humain_m_armurerie01.webp"
	assert [c for c, _, _ in requetes_faisables(man)] == ["image|lieu:la_lame_du_tertre"]
	man["images"]["lieu:la_lame_du_tertre"] = "armurerie_europe_chartres01.jpg"
	assert requetes_faisables(man) == []


# ── Mode doublons (Lutecia, 10/10) ───────────────────────────────────────────────

def _boutique(lid, cite, image, portrait, cat="boucherie", character="pnj:marchand_boucherie"):
	return {"_id": lid, "type": "lieu", "lieu_parent": cite, "categorie": cat,
			"label": "Le Billot du Parvis", "image": image,
			"pnj": [{"character": character, "portrait": portrait}]}


def test_doublons_seule_la_copie_est_refaite():
	"""Le porteur HORS de la cité garde son fichier ; dans la cité, le premier par id. Seule la
	partie en doublon est refaite, l'autre est conservée telle quelle."""
	lieux = {d["_id"]: d for d in (
		_boutique("lieu:auxerre_b", "lieu:auxerre", "boucherie_europe01.png", "marchand_aelis_boucherie.png"),
		_boutique("lieu:b_facade", "lieu:lutecia", "boucherie_europe01.png", "marchand_ogre_f_boucherie.png"),
		_boutique("lieu:a_portrait", "lieu:lutecia", "boucherie_unique.png", "marchand_aelis_boucherie.png"),
		_boutique("lieu:c_garde", "lieu:lutecia", "cuisine01.jpg", "marchand_elfe_m_cuisine.png", "cuisine"),
		_boutique("lieu:d_copie", "lieu:lutecia", "cuisine01.jpg", "marchand_elfe_m_cuisine2.png", "cuisine"),
		# Un PNJ nommé (pas un marchand) ne se refait pas, même partagé.
		_boutique("lieu:e_archi", "lieu:lutecia", "cuisine01.jpg", "x.jpg", "cuisine", "pnj:aelis"),
	)}
	entrees, conserves, ignores = entrees_doublons(lieux, "lieu:lutecia", "Lutecia")
	par = {e["key"]: e for e in entrees}
	assert set(par) == {"lieu:b_facade", "lieu:a_portrait", "lieu:d_copie"} and ignores == []
	assert par["lieu:b_facade"]["doublon"] == ["image"]
	assert conserves["portraits"]["lieu:b_facade"] == "marchand_ogre_f_boucherie.png"
	assert par["lieu:a_portrait"]["doublon"] == ["portrait"]
	assert conserves["images"]["lieu:a_portrait"] == "boucherie_unique.png"
	assert par["lieu:d_copie"]["doublon"] == ["image"]


def test_doublon_de_facade_seule_ne_redit_pas_un_tenancier_inconnu():
	"""Portrait conservé et non générique : sa lignée est inconnue, la façade s'en remet à la
	référence — aucune description entre parenthèses qui pourrait la contredire."""
	lieux = {d["_id"]: d for d in (
		_boutique("lieu:auxerre_b", "lieu:auxerre", "boucherie_europe01.png", "marchand_aelis_boucherie.png"),
		_boutique("lieu:lut_b", "lieu:lutecia", "boucherie_europe01.png", "marchand_garin_boucherie.png"),
	)}
	(e,), _, _ = entrees_doublons(lieux, "lieu:lutecia", "Lutecia")
	assert e["race"] is None and "image 1, but NOT" in e["image"]["prompt"]
	assert "Garin" not in e["image"]["prompt"] and "Lutecia" in e["image"]["prompt"]


def test_doublons_metier_sans_gabarit_signale():
	lieux = {d["_id"]: d for d in (
		_boutique("lieu:a", "lieu:auxerre", "x01.png", "p.png", "metier_sans_gabarit", "pnj:marchand_metier_sans_gabarit"),
		_boutique("lieu:b", "lieu:lutecia", "x01.png", "q.png", "metier_sans_gabarit", "pnj:marchand_metier_sans_gabarit"),
	)}
	entrees, _, ignores = entrees_doublons(lieux, "lieu:lutecia", "Lutecia")
	assert entrees == [] and len(ignores) == 1


def test_une_naine_n_a_jamais_de_barbe():
	"""Consigne de l'auteur (10/10) : portrait, façade ET foule le disent."""
	tirage = ["jeune", "solide", "aux cheveux roux", "le regard vif"]
	assert "sans aucune barbe" in prompt_tenancier("nain", "F", "maroquinerie", "Lutecia", tirage)
	assert "sans aucune barbe" not in prompt_tenancier("nain", "M", "maroquinerie", "Lutecia", tirage)
	assert "no beard at all" in prompt_magasin("maroquinerie", "nain", "F", [], "lieu:lutecia", "Lutecia", "X")
	assert "no beard at all" not in prompt_magasin("maroquinerie", "nain", "M", [], "lieu:lutecia", "Lutecia", "X")
	assert "imberbes" in prompt_tenancier("humain", "M", "boucherie", "Lutecia", tirage)
	assert "always beardless" in prompt_auberge("lieu:lutecia", "Lutecia", None)


def test_refaire_portrait_seulement_s_il_n_est_pas_un_marchand():
	"""Revue de l'auteur (10/10) : façade toujours refaite ; portrait refait s'il vient du fonds des
	personnages (guerrier, clerc) — un portrait de marchand est gardé et joint à la façade."""
	lieux = {d["_id"]: d for d in (
		_boutique("lieu:guerrier", "lieu:lutecia", "j01.png", "Gaspard_Briselame.webp", "jardinier",
				  "pnj:marchand_jardinier"),
		_boutique("lieu:marchand", "lieu:lutecia", "a01.png", "marchand_hobbit_m_atelier_d_artisan.png",
				  "atelier_d_artisan", "pnj:marchand_atelier_d_artisan"),
	)}
	entrees, conserves, ignores = entrees_a_refaire(lieux, "lieu:lutecia", "Lutecia",
												   {"lieu:guerrier", "lieu:marchand", "lieu:ailleurs"})
	par = {e["key"]: e for e in entrees}
	assert par["lieu:guerrier"]["doublon"] == ["portrait", "image"]
	assert par["lieu:marchand"]["doublon"] == ["image"]
	assert conserves == {"portraits": {"lieu:marchand": "marchand_hobbit_m_atelier_d_artisan.png"}, "images": {}}
	assert len(ignores) == 1


def test_facade_une_seule_vitrine_sans_enseigne_et_a_l_echelle():
	"""Revue de l'auteur (10/10) : boutiques ouvertes sur deux pans de mur, faux nom sur un
	écriteau, hobbit trop grand dans sa boutique."""
	p = prompt_magasin("atelier_d_artisan", "hobbit", "M", [], "lieu:lutecia", "Lutecia", "La Besogne des Halles")
	assert "ONE shop window" in p and "Never two open walls" in p
	assert "No hanging shop sign" in p
	assert "small size inside the shop" in p
	assert "small size inside the shop" not in prompt_magasin("boucherie", "ogre", "F", [], "lieu:lutecia", "Lutecia", "X")


def test_image_deja_localisee_ne_double_pas_la_cite():
	assert base_image("atelier_d_artisan_europe_lutecia01.webp", "lieu:lutecia") == "atelier_d_artisan_europe_lutecia"
	assert base_image("archerie_europe01.png", "lieu:rhemi") == "archerie_europe_rhemi"


def test_portrait_dans_la_boutique_pas_dans_la_rue():
	"""Lot de Lutecia (10/10) : tenanciers peints au milieu de la rue (consigne de l'auteur)."""
	p = prompt_tenancier("hobbit", "M", "boucherie", "Lutecia", ["jeune", "solide", "aux cheveux roux", "le regard vif"])
	assert "INTÉRIEUR de sa boutique" in p and "derrière son comptoir" in p
	assert "Des ogres, des nains, des hobbits, des elfes et des humains vaquent à leur occupation" in p


def test_noms_manquants_selon_la_lignee_et_jamais_un_nom_pris():
	lieux = {d["_id"]: d for d in (
		_boutique("lieu:a", "lieu:lutecia", "x.png", "marchand_nain_f_boucherie01.png"),
		_boutique("lieu:b", "lieu:lutecia", "y.png", "Gaspard_Briselame.webp"),
		_boutique("lieu:c", "lieu:lutecia", "z.png", "marchand_elfe_m_cuisine.png"),
		_boutique("lieu:d", "lieu:auxerre", "w.png", "marchand_elfe_m_cuisine.png"),
	)}
	lieux["lieu:c"]["pnj"][0]["nom"] = "Déjà Nommé"
	appels = []

	def tirer(race, sexe, rng, rep, pris):
		appels.append((race, sexe))
		assert "Déjà Nommé" in pris
		return f"{race}-{sexe}"

	entrees = [{"key": "lieu:b", "doublon": ["portrait", "image"], "race": "ogre", "sexe": "M"}]
	noms, inconnus = noms_manquants(lieux, "lieu:lutecia", entrees, {}, tirer)
	assert noms == {"lieu:a": "nain-F", "lieu:b": "ogre-M"} and inconnus == []
	assert lignee_du_tenancier(lieux["lieu:b"]) is None


def test_le_metier_suggere_sans_imposer():
	"""Consigne de l'auteur (10/10) : trois jardinières au même chapeau et au même panier. Objet,
	tenue et marchandises du métier sont des EXEMPLES, et la liberté de composition est dite."""
	p = prompt_tenancier("humain", "F", "jardinier", "Lutecia", ["jeune", "solide", "aux cheveux roux", "le regard vif"])
	assert "par exemple" in p and "rien n'est imposé" in p and "allure qui n'appartient qu'à lui" in p
	f = prompt_magasin("jardinier", "humain", "F", [], "lieu:lutecia", "Lutecia", "X")
	assert "for instance" in f and "character of its own" in f


def test_dix_variantes_par_metier_tirees_par_lieu():
	"""Consigne de l'auteur (10/10) : 10 variantes par gabarit de métier, chacune DIFFÉRENTE ; un
	lieu garde la sienne d'un rejeu à l'autre, deux jardineries n'ont pas forcément la même."""
	from dev.gabarits_metiers import FACADE, PORTRAIT
	from dev.gen_images_magasins import NB_VARIANTES, variante_de
	assert set(PORTRAIT) == set(FACADE) == set(METIERS)
	for cat, (_qui, variantes) in PORTRAIT.items():
		assert len(variantes) == NB_VARIANTES and len(set(variantes)) == NB_VARIANTES, cat
		assert len({v[0] for v in variantes}) == NB_VARIANTES, cat   # l'objet présenté change
	for cat, (_b, variantes) in FACADE.items():
		assert len(variantes) == NB_VARIANTES and len(set(variantes)) == NB_VARIANTES, cat
	assert variante_de("lieu:x") == variante_de("lieu:x")
	from dev.gen_images_magasins import VARIANTE_PAR_LIEU
	for lid, v in VARIANTE_PAR_LIEU.items():   # variante imposée par l'enseigne : prime sur le tirage
		assert variante_de(lid) == v and 0 <= v < NB_VARIANTES, lid
	assert len({variante_de(f"lieu:jardin_{i}") for i in range(30)}) > 5
	tirage = ["jeune", "solide", "aux cheveux roux", "le regard vif"]
	objets = {PORTRAIT["jardinier"][1][v][0] for v in range(NB_VARIANTES)}
	for v in range(NB_VARIANTES):
		p = prompt_tenancier("humain", "F", "jardinier", "Lutecia", tirage, v)
		assert [o for o in objets if o in p] == [PORTRAIT["jardinier"][1][v][0]]
		assert FACADE["jardinier"][1][v] in prompt_magasin("jardinier", "humain", "F", [], "lieu:lutecia", "Lutecia", "X", v)


def test_tenanciers_adultes_de_tous_ages_et_foule_a_parts_egales():
	"""Consigne de l'auteur (10/10) : tenanciers trop vieux par défaut ; foule à parts ÉGALES entre
	les cinq Lignées, même quand le tenancier est humain (elle était alors trop humaine)."""
	vieux = [a for a in AGES if "âgé" in a]
	assert len(vieux) == 1 and len(AGES) >= 8 and "très âgé{e}" not in AGES
	assert "voûté{e}" not in CORPS
	for a in AGES + CORPS + CHEVEUX:
		assert a in TRAITS_EN, a
	ages = [tirage_tenancier(random.Random(i))[0] for i in range(400)]
	assert sum(a in vieux for a in ages) / len(ages) < 0.25
	f = prompt_magasin("boucherie", "humain", "M", [], "lieu:lutecia", "Lutecia", "X")
	assert "EQUAL numbers" in f and "even when the shopkeeper is human" in f
	p = prompt_tenancier("humain", "M", "boucherie", "Lutecia", ["jeune adulte"])
	assert "proportions égales" in p and "même si le tenancier est humain" in p


def test_l_age_tire_est_redit_pour_ne_pas_vieillir_le_tenancier():
	"""Consigne de l'auteur (10/10) : tenanciers trop vieux, surtout les humains."""
	tirage = ["d'une trentaine d'années", "solide", "aux cheveux noirs", "le regard vif"]
	p = prompt_tenancier("humain", "M", "boucherie", "Lutecia", tirage)
	assert "Son âge — d'une trentaine d'années — doit se lire clairement : ne le vieillis pas" in p
	f = prompt_magasin("boucherie", "humain", "M", traits_en(tirage), "lieu:lutecia", "Lutecia", "X")
	assert "in their thirties" in f and "never older" in f
	assert "never older" not in prompt_magasin("boucherie", None, None, [], "lieu:lutecia", "Lutecia", "X")


def test_ecraser_refait_portrait_et_facade_sous_leurs_noms():
	"""Demande de l'auteur (10/10) : naine barbue, hobbit à taille humaine — on remplace les fichiers."""
	lieux = {d["_id"]: d for d in (
		_boutique("lieu:m", "lieu:chartres", "maroquinerie_europe_chartres01.jpg", "marchand_nain_f_maroquinerie03.webp",
				  "maroquinerie", "pnj:marchand_maroquinerie"),
	)}
	(e,), conserves, _ = entrees_a_refaire(lieux, "lieu:chartres", "Chartres", {"lieu:m"}, ecraser=True)
	assert e["doublon"] == ["portrait", "image"] and conserves == {"portraits": {}, "images": {}}
	assert (e["race"], e["sexe"]) == ("nain", "F")   # lignée relue sur le fichier écrasé
	assert e["ecrase"] == {"portrait": "marchand_nain_f_maroquinerie03.webp", "image": "maroquinerie_europe_chartres01.jpg"}
	assert "sans aucune barbe" in e["portrait"]["prompt"] and "no beard at all" in e["image"]["prompt"]
	(e2,), _, _ = entrees_a_refaire(lieux, "lieu:chartres", "Chartres", {"lieu:m"})
	assert "ecrase" not in e2 and e2["doublon"] == ["image"]


def test_relais_hors_les_murs_refait_sans_ecraser():
	"""Consigne de l'auteur (10/10) : « Le Relais de l'Eure » est dans un hameau hors de Chartres ;
	l'image existante est gardée (nouvelle façade au prochain nom libre, rien d'écrasé)."""
	lieux = {"lieu:le_relais_de_l_eure": {"_id": "lieu:le_relais_de_l_eure", "type": "lieu",
										  "lieu_parent": "lieu:chartres", "categorie": "auberge",
										  "label": "Le Relais de l'Eure", "image": "auberge_europe_chartres04.webp"}}
	(e,), conserves, ignores = entrees_a_refaire(lieux, "lieu:chartres", "Chartres", {"lieu:le_relais_de_l_eure"})
	assert ignores == [] and e["portrait"] is None and "ecrase" not in e
	assert e["image"]["base"] == "auberge_europe_chartres"
	assert "hamlet outside the walls of Chartres" in e["image"]["prompt"]
	assert "in the city of Chartres" not in e["image"]["prompt"]
	assert "in the city of Chartres" in prompt_auberge("lieu:chartres", "Chartres", None, "lieu:autre")


def test_portrait_garde_la_petite_taille_des_hobbits_et_des_nains():
	"""Lot de Chartres (10/10) : hobbit et naine à taille humaine dans leur portrait."""
	t = ["jeune adulte", "solide", "aux cheveux noirs", "le regard vif"]
	assert "Garde sa petite taille dans la boutique" in prompt_tenancier("hobbit", "M", "boyauderie", "Chartres", t)
	assert "tout humain présent la dépasse" in prompt_tenancier("nain", "F", "maroquinerie", "Chartres", t)
	assert "petite taille" not in prompt_tenancier("ogre", "F", "boucherie", "Chartres", t)


def test_client_a_cote_du_petit_tenancier_avec_comparatif_explicite():
	"""Consigne de l'auteur (10/10) : échelle CONCRÈTE, client de lignée variable ; entre deux
	hobbits, comparatif explicite en fois la taille d'un humain."""
	from dev.gen_images_magasins import client_de, comparatif_client
	assert "la tête du tenancier arrive à la ceinture du client" in comparatif_client("hobbit", "humain", False)
	meme = comparatif_client("hobbit", "hobbit", True)
	assert "0,5 fois la taille d'un humain" in meme and "même taille" in meme and "la tenancière" in meme
	assert client_de("lieu:x") == client_de("lieu:x")
	t = ["jeune adulte", "solide", "aux cheveux noirs", "le regard vif"]
	p = prompt_tenancier("hobbit", "M", "boyauderie", "Chartres", t, 0, "ogre")
	assert "un client ogre" in p and "1,6 fois" in p
	assert "Juste à côté" not in prompt_tenancier("humain", "M", "boyauderie", "Chartres", t, 0, "ogre")


def test_boutique_hors_les_murs_facade_seule_ecrasee():
	"""Demande de l'auteur (10/10) : « Le Sabot Ferré de la Basse-Ville » — tenancière naine peinte en
	géante ; façade refaite dans le hameau du Relais de l'Eure, portrait gardé, fichier écrasé."""
	lid = "lieu:le_sabot_ferre_de_la_basse_ville"
	lieux = {lid: _boutique(lid, "lieu:chartres", "etable_europe_chartres02.jpg", "marchand_nain_f_etable07.webp",
							"etable", "pnj:marchand_etable")}
	(e,), conserves, _ = entrees_a_refaire(lieux, "lieu:chartres", "Chartres", {lid}, ecraser=True, facade_seule=True)
	assert e["doublon"] == ["image"] and e["ecrase"] == {"image": "etable_europe_chartres02.jpg"}
	assert conserves["portraits"] == {lid: "marchand_nain_f_etable07.webp"}
	p = e["image"]["prompt"]
	assert "same small hamlet outside the walls of Chartres" in p and "in the city of Chartres" not in p
	assert "small size inside the shop" in p and "no beard at all" in p


def test_lot_restreint_aux_boutiques_de_la_cite():
	lot = [{"_id": "lieu:a", "type": "lieu", "lieu_parent": "lieu:auxerre"},
		   {"_id": "link:a", "type": "connection"},
		   {"_id": "lieu:b", "type": "lieu", "lieu_parent": "lieu:lutecia"}]
	assert lieux_du_lot(lot, "lieu:auxerre") == {"lieu:a"}
	assert lieux_du_lot(lot, "lieu:rhemi") == set()


def test_lot_des_caves_ni_ecriteau_ni_orc_ni_naine_a_taille_humaine():
	"""Revue du lot des caves (10/10) : « Caves de Reims » / « LUTECIA TRADE CO. » peints (le nom de la
	cité était dans le prompt du portrait), étiquettes lisibles, ogres verts dans la foule, naine à
	taille humaine, boutiques d'angle ouvertes sur deux rues."""
	portrait = prompt_tenancier("nain", "F", "cave", "Reims", ["jeune"])
	assert "Reims" not in portrait
	assert "aucune étiquette écrite" in portrait and "aucun écriteau" in portrait
	assert "ni des orcs ni des trolls" in portrait
	assert "enfant humain de dix ans" in portrait
	assert "enfant humain de huit ans" in prompt_tenancier("hobbit", "M", "cave", "Reims", [])
	assert "enfant humain" not in prompt_tenancier("ogre", "M", "cave", "Reims", [])
	facade = prompt_magasin("cave", "ogre", "M", [], "lieu:lutecia", "Lutecia", "Le Chai du Petit-Pont")
	assert "no written label" in facade
	assert "the very same skin as the humans" in facade
	assert "never as a corner building" in facade and "side walls of the house are closed masonry" in facade

def test_grande_maison_un_grand_batiment_pas_une_maison_boutique():
	"""Façades d'Orléans (11/11) : « Les Halles du Martroi » sortaient en échoppe de rue. Une grande
	maison a son bâtiment propre ; les garde-fous d'écriture, de foule et de style restent."""
	from dev.gabarits_metiers import BATIMENT_GRANDE_MAISON, FACADE, PORTRAIT
	from dev.gen_spec_rhemi import constantes_source
	racine = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
	fusion = constantes_source(os.path.join(racine, "models", "character_stats.py"),
							   {"LIEU_CATEGORIES_FUSION"})["LIEU_CATEGORIES_FUSION"]
	assert BATIMENT_GRANDE_MAISON and set(BATIMENT_GRANDE_MAISON) <= set(fusion)
	ordinaire = prompt_magasin("cave", "ogre", "M", [], "lieu:orleans", "Orléans", "La Barrique des Quais")
	for cat, batiment in BATIMENT_GRANDE_MAISON.items():
		assert cat in FACADE and cat in PORTRAIT
		f = prompt_magasin(cat, "hobbit", "M", [], "lieu:orleans", "Orléans", "Les Halles du Martroi")
		assert batiment in f
		assert "town house of two or three storeys" not in f and "town house of two or three storeys" in ordinaire
		assert "image 1" in f and "No hanging shop sign" in f
		assert "no written label" in f and "the very same skin as the humans" in f
		assert "small size inside the shop" in f   # échelle d'un hobbit gardée


def test_facade_tenancier_a_l_echelle_de_la_scene():
	"""Revue de l'auteur (11/11) : tenancier peint bien plus grand que la foule (référence en gros
	plan), pire en nain ou en hobbit — échelle absolue, taille de la lignée, jamais la plus grande figure."""
	from dev.gen_images_magasins import BATIMENT_GRANDE_MAISON, FRACTIONS_IMAGE, TAILLES, echelle_scene
	for race in LIGNEES_EN:
		assert race in TAILLES
		p = prompt_magasin("boucherie", race, "M", [], "lieu:orleans", "Orléans", "X")
		assert "never the largest figure" in p and "do not copy its framing or its scale" in p
		assert "never in the foreground" in p
	assert f"about {FRACTIONS_IMAGE[6]} of the image height" in echelle_scene("hobbit")
	assert f"about {FRACTIONS_IMAGE[2]} of the image height" in echelle_scene("ogre")
	assert "as tall as a human" in echelle_scene("elfe")
	assert "The shopkeeper, being" not in echelle_scene(None)   # lignée inconnue : règle générale seule
	grande = prompt_magasin(next(iter(BATIMENT_GRANDE_MAISON)), "nain", "F", [], "lieu:orleans", "Orléans", "X")
	assert "never the largest figure" in grande and "stands in the foreground" not in grande


def test_animation_de_la_rue_tiree_par_lieu():
	"""Revue de l'auteur (11/11) : la rue toujours bondée — l'animation est tirée par lieu, stable,
	et FOULE ne dit plus combien de monde passe."""
	from dev.gen_images_magasins import ANIMATIONS_RUE, FOULE, animation_rue
	phrases = {phrase for _, _, phrase in ANIMATIONS_RUE}
	assert "crowd" not in FOULE.split(".")[0]
	assert animation_rue("lieu:a") == animation_rue("lieu:a")
	tirees = {animation_rue(f"lieu:{i}")[1] for i in range(200)}
	assert tirees == phrases   # toutes atteignables sur 200 lieux
	p = prompt_magasin("boucherie", "humain", "M", [], "lieu:orleans", "Orléans", "X", 0, "lieu:b")
	assert animation_rue("lieu:b")[1] in p
	assert sum(ph in prompt_auberge("lieu:orleans", "Orléans", None, "lieu:c") for ph in phrases) == 1


def test_axes_de_variete_de_la_facade():
	"""Choix de l'auteur (11/11) : point de vue, petite scène de rue, état de la maison — tirés par
	lieu, stables, tous atteignables, chacun présent UNE fois dans la façade et l'auberge."""
	from dev.gen_images_magasins import ETATS_MAISON, POINTS_DE_VUE, SCENES_RUE, tirage_axe
	for axe, opts in (("vue", POINTS_DE_VUE), ("scene", SCENES_RUE), ("etat", ETATS_MAISON)):
		assert tirage_axe(axe, opts, "lieu:a") == tirage_axe(axe, opts, "lieu:a")
		assert {tirage_axe(axe, opts, f"lieu:{i}") for i in range(300)} == set(opts)
		for p in (prompt_magasin("boucherie", "humain", "M", [], "lieu:orleans", "Orléans", "X", 0, "lieu:d"),
				  prompt_auberge("lieu:orleans", "Orléans", None, "lieu:d")):
			assert sum(phrase in p for _, phrase in opts) == 1
	assert all("corner" not in phrase for _, phrase in POINTS_DE_VUE)   # façade de face, pans murés


def test_grand_magasin_jamais_deprecie():
	"""Consigne de l'auteur (11/11) : un grand magasin ou grand atelier (toute catégorie de
	LIEU_CATEGORIES_FUSION, relue) ne tire jamais « vieille » ni « modeste et rapiécée »."""
	from dev.gen_images_magasins import (BATIMENT_GRANDE_MAISON, CATEGORIES_GRANDES, ETATS_DEPRECIATIFS,
		ETATS_MAISON, variete_facade)
	assert set(BATIMENT_GRANDE_MAISON) <= CATEGORIES_GRANDES and "boucherie" not in CATEGORIES_GRANDES
	assert ETATS_DEPRECIATIFS <= {lib for lib, _ in ETATS_MAISON}
	mauvaises = {ph for lib, ph in ETATS_MAISON if lib in ETATS_DEPRECIATIFS}
	for cat in CATEGORIES_GRANDES:
		for i in range(60):
			assert not any(ph in variete_facade(f"lieu:{i}", cat) for ph in mauvaises), cat
	assert any(ph in variete_facade(f"lieu:{i}", "boucherie") for i in range(60) for ph in mauvaises)
	assert not any(ph in prompt_magasin("grandes_halles_alimentaires", "hobbit", "M", [], "lieu:orleans",
										"Orléans", "X", 0, "lieu:les_halles_du_martroi") for ph in mauvaises)


def test_architecture_islandaise_a_reykjavik_seulement():
	"""Auteur (05/12) : façades de Reykjavik en basalte, bois goudronné et toits de tourbe — jamais
	de colombages ni de tuiles ; les autres cités gardent le gabarit pierre et colombages mot pour mot."""
	from dev.gen_images_magasins import ARCHITECTURE_DEFAUT, ARCHITECTURE_EN, ETATS_DEPRECIATIFS, ETATS_MAISON
	isl = ARCHITECTURE_EN["lieu:reykjavik"]
	assert {lib for lib, _ in isl["etats"]} == {lib for lib, _ in ETATS_MAISON}   # filtre des états dépréciatifs
	assert ETATS_DEPRECIATIFS <= {lib for lib, _ in isl["etats"]}
	for cat, lid in (("fumoir", "lieu:a"), ("maison_des_conserves", "lieu:b")):
		p = prompt_magasin(cat, "nain", "F", [], "lieu:reykjavik", "Reykjavík", "X du Port", 0, lid)
		assert "turf" in p and ARCHITECTURE_DEFAUT["style"] not in p, cat
		assert QUARTIERS_EN["lieu:reykjavik"]["du Port"] in p
		assert ARCHITECTURE_DEFAUT["maison"] not in p and "new roof tiles" not in p and "whitewash" not in p, cat
	auberge = prompt_auberge("lieu:reykjavik", "Reykjavík", "de la Baie", "lieu:c")
	assert isl["auberge"] in auberge and ARCHITECTURE_DEFAUT["auberge"] not in auberge
	ailleurs = prompt_magasin("fumoir", "nain", "F", [], "lieu:orleans", "Orléans", "X", 0, "lieu:a")
	assert ARCHITECTURE_DEFAUT["maison"] in ailleurs and ARCHITECTURE_DEFAUT["style"] in ailleurs
	assert "turf" not in ailleurs
	assert ARCHITECTURE_DEFAUT["auberge"] in prompt_auberge("lieu:orleans", "Orléans", None, "lieu:c")

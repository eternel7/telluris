# Influence de Lutècia — personnalités et antichambres (demande du 08/12/2026), delta seul.
#
# Moteur : utils/influence.py, routers/influence.py (docs/conception_interactions_influence.md). Ici :
#   • sept personnalités = un bloc `influence` sur leur doc `pnj:*` (Auteur, 08/12/2026 : une seule identité
#     par personne) — Maëlys de Valombre et Aénor de Sully RELUES du dump, cinq `pnj:*` NEUFS présents dans
#     aucun lieu (le prévôt, le commandeur, l'Architecte en chef, la Hanse, le Grand Coësre) ; offres écrites
#     (mécaniques déjà en jeu : kill, collect, visite, transport) et leurs impacts sur les six opinions ;
#   • les sept intermédiaires RELUS du dump (dev/gen_intermediaires_lutecia.py, Éléonore de Vaugirard,
#     Florian Bouzereau) : une réplique ajoutée à l'accueil, juste avant le départ, qui ouvre l'antichambre
#     (hook `influence`), et son nœud de réponse. Rien d'autre ne change dans leur doc ;
#   • la porte de la Maison aux Piliers déplacée sur la place de Grève (connexion de
#     dev/gen_intermediaires_lutecia.py, ressortie si elle diffère du dump : un seul fichier, CLAUDE.md §18).
#
# Noms des personnalités : leur fonction quand le lore ne les nomme pas (le prévôt, le commandeur, l'Architecte
# en chef) ; Maëlys de Valombre et Aénor de Sully existent ; le Grand Coësre n'est jamais nommé ni vu.
# Ne rejouer dev/gen_intermediaires_lutecia.py qu'AVANT celui-ci (il réécrit les accueils de cinq intermédiaires).
#
#   python dev/gen_influence_lutecia.py [dump]  →  jsons/influence_lutecia_a_importer.json

import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

from utils import influence  # noqa: E402
from utils import lint_dialogues  # noqa: E402

SORTIE = os.path.join(RACINE, "jsons", "influence_lutecia_a_importer.json")
LUTECIA = "lieu:lutecia"
TROIS_JOURS = 3 * 24 * 3600
DEUX_JOURS = 2 * 24 * 3600

# Destinataires d'une course : négociants (destinataires seuls, jamais donneurs — `transport.tient_boutique`).
CATEGORIES_DESTINATAIRES = ("negociant",)


def offre(cle, titre, description, etape_min, objectif, impacts, recompenses, perdant=None):
	o = {"cle": cle, "titre": titre, "description": description, "etape_min": etape_min,
		 "objectif": objectif, "impacts": impacts, "recompenses": recompenses}
	if perdant:
		o["perdant"] = perdant
	return o


def kill(espece, n):
	return {"type": "kill", "cible": espece, "quantite": n}


def collect(item, n):
	return {"type": "collect", "cible": item, "quantite": n}


def visite(lieu):
	return {"type": "visite", "cible": lieu}


def transport(destination, cargaison, duree):
	return {"type": "transport", "destination": destination, "cargaison": cargaison, "duree": duree}


PREVOT = "pnj:prevot_de_lutecia"
GUILDE = "pnj:maelys"                  # existant
TEMPLIERS = "pnj:aenor_de_sully"        # existant
PALADINS = "pnj:commandeur_de_montmartre"
ARCHITECTES = "pnj:architecte_en_chef_de_la_cour_des_arches"
MARCHANDS = "pnj:hanse_de_l_eau"
PEGRE = "pnj:grand_coesre"

# (id, nom, siège, lieu de l'antichambre, intermédiaire, réplique du joueur, réponse de l'intermédiaire, offres)
PERSONNALITES = [
	(PREVOT, "Le prévôt de Lutècia", "Prévôté", "lieu:maison_aux_piliers", "pnj:etienne_boileau",
	 "« Le prévôt aurait-il une affaire à confier ? »",
	 "Il trempe sa plume, sans hâte. « Le prévôt ne demande rien. Il constate que certaines choses seraient "
	 "faites. » Il tourne le registre vers vous, un doigt posé sur une colonne de noms. « Ceux qui les font "
	 "finissent ici. Dans un sens ou dans l'autre. »",
	 [offre("pli_pour_rhemi", "Un pli pour Rhemi",
			"Une lettre de créance cachetée de cire verte, pour la Maison de négoce du Vieux Cloître. Boileau "
			"note l'heure de votre départ ; quelqu'un, là-bas, notera celle de votre arrivée.",
			"inconnu", transport("lieu:la_maison_de_negoce_du_vieux_cloitre",
								 [{"item": "item:Lettre_de_creance", "quantite": 1}], TROIS_JOURS),
			{"confiance": "+"}, {"xp": 30, "cuivre": 30}),
	  offre("pouls_des_halles", "Prendre le pouls des Halles",
			"Une taxe sur les étals se prépare. Le prévôt veut savoir comment les Grandes Halles la recevront "
			"avant que le crieur ne la lise. Allez-y, écoutez, revenez.",
			"inconnu", visite("lieu:les_grandes_halles"), {"dependance": "+"}, {"xp": 10, "cuivre": 10}),
	  offre("affaire_sans_bruit", "Une affaire sans bruit",
			"Des gobelins rôdent dans les bois sous les remparts, plus nombreux qu'à l'ordinaire. Le prévôt "
			"voudrait que ce soit réglé avant que Notre-Dame n'en parle au conseil.",
			"connu", kill("espece:gobelin", 5), {"dette": "++"}, {"xp": 60, "cuivre": 50},
			perdant={"personnalite": TEMPLIERS, "impacts": {"interet": "-"}})]),
	(GUILDE, "Maëlys de Valombre", "Guilde des Aventuriers", "lieu:le_grand_relais_des_frontieres_comptoir",
	 "pnj:eleonore_de_vaugirard",
	 "« La maîtresse a-t-elle des affaires hors du tableau ? »",
	 "Elle ouvre un second registre, plus mince, relié de bleu, et le tourne de façon que vous ne lisiez rien. "
	 "« Certaines affaires ne vont pas au tableau. Elles passent par moi. » Une page tourne. « Et je note qui "
	 "les termine. »",
	 [offre("orcs_des_collines", "Les orcs des collines",
			"Deux équipes de cuivre sont rentrées des collines avec moins de monde qu'au départ. La maîtresse "
			"veut qu'on y retourne, et qu'on en revienne.",
			"inconnu", kill("espece:orc", 3), {"respect": "+"}, {"xp": 50, "cuivre": 40}),
	  offre("herbes_pour_l_infirmerie", "Des herbes pour l'infirmerie",
			"L'infirmerie du Relais manque d'herbes médicinales. Éléonore tient le compte des lits occupés ; il "
			"ne baisse pas.",
			"inconnu", collect("item:Herbes_medicinales", 5), {"confiance": "+"}, {"xp": 20, "cuivre": 25}),
	  offre("contrat_a_verifier", "Un contrat à vérifier",
			"Le conseil voudrait faire passer des rangs de cuivre par les bois sous les remparts. La maîtresse "
			"veut savoir ce qui y tisse avant de signer. Si les bois sont ce qu'elle craint, le prévôt n'aimera "
			"pas ce qu'elle dira au conseil.",
			"connu", kill("espece:araignee", 3), {"dependance": "++"}, {"xp": 50, "cuivre": 40},
			perdant={"personnalite": PREVOT, "impacts": {"interet": "-"}})]),
	(TEMPLIERS, "Aénor de Sully", "Templiers de Notre-Dame", "lieu:notre_dame", "pnj:templier_florian_bouzereau",
	 "« Dame Aénor a-t-elle besoin de quelqu'un ? »",
	 "Il ne quitte pas les portes. « Dame Aénor ne reçoit pas. Elle fait savoir. » De sa ceinture, il tire un "
	 "rouleau scellé de cire rouge et le soupèse. « Et c'est moi qui sais. »",
	 [offre("gargouilles_du_fleuve", "Patrouille sur le fleuve",
			"Des gargouilles nichent le long du fleuve, hors les murs, et remontent la nuit vers le parvis. "
			"Florian en a compté deux de trop cette semaine.",
			"inconnu", kill("espece:gargouille", 2), {"respect": "+"}, {"xp": 60, "cuivre": 40}),
	  offre("cristal_pour_l_autel", "Un cristal pour l'autel",
			"Un cristal de mana jaune, remis à Notre-Dame plutôt que vendu. Les Templiers rationnent les "
			"passages ; chaque cristal qui leur revient en est un que la Hanse ne vendra pas.",
			"connu", collect("item:cristal_de_mana_jaune", 1), {"dependance": "++", "confiance": "+"},
			{"xp": 80, "cuivre": 0}, perdant={"personnalite": MARCHANDS, "impacts": {"interet": "-"}})]),
	(PALADINS, "Le commandeur de Montmartre", "Paladins de Montmartre", "lieu:montmartre", "pnj:thibaut_de_clichy",
	 "« Le commandeur a-t-il besoin de bras ? »",
	 "Il dénoue le cordon d'une carte et l'étale, une pierre à chaque coin. « Les routes ne manquent jamais de "
	 "travail. Les bras, si. » Son doigt suit un trait d'encre jusqu'à un relais cerclé de rouge.",
	 [offre("loups_du_relais", "Les loups du relais",
			"Sur la grande route du nord, les loups tiennent les talus et les voyageurs ne passent plus. Le "
			"chancelier a cerclé le Relais de Saint-Denis en rouge sur sa carte.",
			"inconnu", kill("espece:loup", 4), {"respect": "+"}, {"xp": 30, "cuivre": 30}),
	  offre("remedes_pour_chartres", "Des remèdes pour Chartres",
			"Trois remèdes pour les pèlerins qui attendent à Chartres. La Halle aux changes des Épars les fera "
			"porter.",
			"inconnu", transport("lieu:la_halle_aux_changes_des_epars",
								 [{"item": "item:remede", "quantite": 3}], TROIS_JOURS),
			{"confiance": "++"}, {"xp": 40, "cuivre": 30})]),
	(ARCHITECTES, "L'Architecte en chef de la Cour des Arches", "Architectes de la Cour des Arches",
	 "lieu:la_cour_des_arches", "pnj:pierre_de_montreuil",
	 "« L'Institut a-t-il besoin de quelqu'un ? »",
	 "Il pose son compas sans quitter la mesure des yeux. « L'Institut a des besoins. Il a aussi des "
	 "préférences sur ceux qui les satisfont. » Il glisse vers vous une liste d'une écriture serrée.",
	 [offre("pierre_des_carrieres", "La pierre des carrières",
			"L'Institut taille une voûte d'essai. Il lui faut du calcaire de taille, et Maître Villard ne veut "
			"pas de celui des Halles.",
			"inconnu", collect("item:calcaire", 4), {"dependance": "+"}, {"xp": 25, "cuivre": 30}),
	  offre("cristal_pour_l_institut", "Un cristal pour l'Institut",
			"Un cristal de mana jaune pour les mesures de l'Institut, plutôt que pour l'autel de Notre-Dame. Le "
			"greffier ne cache pas que les Templiers l'auraient voulu.",
			"connu", collect("item:cristal_de_mana_jaune", 1), {"respect": "++"}, {"xp": 80, "cuivre": 0},
			perdant={"personnalite": TEMPLIERS, "impacts": {"interet": "-"}})]),
	(MARCHANDS, "La Hanse de l'eau", "Marchands", "lieu:la_maison_de_negoce_de_la_greve", "pnj:perrenelle_marcel",
	 "« La Hanse a-t-elle une affaire pour moi ? »",
	 "Elle entaille sa taille de bois d'un coup sec et souffle sur la coche. « La Hanse paie ce qu'elle doit, "
	 "le jour dit, au denier près. » Elle range le couteau. « Et elle se souvient de qui l'a fait attendre. »",
	 [offre("sel_pour_orleans", "Du sel pour Orléans",
			"Deux blocs de sel gemme attendus à la Maison de négoce des Gabarres. Perrenelle entaille la taille "
			"au départ ; les gabarriers l'entailleront à l'arrivée.",
			"inconnu", transport("lieu:la_maison_de_negoce_des_gabarres",
								 [{"item": "item:Sel_gemme", "quantite": 2}], TROIS_JOURS),
			{"confiance": "+"}, {"xp": 30, "cuivre": 40}),
	  offre("avant_les_autres", "Avant les autres",
			"Une maison rivale rachète toutes les truffes qui passent les portes. La Hanse veut les siennes "
			"avant.",
			"connu", collect("item:Truffe", 3), {"interet": "+"}, {"xp": 40, "cuivre": 60})]),
	(PEGRE, "Le Grand Coësre", "Cour des Miracles", "lieu:cour_des_miracles", "pnj:ragot_archisuppot",
	 "« Il y aurait du travail, pour le Grand Coësre ? »",
	 "Il remet le bandage en place, sur un bras qui n'a rien. « Le Grand Coësre, il cause pas aux étrangers. » "
	 "Un sourire où manquent deux dents. « Moi, si. Pour lui. »",
	 [offre("paquet_sans_questions", "Un paquet sans questions",
			"Un paquet ficelé serré, pas plus lourd qu'une miche. Ragot ne dit pas ce qu'il contient. À la Pesée "
			"juste du Martroi, à Orléans, quelqu'un l'attend sans poser de questions non plus.",
			"inconnu", transport("lieu:la_pesee_juste_du_martroi",
								 [{"item": "item:relique", "quantite": 1}], DEUX_JOURS),
			{"confiance": "+"}, {"xp": 30, "cuivre": 50}),
	  offre("pour_les_douleurs_de_la_cour", "Pour les douleurs de la Cour",
			"Les infirmes de la Cour guérissent le soir ; certaines douleurs, elles, sont vraies. Ragot veut des "
			"capsules de pavot sans passer par un apothicaire. La prévôté n'aimerait pas l'apprendre.",
			"connu", collect("item:Capsules_de_pavot", 3), {"dette": "++"}, {"xp": 40, "cuivre": 50},
			perdant={"personnalite": PREVOT, "impacts": {"interet": "-"}})]),
]


# Lignée et portrait des personnalités NEUVES (Auteur, 08/12/2026 : chaque personnalité a son portrait, sauf le
# Grand Coësre, jamais vu). Images : dev/gen_images_influence_reykjavik.py (même lot que Reykjavik).
IDENTITES = {
	PREVOT: ("humain", "prevot_humain_m_lutecia01.webp",
			 "Prévôt de Lutècia, sacré à Rhemi : il préside le conseil des institutions et départage ses votes."),
	PALADINS: ("ogre", "commandeur_ogre_m_montmartre01.webp",
			   "Commandeur des Paladins de Montmartre, presque toujours sur les routes ; son chancelier tient son sceau."),
	ARCHITECTES: ("hobbit", "architecte_en_chef_hobbit_f_cour_des_arches01.webp",
				  "Architecte en chef de la Cour des Arches : elle parle pour l'Institut au conseil de Lutècia."),
	MARCHANDS: ("elfe", "maitre_hanse_elfe_m_lutecia01.webp",
				"Maître de la Hanse de l'eau, la compagnie des bateliers et des négociants du fleuve, qui siège au "
				"conseil pour les marchands."),
}


def doc_personnalite(par_id, pid, nom, siege, lieu, interm, offres):
	"""Le doc PNJ RELU (ou neuf, présent dans aucun lieu) + son bloc `influence` : seul champ écrit sur un doc
	relu ; un doc neuf reçoit aussi sa Lignée, son portrait et sa description (`IDENTITES`)."""
	existant = par_id.get(pid)
	if existant and existant.get("type") != "pnj":
		raise SystemExit(f"collision d'_id : {pid} existe déjà en base (type {existant.get('type')!r})")
	doc = json.loads(json.dumps(sans_rev(existant))) if existant else {"_id": pid, "type": "pnj", "nom": nom}
	if pid in IDENTITES:
		doc["race"], doc["portrait"], doc["description"] = IDENTITES[pid]
	doc["influence"] = {"siege": siege, "cite": LUTECIA, "antichambre": lieu, "intermediaire": interm,
						"offres": offres}
	return doc


def personnalites_avec_portrait(par_id):
	"""Les personnalités neuves dotées d'un portrait, telles que `generer` les écrit (repris par Reykjavik)."""
	return [doc_personnalite(par_id, pid, nom, siege, lieu, interm, offres)
			for pid, nom, siege, lieu, interm, _r, _rep, offres in PERSONNALITES if pid in IDENTITES]


def porte_maison_aux_piliers(par_id):
	"""La connexion déplacée de dev/gen_intermediaires_lutecia.py, si elle diffère du dump."""
	import importlib.util
	chemin = os.path.join(RACINE, "dev", "gen_intermediaires_lutecia.py")
	spec = importlib.util.spec_from_file_location("gen_intermediaires_lutecia", chemin)
	gi = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(gi)
	lien = gi._lien("link:maison_aux_piliers_to_lutecia", gi.MAISON, gi.POS_MAISON, "hotel_de_ville")
	return [] if sans_rev(par_id.get(lien["_id"]) or {}) == lien else [lien]


def sans_rev(doc):
	return {k: v for k, v in doc.items() if k != "_rev"}


def pnj_avec_antichambre(pnj_doc, pid, replique, reponse):
	"""Le doc PNJ relu + une réplique à l'accueil (avant le dernier choix, le départ) et son nœud de réponse.
	Idempotent : une réplique `antichambre` déjà posée (import précédent) est retirée puis reposée."""
	doc = json.loads(json.dumps(sans_rev(pnj_doc)))
	dialogue = doc["dialogue"]
	noeuds = dialogue["noeuds"]
	depart = dialogue["noeud_depart"]
	choix = [c for c in noeuds[depart]["choix"] if c.get("id") != "antichambre"]
	choix.insert(len(choix) - 1, {"id": "antichambre", "label": replique, "next": "antichambre", "influence": pid})
	noeuds[depart]["choix"] = choix
	noeuds["antichambre"] = {"texte": reponse, "choix": [
		{"id": "autre", "label": "« Autre chose. »", "next": depart},
		{"id": "partir", "label": "« Je repasserai. »", "next": "fin"},
	]}
	return doc


def dernier_dump():
	dumps = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
	if not dumps:
		raise SystemExit("Aucun dump dans jsons/.")
	return dumps[-1]


def verifier(par_id, docs_personnalites):
	"""Refuse ce qui casserait en jeu sans symptôme : id absent, destinataire qui ne reçoit pas, lieu gardé,
	intermédiaire absent de son lieu, doc fautif."""
	fautes = []
	for doc in docs_personnalites:
		fautes += [f"{doc['_id']} : {f}" for f in influence.fautes_personnalite(doc)]
		b = doc["influence"]
		lieu = par_id.get(b["antichambre"])
		if not lieu:
			fautes.append(f"{doc['_id']} : lieu {b['antichambre']} absent du dump")
		elif b["intermediaire"] not in [p.get("character") for p in lieu.get("pnj") or []]:
			fautes.append(f"{doc['_id']} : {b['intermediaire']} n'est pas posté à {b['antichambre']}")
		for tpl in b["offres"]:
			obj = tpl["objectif"]
			ids = [obj.get("cible"), obj.get("destination")] + [c["item"] for c in obj.get("cargaison") or []]
			for i in filter(None, ids):
				if i not in par_id:
					fautes.append(f"{tpl['cle']} : {i} absent du dump")
			if obj["type"] == "transport" and (par_id.get(obj["destination"]) or {}).get("categorie") \
					not in CATEGORIES_DESTINATAIRES:
				fautes.append(f"{tpl['cle']} : {obj['destination']} ne reçoit pas de livraison")
			if obj["type"] == "visite" and (par_id.get(obj["cible"]) or {}).get("acces"):
				fautes.append(f"{tpl['cle']} : {obj['cible']} est gardé (bloc `acces`)")
	return fautes


def generer(par_id):
	"""Docs à importer : seulement ceux qui diffèrent du dump (CLAUDE.md §11, §18). Refuse toute faute."""
	personnalites, sortie = [], []
	for pid, nom, siege, lieu, interm, replique, reponse, offres in PERSONNALITES:
		existant = par_id.get(pid)
		doc = doc_personnalite(par_id, pid, nom, siege, lieu, interm, offres)
		personnalites.append(doc)
		if not existant or sans_rev(existant) != doc:
			sortie.append(doc)
		if interm not in par_id:
			raise SystemExit(f"{interm} absent du dump")
		pnj_doc = pnj_avec_antichambre(par_id[interm], pid, replique, reponse)
		if sans_rev(par_id[interm]) != pnj_doc:
			sortie.append(pnj_doc)
	fautes = verifier(par_id, personnalites)
	pnjs = [d for d in sortie if d.get("type") == "pnj"]
	analyse = lint_dialogues.analyser({"docs": pnjs}) if pnjs else {}
	fautes += [f"linter : {t}" for t in analyse.get("trouvailles", []) if t.get("niveau") == "erreur"]
	ids = [d["_id"] for d in sortie]
	fautes += [f"doc écrit deux fois : {i}" for i in sorted({i for i in ids if ids.count(i) > 1})]
	if fautes:
		raise SystemExit("Refusé :\n  " + "\n  ".join(map(str, fautes)))
	return sortie + porte_maison_aux_piliers(par_id)


def main():
	dump = sys.argv[1] if len(sys.argv) > 1 else dernier_dump()
	with open(dump, encoding="utf-8") as f:
		docs = generer({d["_id"]: d for d in json.load(f)["docs"]})
	with open(SORTIE, "w", encoding="utf-8") as f:
		json.dump({"docs": docs}, f, ensure_ascii=False, indent=1)
	print(f"{len(docs)} docs → {os.path.relpath(SORTIE, RACINE)} (dump : {os.path.basename(dump)})")


if __name__ == "__main__":
	main()

#!/usr/bin/env python
# dev/gen_rome_credible.py
# Rome plus crédible (docs/plan_rome_credible.md, arbitrages du 25/12/2026) : trois archanges qu'on rencontre sans combat,
# l'enquête du Paradis, la décision suspendue, les traces du choix, la seconde voie sable / cire, deux quêtes facultatives.
#   · textes des répliques, archanges, lieux, énigmes, objets : dev/rome_credible_textes.py
#   · personnages neufs, offres, courses : dev/rome_credible_quetes.py
# ⚠️ Les docs en base sont RELUS du dump et seulement augmentés : tout ce que le lot y pose porte le préfixe `rc_`,
# retiré puis reposé à chaque passage (rejeu sans effet). Ne jamais rejouer dev/gen_quetes_du_paradis.py à la place.
# Usage : python dev/gen_rome_credible.py [jsons/telluris-dump-….json] → jsons/rome_credible_a_importer.json

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_quetes_du_paradis as G  # noqa: E402
import rome_credible_quetes as Q  # noqa: E402
import rome_credible_textes as T  # noqa: E402
from utils import acces, enigmes, lint_dialogues  # noqa: E402

SORTIE = os.path.join(G.RACINE, "jsons", "rome_credible_a_importer.json")
PREFIXE = "rc_"
LIENS = {}   # rempli par les_lieux : {salle: id du lien}


def _p(nom):
	return PREFIXE + nom


def _choix(id_, label, vers=None, si=None, **kw):
	return G.choix(_p(id_), label, vers, **({"condition": json.loads(json.dumps(si))} if si else {}), **kw)


# ─── Écrire dans un arbre ─────────────────────────────────────────────────────────────────
def nettoyer(doc):
	"""Le doc sans rien de ce que le lot y pose : l'état d'avant, que le dump le contienne déjà ou non."""
	arbre = doc["dialogue"]["noeuds"]
	for n in [n for n in arbre if n.startswith(PREFIXE)]:
		del arbre[n]
	for n in arbre.values():
		n["choix"] = [c for c in n["choix"] if not c["id"].startswith(PREFIXE)]
	services = doc.get("services") or {}
	for s in [s for s, conf in services.items() if any(str(n).startswith(PREFIXE) for n in (conf.get("noeuds") or {}).values())]:
		del services[s]
	if "services" in doc and not services:
		del doc["services"]
	return doc


def inserer(arbre, nid, *choix):
	"""Pose des choix avant la SORTIE du nœud (son dernier choix, ou les deux « assez » d'un archange)."""
	liste = arbre[nid]["choix"]
	i = len(liste) - 1
	while i > 0 and liste[i - 1]["id"].startswith("assez"):
		i -= 1
	liste[max(i, 0):max(i, 0)] = choix


def poser(arbre, replique, vers=None):
	"""Une réplique R (ou une relance S d'un nœud neuf) : choix dans `parent`, nœud, relances, retour."""
	parent, vers = replique.get("parent"), vers or replique["vers"]
	inserer(arbre, parent, _choix(replique["id"], replique["label"], _p(replique["id"]), replique["si"]))
	noeuds_de(arbre, replique, vers)


def noeuds_de(arbre, s, vers):
	nid = _p(s["id"])
	assert nid not in arbre, f"nœud posé deux fois : {nid}"
	arbre[nid] = G.noeud(s["texte"], *[_choix(x["id"], x["label"], _p(x["id"]), x["si"]) for x in s["suites"]], G.ok(vers))
	for x in s["suites"]:
		noeuds_de(arbre, x, vers)


# ─── Services ─────────────────────────────────────────────────────────────────────────────
def poser_apport(doc, spec):
	arbre = doc["dialogue"]["noeuds"]
	if spec.get("accueil"):
		label, si = spec["accueil"]
		inserer(arbre, "accueil", _choix("offre", label, _p("propose"), {**(si or {}), "apport_offert": True}))
		arbre[_p("propose")] = G.noeud(spec["propose"], G.choix("plus_tard", "« Plus tard. »", "accueil"))
	inserer(arbre, "accueil",
			_choix("rappel", spec["rappel_label"], _p("rappel"), {"apport_en_cours": True, "apport_possible": False}),
			_choix("remettre", spec["remettre"], None, {"apport_possible": True}, action={"service": "apport", "op": "remettre"}))
	for nid in spec["depuis"]:
		arbre[_p(nid)]["choix"].insert(0, _choix("accepter", spec["accepter"], None, {"apport_offert": True}, action={"service": "apport", "op": "accepter"}))
	arbre[_p("accepte")] = G.noeud(spec["accepte"], G.choix("fin", "(Prendre congé.)", "fin"))
	arbre[_p("rappel")] = G.noeud(spec["rappel"], G.ok())
	arbre[_p("remis")] = G.noeud(spec["remis"], G.ok())
	doc.setdefault("services", {})["apport"] = {"offre": spec["offre"], "noeuds": {
		"accepte": _p("accepte"), "partiel": _p("rappel"), "remis": _p("remis")}}


def poser_don(doc, spec):
	arbre = doc["dialogue"]["noeuds"]
	inserer(arbre, "accueil", _choix("don", spec["choix"], None, {**spec["si"], "don_recu": False}, action={"service": "don"}))
	arbre[_p("donne")] = G.noeud(spec["fait"], G.ok())
	arbre[_p("trop_lourd")] = G.noeud(spec["trop"], G.ok())
	doc.setdefault("services", {})["don"] = G.don(spec["item"], _p("donne"), _p("trop_lourd"))


def poser_course(doc, spec):
	"""Le DONNEUR d'une issue : offre une fois la quête mère finie, tant qu'aucune des trois n'est jouée."""
	arbre, q, qid = doc["dialogue"]["noeuds"], spec["q"], T.issue(spec["q"], spec["cle"])
	soeurs = [T.issue(q, c) for c in T.ISSUES[q]]
	inserer(arbre, "accueil",
			_choix("course", spec["offre"], _p("course"), {**T.fait(q, sauf=soeurs), "transport_offert": True}),
			_choix("relance", spec["relance"], _p("relance"), {"quete_active": {"id": qid}}),
			_choix("course_apres", spec["apres"], _p("course_apres"), T.fait(qid)))
	arbre[_p("course")] = G.noeud(spec["propose"],
		_choix("course_accepter", spec["accepter"], None, {"transport_offert": True}, action={"service": "transport", "op": "accepter"}),
		_choix("course_refuser", spec["refuser"], "accueil"))
	arbre[_p("course_accepte")] = G.noeud(spec["accepte"], G.choix("fin", "(Prendre congé.)", "fin"))
	arbre[_p("course_charge")] = G.noeud("Vos bras sont pleins. Il faudra poser quelque chose avant de repartir.", G.ok())
	arbre[_p("relance")] = G.noeud(spec["rappel"], G.ok())
	arbre[_p("course_apres")] = G.noeud(spec["suite"], G.ok())
	doc.setdefault("services", {})["transport"] = {
		"offre": {"id": qid, "destination": spec["vers"], "cargaison": [{"item": spec["item"], "quantite": 1, "poids": 0.2}],
				  "duree": Q.UN_JOUR, "unique": True, "titre": spec["titre"], "description": spec["description"],
				  "recompenses": {"xp": 200, "cuivre": 300 if spec["cle"] == "vendre" else 0}},
		"noeuds": {"propose": _p("course"), "accepte": _p("course_accepte"), "trop_charge": _p("course_charge")}}


def poser_recu(doc, spec):
	arbre = doc["dialogue"]["noeuds"]
	inserer(arbre, "accueil", _choix("livrer", spec["choix"], None, {"transport_a_livrer": True}, action={"service": "transport", "op": "livrer"}))
	conditions = {s["id"]: s["si"] for s in Q.PNJ.get(doc["_id"], {}).get("suites", [])}
	arbre[_p("livre")] = G.noeud(spec["livre"], *[_choix(f"apres_{s}", label, _p(s), conditions[s]) for s, label in spec["relances"]], G.ok())
	arbre[_p("incomplet")] = G.noeud(spec["incomplet"], G.ok())
	doc.setdefault("services", {}).setdefault("transport", {}).setdefault("noeuds", {}).update(livre=_p("livre"), incomplet=_p("incomplet"))


def equiper(doc):
	"""Répliques, échos, services et énigmes d'un PNJ. L'ordre fixe celui des choix à l'écran."""
	pid, arbre = doc["_id"], doc["dialogue"]["noeuds"]
	if pid in Q.APPORTS:
		poser_apport(doc, Q.APPORTS[pid])
	if pid in Q.HOOKS:
		e, label, si, *ou = Q.HOOKS[pid]
		inserer(arbre, *(ou or ["accueil"]), _choix("enigme", label, "fin", si, enigme=e))
	if pid in Q.DONS:
		poser_don(doc, Q.DONS[pid])
	if pid in Q.COURSES:
		poser_course(doc, Q.COURSES[pid])
	if pid in Q.RECUS:
		poser_recu(doc, Q.RECUS[pid])
	for r in T.REPLIQUES.get(pid, []) + Q.ECHOS.get(pid, []):
		poser(arbre, r)
	return doc


# ─── Docs ─────────────────────────────────────────────────────────────────────────────────
def pnj_neuf(pid, nom, race, vocation, portrait, description, accueil, fin, suites):
	arbre = {"accueil": G.noeud(accueil, G.choix("fin", fin, "fin"))}
	doc = G.V.pnj_doc(pid, nom, race, description, portrait, arbre, vocation=vocation)
	for s in suites:
		poser(arbre, {**s, "parent": "accueil", "vers": "accueil"})
	return equiper(doc)


def les_pnj_neufs():
	anges = [pnj_neuf(pid, nom, "ange", "monstre", portrait, desc, accueil, "(Prendre congé.)", suites)
			 for pid, (nom, portrait, desc, accueil, suites) in T.ARCHANGES.items()]
	return anges + [pnj_neuf(pid, p["nom"], p["race"], p["vocation"], p["portrait"], p["description"], p["accueil"], p["fin"], p["suites"])
					for pid, p in Q.PNJ.items()]


def les_lieux():
	docs = []
	for lid, (label, image, texte, tags, voisin, case, aller, retour, pid) in T.SALLES.items():
		nom, portrait, desc, _a, _s = T.ARCHANGES[pid]
		docs.append(G.lieu(lid, label, texte, "chemin", parent=voisin, image=image, tags=tags,
						   pnj=[G.H.entree_pnj(pid, nom, portrait, desc, [])]))
		docs.append(G.H.lien(voisin, case, aller, lid, retour))
		LIENS[lid] = docs[-1]["_id"]
	return docs


def lieux_relus(par_id):
	"""Les lieux de Rome qui accueillent un personnage neuf : entrée ajoutée en FIN (le premier donneur reste le premier)."""
	docs = {}
	for pid, p in Q.PNJ.items():
		d = docs.setdefault(p["lieu"], json.loads(json.dumps(G.sans_rev(par_id[p["lieu"]]))))
		d["pnj"] = [e for e in d.get("pnj") or [] if e["character"] != pid]
		d["pnj"].append(G.H.entree_pnj(pid, p["nom"], p["portrait"], p["entree"], json.loads(json.dumps(p["conditions"]))))
	return list(docs.values())


def dedoubler(docs):
	"""Les deux voies peuvent désormais être faites : les choix écrits pour l'une OU l'autre ne s'affichent plus deux fois."""
	for pid, cid in ((G.GREGOIRE, "porte_marozia"), (G.AELIS_ROME, "offre_marozia")):
		doc = next((d for d in docs if d["_id"] == pid), None)
		if doc is None:
			continue
		c = next(c for c in doc["dialogue"]["noeuds"]["accueil"]["choix"] if c["id"] == cid)
		q = c["condition"]["quete_reussie"]
		q = [x for x in (q if isinstance(q, list) else [q]) if x["id"] != G.Q_JEUX]
		c["condition"]["quete_reussie"] = q + [{"id": G.Q_JEUX, "attendu": False}]


def pnj_relus(par_id):
	ids = dict.fromkeys([*T.REPLIQUES, *Q.DONS, *Q.COURSES, *Q.RECUS, *Q.ECHOS])
	docs = [equiper(nettoyer(json.loads(json.dumps(G.sans_rev(par_id[i]))))) for i in ids if i not in Q.PNJ and i not in T.ARCHANGES]
	dedoubler(docs)
	return docs


def reporter(docs, par_id):
	"""Pour un générateur PLUS ANCIEN qui réécrit ces PNJ (Hekla, Paradis) : si la base porte déjà le lot, le rejeu le garde."""
	repris = [d for d in docs if d.get("type") == "pnj"
			  and any(n.startswith(PREFIXE) for n in ((par_id.get(d["_id"]) or {}).get("dialogue") or {}).get("noeuds") or {})]
	for d in repris:
		equiper(nettoyer(d))
	dedoubler(repris)
	return docs


def les_enigmes():
	return [G.H.enigme(eid, e["nom"], e["famille"], e["lieu"], e["texte"], e["elements"], e["solution"], e["reussite"], e["echec"],
					   e["commentaires"], e["conditions"], bouton=True) for eid, e in T.ENIGMES.items()]


def les_objets():
	docs = []
	for iid, (nom, icone, texte) in T.OBJETS.items():
		d = G.H.item_quete(iid, nom, texte, icon=icone)
		d["tags"] = ["quete", "rome"]
		docs.append(d)
	return docs


def generer(par_id):
	docs = les_lieux() + les_pnj_neufs() + les_enigmes() + les_objets() + lieux_relus(par_id) + pnj_relus(par_id)
	return json.loads(json.dumps(docs, ensure_ascii=False))


def controler(docs, par_id):
	fautes, vus = [], set()
	for d in docs:
		if d["_id"] in vus:
			fautes.append(f"doc en double : {d['_id']}")
		vus.add(d["_id"])
		if d["_id"] in par_id and par_id[d["_id"]].get("type") != d["type"]:
			fautes.append(f"collision d'_id : {d['_id']}")
		if d["type"] == "enigme":
			fautes += [f"{d['_id']} : {x}" for x in enigmes.valider_enigme(d)]
		for bloc in [d.get("acces") or {}, *(d.get("pnj") or [])]:
			fautes += [f"{d['_id']} : {x}" for x in acces.conditions_invalides({"acces": {"conditions": bloc.get("conditions") or []}})]
	bilan = lint_dialogues.analyser(docs)
	if bilan["erreurs"] or bilan["avertissements"]:
		fautes += [str(t) for t in bilan["trouvailles"]]
	monde = {**par_id, **{d["_id"]: d for d in docs}}
	pris = {(n["lieu"], tuple(n["pos"])) for d in par_id.values() if d.get("type") == "connection" and d["_id"] not in vus for n in d["nodes"]}
	for lid, (_l, _i, _t, _g, voisin, (x, y), *_r) in T.SALLES.items():
		v = monde[voisin]
		grille = v.get("cells") or monde[v["modele"]]["cells"]
		if grille[y][x] != 1 or (voisin, (x, y)) in pris:
			fautes.append(f"{lid} : case ({x}, {y}) de {voisin} prise ou infranchissable")
	return fautes + G.fautes_images(docs)


def main(argv):
	with open(G.V.dernier_dump(argv), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = generer(par_id)
	fautes = controler(docs, par_id)
	if fautes:
		sys.exit("ERREUR :\n  " + "\n  ".join(fautes))
	docs = [d for d in docs if d["_id"] not in par_id or G.sans_rev(par_id[d["_id"]]) != d]
	if not docs:
		print("Rien à importer : le dump est à jour.")
		return
	print("Neufs :", len([d for d in docs if d["_id"] not in par_id]), "· retouchés :", ", ".join(d["_id"] for d in docs if d["_id"] in par_id) or "aucun")
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs → {os.path.relpath(SORTIE, G.RACINE)}")


if __name__ == "__main__":
	try:
		sys.stdout.reconfigure(encoding="utf-8")
	except Exception:
		pass
	main(sys.argv)

# La fin de « La mère des serpents » devant la porte (Mu, rang A) — delta seul (demande du 29/11/2026).
#
# Contenu : `gen_quetes_de_mu.fin_de_la_parole` (§ 5 bis) appliquée aux docs RELUS du dump (ce qui a été
# retouché en base survit) : l'écaille se porte à la porte scellée, Ana s'escorte depuis l'Institut,
# énigme « Le passage de Cerbère », défense de la porte (2 Naga + 1 murène), Cerbère passe ; musiques de
# l'antre et de la chambre du sceau. `gen_quetes_de_mu.py` applique la même fin : son rejeu ne l'efface pas.
#
# Option `--personnage <character:…>` : ajoute au fichier ce personnage remis JUSTE APRÈS la parole
# d'Échidna (écaille au sac, transport vers la porte en cours, dans l'antre, Échidna présente), pour
# tester la fin. ⚠️ PUT complet du doc relu du dump : tout ce que le personnage a fait depuis est perdu.
#
#   python dev/gen_fin_mere_des_serpents.py [dump] [--personnage character:…]
#     →  jsons/fin_mere_des_serpents_a_importer.json

import copy
import importlib.util
import json
import os
import sys
import time

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))


def _charger(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


G = _charger("gen_quetes_de_mu")
SORTIE = os.path.join(RACINE, "jsons", "fin_mere_des_serpents_a_importer.json")


def generer(par_id):
	manquants = [i for i in G.FIN_PAROLE_RETOUCHES if i not in par_id]
	if manquants:
		sys.exit("ERREUR : absents du dump : " + ", ".join(manquants))
	return G.fin_de_la_parole([G.sans_rev(par_id[i]) for i in G.FIN_PAROLE_RETOUCHES])


def personnage_apres_la_parole(perso, now=None):
	"""Le personnage tel qu'il serait en sortant du dialogue d'Échidna, la parole acceptée : la quête
	retirée des archives (réussie ou non), le transport posé comme `transport.accepter_transport` le
	poserait, l'écaille au sac, dans l'antre avec Échidna tirée présente. Les énigmes, l'XP déjà gagnée
	et le relevé ne bougent pas (rien n'est retiré du sac ni des points)."""
	p = G.sans_rev(perso)
	now = int(time.time() if now is None else now)
	offre = G.offre_parole()
	q_ids = {G.Q_PAROLE, G.Q_ESCORTE_ANA}
	p["quetes_terminees"] = [q for q in p.get("quetes_terminees") or [] if q.get("id") not in q_ids]
	p["quetes_actives"] = [q for q in p.get("quetes_actives") or [] if q.get("id") not in q_ids]
	cargaison = [{"item": G.ECAILLE, "poids": float(offre["cargaison"][0]["poids"])}]
	p["quetes_actives"].append({
		"id": offre["id"], "titre": offre["titre"], "description": offre["description"], "rang": "F",
		"giver": G.ANTRE, "objectif": {"type": "transport", "cible": offre["destination"], "quantite": 1},
		"recompenses": {"xp": offre["recompenses"]["xp"], "cuivre": offre["recompenses"]["cuivre"], "items": []},
		"cargaison": copy.deepcopy(cargaison), "retour": False, "progress": 0,
		"accepte_at": now, "expire_at": now + offre["duree"],
	})
	# Références d'inventaire : chaîne `item:…` ou dict `{item, poids…}` (characters.item_ref_id).
	p["inventaire"] = [r for r in p.get("inventaire") or []
					   if (r if isinstance(r, str) else (r or {}).get("item")) != G.ECAILLE] + cargaison
	# Ni passage de Cerbère tenu, ni porte défendue : l'énigme et la victoire de la salle repartent de zéro.
	(p.get("enigmes") or {}).pop(G.E_PASSAGE, None)
	p["battle_maps_gagnees"] = [b for b in p.get("battle_maps_gagnees") or [] if b != G.COMBAT_PORTE]
	p["lieu"], p["position"] = G.ANTRE, {"x": 0, "y": 0}
	p["pnj_present"] = {"lieu": G.ANTRE, "characters": [G.ECHIDNA]}
	p["transport_offert"] = None
	p["escorte_offerte"] = None
	return p


def main(argv):
	args = [a for a in argv[1:]]
	perso_id = None
	if "--personnage" in args:
		i = args.index("--personnage")
		perso_id = args[i + 1]
		del args[i:i + 2]
	with open(G.V.dernier_dump([argv[0]] + args), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = generer(par_id)
	fautes = G.V.controler(docs, par_id)
	if fautes:
		sys.exit("ERREUR :\n  " + "\n  ".join(fautes))
	docs = [d for d in docs if d["_id"] not in par_id or G.sans_rev(par_id[d["_id"]]) != d]
	if perso_id:
		if perso_id not in par_id:
			sys.exit(f"ERREUR : {perso_id} absent du dump")
		docs.append(personnage_apres_la_parole(par_id[perso_id]))
	if not docs:
		print("Rien à importer : le dump est à jour.")
		return
	print("Neufs :", ", ".join(d["_id"] for d in docs if d["_id"] not in par_id) or "aucun")
	print("Retouchés :", ", ".join(d["_id"] for d in docs if d["_id"] in par_id) or "aucun")
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	main(sys.argv)

#!/usr/bin/env python
# dev/gen_images_reprises_decembre.py
# Reprise de 14 images des 20-23/12/2026 (accord de l'Auteur, 23/12/2026 : 0,40 € au plus, reprises comprises), API batch
# Gemini (CLAUDE.md § 22) : personnage différent d'une image à l'autre (réceptionniste naine barbue…), ogres verts ou à
# défenses, ogres torse nu dans le Grand Nord. Prompts d'origine RELUS dans leur générateur, seul l'écart est corrigé.
#
#   python dev/gen_images_reprises_decembre.py preparer | compter | avancer | refaire <clé,clé…>   (moteur : gen_images_hekla)
#   python dev/gen_images_reprises_decembre.py installer <clé,clé…>
#       → après relecture : la nouvelle image prend le NOM ACTUEL (rien à importer), l'ancienne va dans anciennes/

import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_grands_demons as D  # noqa: E402
import gen_images_hekla as H  # noqa: E402
import gen_images_nidaros as N  # noqa: E402
import gen_images_paradis as P  # noqa: E402
import gen_images_uppsala as U  # noqa: E402

DOSSIER = os.path.join(H.RACINE, "dev", "batch", "reprises_decembre")
ANCIENNES = os.path.join(DOSSIER, "anciennes")

PEUPLES = ("Des ogres, des nains, des hobbits, des elfes et des humains vaquent à leur occupation. Ils sont en proportions "
		   "égales : les humains ne sont pas plus nombreux que les autres. Tous, ogres et elfes compris, ont un teint de peau "
		   "humain naturel, clair, hâlé ou brun : aucune peau verte, grise ou rose vif. Les ogres sont de très grands humains "
		   "massifs au visage humain, sans défenses ni crocs : ni orcs, ni trolls. Les nains sont barbus, les naines sont sans "
		   "barbe. Pas de texte visible.")
VETUS = (" Il fait froid : tous, ogres compris, portent tunique de laine à manches, pantalon, bottes et fourrure ; aucun torse "
		 "nu, aucun pagne.")
# Second lot : nommer la peau verte, fût-ce pour l'interdire, la faisait revenir (étable, halle du roi) → teints dits en POSITIF.
PEUPLES_2 = ("Dans la scène, en nombre égal : de grands humains massifs hauts de deux mètres cinquante, à la peau rose pâle et à la "
			 "barbe blonde ; des nains à barbe rousse et des naines sans barbe aux cheveux tressés ; des hobbits aux boucles "
			 "brunes ; des elfes à la peau claire et rosée, aux longs cheveux blonds ; des humains. Tous ont la peau claire des "
			 "gens du Nord et portent tunique de laine à manches longues, pantalon, bottes et manteau de fourrure, dans des bruns, "
			 "des ocres et des bleus.")
REF = (" L'image jointe montre ce même personnage : garde exactement son visage, {quoi}, mais dans la pose et le cadrage "
	   "demandés ici, sans reprendre son décor.")


def _source(module, cle):
	return next(e for e in module.ENTREES if e[0] == cle)


def _reprise(module, cle, *remplacements):
	"""Entrée d'origine, prompt corrigé ; un texte à remplacer introuvable est une erreur (jamais une reprise à l'identique)."""
	c, genre, base, titre, prompt = _source(module, cle)
	for avant, apres in remplacements:
		assert avant in prompt, f"{cle} : « {avant[:60]} » absent du prompt d'origine"
		prompt = prompt.replace(avant, apres)
	return (c, genre, base, titre, prompt)


NORD = (H.FOULE, PEUPLES + VETUS)
CADRE = "La créature occupe environ 80 %"


def _ref(quoi):
	return (CADRE, REF.format(quoi=quoi).strip() + " " + CADRE)


ENTREES = [
	# ── A. Un même personnage, deux visages ──
	_reprise(N, "guilde_comptoir", (
		"derrière le comptoir se tient une employée naine aux tresses grises, sans barbe",
		"derrière le comptoir se tient, seule et bien visible, l'employée de l'image jointe : une naine d'âge mûr, une femme au "
		"visage parfaitement imberbe, sans barbe ni moustache, aux deux longues tresses grises, plume derrière l'oreille, "
		"nettement plus petite qu'un humain ; garde son visage, sa coiffure et sa tenue, mais pas le décor de l'image jointe")),
	_reprise(D, "m_abaddon", ("le visage pâle et calme", "le visage pâle et calme, parfaitement imberbe, sans barbe ni moustache,"),
			 _ref("imberbe, son heaume et ses cheveux")),
	_reprise(P, "m_raphael", ("un archange au visage doux et fatigué", "un archange, un homme mûr au visage doux et fatigué, à la "
							  "courte barbe grise"),
			 ("Il porte une lourde masse de bronze sur l'épaule ;", "Debout, vu en pied de la tête aux bottes, les deux bottes "
			  "visibles et posées à plat, il tient dans sa main droite le manche d'une lourde masse de bronze appuyée sur son "
			  "épaule ; sa main gauche tient l'aiguille ;"), _ref("sa courte barbe grise et ses cheveux")),
	_reprise(D, "m_samael", ("un bandeau de givre sur les yeux", "le crâne entièrement lisse et chauve, sans cheveux ni tresses, un "
							 "bandeau de givre sur les yeux"), _ref("son crâne lisse, son bandeau et son armure")),
	_reprise(D, "m_mammon", ("la peau jaune comme un vieil or", "la peau jaune et ridée comme un vieil or, quelques mèches de cheveux "
							 "gris en désordre autour d'un crâne dégarni, un long nez crochu"),
			 ("un trousseau de petites balances à la ceinture", "trois petites balances de changeur à la ceinture, et rien d'autre : "
			  "aucun pendentif, aucune croix"), _ref("ses mèches grises, ses yeux en pièces de monnaie et sa robe")),
	_reprise(D, "p_paimon", (
		"C'est un roi savant au visage doux et imberbe, la peau brune,",
		"C'est le roi savant de l'image jointe, dont tu gardes exactement le visage : visage doux, parfaitement imberbe, sans barbe "
		"ni ombre de barbe, la peau brun foncé,"),
		("Il écrit à la craie sur sa planchette, et s'interrompt pour écouter.", "La craie à la main, il s'interrompt pour écouter ; "
		 "la planchette est tournée vers lui, on n'en voit que le dos de bois nu.")),
	# ── B. Peuples ou marchand non conformes ──
	_reprise(P, "pantheon", (H.FOULE, PEUPLES)),
	_reprise(N, "corderie", NORD),
	_reprise(N, "etable", (H.FOULE, "Au premier plan, la palefrenière : une naine sans barbe, trapue, au visage imberbe, aux "
							"cheveux gris en désordre, en tablier de cuir, un licol à la main. " + PEUPLES_2)),
	_reprise(N, "negociant", NORD, ("tonneaux de miel", "tonneaux de miel sans aucune marque, caisses de bois nu")),
	_reprise(N, "armurerie", NORD, (
		"forge rougeoyante derrière une large baie", "forge rougeoyante derrière une large baie où travaille à l'enclume le seul "
		"forgeron, un nain trapu à l'épaisse barbe noire et aux cheveux noirs, en tablier de cuir")),
	# ── C. Ogres torse nu dans le Grand Nord ──
	_reprise(U, "g_rec", NORD, (U.NORD, "à Uppsala, cité du Grand Nord : une vaste salle close et chauffée, murs de rondins et de "
							 "pierre grise, haute charpente de bois sombre aux poutres sculptées de bêtes entrelacées, la neige "
							 "seulement derrière les vitres")),
	_reprise(N, "guilde_reception", NORD),
	_reprise(N, "halle_roi", (H.FOULE, PEUPLES_2)),
]

REFERENCES = {
	"guilde_comptoir": "pnj/guilde_nain_f_nidaros01.webp",
	"m_abaddon": "pnj/abaddon_enfer01.webp",
	"m_raphael": "pnj/raphael_paradis01.webp",
	"m_samael": "pnj/samael_enfer01.webp",
	"m_mammon": "pnj/mammon_enfer01.webp",
	"p_paimon": "monsters/paimon_transparent.webp",
}


def nom_actuel(genre, base):
	return f"{base}_transparent.webp" if genre == "monstre" else f"{base}01.webp"


def preparer():
	os.makedirs(DOSSIER, exist_ok=True)
	e = H.entrees()
	assert len(e) == len(ENTREES), "clé en double"
	for v in e.values():
		assert v["prompt"].startswith("Réalise l'image")
		assert os.path.exists(os.path.join(H.CIBLES[v["genre"]], nom_actuel(v["genre"], v["base"]))), v["base"]
	with open(H.PROMPTS, "w", encoding="utf-8") as f:
		json.dump(e, f, ensure_ascii=False, indent="\t")
	lignes = [f"# Reprises d'images de décembre — {len(e)} prompts (Gemini)", "",
			  "Généré par `dev/gen_images_reprises_decembre.py preparer`. Règles : `docs/prompts_images.md`.", ""]
	for cle, v in e.items():
		ref = f", image jointe `{v['reference']}`" if v.get("reference") else ""
		lignes += [f"**`{v['base']}` — {v['titre']}** (clé `{cle}`{ref})", "```", v["prompt"], "```", ""]
	with open(H.PROMPTS_MD, "w", encoding="utf-8") as f:
		f.write("\n".join(lignes))
	print(f"{len(e)} prompts → {os.path.relpath(H.PROMPTS, H.RACINE)} (+ prompts.md)")


def _garder_echec(cle, octets, ext, motif, man):
	os.makedirs(H.ECHECS, exist_ok=True)
	n = sum(1 for e in man["echecs"] if e["cle"] == cle) + 1
	nom = f"{cle}_echec{n:02d}{ext}"
	with open(os.path.join(H.ECHECS, nom), "wb") as f:
		f.write(octets)
	man["echecs"].append({"cle": cle, "fichier": f"dev/batch/reprises_decembre/echecs/{nom}", "motif": motif, "lot": man["batch"]})


def installer(cles):
	"""Nouvelle image → nom actuel (WebP), ancienne → anciennes/. Rejouable : une clé déjà installée est passée."""
	from PIL import Image
	man, prompts = H._manifeste(), H._prompts()
	os.makedirs(ANCIENNES, exist_ok=True)
	for cle in cles:
		v, nouveau = prompts[cle], man["images"][cle]
		nom = nom_actuel(v["genre"], v["base"])
		if nouveau == nom:
			print(f"  = {nom} déjà installée")
			continue
		dossier = H.CIBLES[v["genre"]]
		ancienne = os.path.join(ANCIENNES, nom)
		assert not os.path.exists(ancienne), f"{ancienne} existe déjà"
		shutil.move(os.path.join(dossier, nom), ancienne)
		source = os.path.join(dossier, nouveau)
		if nouveau.endswith(".webp"):
			shutil.move(source, os.path.join(dossier, nom))
		else:
			Image.open(source).convert("RGB").save(os.path.join(dossier, nom), "WEBP", quality=90)
			os.remove(source)
		man["images"][cle] = nom
		H._manifeste(man)
		print(f"  ✓ {nouveau} → {nom}")


def rediriger():
	"""Globales du moteur de l'Hekla → ce lot (dossier, entrées, références, échecs)."""
	H.DOSSIER = DOSSIER
	H.PROMPTS = os.path.join(DOSSIER, "prompts.json")
	H.PROMPTS_MD = os.path.join(DOSSIER, "prompts.md")
	H.MANIFESTE = os.path.join(DOSSIER, "manifeste.json")
	H.REQUETES = os.path.join(DOSSIER, "requetes.jsonl")
	H.BRUTES = os.path.join(DOSSIER, "brutes")
	H.ECHECS = os.path.join(DOSSIER, "echecs")
	H.ENTREES = ENTREES
	H.REFERENCES = REFERENCES
	H._garder_echec = _garder_echec


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	rediriger()
	listes = {"refaire": H.refaire, "installer": installer}
	if len(sys.argv) == 3 and sys.argv[1] in listes:
		return listes[sys.argv[1]]([c.strip() for c in sys.argv[2].split(",") if c.strip()])
	actions = {"preparer": preparer, "compter": H.compter, "avancer": H.avancer}
	if len(sys.argv) != 2 or sys.argv[1] not in actions:
		raise SystemExit("Usage : gen_images_reprises_decembre.py preparer|compter|avancer|refaire <clés>|installer <clés>")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	main()

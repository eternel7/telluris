#!/usr/bin/env python
# dev/gen_images_influence_mu.py
# Portraits de l'influence à Mu (dev/gen_influence_mu.py, Auteur 10/12/2026) : les trois personnalités neuves
# qu'on voit (le Ra-Mu et le Courant ne sont jamais vus : aucun portrait) et les quatre intermédiaires neufs.
# Aucun lieu neuf (l'antichambre de la garde = les ouvrages de la périphérie). Lot Gemini (batch, −50 %).
# Règles : docs/prompts_images.md (« Réalise l'image de… », style en entier, aucun nom propre) ; à Mu, ne JAMAIS
# nommer la bulle ni le dôme (Auteur, 28/11 : le mot place la scène dehors) — gabarit de dev/gen_images_mu.py.
#
#   python dev/gen_images_influence_mu.py preparer   → dev/batch/influence_mu/prompts.json + prompts.md (gratuit)
#   python dev/gen_images_influence_mu.py compter    → images restantes et coût estimé
#   python dev/gen_images_influence_mu.py avancer    → soumet / suit / récupère (PAYANT), à rejouer jusqu'à « terminé »
#
# Sortie : templates/resources/pnj/<base>.webp. Une image déjà présente n'est jamais écrasée : elle part dans
# dev/batch/influence_mu/anciennes/.

import base64
import io
import json
import os
import shutil
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_magasins as magasins  # noqa: E402

RACINE = magasins.RACINE
DOSSIER = os.path.join(RACINE, "dev", "batch", "influence_mu")
PROMPTS = os.path.join(DOSSIER, "prompts.json")
PROMPTS_MD = os.path.join(DOSSIER, "prompts.md")
MANIFESTE = os.path.join(DOSSIER, "manifeste.json")
REQUETES = os.path.join(DOSSIER, "requetes.jsonl")
ANCIENNES = os.path.join(DOSSIER, "anciennes")
PLAFOND = 10  # sept portraits, et de quoi en refaire trois sans redemander

# docs/prompts_images.md § 0.1 bis (portraits), écrit en entier.
STYLE_PORTRAIT = ("Illustration de fantasy médiévale semi-réaliste, dans le style d'un RPG narratif 2D haut de gamme : "
				  "peinture numérique détaillée, lumière naturelle chaude, palette chaude et terreuse relevée de touches "
				  "de couleurs vives, proportions crédibles ; pas une photographie. Image entièrement dépourvue "
				  "d'écriture : aucun nom, aucune lettre, aucune signature, aucun monogramme, aucun filigrane, aucune "
				  "enseigne lisible.")
# Repris tel quel de dev/gen_images_mu.ABRI (portraits du marché et des temples déjà en jeu).
ABRI = ("Toute la scène se passe dans une cité claire de pierre et de corail, sous un ciel lumineux d'un blanc doré, "
		"lanternes, lumière chaude. Si le ciel est visible, des animaux marins y flottent, bancs de poissons, raies, "
		"méduses, une baleine lointaine, en silhouettes douces dans la lumière : on comprend que la cité est au fond de "
		"l'eau ; mais aucune vue sur l'océan sombre, aucune fenêtre ouverte sur l'extérieur, et rien de tout cela ne "
		"se trouve au niveau du sol ni dans les rues.")
# Sous la cité (le réseau ancien) : aucun ciel.
SOUS_LA_CITE = ("Toute la scène se passe sous terre, dans des galeries de pierre claire veinée d'or plus anciennes que "
				"toute carte, éclairées de lanternes et d'un reflet d'eau dorée ; aucun ciel, aucune vue sur l'extérieur.")
OGRE = "au teint de peau humain, jamais vert, ni orc ni troll"
CAD = "Il se tient légèrement décalé du centre et regarde droit vers le spectateur."
CAD_F = "Elle se tient légèrement décalée du centre et regarde droit vers le spectateur."


def _p(sujet, decor, f=False, abri=ABRI):
	return (f"Réalise l'image du portrait illustré d'un personnage de fantasy médiévale, format paysage large 16:9. "
			f"{sujet} {CAD_F if f else CAD} Décor : {decor} {abri} {STYLE_PORTRAIT}")


# base de fichier : (titre, prompt) — bases = dev/gen_influence_mu.PORTRAITS (verrouillé par tests/test_influence_mu.py).
TOUT = {
	# ── Personnalités ──
	"commandeur_humain_m_paladins_de_mu01": ("Commandeur des Paladins de Mu (les galeries)", _p(
		"Un humain d'une cinquantaine d'années, aux oreilles rondes d'humain, sec et noueux, la peau hâlée, les "
		"cheveux noirs grisonnants noués en chignon haut, une barbe courte, les yeux plissés de qui vit loin de la "
		"lumière. Il porte une tunique blanche à motifs géométriques tissés sur une armure souple d'écailles de "
		"corail mort, une lance courte à pointe de pierre polie à la main, une lanterne de bronze à la ceinture. Il "
		"a de l'eau jusqu'aux chevilles et semble impatient de redescendre.",
		"une galerie voûtée à demi noyée, des bassins de régulation en gradins reliés par des vannes de pierre, une "
		"eau qui tourne lentement, un relais de garde taillé dans la paroi, des marques gravées sans lettres sur une "
		"margelle.", abri=SOUS_LA_CITE)),
	"architecte_en_chef_elfe_m_institut_de_mu01": ("Architecte en chef de l'Institut de Mu", _p(
		"Un elfe extrêmement âgé, très grand et voûté, aux oreilles pointues, au visage ridé et fin comme un "
		"parchemin, aux très longs cheveux blancs tressés de fils de nacre, au regard doux et absolument sûr de lui. "
		"Longue robe d'or pâle et d'écru, un manteau de tapa beige à motifs géométriques, un bâton de bois flotté "
		"blanchi. De ses longs doigts, il soulève avec précaution une petite cale de nacre, comme on soulève une "
		"pièce qu'on pourra reposer.",
		"une salle haute sous une coupole d'or pâle, des vasques où pousse un corail qui luit d'un jaune très doux, "
		"des tables couvertes de gabarits de pierre et de nacre, des Architectes flous qui parlent bas au fond.")),
	"maitre_des_ouvrages_nain_m_lisiere_de_mu01": ("Maître des ouvrages de la lisière (garde)", _p(
		"Un nain d'une soixantaine d'années, à hauteur d'un enfant de dix ans, large comme une porte, les avant-bras "
		"couverts de vase séchée et de vieilles brûlures, la barbe noire et grise coupée court pour ne pas se prendre "
		"dans les mécanismes, le crâne rasé. Tablier de cuir épais sur une tunique de travail, un lourd maillet "
		"de bronze à long manche sur l'épaule. Il a l'air de quelqu'un qu'on dérange.",
		"un atelier de pierre adossé à une haute paroi courbe d'un or mat, qu'on ne voit pas au travers : des grilles neuves et des grilles "
		"tordues empilées, une porte ronde de sas en bronze démontée sur des tréteaux, des leviers de vanne en bois et en bronze "
		"pendus au mur, de l'eau qui court dans des conduites ouvertes.")),
	# ── Intermédiaires ──
	"sergent_du_sceau_nain_m_conseil_de_mu01": ("Sergent du sceau (Templiers de Mu)", _p(
		"Un vieux nain d'environ soixante-dix ans, à hauteur d'un enfant de dix ans, maigre pour un nain, la barbe "
		"blanche taillée au carré, les sourcils broussailleux, le dos raide. Il porte la robe grise des Templiers de "
		"la cité sur une cotte d'écailles de corail mort, sans aucun emblème. Assis sur la dernière marche d'un "
		"escalier de pierre, un petit carnet de cuir ouvert sur les genoux, il passe le pouce sur une fissure fine "
		"comme un cheveu.",
		"le pied d'un grand escalier de pierre claire qui monte vers une pyramide à degrés couronnée d'un soleil d'or ; "
		"des gardes en gris flous en haut des marches.")),
	"chancelier_hobbit_m_reseau_ancien_de_mu01": ("Chancelier du commandeur des Paladins de Mu", _p(
		"Un hobbit potelé d'une quarantaine d'années, à hauteur d'un enfant de huit ans, les cheveux bruns bouclés "
		"soigneusement peignés, un sourire empressé, une légère courbette. Tunique blanche à motifs géométriques "
		"tissés, une ceinture où pendent trois plumes taillées et un encrier de nacre. Il se tient derrière une "
		"petite table pliante, un grand registre ouvert couvert de colonnes serrées sans lettres lisibles.",
		"une dalle sèche entre deux bassins de pierre en gradins, sous une voûte basse, une vanne de pierre, une "
		"lanterne posée sur la table, l'eau qui reflète l'or des parois.", abri=SOUS_LA_CITE)),
	"acolyte_humaine_f_temple_de_tangaroa01": ("Acolyte du bassin des offrandes (temple de Tangaroa)", _p(
		"Une humaine d'une trentaine d'années, aux oreilles rondes d'humain, la peau brune, les cheveux noirs "
		"épais retenus par un peigne d'écaille, le visage grave et fatigué, une petite cicatrice de corde sur la "
		"main. Jupe et cape d'algues tressées sur une tunique écrue, un collier d'une seule dent de requin. "
		"Agenouillée au bord d'un bassin de pierre, elle repêche à la main un bracelet de corail et le range dans un "
		"panier tressé.",
		"le parvis d'un petit temple-pyramide à degrés couronné d'un soleil d'or, deux bassins de pierre devant sa "
		"porte, l'un où flottent des fleurs blanches, l'autre où l'on a déposé des poissons, des coquillages et des "
		"cordelettes nouées.", f=True)),
	"passeur_hobbit_m_quai_de_mu01": ("Passeur de corail (quai des pêcheurs)", _p(
		"Un hobbit maigre d'une trentaine d'années, à hauteur d'un enfant de huit ans, le visage anguleux, un "
		"sourire en coin qui montre toutes ses dents, des yeux qui ne cessent de compter. Vêtements de toile usés "
		"mais propres, un tablier de sécheur taché de sel, un couteau à fendre le poisson à la ceinture. Il retourne "
		"des poissons fendus sur une claie de bois et en renifle un, l'air faussement innocent.",
		"le bout d'un quai de pierre au bord d'un bassin intérieur : des barques, des filets qui sèchent, des "
		"casiers, et derrière lui une grosse cloche de plongée en bronze pendue à un portique de bois.")),
}
assert all(p.startswith("Réalise l'image") for _, p in TOUT.values())
assert all(m not in p.lower() for _, p in TOUT.values() for m in ("bulle", "dôme", " mu ", "tangaroa"))
assert len(TOUT) <= PLAFOND, f"{len(TOUT)} images > plafond {PLAFOND}"


def preparer():
	os.makedirs(DOSSIER, exist_ok=True)
	with open(PROMPTS, "w", encoding="utf-8") as f:
		json.dump({b: {"titre": t, "prompt": p} for b, (t, p) in TOUT.items()}, f, ensure_ascii=False, indent="\t")
	lignes = [f"# Influence à Mu — {len(TOUT)} prompts (Gemini, lot)", ""]
	for b, (t, p) in TOUT.items():
		lignes += [f"**`{b}` — {t}**", "```", p, "```", ""]
	with open(PROMPTS_MD, "w", encoding="utf-8") as f:
		f.write("\n".join(lignes))
	print(f"{len(TOUT)} prompts → {os.path.relpath(PROMPTS, RACINE)} (+ prompts.md)")


def _manifeste(nouveau=None):
	os.makedirs(DOSSIER, exist_ok=True)
	if nouveau is not None:
		with open(MANIFESTE, "w", encoding="utf-8") as f:
			json.dump(nouveau, f, ensure_ascii=False, indent="\t")
		return nouveau
	if os.path.exists(MANIFESTE):
		with open(MANIFESTE, encoding="utf-8") as f:
			return json.load(f)
	return _manifeste({"modele": magasins.MODELE_GEMINI, "batch": None, "lots": [], "images": {}, "echecs": []})


def compter():
	rest = [b for b in TOUT if b not in _manifeste()["images"]]
	unit = magasins.EUR_PAR_IMAGE_INTERACTIF * magasins.REMISE_BATCH
	print(f"{len(rest)}/{len(TOUT)} image(s) à générer ; en lot ≈ {len(rest) * unit:.2f} € ({unit:.3f} €/image, "
		  f"modèle {magasins.MODELE_GEMINI})")


def _recuperer(man):
	os.makedirs(ANCIENNES, exist_ok=True)
	ecrites, erreurs = 0, []
	for cle, part, r in magasins.reponses_lot(man["batch"]):
		if cle not in TOUT or cle in man["images"]:
			continue
		if not part:
			erreurs.append(f"{cle} : {json.dumps(r.get('error') or r, ensure_ascii=False)[:300]}")
			man["echecs"].append({"cle": cle, "lot": man["batch"]})
			continue
		octets = base64.b64decode(part["inlineData"]["data"])
		rejet = magasins.image_degeneree(*magasins._mesures(octets))
		if rejet:
			erreurs.append(f"{cle} : image {rejet}")
			man["echecs"].append({"cle": cle, "motif": rejet, "lot": man["batch"]})
			continue
		cible = os.path.join(magasins.DOSSIER_PNJ, cle + ".webp")
		if os.path.exists(cible):  # jamais d'écrasement : l'ancienne version est gardée
			n = 1
			while os.path.exists(os.path.join(ANCIENNES, f"{cle}_v{n}.webp")):
				n += 1
			shutil.move(cible, os.path.join(ANCIENNES, f"{cle}_v{n}.webp"))
		Image.open(io.BytesIO(octets)).convert("RGB").save(cible, "WEBP", quality=85)
		man["images"][cle] = cle + ".webp"
		ecrites += 1
		print("  ✓", cle + ".webp")
	man["lots"].append(man["batch"])
	man["batch"] = None
	_manifeste(man)
	print(f"{ecrites} image(s) écrite(s), {len(erreurs)} échec(s), {len(man['images'])}/{len(TOUT)} au total")
	for e in erreurs:
		print("  ✗", e)


def avancer():
	man = _manifeste()
	if man.get("batch"):
		statut = magasins.statut_lot(man["batch"])
		meta = statut.get("metadata") or statut
		etat = meta.get("state")
		print(man["batch"], "→", etat, "|", meta.get("batchStats"))
		if etat in magasins.ETATS_ECHOUES:
			print("⚠ Lot en échec : ses requêtes repartiront au prochain `avancer`.")
			man["lots"].append(man["batch"])
			man["batch"] = None
			_manifeste(man)
			return
		if etat not in magasins.ETATS_REUSSIS and not statut.get("done"):
			print("En cours : rejouer `avancer` plus tard.")
			return
		_recuperer(man)
		return
	rest = [b for b in TOUT if b not in man["images"]]
	if not rest:
		print("Terminé : toutes les images sont générées.")
		return
	soumises = len(man["echecs"]) + len(man["images"])
	if soumises + len(rest) > PLAFOND:
		raise SystemExit(f"Plafond de {PLAFOND} images atteint ({soumises} déjà payées) : demander à l'Auteur.")
	os.makedirs(DOSSIER, exist_ok=True)
	with open(REQUETES, "w", encoding="utf-8") as f:
		for b in rest:
			f.write(json.dumps({"key": b, "request": magasins.requete_gemini(TOUT[b][1])}, ensure_ascii=False) + "\n")
	man["batch"] = magasins.soumettre_lot(REQUETES, man["modele"], f"images-influence-mu-{len(man['lots']) + 1}")
	_manifeste(man)
	print(f"Lot soumis ({len(rest)} requête(s)) :", man["batch"])


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	actions = {"preparer": preparer, "compter": compter, "avancer": avancer}
	if len(sys.argv) != 2 or sys.argv[1] not in actions:
		raise SystemExit("Usage : gen_images_influence_mu.py preparer|compter|avancer")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	main()

#!/usr/bin/env python
# dev/convertir_jpg_webp.py
# JPG → WebP des images de templates/resources (Auteur, 19/12/2026), suite des passes « webp power ».
# Un JPG est REMPLAÇABLE s'il n'est cité par aucun doc d'ÉTAT (personnage, compagnon, monture, employé,
# propriété, protégé, combat, message, service, sous-lieu de colonie) : l'import étant un PUT complet,
# réécrire un doc d'état depuis le dump écraserait la partie jouée depuis — ceux-là restent en JPG.
#   - WebP du même nom déjà présent et IDENTIQUE ⇒ le JPG part seul ; DIFFÉRENT ⇒ rien ne bouge.
#   - Sinon : WebP écrit (mêmes dimensions), JPG supprimé.
#   - Docs de CONTENU du dump qui citent un nom converti ⇒ réécrits → jsons/webp_jpg_restants_a_importer.json.
#   - Code, générateurs, tests et docs du dépôt : nom exact réécrit (fins de ligne gardées).
# Usage : python dev/convertir_jpg_webp.py compter|appliquer
#         python dev/convertir_jpg_webp.py reimporter [dump]   ← images déjà converties : fichier d'import
#           refait sur un dump plus récent (remplacé = nom .jpg cité dont seul le .webp est sur le disque)
#         python dev/convertir_jpg_webp.py relais compter|appliquer [joueurs]   ← PNG ET JPG de `DOSSIERS_RELAIS`,
#           SANS import ni réécriture : le serveur sert le WebP sous l'ancien nom (utils/images_relais.py).
#           Garde ce qu'un doc d'état cite dans N'IMPORTE LEQUEL des dumps présents, et l'original
#           quand le WebP n'est pas plus léger. `joueurs` : convertit AUSSI ce que citent les docs d'état
#           (le relais les sert sous l'ancien nom, aucun doc n'est touché).

import glob
import json
import os
import re
import sys
from multiprocessing import Pool

from PIL import Image, ImageOps

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESSOURCES = os.path.join(RACINE, "templates", "resources")
SORTIE = os.path.join(RACINE, "jsons", "webp_jpg_restants_a_importer.json")
QUALITE = 88
ETAT = {"character", "aventurier", "monture", "employe", "propriete", "protege", "combat", "message",
		"service", "implantation"}
EXT = (".jpg", ".jpeg")
NOM = re.compile(r"[^\s\"'/\\(),:;<>=`|\[\]{}]+\.jpe?g", re.I)
CODE = ["main.py", "utils/**/*.py", "routers/**/*.py", "db/**/*.py", "models/**/*.py", "templates/**/*.html",
		"templates/**/*.js", "dev/*.py", "dev/*.js", "tests/**/*.py", "tests/donnees/*.json", "docs/**/*.md",
		"docs/lore/*.json", "CLAUDE.md", ".claude/skills/**/*.md"]
HORS_CODE = ("docs/archives/",)   # sources du lore figées (telluris-lore)
DOSSIERS_RELAIS = ("pnj", "towns", "characters", "battle_maps")
EXT_RELAIS = (".png",) + EXT
QUALITE_RELAIS = 90
SEUIL_IDENTIQUE = 2.0   # écart moyen de gris (0-255) sous lequel deux images sont la même


def _webp(nom):
	return os.path.splitext(nom)[0] + ".webp"


def _dump(nom=None):
	chemin = (os.path.join(RACINE, "jsons", nom) if nom
			  else sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))[-1])
	with open(chemin, encoding="utf-8") as f:
		return os.path.basename(chemin), json.load(f)["docs"]


def _est_etat(doc):
	pref = doc["_id"].split(":", 1)[0]
	return pref in ETAT or (pref == "lieu" and ("colonie" in doc or doc["_id"].startswith("lieu:colonie_")))


def _noms(v, out):
	if isinstance(v, str):
		out.update(m.group(0) for m in NOM.finditer(v))
		out.add(v.rsplit("/", 1)[-1])
	elif isinstance(v, dict):
		for x in v.values():
			_noms(x, out)
	elif isinstance(v, list):
		for x in v:
			_noms(x, out)
	return out


def _gris(chemin):
	"""Vignette de gris, posée sur un fond neutre : la couleur cachée sous un pixel transparent (que le
	WebP ne garde pas) ne compte pas."""
	im = Image.open(chemin).convert("RGBA")
	return Image.alpha_composite(Image.new("RGBA", im.size, (128, 128, 128, 255)), im).convert("L").resize((64, 40))


def _ecart(a, b):
	A, B = _gris(a), _gris(b)
	pa, pb = A.tobytes(), B.tobytes()
	return sum(abs(x - y) for x, y in zip(pa, pb)) / len(pa)


def plan():
	jpgs = {}
	for racine, _, fichiers in os.walk(RESSOURCES):
		for f in fichiers:
			if f.lower().endswith(EXT):
				jpgs.setdefault(f, []).append(os.path.join(racine, f))
	nom_dump, docs = _dump()
	cites_etat = set()
	for d in docs:
		if _est_etat(d):
			cites_etat |= _noms(d, set())
	a_convertir, doublons, differents, gardes = [], [], [], []
	for nom, chemins in sorted(jpgs.items()):
		if nom in cites_etat or len(chemins) > 1:
			gardes.append(nom)
			continue
		src = chemins[0]
		cible = os.path.join(os.path.dirname(src), _webp(nom))
		if os.path.exists(cible):
			(doublons if _ecart(src, cible) < SEUIL_IDENTIQUE else differents).append((src, cible))
		else:
			a_convertir.append((src, cible))
	remplaces = {os.path.basename(s) for s, _ in a_convertir + doublons}
	return nom_dump, docs, a_convertir, doublons, differents, gardes, remplaces


def _reecrire(texte, remplaces):
	return NOM.sub(lambda m: _webp(m.group(0)) if m.group(0) in remplaces else m.group(0), texte)


def _reecrire_doc(v, remplaces):
	if isinstance(v, str):
		base = v.rsplit("/", 1)[-1]   # valeur entière : un nom à espaces (« Set437-Magister Othmar Vey.jpg »)
		if base in remplaces:
			return v[:len(v) - len(base)] + _webp(base)
		return _reecrire(v, remplaces)
	if isinstance(v, dict):
		return {k: _reecrire_doc(x, remplaces) for k, x in v.items()}
	if isinstance(v, list):
		return [_reecrire_doc(x, remplaces) for x in v]
	return v


def docs_reecrits(docs, remplaces):
	out = []
	for d in docs:
		if _est_etat(d) or d["_id"].startswith("_design/"):
			continue
		n = _reecrire_doc(d, remplaces)
		if n != d:
			n.pop("_rev", None)
			out.append(n)
	return out


def _fichiers_code():
	vus = set()
	for motif in CODE:
		for f in glob.glob(os.path.join(RACINE, motif), recursive=True):
			rel = os.path.relpath(f, RACINE).replace(os.sep, "/")
			if "__pycache__" not in f and not rel.startswith(HORS_CODE) and os.path.isfile(f) and f not in vus:
				vus.add(f)
				yield f


def code_reecrit(remplaces, ecrire):
	touches = []
	for f in _fichiers_code():
		if os.path.abspath(f) == os.path.abspath(__file__):
			continue
		try:
			with open(f, encoding="utf-8", newline="") as h:
				s = h.read()
		except UnicodeDecodeError:
			continue
		n = _reecrire(s, remplaces)
		if n != s:
			touches.append(os.path.relpath(f, RACINE))
			if ecrire:
				with open(f, "w", encoding="utf-8", newline="") as h:
					h.write(n)
	return touches


def _convertir(paire):
	src, cible = paire
	im = Image.open(src)
	im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB")
	im.save(cible, "WEBP", quality=QUALITE, method=6)
	a, b = os.path.getsize(src), os.path.getsize(cible)
	os.remove(src)
	return a, b


def reimporter(nom=None):
	disque = set()
	for _, _, fichiers in os.walk(RESSOURCES):
		disque.update(fichiers)
	nom_dump, docs = _dump(nom)
	cites = set()
	for d in docs:
		cites |= _noms(d, set())
	remplaces = {n for n in cites if n.lower().endswith(EXT) and n not in disque and _webp(n) in disque}
	casses = sorted({n for d in docs if _est_etat(d) for n in _noms(d, set()) & remplaces})
	nouveaux = docs_reecrits(docs, remplaces)
	with open(SORTIE, "w", encoding="utf-8") as f:
		json.dump(nouveaux, f, ensure_ascii=False, indent=1)
	print(f"dump : {nom_dump} ; noms remplacés : {len(remplaces)} ; docs réécrits : {len(nouveaux)}")
	print(f"⚠ docs d'état citant un JPG converti : {len(casses)}", casses[:10])
	print("→", os.path.relpath(SORTIE, RACINE))


def _tous_les_noms(v, out):
	"""Toute chaîne, clés comprises, réduite à son nom de fichier."""
	if isinstance(v, str):
		out.add(v.rsplit("/", 1)[-1].lower())
		out.update(m.lower() for m in re.findall(r"[^\s\"'/\\(),:;<>=`|]+\.(?:png|jpe?g)", v, re.I))
	elif isinstance(v, dict):
		for k, x in v.items():
			_tous_les_noms(k, out)
			_tous_les_noms(x, out)
	elif isinstance(v, list):
		for x in v:
			_tous_les_noms(x, out)
	return out


def plan_relais(joueurs_aussi=False):
	"""(à convertir, doublons identiques, homonymes différents, gardés) — listes de (source, cible)."""
	joueurs = set()
	for f in glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")):
		for d in _dump(os.path.basename(f))[1]:
			if _est_etat(d):
				_tous_les_noms(d, joueurs)
	assert joueurs, "aucun dump : impossible de savoir ce que les joueurs utilisent"
	a_convertir, doublons, differents, gardes = [], [], [], []
	for dossier in DOSSIERS_RELAIS:
		chemin = os.path.join(RESSOURCES, dossier)
		noms = sorted(os.listdir(chemin))
		cibles = [_webp(n).lower() for n in noms if n.lower().endswith(EXT_RELAIS)]
		for nom in noms:
			if not nom.lower().endswith(EXT_RELAIS):
				continue
			paire = (os.path.join(chemin, nom), os.path.join(chemin, _webp(nom)))
			if nom.lower() in joueurs and not joueurs_aussi:
				gardes.append(paire)
			elif os.path.exists(paire[1]):
				with Image.open(paire[0]) as a, Image.open(paire[1]) as b:
					memes = a.size == b.size
				(doublons if memes and _ecart(*paire) < SEUIL_IDENTIQUE else differents).append(paire)
			elif cibles.count(_webp(nom).lower()) > 1:   # x.png et x.jpg : une seule cible
				differents.append(paire)
			else:
				a_convertir.append(paire)
	return a_convertir, doublons, differents, gardes


def _convertir_relais(paire):
	"""Écrit le WebP, le RELIT, puis retire l'original. → (avant, après) ; après = None si gardé."""
	src, cible = paire
	with Image.open(src) as brut:
		icc = brut.info.get("icc_profile")
		im = ImageOps.exif_transpose(brut)
		im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info else "RGB")
	im.save(cible, "WEBP", quality=QUALITE_RELAIS, method=6, **({"icc_profile": icc} if icc else {}))
	avant, apres = os.path.getsize(src), os.path.getsize(cible)
	with Image.open(cible) as w:
		w.load()
		bon = w.size == im.size and _ecart(src, cible) < SEUIL_IDENTIQUE
	if not bon or apres >= avant:
		os.remove(cible)
		return src, avant, None
	os.remove(src)
	return src, avant, apres


def relais(ecrire, joueurs_aussi=False):
	a_convertir, doublons, differents, gardes = plan_relais(joueurs_aussi)
	poids = lambda l: sum(os.path.getsize(s) for s, _ in l) / 1e6
	for titre, l in (("à convertir", a_convertir), ("doublons d'un WebP identique (original retiré)", doublons),
					 ("WebP homonyme d'une AUTRE image (rien ne bouge)", differents), ("utilisés par des joueurs (gardés)", gardes)):
		print(f"{titre} : {len(l)} ({poids(l):.0f} Mo)")
	for s, _ in differents:
		print("   ≠", os.path.relpath(s, RESSOURCES))
	if not ecrire:
		return
	with Pool() as pool:
		res = pool.map(_convertir_relais, a_convertir, chunksize=2)
	for s, _ in doublons:
		os.remove(s)
	faits = [r for r in res if r[2] is not None]
	print(f"converties : {len(faits)}, {sum(r[1] for r in faits) / 1e6:.0f} → {sum(r[2] for r in faits) / 1e6:.0f} Mo")
	print("gardées telles quelles (WebP plus lourd ou infidèle) :", [os.path.basename(r[0]) for r in res if r[2] is None])


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	if len(sys.argv) >= 3 and sys.argv[1] == "relais" and sys.argv[2] in ("compter", "appliquer") \
			and sys.argv[3:] in ([], ["joueurs"]):
		return relais(sys.argv[2] == "appliquer", sys.argv[3:] == ["joueurs"])
	if len(sys.argv) in (2, 3) and sys.argv[1] == "reimporter":
		return reimporter(sys.argv[2] if len(sys.argv) == 3 else None)
	if len(sys.argv) != 2 or sys.argv[1] not in ("compter", "appliquer"):
		raise SystemExit("Usage : convertir_jpg_webp.py [relais] compter|appliquer")
	ecrire = sys.argv[1] == "appliquer"
	nom_dump, docs, a_convertir, doublons, differents, gardes, remplaces = plan()
	nouveaux = docs_reecrits(docs, remplaces)
	ids = [d["_id"] for d in nouveaux]
	assert len(ids) == len(set(ids)), "collision d'_id"
	print(f"dump : {nom_dump}")
	print(f"à convertir : {len(a_convertir)} ({sum(os.path.getsize(s) for s, _ in a_convertir) // 2**20} Mo)")
	print(f"doublons (WebP identique déjà là, JPG supprimé seul) : {len(doublons)}")
	print(f"WebP du même nom mais image différente (rien ne bouge) : {len(differents)}")
	for s, _ in differents:
		print("   ≠", os.path.relpath(s, RESSOURCES))
	print(f"gardés en JPG (cités par un doc d'état) : {len(gardes)}")
	print(f"docs de contenu réécrits : {len(nouveaux)}")
	touches = code_reecrit(remplaces, ecrire)
	print(f"fichiers du dépôt réécrits : {len(touches)}")
	if not ecrire:
		return
	with open(SORTIE, "w", encoding="utf-8") as f:
		json.dump(nouveaux, f, ensure_ascii=False, indent=1)
	print("→", os.path.relpath(SORTIE, RACINE))
	for s, _ in doublons:
		os.remove(s)
	avant = apres = 0
	with Pool() as pool:
		for i, (a, b) in enumerate(pool.imap_unordered(_convertir, a_convertir, chunksize=8), 1):
			avant, apres = avant + a, apres + b
			if i % 200 == 0:
				print(f"  {i}/{len(a_convertir)}", flush=True)
	print(f"converties : {len(a_convertir)}, {avant // 2**20} → {apres // 2**20} Mo")


if __name__ == "__main__":
	main()

# utils/portraits_pnj.py
# Plusieurs portraits pour un PNJ, TIRÉS AU SORT par passage (pur) — Auteur, 10/12/2026 :
#
#   "portrait": "maitre_des_ouvrages_nain_m_lisiere_de_mu01.webp",     # portrait par défaut (inchangé)
#   "portraits": ["maitre_des_ouvrages_nain_m_lisiere_de_mu01.webp",
#                 "maitre_des_ouvrages_nain_m_lisiere_de_mu02.webp"]
#
# Liste EXPLICITE sur le doc `pnj:*`, jamais lue dans le dossier (même raison que `utils/images_lieu.py`).
# Tirage par PASSAGE dans le lieu où on le voit (`character["passages"][lieu]`, compté à l'entrée par
# `pnj.poser_pnj_present`) : un rafraîchissement ne retire pas, ressortir puis revenir retire. Gardé sur
# `character["portraits_tires"][pid] = {"lieu", "passage", "portrait"}`. Liste absente, ou moins de deux
# fichiers présents ⇒ `portrait` du doc, comportement d'avant (convention 4).
# Branché : antichambre d'influence (`routers/influence.py`), panneau de dialogue (`routers/pnj.py`).
#
# Module PUR : l'existence des fichiers et le hasard sont injectés.

import os
import random

from utils import images_relais

DOSSIER = os.path.join("templates", "resources", "pnj")


def existe_portrait(nom: str) -> bool:
	return images_relais.existe(os.path.join(DOSSIER, nom))


def variantes(doc: dict, existe_fn=existe_portrait) -> list:
	"""Portraits SERVABLES de `portraits` : présents sur le disque, sans doublon, dans l'ordre écrit."""
	vus, out = set(), []
	for f in (doc or {}).get("portraits") or []:
		if isinstance(f, str) and f and f not in vus and existe_fn(f):
			vus.add(f)
			out.append(f)
	return out


def _passage(character: dict, lieu_id) -> int:
	n = ((character or {}).get("passages") or {}).get(lieu_id, 0)
	return n if isinstance(n, int) and not isinstance(n, bool) else 0


def _gardee(character: dict, doc: dict, lieu_id, choix: list) -> str | None:
	t = ((character or {}).get("portraits_tires") or {}).get((doc or {}).get("_id"))
	if isinstance(t, dict) and t.get("lieu") == lieu_id and t.get("passage") == _passage(character, lieu_id) \
			and t.get("portrait") in choix:
		return t["portrait"]
	return None


def tirer(character: dict, doc: dict, lieu_id, existe_fn=existe_portrait, choix_fn=random.choice) -> bool:
	"""Tire le portrait de ce PNJ pour le passage courant s'il n'est pas déjà tiré (mute sans save).
	→ True si le personnage a changé."""
	pid = (doc or {}).get("_id")
	choix = variantes(doc, existe_fn)
	if not pid or not lieu_id or len(choix) < 2 or _gardee(character, doc, lieu_id, choix):
		return False
	tous = character.get("portraits_tires")
	if not isinstance(tous, dict):
		tous = {}
	tous[pid] = {"lieu": lieu_id, "passage": _passage(character, lieu_id), "portrait": choix_fn(choix)}
	character["portraits_tires"] = tous
	return True


def portrait_effectif(character: dict, doc: dict, lieu_id, existe_fn=existe_portrait) -> str | None:
	"""Le portrait à afficher : celui tiré pour CE passage s'il est toujours servable, sinon `portrait`."""
	choix = variantes(doc, existe_fn)
	if len(choix) >= 2:
		gardee = _gardee(character, doc, lieu_id, choix)
		if gardee:
			return gardee
	return (doc or {}).get("portrait")


def portrait_dialogue(character: dict, doc: dict, lieu_id, portrait_entree: str | None,
					  existe_fn=existe_portrait) -> str | None:
	"""Le portrait du panneau de dialogue. Celui de l'entrée du lieu prime (tenancier nommé d'une boutique),
	sauf s'il est lui-même l'une des `portraits` du doc : le tirage du passage s'applique alors."""
	if portrait_entree and portrait_entree not in variantes(doc, existe_fn):
		return portrait_entree
	return portrait_effectif(character, doc, lieu_id, existe_fn)

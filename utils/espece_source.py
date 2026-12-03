"""Espèce d'où vient une matière animale — SEUL point de passage item → espèce (pur).

Partagé par la focalisation (biais des tirages), le rang d'une quête (`rang_quete`), le guide
local (`guides.lieux_de_cible`) et 🔎 se renseigner (`renseignement.pistes_de`). Ne jamais le
recopier : trois copies de la règle du nom avaient divergé de la donnée (une PARTIE,
`item:griffon_tete`, ne porte pas le nom de son espèce — elle a `source_espece`).
"""


def _par_le_nom(item_id: str) -> str:
	"""item:<sub> → espece:<sub> (règle 1-pour-1 du loot d'une carcasse entière)."""
	return "espece:" + item_id[len("item:"):] if item_id.startswith("item:") else ""


def espece_source(item_id: str, get_doc_fn=None) -> str | None:
	"""Espèce d'une matière : d'abord la `source_espece` du doc item, puis la règle du nom — la
	première qui existe en base. Aucune ⇒ None. Sans `get_doc_fn` : la règle du nom seule
	(existence non vérifiable)."""
	if not isinstance(item_id, str) or not item_id.startswith("item:"):
		return None
	nom = _par_le_nom(item_id)
	if get_doc_fn is None:
		return nom
	src = (get_doc_fn(item_id) or {}).get("source_espece")
	for espece in (src, nom):
		if isinstance(espece, str) and espece.startswith("espece:") and get_doc_fn(espece):
			return espece
	return None

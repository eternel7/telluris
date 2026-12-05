# Contenants (pur) — un objet à poids fixe qui contient un poids supérieur.
#
# Conception : docs/conception_contenants.md ; lore : docs/lore/monde/20261102_sacs_des_legendes.md.
#
# - Le doc item porte la capacité : `contenant: {capacite_kg, maree?}`.
# - Le CONTENU vit sur la RÉFÉRENCE d'inventaire de l'exemplaire (`ref["contenu"]`), comme le
#   texte d'un livre écrit ou `nom_perso` : il suit le contenant partout (sac, compagnon,
#   monture, coffre, sol) sans une ligne de code ailleurs.
# - RANGÉ = INERTE : tout ce qui lit `inventaire` ne voit que la référence du contenant —
#   grimoires, outils, combat, charge physique ET magique (Auteur, 02/11 : « il ne pèse
#   rien »). `item_ref_weight` ignore `contenu` : le contenant pèse son seul poids.
# - SAUF vente en boutique et remises de quête (Auteur, 07/11) : le contenant y est un
#   PORTEUR de plus, comme un compagnon (§ Contenants comme porteurs).
# - Aucun contenant dans un autre (Auteur) ; aucune migration : `contenu` absent = vide, une
#   référence chaîne devient un dict à la première mise.
# - Marée (`contenant.maree`, Sac de Manannán) : temps RÉEL, aucune horloge (cf. portails) ;
#   on dépose à tout moment, on ne voit ni ne reprend le contenu qu'à marée haute.
#
# Pur : mute sans sauver (l'appelant persiste), `now` et les lecteurs injectés.

from models import character_stats
from utils.characters import item_ref_id, item_ref_weight

# Vente à un marchand, don à un atelier : jamais un contenant plein (Auteur, 02/11).
REFUS_PLEIN = "Videz-le d'abord."


def bloc(doc) -> dict:
	b = (doc or {}).get("contenant") if isinstance(doc, dict) else None
	return b if isinstance(b, dict) else {}


def capacite(doc) -> float:
	try:
		return max(0.0, float(bloc(doc).get("capacite_kg") or 0))
	except (TypeError, ValueError):
		return 0.0


def est_contenant(doc) -> bool:
	return capacite(doc) > 0


def a_maree(doc) -> bool:
	return bool(bloc(doc).get("maree"))


def contenu(ref) -> list:
	if isinstance(ref, dict) and isinstance(ref.get("contenu"), list):
		return ref["contenu"]
	return []


def refs_possedees(sacs: list):
	"""Chaque référence POSSÉDÉE par ces porteurs : sac, équipement porté (`slots`), et le
	contenu de tout contenant (porté ou dans le sac), marée comprise — posséder n'est pas
	sortir. SOURCE UNIQUE des contrôles de possession (porte `item`, don `unique`, carte de
	guilde), via `recrutement.refs_du_groupe`. Le sol n'en est pas. Un slot hérité qui tient
	le doc item entier compte par son `_id`."""
	for sac in sacs or []:
		sac = sac or {}
		portes = []
		for v in (sac.get("slots") or {}).values():
			if isinstance(v, dict) and "item" not in v and v.get("_id"):
				v = v["_id"]
			if v:
				portes.append(v)
		for ref in list(sac.get("inventaire") or []) + portes:
			yield ref
			yield from contenu(ref)


def est_vide(ref) -> bool:
	return not contenu(ref)


def poids_contenu(ref, poids_fn=item_ref_weight) -> float:
	return round(sum(poids_fn(r) for r in contenu(ref)), 2)


def poids_total(ref, poids_fn=item_ref_weight) -> float:
	"""Contenant + contenu. ⚠️ Seul usage : la limite de vol d'un coffre (Auteur, 02/11) ;
	partout ailleurs le contenant ne pèse que lui-même."""
	return round(poids_fn(ref) + poids_contenu(ref, poids_fn), 2)


# ── Marée ────────────────────────────────────────────────────────────────────────

def _phase(now: int) -> int:
	"""Secondes écoulées depuis la dernière pleine mer."""
	return (int(now) - int(character_stats.MAREE_REFERENCE_EPOCH)) % int(character_stats.MAREE_PERIODE_S)


def maree_haute(now: int) -> bool:
	"""Fenêtre centrée sur la pleine mer : `fenêtre/2` avant et après."""
	p = _phase(now)
	demi = int(character_stats.MAREE_FENETRE_S) / 2
	return p <= demi or p >= int(character_stats.MAREE_PERIODE_S) - demi


def prochaine_maree(now: int) -> int:
	"""Epoch du début de la prochaine fenêtre de marée haute (strictement après `now` si la
	mer est basse ; si elle est haute, début de la SUIVANTE)."""
	periode = int(character_stats.MAREE_PERIODE_S)
	demi = int(character_stats.MAREE_FENETRE_S) // 2
	p = _phase(now)
	debut = int(now) - p + periode - demi   # début de la fenêtre qui précède la prochaine pleine mer
	while debut <= int(now):
		debut += periode
	return debut


def fin_maree(now: int) -> int | None:
	"""Epoch de fin de la fenêtre en cours, None si la mer est basse."""
	if not maree_haute(now):
		return None
	periode = int(character_stats.MAREE_PERIODE_S)
	demi = int(character_stats.MAREE_FENETRE_S) // 2
	p = _phase(now)
	return int(now) + (demi - p if p <= demi else periode - p + demi)


def accessible(doc, now: int) -> bool:
	"""Le contenu se voit et se reprend : toujours, sauf un contenant à marée hors fenêtre."""
	return not a_maree(doc) or maree_haute(now)


# ── Ranger / sortir ──────────────────────────────────────────────────────────────

def localiser(refs: list, idx, item_id) -> int | None:
	"""Position adressée par index vérifié par `item_id`, repli sur le premier exemplaire
	de l'item (même contrat que `routers/user._take_ref`, sans retirer)."""
	if isinstance(idx, int) and not isinstance(idx, bool) and 0 <= idx < len(refs) \
			and (item_id is None or item_ref_id(refs[idx]) == item_id):
		return idx
	if item_id is not None:
		return next((i for i, r in enumerate(refs) if item_ref_id(r) == item_id), None)
	return None


def rang_homonyme(refs: list, pos: int) -> int:
	"""Rang de `refs[pos]` parmi les exemplaires du MÊME item qui le précèdent (0 = le premier).
	Adresse STABLE d'un contenant le temps d'un combat : retirer un remède, un piège ou un
	composant du sac décale les positions, jamais ce rang (un contenant ne se consomme pas)."""
	iid = item_ref_id(refs[pos])
	return sum(1 for r in refs[:pos] if item_ref_id(r) == iid)


def position_par_rang(refs: list, item_id, rang, index=None) -> int | None:
	"""Position du `rang`-ième exemplaire de `item_id` (cf. `rang_homonyme`), None s'il n'y est
	plus. Sans `rang` (adresse écrite avant lui) : `localiser(index, item_id)`."""
	if rang is None:
		return localiser(refs, index, item_id)
	n = -1
	for i, r in enumerate(refs):
		if item_ref_id(r) == item_id:
			n += 1
			if n == rang:
				return i
	return None


def figer_ref(ref, poids_fn=item_ref_weight) -> dict:
	"""La référence en dict : une chaîne legacy prend son poids effectif (la charge portée
	ne bouge pas), comme `characters.renommer_ref`."""
	if isinstance(ref, dict):
		return ref
	return {"item": ref, "poids": poids_fn(ref)}


def peut_ranger(ref_c, doc_c, ref, doc, poids_fn=item_ref_weight) -> tuple[bool, str]:
	if not est_contenant(doc_c):
		return False, "Cet objet n'est pas un contenant."
	if ref is ref_c:
		return False, "Un contenant ne se range pas en lui-même."
	if est_contenant(doc):
		return False, "Un contenant magique ne se range pas dans un autre."
	cap = capacite(doc_c)
	if poids_contenu(ref_c, poids_fn) + poids_fn(ref) > cap + 1e-9:
		return False, f"Le contenant est plein ({cap:g} kg)."
	return True, ""


def ranger(porteur: dict, pos_c: int, pos: int, poids_fn=item_ref_weight) -> dict:
	"""Passe `inventaire[pos]` dans le contenant `inventaire[pos_c]` (gardes faites par
	l'appelant via `peut_ranger`). Renvoie la référence rangée."""
	inv = porteur.get("inventaire") or []
	conteneur = figer_ref(inv[pos_c], poids_fn)
	inv[pos_c] = conteneur
	ref = inv.pop(pos)
	conteneur.setdefault("contenu", []).append(ref)
	porteur["inventaire"] = inv
	return ref


def _extraire(porteur: dict, pos_c: int, j: int) -> object:
	"""Retire `contenu[j]` du contenant `inventaire[pos_c]`. Un contenant vidé perd sa clé `contenu`."""
	conteneur = (porteur.get("inventaire") or [])[pos_c]
	ref = conteneur["contenu"].pop(j)
	if not conteneur["contenu"]:
		conteneur.pop("contenu", None)
	return ref


def sortir(porteur: dict, pos_c: int, j: int) -> object:
	"""Remet `contenu[j]` du contenant `inventaire[pos_c]` dans le sac du porteur (charge
	vérifiée par l'appelant). Un contenant vidé perd sa clé `contenu`."""
	ref = _extraire(porteur, pos_c, j)
	inv = porteur.get("inventaire") or []
	inv.append(ref)
	porteur["inventaire"] = inv
	return ref


# ── Contenants comme porteurs (vente, remises de quête) ─────────────────────────
#
# Auteur, 07/11 : à la vente en boutique et aux remises de quête, un contenant est un PORTEUR
# de plus, comme un compagnon ou une monture : son contenu se vend et se remet sans être
# sorti. Partout ailleurs (charge, combat, grimoires, outils) il reste INERTE.
#
# Un « sac virtuel » = `{"inventaire": copie du contenu, CLE_VIRTUEL: {porteur, ref, index, doc}}` :
# les fonctions qui vident des sacs (`quetes.retirer_items_sacs`, `chasse.retirer_objet_apport`,
# `transport.livrer_transport`) le traitent comme n'importe quel sac ; `reporter` réécrit
# ensuite son inventaire sur la référence du contenant — AVANT le save du porteur réel.

CLE_VIRTUEL = "_contenant"


def est_virtuel(sac) -> bool:
	return isinstance(sac, dict) and CLE_VIRTUEL in sac


def sacs_ouverts(sacs: list, get_doc_fn, now: int) -> list:
	"""Un sac virtuel par contenant NON VIDE et ACCESSIBLE (marée) de ces sacs, dans leur ordre.

	`_id` = `<id du porteur>#<position du contenant>` : la commande adresse ses sacs par id
	(`retenus`, pièce apportée) — deux contenants ne doivent pas se confondre. ⚠️ Jamais
	sauvé : `porteurs_reels` renvoie au doc réel. `nom` = celui du contenant (libellés)."""
	out = []
	for sac in sacs or []:
		for i, ref in enumerate((sac or {}).get("inventaire") or []):
			if not contenu(ref):
				continue
			doc = get_doc_fn(item_ref_id(ref))
			if not est_contenant(doc) or not accessible(doc, now):
				continue
			out.append({"_id": f"{(sac or {}).get('_id') or ''}#{i}",
						"nom": (ref.get("nom_perso") if isinstance(ref, dict) else "") or doc.get("nom") or "",
						"inventaire": list(ref["contenu"]),
						CLE_VIRTUEL: {"porteur": sac, "ref": ref, "index": i, "doc": doc}})
	return out


def avec_contenants(sacs: list, get_doc_fn, now: int) -> list:
	"""Les sacs réels EN TÊTE (principal d'abord, Convention §7 : à égalité, le sac porté se
	vide avant le contenant), puis leurs contenants ouverts."""
	return list(sacs or []) + sacs_ouverts(sacs, get_doc_fn, now)


def reporter(sacs: list) -> None:
	"""Réécrit l'inventaire de chaque sac virtuel sur la référence de son contenant (un
	contenant vidé perd sa clé `contenu`, comme dans `sortir`). Mute sans sauver."""
	for s in sacs or []:
		if not est_virtuel(s):
			continue
		ref, inv = s[CLE_VIRTUEL]["ref"], list(s.get("inventaire") or [])
		if inv:
			ref["contenu"] = inv
		else:
			ref.pop("contenu", None)


def porteurs_reels(sacs: list, exclure=None) -> list:
	"""Les docs à persister derrière ces sacs : un virtuel renvoie à son porteur ; sans doublon,
	sans `exclure` (le principal, sauvé à part et en premier)."""
	out = []
	for s in sacs or []:
		p = s[CLE_VIRTUEL]["porteur"] if est_virtuel(s) else s
		if p is exclure or any(p is o for o in out):
			continue
		out.append(p)
	return out


def sac_vise(porteur: dict, index_c, item_id_c, get_doc_fn, now: int) -> tuple[list, dict | None, tuple | None]:
	"""Liste où chercher l'objet d'une action adressée (vente, marchandage) : l'inventaire du
	porteur, ou le contenu d'un de ses contenants si `index_c`/`item_id_c` est donné.
	→ (liste, ref du contenant ou None, refus `(code HTTP, raison)` ou None)."""
	inv = porteur.setdefault("inventaire", [])
	if index_c is None and item_id_c is None:
		return inv, None, None
	pos = localiser(inv, index_c, item_id_c)
	doc = get_doc_fn(item_ref_id(inv[pos])) if pos is not None else None
	if pos is None or not est_contenant(doc):
		return [], None, (422, "Contenant introuvable dans ce sac.")
	if not accessible(doc, now):
		return [], None, (409, "La mer s'est retirée : le sac semble vide jusqu'à la prochaine marée haute.")
	ref_c = inv[pos]
	return contenu(ref_c), (ref_c if isinstance(ref_c, dict) else None), None


def nettoyer(ref_c) -> None:
	"""Un contenant vidé par une vente perd sa clé `contenu`."""
	if isinstance(ref_c, dict) and not ref_c.get("contenu"):
		ref_c.pop("contenu", None)


# ── Contenants comme DESTINATAIRES (butin, sol, inventaire de groupe) ───────────
#
# Chaque contenant porté par le principal, un compagnon ou une monture reçoit comme un porteur
# de plus : butin de combat (`/collect`, butin d'étage), objet du sol (menu ⇄), transfert du panneau
# 👥. Adressage : porteur + `contenant_index` vérifié par `contenant_item_id` (`localiser`).
# Déposer reste possible à marée basse ; reprendre non (même règle que ranger / sortir).

def cle(porteur_id, index) -> str:
	"""Clé client d'un contenant — même format que l'`_id` des sacs virtuels."""
	return f"{porteur_id or ''}#{index}"


def _nom_porteur(p: dict) -> str:
	return f"{p.get('prenom', '') or ''} {p.get('nom', '') or ''}".strip() or "?"


def destinations(porteurs: list, get_doc_fn, now: int, poids_fn=item_ref_weight,
				 en_attente: dict | None = None) -> list:
	"""Un destinataire par contenant des sacs de `porteurs`, dans leur ordre (Convention §7 :
	principal en tête). `charge_kg`/`libre` à None hors marée (le sac « semble vide » : le
	client ne grise rien, le serveur tranche). `en_attente` : kg déjà promis par clé (butin
	d'étage pas encore versé)."""
	out = []
	for p in porteurs or []:
		for i, ref in enumerate((p or {}).get("inventaire") or []):
			doc = get_doc_fn(item_ref_id(ref))
			if not est_contenant(doc):
				continue
			k = cle(p.get("_id"), i)
			ouvert = accessible(doc, now)
			cap = capacite(doc)
			charge = round(poids_contenu(ref, poids_fn) + float((en_attente or {}).get(k, 0) or 0), 2)
			out.append({
				"cle": k,
				"porteur_id": p.get("_id"),
				"porteur_nom": _nom_porteur(p),
				"index": i,
				"item_id": item_ref_id(ref),
				"nom": (ref.get("nom_perso") if isinstance(ref, dict) else "") or doc.get("nom") or "",
				"icon": doc.get("icon", ""),
				"capacite_kg": cap,
				"maree": a_maree(doc),
				"accessible": ouvert,
				"charge_kg": charge if ouvert else None,
				"libre": round(max(0.0, cap - charge), 2) if ouvert else None,
			})
	return out


def contenant_de(porteur: dict, index_c, item_id_c, get_doc_fn) -> tuple[int | None, dict | None]:
	"""(position, doc) du contenant adressé dans le sac du porteur, (None, None) sinon."""
	inv = (porteur or {}).get("inventaire") or []
	pos = localiser(inv, index_c, item_id_c)
	doc = get_doc_fn(item_ref_id(inv[pos])) if pos is not None else None
	if pos is None or not est_contenant(doc):
		return None, None
	return pos, doc


def peut_recevoir(ref_c, doc_c, refs: list, get_doc_fn, poids_fn=item_ref_weight,
				  deja_kg: float = 0) -> tuple[bool, str]:
	"""Plusieurs objets d'un coup (lignes de butin) : aucun contenant parmi eux, et la place
	cumulée tient — `deja_kg` = poids promis mais pas encore rangé."""
	if not est_contenant(doc_c):
		return False, "Cet objet n'est pas un contenant."
	for r in refs or []:
		if est_contenant(get_doc_fn(item_ref_id(r))):
			return False, "Un contenant magique ne se range pas dans un autre."
	cap = capacite(doc_c)
	if poids_contenu(ref_c, poids_fn) + float(deja_kg or 0) + sum(poids_fn(r) for r in refs or []) > cap + 1e-9:
		return False, f"Le contenant est plein ({cap:g} kg)."
	return True, ""


def deposer(porteur: dict, index_c, item_id_c, ref, get_doc_fn, poids_fn=item_ref_weight,
			controler: bool = True) -> tuple[bool, str, dict | None]:
	"""Range `ref` (venue d'AILLEURS que ce sac : sol, butin, autre porteur) dans le contenant
	adressé. `controler=False` : capacité déjà validée (versement du butin d'étage). Mute sans
	sauver. → (ok, raison, réf du contenant)."""
	pos, doc = contenant_de(porteur, index_c, item_id_c, get_doc_fn)
	if pos is None:
		return False, "Contenant introuvable dans ce sac.", None
	inv = porteur["inventaire"]
	if ref is inv[pos]:
		return False, "Un contenant ne se range pas en lui-même.", None
	if controler:
		ok, raison = peut_ranger(inv[pos], doc, ref, get_doc_fn(item_ref_id(ref)), poids_fn)
		if not ok:
			return False, raison, None
	ref_c = figer_ref(inv[pos], poids_fn)
	inv[pos] = ref_c
	ref_c.setdefault("contenu", []).append(ref)
	return True, "", ref_c


def retirer(porteur: dict, index_c, item_id_c, idx, item_id, get_doc_fn, now: int) -> tuple[bool, str, object]:
	"""Sort du contenant adressé l'objet `idx`/`item_id` SANS le poser nulle part (l'appelant
	le remet à un autre sac, après avoir vérifié sa charge avec `trouver_dedans`). Refus hors
	marée. Mute sans sauver. → (ok, raison, réf retirée)."""
	pos, doc = contenant_de(porteur, index_c, item_id_c, get_doc_fn)
	if pos is None:
		return False, "Contenant introuvable dans ce sac.", None
	if not accessible(doc, now):
		return False, "La mer s'est retirée : le sac semble vide jusqu'à la prochaine marée haute.", None
	ref_c = porteur["inventaire"][pos]
	dedans = contenu(ref_c)
	j = localiser(dedans, idx, item_id)
	if j is None:
		return False, "Cet objet n'est plus dans le contenant.", None
	ref = dedans.pop(j)
	nettoyer(ref_c)
	return True, "", ref


def trouver_dedans(porteur: dict, index_c, item_id_c, idx, item_id, get_doc_fn):
	"""La réf visée dans le contenant, en LECTURE (contrôle de charge avant `retirer`)."""
	pos, _doc = contenant_de(porteur, index_c, item_id_c, get_doc_fn)
	if pos is None:
		return None
	dedans = contenu(porteur["inventaire"][pos])
	j = localiser(dedans, idx, item_id)
	return dedans[j] if j is not None else None


# ── Vues ─────────────────────────────────────────────────────────────────────────

def resume(ref, doc, now: int, poids_fn=item_ref_weight) -> dict | None:
	"""Bloc léger posé par `resolve_item_ref` sur chaque contenant (sac, sol, coffre…). Hors
	marée, le sac « semble vide » : ni charge ni nombre."""
	if not est_contenant(doc):
		return None
	ouvert = accessible(doc, now)
	out = {
		"capacite_kg": capacite(doc),
		"maree": a_maree(doc),
		"accessible": ouvert,
		"charge_kg": poids_contenu(ref, poids_fn) if ouvert else 0,
		"nb": len(contenu(ref)) if ouvert else 0,
	}
	if out["maree"]:
		out["prochaine_maree_at"] = prochaine_maree(now)
		out["fin_maree_at"] = fin_maree(now)
	return out


def vue(ref, doc, now: int, resolve_fn, poids_fn=item_ref_weight) -> dict:
	"""Bloc complet de `GET /api/contenant` : le résumé + le contenu résolu (indexé par sa
	position réelle), vide hors marée."""
	out = resume(ref, doc, now, poids_fn) or {}
	out["contenu"] = [dict(d, idx=j) for j, r in enumerate(contenu(ref)) if (d := resolve_fn(r))] \
		if out.get("accessible") else []
	return out

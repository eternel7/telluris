"""Archives akashiques, les livres (pur) — docs/plan_archives_akashiques.md, docs/livres_des_archives.md.

RIEN N'EST RECOPIÉ : le premier étage lit les sections de `docs/lore/redige/01`–`11` (celles de
/admin/lore), les brouillons et les livres du personnage se lisent dans `docs/livres_des_archives.md`,
par titre. Ce module ne porte que le rangement, les conditions et les trous.

Un lieu des Archives porte `archives: {etage: 1|2|3, travees: [[[x, y], …], …]}`
(et au troisième étage `blanc`, la colonne où commence l'échange, `sortie: {lieu, position}`). Les livres se
répartissent sur les travées ; seule la travée sous les pieds propose ses boutons.

État, sur `character["archives"]` : `lus` (ids, dans l'ordre), `emporte`, `aelis` (0 → 3),
`seches` ({id: n° de réplique}), `blanc` et `premier_pas` (utils/archives_blanc.py)."""

import html
import re
import zlib
from pathlib import Path

from utils import lore, lore_outils, quetes, recherche_personne, traces_vecues

SOURCE = lore.RACINE / "livres_des_archives.md"
REDIGE = lore.RACINE / "lore" / "redige"
_RE_CHAPITRE = re.compile(r"^(0[1-9]|1[01])_.*\.md$")

LIVRES_PAR_TRAVEE = 5
CONTRATS_MAX = 10
VOIX = {"M": "tom", "F": "siwis"}

# ── Premier étage : sections du lore rédigé ─────────────────────────────────────

# Sections hors des Archives : la première dirait tout trop tôt (réécrite au bord du blanc), la
# seconde est une note de conception (« dans la bouche d'un personnage »).
EXCLUES = {"11#la-verite-qu-on-ne-dit-pas-aux-debutants", "11#ce-qui-ne-sera-pas-tranche"}
_RE_JOUEURS = re.compile(r"\bjoueu(?:r|se)s?\b", re.I)
_VERITE = "**Vérité du monde**"  # encadré de Mu : seulement si Échidna l'a raconté
QUETE_ECHIDNA = "quete:la_mere_des_serpents"
_RE_NON_TRANCHE = re.compile(r"\s*\*\([^)]*non tranché[^)]*\)\*")

# Brouillon → section qu'il contredit, juste après laquelle il se range.
BROUILLONS = {
	"Mu, noyée par le Déluge": "01#l-antediluvien",
	"Winchester, dite Camelot": "05#camelot-la-cite-de-la-table-ronde",
	"Le duc d'Orléans": "05#orleans-la-cite-du-fleuve-et-des-passages",
	"Le fil de Chartres": "05#chartres-le-labyrinthe-l-ecole-et-le-grenier",
	"Le trident d'or de Mu": "06#mu-la-cite-sous-la-mer",
	"Les pierres qui se souviennent": "06#mu-la-cite-sous-la-mer",
	"Ce qu'Atlantis apprit de Mu": "06#atlantis",
	"Une seule mère": "07#ceux-qui-ne-sont-pas-des-monstres",
	"Le bélier de Mu": "10#les-contenants-des-legendes",
	"Le dernier voyage d'Orphée": "10#ceux-qui-savent-encore",
	"Le crépuscule des dieux": "11#les-autres-mondes",
	"Le jardin derrière le ciel": "11#les-grigori-les-veilleurs",
}


def _reussie(qid):
	return {"quete_reussie": {"id": qid}}


def _visite(lid):
	return {"lieu_visite": {"lieu": lid}}


# ── Conditions ──────────────────────────────────────────────────────────────────

BUCHERONS = "quete:escorte_bucherons_d_auxerre"
CONVOI = "quete:escorte_convoi_de_lutecia"
LAVOIR = "quete:la_petite_du_lavoir"
CAISSE = "quete:la_caisse_des_moineaux"
COQ = "lieu:le_coq_de_lutece"
AUBERGE_MILO = "lieu:auberge_de_la_tour_de_l_horloge"
GALETS = traces_vecues.GALETS
SCELLEE, REFUSEE = "quete:sceller_l_issue_du_cocyte", "quete:refuser_la_sentence"
PASQUINO = {"denoncer": "quete:la_page_du_guide_denoncer", "couvrir": "quete:la_page_du_guide_couvrir",
			"rompre": "quete:la_page_du_guide_rompre"}
GRAVEE, VIERGE = "quete:graver_la_baguette", "quete:laisser_la_baguette_vierge"
COMBAT_ECHIDNA = "lieu:combat_de_l_antre_d_echidna"
# Passages au Coq après lesquels Élise est partie (sa présence s'arrête au huitième).
ELISE_PARTIE = 8
FINS = ("revenir", "transmettre", "garder", "chercher")


def quete_de_fin(decision: str) -> str:
	return f"quete:apres_le_blanc_{decision}"


class Faits:
	"""Ce que le personnage a vécu, lu sur son doc. `clause_fn(conditions)` = `acces.clauses_remplies`
	fermé sur lui : le vocabulaire des dialogues, aucun autre."""

	def __init__(self, character: dict, clause_fn, get_doc_fn, autre_fn=None):
		self.c = character or {}
		self.tient = lambda *clauses: bool(clause_fn(list(clauses)))
		self.get_doc = get_doc_fn
		self._autre_fn, self._autre = autre_fn, None
		self.etat = self.c.get("archives") if isinstance(self.c.get("archives"), dict) else {}
		self.lus = [x for x in self.etat.get("lus") or [] if isinstance(x, str)]

	def reussie(self, qid) -> bool:
		return self.tient(_reussie(qid))

	def passages(self, lid) -> int:
		n = (self.c.get("passages") or {}).get(lid)
		return n if isinstance(n, int) else 0

	def possede(self, item) -> bool:
		return self.tient({"item": {"item": item}})

	@property
	def raison(self):
		return (self.c.get("intro") or {}).get("raison")

	@property
	def milo_mort(self) -> bool:
		return self.reussie(CONVOI)

	@property
	def elise_partie(self) -> bool:
		return self.passages(COQ) >= ELISE_PARTIE

	@property
	def caisse(self):
		"""« remise », « perdue » (non remise, œil perdu) ou None (jamais confiée, ou en cours)."""
		if self.reussie(CAISSE):
			return "remise"
		return "perdue" if self.tient({"quete_echouee": {"id": CAISSE}}) else None

	@property
	def pasquino(self):
		return next((k for k, q in PASQUINO.items() if self.reussie(q)), None)

	@property
	def baguette(self):
		return "gravee" if self.reussie(GRAVEE) else "vierge" if self.reussie(VIERGE) else None

	@property
	def autre(self):
		"""{prenom, lieu} d'un autre personnage du même compte, ou None (lu une fois, à la demande)."""
		if self._autre is None:
			self._autre = (self._autre_fn() if self._autre_fn else None) or {}
		return self._autre or None


def autre_personnage(character: dict, personnages: list, get_doc_fn):
	"""Le personnage du MÊME compte laissé depuis le plus longtemps → {prenom, lieu}. Les parties
	datées d'abord ; un personnage de test n'en est pas un."""
	uid = (character or {}).get("user_id")
	autres = [p for p in personnages or [] if uid and p.get("user_id") == uid and p.get("prenom")
			  and p.get("_id") != character.get("_id") and not p.get("test")]
	autres.sort(key=lambda p: (not isinstance(p.get("dernier_jeu"), int), p.get("dernier_jeu") or 0, p["_id"]))
	for p in autres:
		lieu = get_doc_fn(p.get("lieu")) if p.get("lieu") else None
		if lieu and lieu.get("label"):
			return {"prenom": p["prenom"], "lieu": lieu["label"]}
	return None


# ── Lecture des sources ─────────────────────────────────────────────────────────

def _paragraphes(md: str) -> list:
	return [b.strip("\n") for b in re.split(r"\n\s*\n", md) if b.strip()]


def _sections_lore(fichier: Path) -> list:
	"""[{id, titre, blocs}] des sections qui ont un texte propre, au niveau le plus fin."""
	num = fichier.name[:2]
	md = fichier.read_text(encoding="utf-8").replace("\r\n", "\n")
	md = re.split(r"\n---\s*\n", md)[0]  # « Sources : … » en pied de chapitre
	out, pris, courant = [], set(), None
	for ligne in md.split("\n"):
		m = lore._RE_TITRE.match(ligne)
		if m:
			titre = lore._texte_brut(m.group(2))
			courant = {"id": f"{num}#{lore._slug(titre, pris)}", "titre": titre,
					   "niveau": len(m.group(1)), "md": []}
			out.append(courant)
		elif courant:
			courant["md"].append(ligne)
	livres = []
	for s in out:
		if s["niveau"] == 1 or s["id"] in EXCLUES:
			continue
		blocs = []
		for b in _paragraphes("\n".join(s["md"])):
			if _RE_JOUEURS.search(b) or lore._RE_PROPOSITION.search(b):
				continue
			blocs.append(_RE_NON_TRANCHE.sub("", b))
		if blocs:
			livres.append({"id": s["id"], "titre": s["titre"], "chapitre": num, "blocs": blocs})
	return livres


_RE_REFLEXION = re.compile(r"^\*\*Réflexion\*\*\s*(?:\*\[.*?\]\*\s*)?—\s*(.*)$")
_RE_APRES = re.compile(r"^\*\*Après\*\*\s*(?:\*\[.*?\]\*\s*)?—\s*(.*)$")


def lire_source(md: str) -> dict:
	"""{titre: {groupes: [[paragraphe…]…], apres: [réplique…], reflexions: [réplique…]}} des titres `###`. Un groupe = des
	lignes `>` contiguës ; les conditions entre crochets ne sont jamais rendues."""
	out, s, groupe = {}, None, None
	for ligne in md.replace("\r\n", "\n").split("\n") + [""]:
		m = re.match(r"^(#{1,3})\s+(.*?)\s*$", ligne)
		if m:
			s, groupe = None, None
			if len(m.group(1)) == 3:
				s = out.setdefault(m.group(2), {"groupes": [], "apres": [], "reflexions": []})
			continue
		if s is None:
			continue
		if ligne.startswith(">"):
			if groupe is None:
				groupe = []
				s["groupes"].append(groupe)
			groupe.append(ligne[1:].strip())
			continue
		groupe = None
		a = _RE_APRES.match(ligne)
		if a:
			s["apres"].append(a.group(1).strip())
		a = _RE_REFLEXION.match(ligne)
		if a:
			s["reflexions"].append(a.group(1).strip())
	for v in out.values():
		v["groupes"] = [_paragraphes("\n".join(g)) for g in v["groupes"]]
	return out


def _repliques_liste(md: str, titre: str) -> list:
	"""Répliques en liste (`- …`) d'une section `##` (les fins sèches)."""
	m = re.search(rf"^## [\d.]*\s*{re.escape(titre)}\s*$(.*?)^## ", md, re.M | re.S)
	return [l[2:].strip() for l in m.group(1).split("\n") if l.startswith("- ")] if m else []


_CACHE = {}


def corpus() -> dict:
	"""Tout ce qui se lit dans les fichiers, relu dès que l'un d'eux change (mémo de process)."""
	fichiers = sorted(f for f in REDIGE.iterdir() if _RE_CHAPITRE.match(f.name))
	cle = tuple((f.name, f.stat().st_mtime_ns) for f in fichiers + [SOURCE, lore.RACINE / lore_outils.FICHIER_ENTITES])
	if _CACHE.get("cle") == cle:
		return _CACHE["corpus"]
	md = SOURCE.read_text(encoding="utf-8")
	source = lire_source(md)
	sections = [s for f in fichiers for s in _sections_lore(f)]
	ranges = []
	for s in sections:
		ranges.append(s)
		ranges += [{"id": "b:" + t, "titre": t, "brouillon": True}
				   for t, voisin in BROUILLONS.items() if voisin == s["id"] and t in source]
	c = {"source": source, "sections": {s["id"]: s for s in sections}, "etage1": ranges,
		 "fichiers": {f.name: f.name[:2] for f in fichiers},
		 "seches": _repliques_liste(md, "Les fins sèches")}
	c["entites"] = _livres_des_entites(sections)
	_CACHE.update(cle=cle, corpus=c)
	return c


def fautes() -> list:
	"""Adresses écrites à la main qui ne mènent plus à rien (contrôle, jamais montré au joueur)."""
	c = corpus()
	out = [f"brouillon « {t} » : section {v} introuvable" for t, v in BROUILLONS.items() if v not in c["sections"]]
	out += [f"titre absent de {SOURCE.name} : {t}" for t in [*BROUILLONS, *TITRES_ECRITS] if t not in c["source"]]
	titres = {s["titre"] for s in c["sections"].values()}
	ecrites = {t[len(TITRE_REFLEXION):] for t in c["source"] if t.startswith(TITRE_REFLEXION)}
	out += [f"réflexion sur une page inconnue : {t}" for t in sorted(ecrites - titres)]
	out += [f"condition de réflexion sans réplique : {t}" for t in REFLEXIONS_VECUES if t not in ecrites]
	if len(c["seches"]) < 5:
		out.append("fins sèches : cinq répliques attendues")
	return out


def _livres_des_entites(sections: list) -> dict:
	"""{id d'entité: id du livre} : la section qui porte son nom en titre, sinon celle qui la cite le plus."""
	donnees = lore_outils.charger_entites()
	titres, mentions = {}, {}
	for s in sections:
		for e in lore_outils.entites_citees(s["titre"], donnees):
			titres.setdefault(e, s["id"])
		for e, n in lore_outils.entites_citees("\n".join(s["blocs"]), donnees).items():
			if n > mentions.get(e, (0, ""))[0]:
				mentions[e] = (n, s["id"])
	return {**{e: i for e, (_, i) in mentions.items()}, **titres}


# ── Rendu ───────────────────────────────────────────────────────────────────────

_RE_DIDASCALIE = re.compile(r"\*\(.*?\)\*")
_RE_BALISES = re.compile(r"<[^>]+>")


def _bloc(md: str, trous: dict | None = None, lien_fn=lambda u: None, finir=lambda h: h) -> dict:
	"""{html, dit} : le bloc rendu (échappé) et ce que la voix en dit (sans les didascalies)."""
	def remplir(t, f=lambda v: v):
		for k, v in (trous or {}).items():
			t = t.replace("{" + k + "}", f(str(v)))
		return t
	corps = finir(remplir(lore.rendre(md, lien_fn)[0], lambda v: html.escape(v, quote=False)))
	dit = lore.rendre(_RE_DIDASCALIE.sub(" ", md))[0]
	dit = re.sub(r"</(?:li|tr|p)>", "\n", re.sub(r"</t[hd]>", ", ", dit))
	dit = remplir(html.unescape(_RE_BALISES.sub("", dit)))
	for a, b in (("« ", "«\u00a0"), (" »", "\u00a0»"), (" ?", "\u00a0?"), (" !", "\u00a0!")):
		corps = corps.replace(a, b)
	return {"html": corps, "dit": re.sub(r"[ \t]+", " ", re.sub(r"\s*\n\s*", "\n", dit)).strip()}


def _rendre_section(s: dict, faits: Faits) -> list:
	c = corpus()

	def lien(url):
		"""Renvoi vers un autre chapitre → le livre du même nom, sinon le premier du chapitre."""
		if re.match(r"^[a-z]+:", url):
			return None
		fichier, _, ancre = url.partition("#")
		num = c["fichiers"].get(Path(fichier).name) if fichier else s["chapitre"]
		if not num or "/" in fichier:
			return None
		cible = f"{num}#{ancre}"
		if cible not in c["sections"]:
			cible = next((i for i, x in c["sections"].items() if x["chapitre"] == num), None)
		return ("#livre:" + cible, False) if cible and cible != s["id"] else None

	def finir(h):
		return lore_outils.lier_entites(h, lore_outils.charger_entites(), "", url_fn=vers)

	vus = set()

	def vers(e):
		cible = c["entites"].get(e["id"])
		if not cible or cible == s["id"] or cible in vus:
			return None
		vus.add(cible)
		return "#livre:" + cible

	return [_bloc(b, None, lien, finir) for b in s["blocs"]
			if _VERITE not in b or faits.reussie(QUETE_ECHIDNA)]


# ── Livres écrits : pages, conditions, réplique d'après ─────────────────────────
# Chaque livre rend None (absent du rayon) ou {groupes, apres, …} : indices dans la source.

def _apres_premier(*cas):
	"""Première réplique dont la condition tient (0 ou 1)."""
	return next(([i] for ok, i in cas if ok), [])


# Réflexions sur les pages du monde (docs/livres_des_archives.md § 1 bis) qui supposent quelque chose de vécu.
TITRE_REFLEXION = "Réflexion : "
_TRONE = _visite("lieu:salle_du_trone_celeste")
REFLEXIONS_VECUES = {
	"L'Âge des Donjons": lambda f: f.reussie(QUETE_ECHIDNA),
	"Mu, la cité sous la mer": lambda f: f.reussie(QUETE_ECHIDNA),
	"Échidna": lambda f: f.reussie(QUETE_ECHIDNA),
	"Des portails plus anciens que les frères": lambda f: f.tient(_visite("lieu:seuil_de_l_hekla")),
	"Les donjons": lambda f: f.tient(_visite("lieu:la_mine_aux_cristaux")),
	"Les cristaux de mana": lambda f: f.tient(_visite("lieu:mu")),
	"Les Paladins, gardiens des routes": lambda f: f.reussie(BUCHERONS),
	"Les Templiers, gardiens des portes": lambda f: f.tient(_TRONE),
	"Babylone": lambda f: f.tient(_TRONE),
	"Les Architectes, maîtres des passages": lambda f: f.reussie("quete:la_descente_de_mu"),
	"Lutècia, la capitale du passage": lambda f: f.passages(COQ) >= 1,
	"Rome, la ville aux deux visages": lambda f: any(f.reussie(q) for q in PASQUINO.values()),
	"Les Strigoï": lambda f: f.reussie("quete:les_morts_d_escolives"),
	"Les loups-garous de France": lambda f: f.reussie("quete:la_bete_de_dun_les_places"),
}


def _reflexion_du_monde(titre: str, f: Faits) -> list:
	s = corpus()["source"].get(TITRE_REFLEXION + titre)
	return s["reflexions"][:1] if s and REFLEXIONS_VECUES.get(titre, lambda f: True)(f) else []


SOUVENIR_ABSENT = "« Je ne me souviens pas de cette soirée. »"


def _brouillon(t, f: Faits) -> dict:
	apres = {
		"Mu, noyée par le Déluge": lambda: _apres_premier((f.reussie(QUETE_ECHIDNA), 1), (f.tient(_visite("lieu:mu")), 0)),
		"Le trident d'or de Mu": lambda: ([0] + ([1] if f.tient(_visite("lieu:atlantis")) else [])
										  if f.tient(_visite("lieu:mu")) else []),
		"Une seule mère": lambda: _apres_premier((f.reussie(QUETE_ECHIDNA), 0)),
		"Les pierres qui se souviennent": lambda: _apres_premier((f.reussie("quete:la_descente_de_mu"), 0)),
		"Ce qu'Atlantis apprit de Mu":
			lambda: _apres_premier((f.tient(_visite("lieu:la_maison_du_port_exterieur_comptoir")), 0)),
		"Winchester, dite Camelot": lambda: _apres_premier((f.tient(_visite("lieu:camelot")), 0)),
		"Le duc d'Orléans": lambda: _apres_premier((f.tient(_visite("lieu:orleans")), 0)),
		"Le fil de Chartres": lambda: _apres_premier((f.tient(_visite("lieu:labyrinthe_du_puits_de_chartres")), 0),
													 (f.tient(_visite("lieu:chartres")), 1)),
		"Le crépuscule des dieux": lambda: _apres_premier((f.tient(_visite("lieu:cour_des_morts_d_asgard")), 0)),
	}.get(t, lambda: [0])()
	return {"groupes": [0], "apres": apres}


# Autres vies : titre de la source → la raison qu'elle raconte.
AUTRES_VIES = {
	"Tu n'avais jamais imaginé… (la cendre)": "pillage",
	"Tu n'avais jamais imaginé… (le grain)": "famine",
	"Tu n'avais jamais imaginé… (la sentence)": "exil",
	"Tu n'avais jamais imaginé… (le silence)": "secret",
}
TITRE_AUTRE_VIE = "Tu n'avais jamais imaginé…"

# Affaire finie : quête → titre de son livre.
AFFAIRES = {
	BUCHERONS: "La grotte aux trois loups",
	"quete:la_bete_de_dun_les_places": "La bête de Dun-les-Places",
	"quete:les_morts_d_escolives": "Les morts d'Escolives",
	"quete:escorte_montmartre_route_de_saint_denis": "La route de Saint-Denis",
	"quete:piece_derriere_le_mur": "La boîte de Villard",
	"quete:rang_b_porte_qui_ne_devait_pas_s_ouvrir": "La porte tiède",
	"quete:la_descente_de_l_hekla": "L'Hekla",
	"quete:la_porte_de_saint_pierre": "La Voix",
	"quete:celles_qui_gravent": "Celles qui gravent",
}
# Quêtes qui ont déjà leur livre : jamais un « contrat » de plus.
_QUETES_RACONTEES = {*AFFAIRES, CONVOI, LAVOIR, CAISSE, QUETE_ECHIDNA, SCELLEE, REFUSEE, GRAVEE, VIERGE,
					 *PASQUINO.values(), *(quete_de_fin(d) for d in FINS)}

# Livre qu'il peut garder sous le bras → clé de l'échange du blanc (docs/dialogue_du_blanc.md § 2.2).
EMPORTABLES = {
	"p:Milo — La colline": "milo", "p:Milo — Notre carte": "milo", "p:Milo — La sacoche": "milo",
	"p:Milo — Le convoi": "milo", "p:Élise — Le plancher": "elise", "p:Élise — Le panier": "elise",
	"p:Églantine — Les vingt cristaux": "eglantine", "p:Églantine — La treizième nuit": "eglantine",
	"p:Pasquino — La page criée": "pasquino", "p:Pasquino — La page déchirée": "pasquino",
	"p:Pasquino — L'assiette": "pasquino", "p:La mort d'Éléonore de Rochefort": "eleonore",
	"p:Le départ": "depart",
}

AELIS = "p:Aélis de Montfaucon"
DERNIER = "p:Le dernier livre"
PUPITRE = "p:Le pupitre"
CONTRAT = "Le contrat"
AUTRE = "p:autre"
TITRE_AUTRE = "{prenom_autre}"
SANS_NOM = "p:Le livre sans nom"
SANS_NOM_2 = "p:Le livre sans nom — Les dernières pages"

TITRES_ECRITS = (
	"Le départ", *AUTRES_VIES, "Églantine — Le noyer", "Églantine — Le trou du rempart",
	"Églantine — Les vingt cristaux", "Églantine — La treizième nuit", "Milo — La colline",
	"Milo — Notre carte", "Milo — La sacoche", "Milo — Le convoi", "Élise — Le plancher", "Élise — Le panier",
	"Pasquino — Les clés", "Pasquino — La page criée", "Pasquino — La page déchirée", "Pasquino — L'assiette",
	"Échidna — L'eau noire", "Échidna — Le passage", "Échidna — L'arme levée", "L'issue — La marche du trône",
	"L'issue — La main de Michel", "L'issue — Pas sans savoir", "Le puits — Ce qui manque",
	"La baguette — Entre le village et la route", "La baguette — Une ligne", "La baguette — Le bois lisse",
	"Aélis de Montfaucon", "La mort d'Éléonore de Rochefort", "Le poste de garde",
	"Hugues, Martin et le jeune Étienne", *AFFAIRES.values(), CONTRAT, TITRE_AUTRE, "Le dernier livre",
	"Derrière l'œil", "Le livre sans nom", "Le livre sans nom — Les dernières pages", "Le pupitre")

_NOMBRES = ("Un", "deux", "trois", "quatre")


def _scene(f: Faits, pnj, noeud) -> list:
	"""La remarque de qui n'a pas gardé la trace de cette conversation."""
	return [] if traces_vecues.dialogue_vu(f.c, pnj, noeud) else [SOUVENIR_ABSENT]


def _livres_du_personnage(f: Faits) -> list:
	"""Groupes de livres du deuxième étage, dans l'ordre du rayon : [[{id, titre, groupes, apres…}]…].
	`sec` = une fin qu'il n'a pas vécue et n'ouvre pas."""
	def l(titre, groupes=(0,), apres=(), **k):
		return {"id": "p:" + titre, "titre": titre, "source": titre, "groupes": list(groupes),
				"apres": list(apres), **k}

	def fins(cas):
		"""[(titre, vécue, groupes, apres)] : rien tant qu'aucune n'a été vécue."""
		if not any(v for _, v, _, _ in cas):
			return []
		return [l(t, g, a) if v else l(t, sec=True) for t, v, g, a in cas]

	groupes = []
	raison = f.raison if f.raison in AUTRES_VIES.values() else None
	groupes.append([l("Le départ", [0] if raison else [0, 1],
					  [2] if not raison else [1] if raison == "secret" else [0], sans_raison=not raison)])
	vies = [t for t, r in AUTRES_VIES.items() if r != raison]
	# « La première ouverte » / « toutes ouvertes » : lu dans l'ordre des lectures, celle-ci comprise.
	lues = [x for x in f.lus if x in {"p:" + t for t in vies}]
	groupes.append([dict(l(t, [0]), titre=TITRE_AUTRE_VIE, vie=True) for t in vies])
	for v in groupes[-1]:
		if lues and lues[0] == v["id"]:
			v["apres"] = [("source", "Tu n'avais jamais imaginé… (le silence)", 0)]
		elif len(lues) == len(vies) and lues[-1] == v["id"] and f.milo_mort:
			v["apres"] = [("source", "Tu n'avais jamais imaginé… (le silence)", 1)]

	eg = []
	lavoir, caisse = f.reussie(LAVOIR), f.caisse
	if lavoir or caisse:
		eg.append(l("Églantine — Le noyer"))
	if lavoir:
		retard = 1 if f.tient({"quete_retard": {"id": LAVOIR}}) else 0
		eg.append(l("Églantine — Le trou du rempart", [retard], reflexion=retard))
	if caisse:
		eg.append(l("Églantine — Les vingt cristaux", apres=[0 if caisse == "remise" else 1]))
		eg.append(l("Églantine — La treizième nuit", apres=[1 if caisse == "remise" else 0]))
	groupes.append(eg)

	mi = []
	if f.milo_mort:
		milo = "pnj:milo_cartographe"
		if f.passages(AUBERGE_MILO) >= 1:
			mi.append(l("Milo — La colline", apres=_scene(f, milo, "s1_01")))
		if f.reussie(BUCHERONS):
			mi.append(l("Milo — Notre carte", apres=_scene(f, milo, "s3_01")))
		mi.append(l("Milo — La sacoche", apres=_scene(f, milo, "s4_01") + [0]))
		mi.append(l("Milo — Le convoi", apres=[0]))
	groupes.append(mi)

	el = []
	if f.elise_partie:
		elise = "pnj:elise_herboriste"
		el = [l("Élise — Le plancher", apres=_scene(f, elise, "s1_01")),
			  l("Élise — Le panier", apres=_scene(f, elise, "s4_01") + [0])]
	groupes.append(el)

	fin = f.pasquino
	pa = fins([("Pasquino — La page criée", fin == "denoncer", [0], [("source", "Pasquino — L'assiette", 0)]),
			   ("Pasquino — La page déchirée", fin == "couvrir", [0], [0, ("source", "Pasquino — L'assiette", 0)]),
			   ("Pasquino — L'assiette", fin == "rompre", [0], [0])])
	groupes.append(([l("Pasquino — Les clés")] + pa) if pa else [])

	combattue = f.tient({"combat_gagne": {"lieu": COMBAT_ECHIDNA}})
	passe = f.reussie(QUETE_ECHIDNA) and f.tient({"enigme_resolue": {"id": "enigme:passage_de_cerbere"}})
	groupes.append(([l("Échidna — L'eau noire")] if combattue or f.reussie(QUETE_ECHIDNA) else [])
				   + fins([("Échidna — Le passage", passe, [0], [0]), ("Échidna — L'arme levée", combattue, [0], [0])]))

	scellee, refusee = f.reussie(SCELLEE), f.reussie(REFUSEE)
	sac = not scellee and not refusee and f.possede("item:sceau_de_l_issue")
	groupes.append(fins([("L'issue — La marche du trône", scellee, [0], []),
						 ("L'issue — La main de Michel", refusee, [0], [0]),
						 ("L'issue — Pas sans savoir", sac, [0], [0])]))

	pu = []
	if f.tient(_visite(traces_vecues.PUITS)):
		offert = [1 + i for i, g in enumerate(GALETS) if f.possede(g)][:1]
		blot = [4] if f.c.get("puits_sans_offrande") else []
		pu = [l("Le puits — Ce qui manque", [0] + (offert or blot), [0] if offert else [])]
	groupes.append(pu)

	bag = fins([("La baguette — Une ligne", f.baguette == "gravee", [0], [0]),
				("La baguette — Le bois lisse", f.baguette == "vierge", [0], [0])])
	groupes.append(([l("La baguette — Entre le village et la route")] + bag) if bag else [])

	# Deux refus, et le bouton s'en va ; la travée garde sa place (rien ne se décale).
	groupes.append([dict(l("Aélis de Montfaucon", []), refus=True, masque=int(f.etat.get("aelis") or 0) >= 2)]
				   if f.reussie(BUCHERONS) else [])

	av = []
	if f.reussie(CONVOI):
		av.append(l("La mort d'Éléonore de Rochefort", apres=[0, 1]))  # le convoi réussi, Milo est mort
		if "p:La mort d'Éléonore de Rochefort" in f.lus:
			av.append(l("Le poste de garde", apres=[0] if f.reussie("quete:escorte_montmartre_route_de_saint_denis") else []))
	if f.reussie(BUCHERONS):
		av.append(l("Hugues, Martin et le jeune Étienne", apres=[0]))
	groupes.append(av)

	finies, vues = [], set()
	for q in f.c.get("quetes_terminees") or []:
		if q.get("id") in AFFAIRES and not q.get("echec") and q["id"] not in vues:
			vues.add(q["id"])
			t = AFFAIRES[q["id"]]
			finies.append(l(t, apres=[0] if t == "L'Hekla" else []))
	groupes += _paquets(finies)
	groupes += _paquets(_contrats(f))
	if f.autre:
		groupes.append([{"id": AUTRE, "titre": f.autre["prenom"], "source": TITRE_AUTRE, "groupes": [0], "apres": [0]}])
	return [g for g in groupes if g]


def _paquets(livres: list) -> list:
	return [livres[i:i + LIVRES_PAR_TRAVEE] for i in range(0, len(livres), LIVRES_PAR_TRAVEE)]


def _contrats(f: Faits) -> list:
	out, vus = [], set()
	for q in f.c.get("quetes_terminees") or []:
		qid, titre = q.get("id"), q.get("titre")
		if len(out) >= CONTRATS_MAX:
			break
		if not qid or not titre or q.get("echec") or qid in _QUETES_RACONTEES or qid in vus:
			continue
		o = recherche_personne.origine(q, f.get_doc)
		if not o or not o.get("lieu"):
			continue
		vus.add(qid)
		# Une page sur trois, toujours la même pour cette quête. La troisième raconte le lendemain du
		# donneur : sans personne à nommer, seulement les deux premières.
		n = zlib.crc32(qid.encode()) % (3 if o.get("nom") else 2)
		out.append({"id": "q:" + qid, "titre": titre, "source": CONTRAT, "groupes": [n], "contrat": True, "apres": [],
					"trous": {"titre": titre.rstrip(" ."), "donneur": o.get("nom") or "Le tableau", "lieu": o["lieu"]}})
	premier = next((x for x in f.lus if x.startswith("q:")), None)
	for x in out:
		if x["id"] == premier:
			x["apres"] = [0]
	return out


def _livres_du_bord(f: Faits) -> list:
	"""Troisième étage : trois rayonnages."""
	def l(titre, **k):
		return {"id": "p:" + titre, "titre": titre, "source": titre, "groupes": [0], "apres": [0], **k}
	return [[l("Derrière l'œil")],
			[l("Le livre sans nom", sans_titre=True)]
			+ ([l("Le livre sans nom — Les dernières pages", sans_titre=True)] if SANS_NOM in f.lus else []),
			[l("Le pupitre", titre_bouton="👁 Regarder le pupitre", muet=True)]]


# ── Rayons ──────────────────────────────────────────────────────────────────────

def repartir(livres: list, n: int) -> list:
	"""`livres` en `n` paquets contigus, aussi égaux que possible."""
	return [livres[i * len(livres) // n:(i + 1) * len(livres) // n] for i in range(n)] if n > 0 else []


def rayons(etage: int, nb_travees: int, f: Faits) -> list:
	"""Livres de chaque travée. Au deuxième étage, le dernier livre est sur la dernière travée, au pied
	de l'escalier ; les autres groupes suivent l'ordre des travées du lieu, puis le vide."""
	if etage == 1:
		return repartir(corpus()["etage1"], nb_travees)
	if etage == 3:
		return (_livres_du_bord(f) + [[]] * nb_travees)[:nb_travees]
	groupes = _livres_du_personnage(f)[:max(0, nb_travees - 1)]
	groupes += [[]] * (nb_travees - 1 - len(groupes))
	return groupes + [[{"id": DERNIER, "titre": "Le dernier livre", "source": "Le dernier livre",
						"groupes": [0], "apres": [0], "ecrit": True}]]


def conf(lieu_doc) -> dict | None:
	a = (lieu_doc or {}).get("archives")
	return a if isinstance(a, dict) and a.get("etage") in (1, 2, 3) and isinstance(a.get("travees"), list) else None


def au_blanc(lieu_doc, position, character) -> bool:
	"""Plus un rayonnage en vue (`archives.blanc` = colonne à partir de laquelle il n'avance plus),
	et l'échange n'a pas encore eu lieu."""
	a = conf(lieu_doc)
	x, seuil = (position or {}).get("x"), (a or {}).get("blanc")
	if not a or a["etage"] != 3 or not isinstance(seuil, int) or not isinstance(x, int) or x < seuil:
		return False
	return not ((character.get("archives") or {}).get("blanc") or {}).get("decision")


def travee_ici(lieu_doc, position) -> int | None:
	a = conf(lieu_doc)
	if not a:
		return None
	ici = [(position or {}).get("x"), (position or {}).get("y")]
	return next((i for i, cases in enumerate(a["travees"]) if ici in cases), None)


def _bouton(l: dict, f: Faits) -> dict:
	texte = l.get("titre_bouton") or ("📖 …" if l.get("sans_titre") else f"📖 {l['titre']}")
	return {"id": l["id"], "libelle": texte, "lu": l["id"] in f.lus}


def vue_travee(lieu_doc, position, f: Faits) -> dict | None:
	"""Bloc `archives` de /play et de chaque pas : les boutons de la travée (liste vide ailleurs)."""
	a = conf(lieu_doc)
	if not a:
		return None
	n = travee_ici(lieu_doc, position)
	livres = [] if n is None else rayons(a["etage"], len(a["travees"]), f)[n]
	return {"etage": a["etage"], "travee": n, "livres": [_bouton(x, f) for x in livres if not x.get("masque")],
			"blanc": au_blanc(lieu_doc, position, f.c)}


# Répliques du refus (docs/livres_des_archives.md § 2.12), hors citation dans la source.
REFUS_AELIS = ("« Pas celui-là. »", "« J'ai dit non. »", "« Elle me dira, si elle veut. »")


def _remarque_aelis(character: dict, lieu_doc, avant, f: Faits) -> str | None:
	"""Troisième temps du refus d'Aélis, dit une fois : au passage SUIVANT dans sa travée (mute sans
	sauver)."""
	a = conf(lieu_doc)
	if not a or a["etage"] != 2 or int(f.etat.get("aelis") or 0) != 2:
		return None
	n = travee_ici(lieu_doc, character.get("position"))
	if n is None or n == travee_ici(lieu_doc, avant):
		return None
	if not any(x["id"] == AELIS for x in rayons(2, len(a["travees"]), f)[n]):
		return None
	character["archives"]["aelis"] = 3
	return REFUS_AELIS[2]


def trouver(etage: int, nb_travees: int, livre_id: str, f: Faits, travee: int | None):
	"""Le livre demandé s'il est sous la main : sur la travée, ou — au premier étage — suivi depuis un
	autre livre du lore."""
	for i, livres in enumerate(rayons(etage, nb_travees, f)):
		for x in livres:
			if x["id"] == livre_id and not x.get("masque") and (i == travee or etage == 1):
				return x
	return None


# ── Ouvrir ──────────────────────────────────────────────────────────────────────

def _a_lieu(label: str) -> str:
	"""« à » + le nom d'un lieu, contracté : au Bastion, aux Moineaux, à la Halle, à l'Enclos."""
	for article, contracte in (("Le ", "au "), ("Les ", "aux "), ("La ", "à la "), ("L'", "à l'"), ("L’", "à l’")):
		if label.startswith(article):
			return contracte + label[len(article):]
	return "à " + label


def noter_lecture(character: dict, livre_id: str) -> None:
	lus = character.setdefault("archives", {}).setdefault("lus", [])
	if livre_id not in lus:
		lus.append(livre_id)


def ouvrir(livre: dict, f: Faits) -> dict:
	"""{id, titre, blocs:[{html, dit}], apres:[…], …}. À appeler APRÈS `noter_lecture` (les répliques
	« la première », « toutes » comptent celle-ci)."""
	base = {"id": livre["id"], "titre": "…" if livre.get("sans_titre") else livre["titre"],
			"muet": bool(livre.get("muet")), "ecrit": bool(livre.get("ecrit")),
			"emportable": livre["id"] in EMPORTABLES,
			"emporte": f.etat.get("emporte") == livre["id"]}
	c = corpus()
	if livre["id"] in c["sections"]:
		return {**base, "blocs": _rendre_section(c["sections"][livre["id"]], f),
				"apres": [_bloc(r) for r in _reflexion_du_monde(livre["titre"], f)]}
	titre_source = livre.get("source") or livre["titre"]
	s = c["source"][titre_source]
	fiche = _brouillon(titre_source, f) if livre.get("brouillon") else livre
	n = len(f.lus)
	trous = {"prenom": f.c.get("prenom", ""),
			 "nb_livres": n, "traits_1": ", ".join(_NOMBRES[:max(1, min(4, f.passages(COQ)))])}
	if f.autre and livre["id"] == AUTRE:
		trous.update(prenom_autre=f.autre["prenom"], lieu_autre=f.autre["lieu"])
	trous.update(fiche.get("trous") or {})
	groupes = [p for g in fiche["groupes"] for p in s["groupes"][g]]
	if fiche.get("sans_raison"):  # la page sans marque de doigt : son dernier alinéa change
		groupes = s["groupes"][0][:-1] + s["groupes"][1]
	pages = []
	for p in groupes:
		if n == 1:
			p = p.replace("{nb_livres} livres ouverts", "{nb_livres} livre ouvert")
		if "lieu" in trous:
			p = p.replace("à {lieu}", _a_lieu(trous["lieu"]))
		pages.append(_bloc(p, trous))
	apres = []
	for a in fiche["apres"]:
		if isinstance(a, tuple):
			apres.append(c["source"][a[1]]["apres"][a[2]])
		else:
			apres.append(s["apres"][a] if isinstance(a, int) else a)
	if not apres:  # rien vérifié, rien corrigé : la réflexion de cette page, s'il en a une
		apres = s["reflexions"][fiche.get("reflexion", 0):][:1]
	return {**base, "blocs": pages, "apres": [_bloc(a) for a in apres]}


def refuser(character: dict, livre: dict) -> dict | None:
	"""Livre qu'il n'ouvre pas : Aélis (deux fois, puis le bouton s'en va), une fin sèche (une réplique
	par livre, jamais deux fois la même). None si le livre s'ouvre."""
	etat = character.setdefault("archives", {})
	if livre.get("refus"):
		n = int(etat.get("aelis") or 0)
		etat["aelis"] = n + 1
		texte = REFUS_AELIS[min(n, 1)]
	elif livre.get("sec"):
		dites = etat.setdefault("seches", {})
		repliques = corpus()["seches"]
		if livre["id"] not in dites:
			libres = [i for i in range(len(repliques)) if i not in dites.values()]
			dites[livre["id"]] = libres[0] if libres else len(dites) % len(repliques)
		texte = repliques[dites[livre["id"]] % len(repliques)]
	else:
		return None
	return {"id": livre["id"], "titre": livre["titre"], "blocs": [], "apres": [_bloc(texte)], "refus": True}


def emporter(character: dict, livre: dict) -> bool:
	"""Garde CE livre sous le bras (un seul ; reprendre le même le repose)."""
	if livre["id"] not in EMPORTABLES or livre.get("sec"):
		return False
	etat = character.setdefault("archives", {})
	if etat.get("emporte") == livre["id"]:
		etat.pop("emporte")
	else:
		etat["emporte"] = livre["id"]
	return True


def textes_a_dire(ouvert: dict, partie: str = "page") -> list:
	"""Ce que la voix dit : la `page` (rien si elle est muette), ou ce qu'il ajoute (`apres`)."""
	blocs = ouvert["apres"] if partie == "apres" else [] if ouvert.get("muet") else ouvert["blocs"]
	return [b["dit"] for b in blocs if b["dit"]]


def voix_de(character: dict) -> str:
	return VOIX.get(str((character or {}).get("sex") or "").upper()[:1], "siwis")


# ── Branchement en jeu ──────────────────────────────────────────────────────────

def faits_en_jeu(character: dict, get_doc_fn, find_docs_fn) -> Faits:
	from utils import acces

	def autre():
		uid = character.get("user_id")
		persos = find_docs_fn({"type": "character", "user_id": uid},
							  fields=["_id", "user_id", "prenom", "test", "dernier_jeu", "lieu"]) if uid else []
		return autre_personnage(character, persos, get_doc_fn)
	return Faits(character, lambda conds: acces.clauses_remplies(character, conds, get_doc_fn), get_doc_fn, autre)


def payload(character: dict, lieu_doc, get_doc_fn, find_docs_fn) -> dict | None:
	"""Bloc `archives` de /play et de chaque pas ; None hors des Archives (aucune lecture)."""
	return vue_travee(lieu_doc, character.get("position"), faits_en_jeu(character, get_doc_fn, find_docs_fn)) if conf(lieu_doc) else None


def au_pas(character: dict, lieu_doc, avant, get_doc_fn, find_docs_fn) -> str | None:
	"""Réplique due à CE pas (mute sans sauver) : le premier pas après le blanc, le refus d'Aélis."""
	etat = character.get("archives")
	if not etat:
		return None
	decision = etat.pop("premier_pas", None)
	if decision:
		from utils import archives_blanc
		return archives_blanc.PREMIER_PAS.get(decision)
	return _remarque_aelis(character, lieu_doc, avant, faits_en_jeu(character, get_doc_fn, find_docs_fn)) if conf(lieu_doc) else None

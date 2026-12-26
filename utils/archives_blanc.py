"""Le blanc : l'échange entre le personnage et le joueur (pur) — texte : docs/dialogue_du_blanc.md.

La scène est UN générateur (`_scene`) : il rend une étape, reçoit la réponse, rend la suivante. L'état
sauvé n'est donc que la liste des réponses ; chaque requête REJOUE la scène depuis le début. Les faits
vécus sont figés à la première réponse (`faits`), sinon un rejeu pourrait diverger.

Étape : {dit: [{t, pause?, effet?}], choix: [libellé…], libre?, attente?, fin?}
  `pause` : ms d'attente APRÈS la phrase ; `effet` : palier d'effacement de l'interface ;
  `attente` : ms avant que les réponses reviennent.
Réponse : {"c": n° du choix, "ms": temps depuis le début de l'affichage, "apres": temps depuis sa fin
(None = non mesuré)} ou {"libre": bool} (a-t-il écrit ?).

⚠️ Toute phrase d'ici figure au mot près dans le document (verrouillé par tests/test_archives_blanc.py)."""

import statistics
import zlib

from utils import archives

RIEN = "(Rien.)"
DECISIONS = {"S": "revenir", "T": "transmettre", "G": "garder", "C": "chercher"}

# ── La vitesse ──────────────────────────────────────────────────────────────────
MESURES = 5            # premières réponses qui donnent son rythme
MOTS_MIN = 8           # une réplique plus courte n'est jamais mesurée
FRACTION = 1 / 3       # trop vite = moins du tiers de ce rythme
MS_PAR_MOT = 240       # rythme supposé tant que les cinq réponses manquent (250 mots par minute)
RYTHME_MIN = 120       # personne ne lit deux fois plus vite : qui a tout sauté dès le début n'en fait pas sa règle
LENTEUR_MS = 60_000    # « Tu as mis du temps. »
ASSIS_MS = 8_000
SERIE_DU_HAUT = 5      # réponses de suite au premier bouton

PAUSE_COURTE = 900
PHRASE_MAX = 200       # signes de la phrase libre


def faits_de(f: archives.Faits) -> dict:
	"""Les faits que la scène peut citer, en données simples (figées sur le personnage)."""
	emporte = archives.EMPORTABLES.get(f.etat.get("emporte"))
	autre = f.autre or {}
	return {
		"lus": len(f.lus), "emporte": emporte, "raison": f.raison,
		"milo": f.milo_mort, "elise": f.elise_partie, "caisse": f.caisse, "pasquino": f.pasquino,
		"baguette": f.baguette or "vierge",
		"connus": bool(f.passages(archives.AUBERGE_MILO) or f.passages(archives.COQ)),
		"milo_dernier_mot": archives.traces_vecues.dialogue_vu(f.c, "pnj:milo_cartographe", "s4_32"),
		"autre": {"prenom": autre["prenom"], "lieu": autre["lieu"]} if autre else None,
	}


def _b(t, pause=0, effet=None):
	b = {"t": t}
	if pause:
		b["pause"] = pause
	if effet:
		b["effet"] = effet
	return b


def _mots(dit) -> int:
	return sum(len(b["t"].split()) for b in dit)


class _Fil:
	"""Ce que la scène retient d'une réponse à l'autre."""

	def __init__(self, faits):
		self.f = faits
		self.points = dict.fromkeys("STGC", 0)
		self.reste = []        # phrases à dire en tête de la prochaine étape
		self.temps = []        # ms par mot des réponses mesurées
		self.alertes = 0
		self.mesure = True
		self.serie = 0
		self.dites = set()     # habitudes déjà relevées
		self.lent = False
		self.absence_dite = False   # § 8.1 passé : il sait ce que l'absence veut dire

	def dire(self, *lignes):
		self.reste += [_b(x) if isinstance(x, str) else x for x in lignes]

	def peser(self, lettres):
		for l in lettres or "":
			self.points[l] += 1

	def section(self):
		"""Entre deux sections : ses habitudes, une fois chacune."""
		if self.serie >= SERIE_DU_HAUT and "haut" not in self.dites:
			self.dites.add("haut")
			self.dire("Tu prends toujours celle du haut. Regarde en bas, des fois. Il y a de bonnes choses.")
		if self.lent and "lent" not in self.dites:
			self.dites.add("lent")
			self.dire("Tu as mis du temps. Merci.")

	def _trop_vite(self, ms, mots):
		if ms is None or mots < MOTS_MIN:
			return False
		par_mot = ms / mots
		rythme = max(RYTHME_MIN, statistics.median(self.temps[:MESURES])) if len(self.temps) >= MESURES else MS_PAR_MOT
		self.temps.append(par_mot)
		return par_mot < rythme * FRACTION

	def demander(self, choix, rappel=None):
		"""Une question : (libellé, poids, réponse du personnage…) par choix → n° choisi. `rappel` :
		(juste, faux, faux), ce qu'il peut vérifier juste après cette réplique."""
		dit, self.reste = self.reste, []
		libelles = [c[0] for c in choix]
		r = yield {"dit": dit, "choix": libelles, "absence_dite": self.absence_dite}
		n, ms = r["c"], r.get("ms")
		if (r.get("apres") or 0) >= LENTEUR_MS:
			self.lent = True
		if self._trop_vite(ms, _mots(dit)) and self.mesure:
			n = yield from self._relever(dit, libelles, n, rappel)
		self.serie = self.serie + 1 if n == 0 and len(choix) > 1 else 0
		self.peser(choix[n][1])
		self.dire(*choix[n][2:])
		return n

	def _relever(self, dit, libelles, n, rappel):
		"""Trop vite. La première fois, il ne le relève que s'il a de quoi vérifier."""
		if self.alertes == 0:
			if not rappel:
				return n
			self.alertes = 1
			r = yield {"dit": [_b("Tu n'as pas lu.")], "choix": ["« Si. Je lis vite. »", "« Non. Redis-le. »"]}
			if r["c"] == 1:
				r = yield {"dit": [_b("Merci. Ça n'a pas dû être facile à choisir, celle-là.")] + dit, "choix": libelles}
				return r["c"]
			juste = zlib.crc32(rappel[0].encode()) % len(rappel)
			ordre = list(rappel[1:])
			ordre.insert(juste, rappel[0])
			r = yield {"dit": [_b("Alors qu'est-ce que je viens de te dire ?")], "choix": ordre}
			if r["c"] == juste:
				self.mesure = False
				self.dire("Pardon. C'est moi qui parle lentement.")
				return n
			r = yield {"dit": [_b("Non. Ce n'est pas grave. Je recommence.")] + dit, "choix": libelles}
			return r["c"]
		self.alertes += 1
		if self.alertes == 2:
			r = yield {"dit": [_b("Tu me réponds n'importe quoi. Tu veux juste passer à la suite. La suite, c'est moi.")]
					   + dit, "choix": libelles}
			return r["c"]
		self.mesure = False
		# Il reprend sa question, plus courte : sa dernière phrase.
		r = yield {"dit": [_b("Je m'assois. Quand tu voudras.", ASSIS_MS), dit[-1]], "choix": libelles}
		return r["c"]


# ── La scène ────────────────────────────────────────────────────────────────────

RAPPELS = {
	"milo": ("« Que tu as cherché la page où tu réponds non. »", "« Que Milo t'attendait à Lutècia. »",
			 "« Que tu avais perdu sa carte. »"),
	"elise": ("« Qu'on a compté tes visites. »", "« Qu'elle ne t'aimait pas. »", "« Que tu lui dois des fleurs. »"),
	"depart": ("« Que la marque du doigt n'est pas la tienne. »", "« Que tu veux rentrer au village. »",
			   "« Que la page était arrachée. »"),
	"liste": ("« Que tu m'en voulais. »", "« Que tu veux sortir. »", "« Que je mens. »"),
	"absence": ("« Que tu n'attends pas. »", "« Que tu as froid. »", "« Que tu dors mal. »"),
}


def _livre_tenu(f) -> str:
	"""Celui que le joueur a choisi, sinon le premier dont le fait existe."""
	if f["emporte"]:
		return f["emporte"]
	return next((k for k, v in (("milo", f["milo"]), ("elise", f["elise"]), ("eglantine", f["caisse"]),
								("pasquino", f["pasquino"])) if v), "depart")


def _lignes_du_livre(cle, f) -> list:
	if cle == "milo":
		return ["C'est celui de Milo. Il y a la page où il boucle sa sacoche, et où il dit : « Je viens avec vous. » J'ai cherché celle où je réponds non.",
				"J'ai tourné toutes les feuilles. Il n'y en a pas."]
	if cle == "elise":
		return ["C'est celui d'Élise. Dans la marge, quelqu'un a fait des traits. Un pour chaque fois que j'ai poussé la porte du Coq. Au huitième, elle prend son panier.",
				"Si je m'étais fait recoudre ailleurs, elle serait peut-être encore en train de râler pour son plancher."]
	if cle == "eglantine":
		if f["caisse"] == "perdue":
			return ["C'est celui d'Églantine. Il a deux fins. Dans l'autre, elle compte vingt cristaux sous son manteau. Elle les compte avec ses deux yeux."]
		return ["C'est celui d'Églantine. Il a deux fins. Dans la mienne, elle compte vingt cristaux sous son manteau. Dans l'autre, l'encre est sèche, et elle porte un bandeau."]
	if cle == "pasquino":
		return ["C'est celui de Pasquino. Il a trois fins. J'ai lu la mienne. Les deux autres, je ne les ai pas ouvertes. Je les ai pesées. Elles font le même poids."]
	if cle == "eleonore":
		return ["C'est un livre qui ment. Il dit que Dame Éléonore est morte sur la route, et que Frère Martin me l'a raconté. Je l'ai pourtant quittée sur ses deux jambes.",
				"Elle devait mourir. Quelqu'un a changé d'avis."] + (["Pour Milo, non."] if f["milo"] else [])
	return ["C'est le plus mince. Une page. On y demande pourquoi j'ai quitté les miens, et il y a quatre réponses en dessous."]


_DEPART = {
	"pillage": ("« Des pillards ont brûlé mon village. » J'en sens encore la fumée quand le vent tourne.",
				"Il brûlait déjà, avant que tu poses le doigt ?"),
	"famine": ("« La terre ne nourrissait plus les miens. » Les bras serraient fort, ce matin-là. Personne n'avait mangé.",
			   "Elle donnait encore, avant que tu poses le doigt ?"),
	"exil": ("« On m'a chassé, à tort ou à raison. » J'ai passé des nuits à chercher si c'était à tort.",
			 "J'avais fait quelque chose, avant que tu poses le doigt ?"),
	"secret": ("« Je préfère n'en rien dire. » On me l'a demandé, tu sais. Dans les auberges, sur les routes. Je répondais ça, et je croyais cacher quelque chose.",
			   "J'ai cherché, le soir. Il n'y a rien derrière. Tu le savais ?"),
}

_VRAI_CHOIX = {
	"denoncer": "À Rome, avec Pasquino, il y avait trois chemins. Tu m'as fait donner la page à la gardienne des oies. Elle a lu onze noms tout haut, et elle a gardé le douzième. C'était le mien. Personne ne te tenait la main.",
	"couvrir": "À Rome, avec Pasquino, il y avait trois chemins. Tu m'as fait lui rendre la page, et prendre la bourse. Onze noms, il y avait dessus. Personne ne te tenait la main.",
	"rompre": "À Rome, avec Pasquino, il y avait trois chemins. Tu as fait glisser la page sous son assiette, sans un mot. Il a lu debout, et il a laissé ses clés. Personne ne te tenait la main.",
	"remise": "Les cristaux d'Églantine, c'était toi. Personne ne nous a rien demandé d'autre que d'y penser à temps. On y a pensé.",
	"perdue": "Les cristaux d'Églantine. Douze nuits. On avait douze nuits, et tu m'as fait faire autre chose.",
	"gravee": "La baguette, chez les Nornes. On pouvait la laisser lisse. Tu as gravé. J'avais le couteau, mais c'est toi qui appuyais.",
	"vierge": "La baguette, chez les Nornes. On pouvait y graver ce qu'on voulait. Tu l'as rendue lisse. J'avais le couteau dans la main, et je l'ai reposé sans savoir pourquoi.",
}

_FINS = {
	"S": ["Je rentre.",
		  "Il y a des gens assis à la cime, dans le vent, qui m'attendent sans savoir ce que j'attends. Ils ont sûrement fait du feu. Ils l'ont sûrement mal fait.",
		  "J'aimerais que tu viennes. Pas devant. À côté, si ça existe."],
	"T": ["Je vais le raconter.",
		  "Je ne dirai pas tout, je n'ai pas les mots. Je dirai une chandelle, un mur, une main. Ils comprendront de travers. Celui qui est venu ici avant moi a dû faire pareil, et ses dernières pages sont blanches.",
		  "Je raconterai quand même. Quelqu'un comprendra mal d'une meilleure façon que moi."],
	"G": ["Je ne dirai rien.", None,
		  "Je le saurai, et tu le sauras. Ça fait deux. C'est assez pour porter quelque chose."],
	"C": ["Je continue.",
		  "Toi, tu ne sais pas qui écrit. Moi non plus. Ça fait une bonne raison de ne pas redescendre pour de bon.",
		  "Je n'ai rien contre toi. Mais il y aura des portes où tu appuieras, et je n'irai pas. Et d'autres où j'irai avant."],
}
_SECONDES = {
	"S": "Mais je dormirai chez les miens. Le reste attendra le matin.",
	"T": "Et si on me demande, un soir, je ne mentirai pas.",
	"G": "Mais il y a une chose que je ne dirai à personne. Celle que tu as écrite.",
	"C": "Et je garde un œil ouvert. Quelqu'un tient bien la plume.",
}
PREMIER_PAS = {"revenir": "Doucement. Ils dorment.", "transmettre": "Par où je commence ?",
			   "garder": "…", "chercher": "Celui-là, c'était toi ou moi ?"}


def points_des_faits(f) -> dict:
	p = dict.fromkeys("STGC", 0)
	if f["connus"] or f["milo"] or f["elise"]:
		p["S"] += 1
	p["T" if f["baguette"] == "gravee" else "G"] += 1
	if f["pasquino"]:
		p["T" if f["pasquino"] == "denoncer" else "G"] += 1
	if f["lus"] >= 10:
		p["C"] += 1
	return p


def decider(points: dict, plaidee, baguette) -> tuple:
	"""(décision, seconde ou None). Égalité : la plaidée, puis celle de la baguette, puis S, C, T, G."""
	ordre = [x for x in (plaidee, "T" if baguette == "gravee" else "G", *"SCTG") if x]
	rang = sorted("STGC", key=lambda k: (-points[k], ordre.index(k)))
	return rang[0], rang[1] if points[rang[0]] - points[rang[1]] <= 1 else None


def _scene(f):
	x = _Fil(f)

	# 1. L'arrêt
	x.dire(_b("Attends.", 3500, "arret"), _b("Non. Ce n'est pas cassé. C'est moi qui n'avance plus.", 1500, "fleches"),
		   "Tu es là.")
	yield from x.demander([
		("« Oui. »", "", "Tu réponds. Bien. Je ne savais pas ce que j'aurais fait, sinon."),
		("« Tu m'entends ? »", "", "Depuis longtemps, je crois. « Tourne à gauche. » « Ramasse ça. » « Parle-lui. » Je prenais ça pour des envies à moi."),
		(RIEN, "", "Tu ne dis rien. Mais tu es là. Tout seuls, mes pieds ne m'auraient pas mené dans du blanc."),
	])
	x.dire("J'ai une question à te poser. J'en ai plusieurs. Je vais essayer de les prendre dans l'ordre.")

	# 2. Le livre
	if f["emporte"]:
		x.dire("D'abord, ça. Le livre que tu m'as mis dans les mains. Je l'ai encore.")
	elif not f["lus"]:
		x.dire("D'abord, ça. Deux étages de livres, et tu m'as fait traverser sans en ouvrir un. Moi, j'ai regardé.")
	elif f["lus"] < 10:
		x.dire("D'abord, ça. Tu m'as fait lire à voix haute. J'en ai gardé un. Tu ne m'as pas vu le prendre.")
	else:
		x.dire("D'abord, ça. Tu m'as fait lire à voix haute jusqu'à ce que ma gorge me brûle. J'en ai gardé un.")
	tenu = _livre_tenu(f)
	x.dire(*_lignes_du_livre(tenu, f), "Tu t'en souviens, toi ?")
	yield from x.demander([
		("« Oui. »", "S", "Alors on est deux. C'est plus que je ne pensais."),
		("« Raconte-le-moi. »", "T", "Tu y étais. Mais je veux bien. On m'a appris à raconter, sur les routes. On garde le nom des gens, et on ne se donne pas le beau rôle."),
		("« Pas vraiment. »", "C", "Moi, si. Il va falloir qu'on m'explique. On était deux au même endroit, et il n'y en a qu'une moitié qui se rappelle."),
		(RIEN, "G", "D'accord. Je le range."),
	], RAPPELS.get(tenu) if tenu in ("milo", "elise") else None)

	# 3. L'accusation
	x.section()
	marque = f["raison"] in _DEPART
	if tenu != "depart":
		x.dire("J'ai trouvé la page du départ. « Pourquoi avoir quitté les tiens ? » Quatre lignes."
			   + (" Il y a la marque d'un doigt sur l'une d'elles. Ce n'est pas le mien." if marque else ""))
	elif marque:
		x.dire("« Pourquoi avoir quitté les tiens ? » Quatre lignes. Il y a la marque d'un doigt sur l'une d'elles. Ce n'est pas le mien.")
	if marque:
		x.dire(*_DEPART[f["raison"]])
	else:
		x.dire("Sur la mienne, il n'y a pas de marque. Personne n'a répondu. J'ai marché depuis Auxerre sans qu'on ait dit pourquoi.",
			   "Tu le savais ?")
	yield from x.demander([
		("« Je ne savais pas que tu le sentirais. »", "S", "Moi non plus, je ne savais pas que ça venait d'ailleurs."),
		("« Il fallait bien une raison. »", "C", "Pour toi, il en fallait une. Moi, j'aurais préféré un toit."),
		("« Je ne sais pas. »", "G", "Voilà. C'est ce que j'ai pensé aussi. J'aurais voulu que tu en saches plus que moi."),
		(RIEN, "G", "Tu peux prendre ton temps. Elle date, celle-là. Elle attendra bien encore un peu."),
	], RAPPELS["depart"] if marque else None)
	x.dire("Après, il y a eu les loups. Les os qu'on remet en place. Le froid, tout en bas, où les larmes gèlent. Les gens qu'on enterre, et ceux qu'on n'enterre même pas.",
		   "Si tu peux décider, pourquoi m'as-tu laissé souffrir ?")

	# 4. La défense
	defense = yield from x.demander([
		("« Je joue à un jeu. C'est un autre qui l'a écrit. »", "C"),
		("« On me donnait trois phrases. J'en prenais une. »", "C"),
		("« C'est moi. J'ai choisi. »", "S"),
		("« Parce que tu te relevais, à chaque fois. »", "T"),
		(RIEN, "G"),
	])
	if defense == 0:
		x.dire("Un jeu.", "Avec des dés ? J'en ai vu perdre leur cheval, aux dés. Mais le cheval, on ne lui demandait rien.")
		yield from x.demander([
			("« Pour moi, c'en est un. Pas pour toi. »", "", "Non. Pas pour moi. Merci de l'avoir dit dans cet ordre."),
			("« Je ne voulais pas te blesser. »", "",
			 _b("Je te crois. Le garçon qui lance des pierres dans la mare n'en veut pas aux grenouilles.", PAUSE_COURTE),
			 "Ça ne change rien à la pierre."),
			("« On y tient, à ce jeu. À toi aussi. »", "", _b("On tient à son cheval. On ne le joue pas.", PAUSE_COURTE),
			 "Enfin. Tu es là. Tu aurais pu t'arrêter à la porte."),
		])
		x.dire("Tu dis qu'un autre l'a écrit. Tu le connais ?")
		yield from x.demander([
			("« Non. »", "", "Alors tu n'en sais pas plus que moi. Ça m'arrange presque."),
			("« Je sais qu'il existe. C'est tout. »", "", "C'est ce qu'on me disait des dieux. J'ai vu un trône, depuis. Il n'y avait personne dessus."),
		])
	elif defense == 1:
		x.dire("Trois.", "Et les choses que tu aurais voulu dire, et qui n'y étaient pas ?")
		yield from x.demander([
			("« Il y en a eu beaucoup. »", "", "Moi aussi. J'ouvrais la bouche, et il en sortait une autre."),
			("« Je prenais la moins mauvaise. »", "", "C'est ce qu'on fait, sur les routes. Je croyais que c'était parce qu'il pleuvait."),
			("« Je n'y pensais pas. »", "", "Moi non plus. Jusqu'aux livres."),
		])
		x.dire("Et c'est qui, celui qui écrit les phrases ?")
		yield from x.demander([
			("« Un autre. Il n'est pas ici. »", "", "Il n'est jamais ici. C'est curieux, quand même. On est deux ici, et c'est le troisième qu'on cherche."),
			("« Je ne sais pas. »", "", "Bon. On ne le saura pas ce soir."),
		])
	elif defense == 2:
		x.dire("Tu es la première personne à me dire ça. En haut, en bas, partout où j'ai mis les pieds, on m'a montré quelqu'un d'autre du doigt.")
		yield from x.demander([
			("« Et je m'en veux, pour certaines. »", "", "Lesquelles ? Non. Ne dis pas. J'ai les miennes, je les reconnaîtrais."),
			("« Je recommencerais. »", "", _b("Tu dis ça parce que tu n'as pas eu froid.", PAUSE_COURTE), "Moi aussi, je crois. Pas tout."),
			("« On m'a aussi forcé la main. »", "", "Ah. Alors ce n'est pas toi. C'est toi et quelqu'un."),
		])
	elif defense == 3:
		x.dire("Je me relevais parce que tu me relevais.", "Ou l'inverse. J'étais par terre, je n'ai pas bien vu.")
		yield from x.demander([
			("« C'était toi. »", "", "Alors laisse-moi celle-là. Je n'en ai pas tant qui soient à moi."),
			("« C'était nous deux. »", "", "C'est une réponse qui arrange tout le monde. Je la prends quand même."),
		])
	else:
		x.dire("Tu ne réponds pas.", "J'ai vu des gens très haut placés avoir réponse à tout. Je n'en savais pas plus en redescendant. Garde ton silence. Il est plus propre.")

	# 5. Là, tu avais le choix
	x.section()
	x.dire("Attends. Je veux être juste.", _VRAI_CHOIX[f["pasquino"] or f["caisse"] or f["baguette"]], "Là, tu avais le choix.")
	yield from x.demander([
		("« Oui. »", "", "Bon. Merci. Il fallait que quelqu'un le dise."),
		("« J'ai fait ce que j'ai pu. »", "", "Moi aussi. On aurait pu se le dire avant."),
		("« Tu aurais fait autrement ? »", "C", "Je ne sais pas. C'est bien ça qui me tient debout ici, et pas à la cime avec les autres."),
	])
	une_reponse = "À chaque ligne, je n'avais qu'une réponse. J'ai cherché la deuxième. J'ai gratté le papier."
	if f["milo"]:
		x.dire("Mais Milo. J'ai repris la page de la veille. Je lui demande s'il sait se battre. « Non. » Courir ? « Assez vite. » Et moi, je lui dis qu'il a toutes les qualités requises.",
			   une_reponse, "Là, non. Là, tu ne pouvais rien.")
		if f["milo_dernier_mot"]:
			x.dire("« Tu me le racontes en premier. » Il l'a dit à moi. Tu l'as entendu aussi, alors.")
	elif f["elise"]:
		x.dire("Mais Élise. J'ai repris la page. Je propose de venir avec elle. Je le propose deux fois. « Tu as mieux à faire », elle dit, et je réponds : « Probablement. »",
			   une_reponse, "Là, non. Là, tu ne pouvais rien.")
	else:
		x.dire("Mais la route d'Auxerre, le premier soir. Elle partait du bois et elle allait aux remparts. J'ai retourné la page. Il n'y avait pas d'autre route.",
			   "Là, non. Là, tu ne pouvais rien.")
	yield from x.demander([
		("« Je l'ai appris en même temps que toi. »", "S", "… Oui. Ça, je veux bien le croire. Je me rappelle qu'on n'a plus bougé, un moment. Je pensais que c'était moi."),
		("« J'aurais voulu une autre page. »", "C", "Moi aussi. J'ai regardé derrière la couverture."),
		(RIEN, "G", "Oui. Moi non plus, je n'ai rien dit, ce jour-là."),
	])
	# Aucune réponse n'est proposée : cinq secondes de blanc.
	x.dire(_b("Alors qui ?", 5000), "Personne. Je m'en doutais. Je voulais l'entendre quand même.")

	# 6. Les autres phrases
	x.section()
	x.dire("J'ai remarqué quelque chose. Quand tu me réponds, il y a plusieurs phrases. Tu en gardes une.", "Où vont les autres ?")
	n = yield from x.demander([
		("« Elles restent là. Je n'ai droit qu'à une. »", ""),
		("« Ce n'est pas moi qui les écris. »", ""),
		(RIEN, "", "Même celle où tu ne dis rien, elle était dans le tas. Je l'ai vue."),
	])
	if n == 1 and defense == 2:
		x.dire("Tout à l'heure, tu disais que c'était toi.", "Les deux sont vrais, c'est ça ? Tu choisis, et tu ne choisis pas dans quoi.")
	x.dire("Celles-ci aussi ?")
	yield from x.demander([("« Celles-ci aussi. »", "")])
	x.dire(_b("Toi non plus, alors.", 5000),
		   "Je t'en ai voulu pendant deux étages. J'avais préparé des choses à dire. Elles étaient bonnes.",
		   "Et tu es dans le même livre que moi. Une page plus haut.")
	yield from x.demander([
		("« Une page plus haut, on n'a pas froid. »", "S", "Non. C'est vrai. On n'est pas à égalité. Mais on est du même côté de la reliure."),
		("« Et au-dessus de moi ? »", "C", "Ah. Tu vois. Ça commence par une petite question comme ça, et après on se retrouve dans du blanc."),
		("« Qu'est-ce que tu avais préparé ? »", "T",
		 _b("« Tu m'as peut-être donné un monde où vivre. Mais ce que j'y ai vécu m'appartient. » Je l'ai répétée dans l'escalier.", PAUSE_COURTE),
		 "Je la garde, d'ailleurs. Elle est encore vraie."),
	], RAPPELS["liste"])

	# 7. La phrase
	x.section()
	x.dire("Dis-m'en une qui n'est pas dans la liste.")
	dit, x.reste = x.reste, []
	r = yield {"dit": dit, "choix": [], "libre": True}
	ecrite = bool(r.get("libre"))
	if ecrite:
		x.dire(_b("…", 2500), "Je ne comprends pas tout.",
			   "Il y a des mots, on dirait qu'ils viennent de plus loin que le reste. Mais celle-là, personne ne te l'a donnée. Ça se voit. Elle ne tombe pas au même endroit que les autres.",
			   "Je la plie. Je la mets avec mes affaires.")
	else:
		x.dire(_b("Rien.", 2500), "Non. Pas « rien ». Tout à l'heure, le silence était dans la liste. Celui-là, tu l'as fait à la main.",
			   "Je plie la feuille quand même. On ne sait jamais, elle se remplira peut-être.")

	# 8. Ce que lui ne peut pas savoir
	x.dire("À mon tour d'en vouloir une vraie. Il y a des choses que je ne peux demander qu'à toi.",
		   "Quand tu n'es pas là, je n'attends pas. Je ferme les yeux, je les rouvre, et la lune a changé. Mon feu est froid et je n'ai pas faim.",
		   "Il se passe quoi, de ton côté ?")
	yield from x.demander([
		("« Une autre vie. »", "", _b("Longue ?", PAUSE_COURTE), "Non, laisse. Tu as l'air de l'aimer. C'est bien, d'avoir où aller."),
		("« Je pense à toi, parfois. »", "S", "Ça doit être ça, les fois où je me retourne sans raison."),
		("« Rien d'intéressant. »", "", ("Tu mens moins bien que Pasquino." if f["pasquino"] else "Tu mens mal.") + " C'est plutôt une qualité."),
	], RAPPELS["absence"])
	x.absence_dite = True
	if f["autre"]:
		nom = f["autre"]["prenom"]
		x.dire(f"Il y avait un livre qui n'était pas le mien. Même écriture. La même marque de doigt. {nom}. La dernière page dit : « {f['autre']['lieu']} », et puis plus rien.",
			   "Ses yeux sont fermés depuis combien de temps ?")
		yield from x.demander([
			("« Longtemps. »", "", "Va lui ouvrir. Un soir. Même pour rien, même pour faire trois pas."),
			("« J'y retournerai. »", "S", "Ne lui parle pas de moi. Ou si. Dis que quelqu'un a lu son livre jusqu'au bout."),
			("« C'est toi que j'ai choisi. »", "", f"Ce n'est pas une chose à me dire. {nom} a lu la même, peut-être."),
		])
	x.dire("Tu reviendras ?")
	yield from x.demander([
		("« Oui. »", "S", "D'accord. Je ne te demande pas quand."),
		("« Je ne peux pas te le promettre. »", "C",
		 ("Élise l'avait promis, elle." if f["elise"] else "On me l'a souvent promis, sur les quais.") + " J'aime mieux comme ça."),
		("« Un jour, je ne reviendrai plus. »", "T",
		 _b("Je sais. Je l'ai compris en refermant l'autre livre. Je m'en suis fait une idée. Je rouvrirai les yeux sur rien, et ce ne sera même pas long.", PAUSE_COURTE),
		 "Il faudra que quelqu'un l'ait raconté, d'ici là."),
		(RIEN, "G", "Tu ne veux pas mentir. Ça me va."),
	])

	# 9. Il décide
	x.section()
	x.dire("Bon. Je sais, maintenant. On ne peut pas désapprendre. J'ai essayé, dans l'escalier.",
		   "Il y a ce que je sais, et il y a ce que j'en fais. Et ça, je crois que je vais m'en occuper.",
		   "Tu veux dire quelque chose, avant ?")
	n = yield from x.demander([
		("« Raconte-le. Il faut qu'on sache. »", "TT"),
		("« Garde-le pour toi. »", "GG"),
		("« Cherche celui qui écrit. »", "CC"),
		("« Retourne auprès des tiens. »", "SS"),
		("« C'est à toi de voir. »", "", "… Personne ne m'avait encore laissé une phrase aussi courte."),
	])
	plaidee = "TGCS"[n] if n < 4 else None
	points = {k: v + x.points[k] for k, v in points_des_faits(f).items()}
	decision, seconde = decider(points, plaidee, f["baguette"])
	if plaidee:
		x.dire("J'allais dire pareil. Je préfère que ce soit moi qui le dise." if plaidee == decision
			   else "J'ai écouté. Jusqu'au bout, tu remarqueras. Et c'est non.")
	garder = ("Pas parce que c'est un secret. "
			  + ("Tu vois Marjolaine, au Coq, qui compte ses gouttes en remuant les lèvres ?" if f["elise"]
				 else "Tu vois le garçon d'écurie qui parle à ses chevaux ?")
			  + " Je ne vais pas aller lui dire que quelqu'un " + ("la" if f["elise"] else "le") + " regarde faire.")
	x.dire(*(p or garder for p in _FINS[decision]))
	# « Celle que tu as écrite » suppose qu'il a écrit.
	if seconde and not (seconde == "G" and not ecrite):
		x.dire(_SECONDES[seconde])

	# 10. La fin
	x.dire("Une dernière chose. Tu m'as fait faire beaucoup de choses sans me demander.", "Demande-moi.")
	yield from x.demander([
		("« On y va ? »", "", "On y va."),
		("« Tu veux bien continuer ? »", "", "Oui. Tu vois, ce n'était pas long à dire."),
		(RIEN, "", "… Tu apprendras."),
	])
	x.dire("Et ne me demande plus pourquoi je veux continuer. J'ai vu tous les livres. Le mien n'est pas fini.")
	yield {"dit": x.reste, "choix": [], "fin": DECISIONS[decision], "seconde": DECISIONS.get(seconde),
		   "absence_dite": True}


# ── Rejeu ───────────────────────────────────────────────────────────────────────

def _valide(etape, r) -> bool:
	if etape.get("fin"):
		return False
	if etape.get("libre"):
		return isinstance(r.get("libre"), bool)
	c = r.get("c")
	return isinstance(c, int) and not isinstance(c, bool) and 0 <= c < len(etape["choix"])


def rejouer(faits: dict, reponses: list) -> tuple:
	"""(étape courante, nombre de réponses reprises). Une réponse que la scène ne sait plus lire (texte
	retouché depuis) arrête le rejeu là : l'échange reprend à cette question."""
	scene = _scene(faits)
	etape, n = next(scene), 0
	for r in reponses or []:
		if not isinstance(r, dict) or not _valide(etape, r):
			break
		etape, n = scene.send(r), n + 1
	return etape, n


def ms_valide(ms):
	"""Temps de réponse mesuré par le client ; None = non mesuré (réglage, voix, silence)."""
	return ms if isinstance(ms, int) and not isinstance(ms, bool) and 0 <= ms < 86_400_000 else None


def repondre(blanc: dict, reponse: dict, maintenant: int) -> bool:
	"""Ajoute une réponse (mute sans sauver) ; False si elle ne répond pas à l'étape courante."""
	etape, n = rejouer(blanc["faits"], blanc.get("reponses"))
	if etape.get("libre"):
		r = {"libre": bool(reponse.get("libre"))}
	else:
		r = {"c": reponse.get("c"), "ms": ms_valide(reponse.get("ms")), "apres": ms_valide(reponse.get("apres"))}
	if not _valide(etape, r):
		return False
	blanc["reponses"] = (blanc.get("reponses") or [])[:n] + [r]
	blanc["at"] = maintenant
	return True


# ── L'absence en cours de route ─────────────────────────────────────────────────
ABSENCE_MIN_S = 60  # un rechargement de page n'est pas une absence


def retour(blanc: dict, etape: dict, maintenant: int) -> list:
	"""Ce qu'il dit à qui revient en cours d'échange, avant de reprendre sa réplique."""
	at = (blanc or {}).get("at")
	if not blanc or not blanc.get("reponses") or not isinstance(at, int) or maintenant - at < ABSENCE_MIN_S:
		return []
	s = maintenant - at
	lignes = ["Te revoilà. J'ai à peine cligné des yeux." if s < 3600
			  else "Tu n'étais plus là. Le blanc n'a pas bougé. Moi non plus." if s < 86400
			  else "Tu n'étais plus là. Longtemps, je crois. Ici, on ne voit pas la lune."]
	if etape.get("absence_dite"):
		lignes.append("Alors c'était comment, de ton côté ?")
	return [_b(x) for x in lignes]


def vue(etape: dict, n: int, prefixe=()) -> dict:
	"""Étape envoyée au client. `n` = nombre de réponses déjà données : un double clic se refuse."""
	dit = [{k: b[k] for k in ("t", "pause", "effet") if k in b} for b in [*prefixe, *etape["dit"]]]
	return {"n": n, "dit": dit, "choix": etape["choix"], "libre": bool(etape.get("libre")),
			"phrase_max": PHRASE_MAX, "fin": bool(etape.get("fin"))}

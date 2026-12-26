#!/usr/bin/env python
# dev/gen_images_magasins.py
# Images d'une cité, d'un seul tenant : PORTRAIT de chaque tenancier (§2), FAÇADE de chaque
# boutique (§1 bis) et de chaque auberge. Gabarits : docs/prompts_images.md. API BATCH de Gemini
# (−50 % du prix interactif, résultat sous 24 h).
#
#   python dev/gen_images_magasins.py preparer  --cite lieu:chartres [--sauf lieu:x,lieu:y]
#   python dev/gen_images_magasins.py preparer  --cite lieu:auxerre --lot jsons/caves_negoces_a_importer.json  → ses seules boutiques
#   python dev/gen_images_magasins.py avancer   --cite …  → l'étape suivante, quelle qu'elle soit (PAYANT)
#   python dev/gen_images_magasins.py essai     --cite … [--seulement …] [--limite N]  → interactif, essais/
#   python dev/gen_images_magasins.py soumettre | etat | recuperer --cite …
#   python dev/gen_images_magasins.py appliquer --cite lieu:a,lieu:b,… → UN SEUL jsons/images_magasins_a_importer.json (une cité : …_<cite>_…)
#
# DEUX lots, enchaînés : la façade joint le portrait de SON tenancier, avant le prompt (« image 1 »),
# il faut donc que ce portrait existe. Chaque soumission envoie tout ce qui est faisable À CE
# MOMENT (`requetes_faisables`) : lot 1 = portraits + auberges (sans tenancier) ; `recuperer`
# réécrit alors requetes.jsonl avec le lot 2 = façades des boutiques. `avancer`, rejoué jusqu'à
# « terminé », soumet / suit / récupère / resoumet sans qu'on ait à savoir où on en est.
# Une requête échouée ou une image rejetée repart dans le lot suivant.
#
# Repli local gratuit : `generer [--essai]` (ComfyUI + FLUX.2 Klein, façades seulement, une fois
# les portraits récupérés). `generer` exige le serveur ComfyUI lancé par
# C:\ComfyUI_windows_portable\run_telluris.bat : `--bf16-text-enc` (l'encodeur Qwen3 déborde en
# fp16 → NaN, image de bruit), `--fp32-vae`, `--disable-smart-memory` (tout déchargé après chaque image).
# Tout l'état vit dans dev/batch/<cite>/images/manifeste.json, sauvé après CHAQUE image : une
# interruption ne perd rien, le rejeu reprend où il s'était arrêté. (Rhemi a été fait avant la
# fusion : dev/batch/rhemi/manifeste.json + magasins/, archives d'un autre format.)
#
# ⚠️ Aucun NOM dans un prompt, ni boutique ni tenancier, ni « Telluris » : le modèle le peint en
# enseigne ou en signature.
# ⚠️ Le portrait montre le tenancier face à nous, qui vend ; la façade le montre AU TRAVAIL
# (consigne de l'auteur, 09/10). Les traits tirés pour le portrait sont REDITS dans la façade.
# ⚠️ Aucune image existante n'est écrasée : prochain `…NN` libre (`nom_libre`). Format natif du
# modèle (Flash Lite → .jpg).
# ⚠️ `appliquer` relit le dump le plus récent et ne change QUE `pnj[0].portrait` et `image`
# (import = PUT complet, CLAUDE.md §11).
# La clé GEMINI_API_KEY est lue dans l'environnement (ou le registre Windows), jamais affichée.

import argparse
import base64
import io
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOSSIER_PNJ = os.path.join(RACINE, "templates", "resources", "pnj")
DOSSIER_TOWNS = os.path.join(RACINE, "templates", "resources", "towns")
API = "https://generativelanguage.googleapis.com"
MODELE_GEMINI = "gemini-3.1-flash-lite-image"
RATIO = "16:9"

# Coût réellement observé le 08/10/2026 : 0,16 € pour 4 portraits interactifs → ~0,04 €
# l'image ; le batch en coûte la moitié.
EUR_PAR_IMAGE_INTERACTIF = 0.04
REMISE_BATCH = 0.5

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lignees  # noqa: E402
PORTRAIT_GENERIQUE = re.compile(rf"^marchand_({lignees.MOTIF})_([mf])_")

# Cités dont le doc `lieu:*` n'a pas de label.
NOMS_CITES = {"lieu:rhemi": "Reims"}


# ══ Portrait du tenancier (§2, en français) ═══════════════════════════════════════

# Lignée : repère reconnaissable, jamais une règle de corps (docs/prompts_images.md §2).
LIGNEES = {
	"nain": ("Une naine", "Un nain",
			 "nettement plus petit{e} qu'un humain — un humain se tient au même plan, et {il} lui arrive à peine à la taille —, tête et mains grandes pour sa taille{imberbe}"),
	"hobbit": ("Une hobbit", "Un hobbit",
			   "de toute petite taille d'adulte, pieds nus — un humain au même plan le{a} dépasse de deux têtes"),
	"elfe": ("Une elfe", "Un elfe", "aux oreilles longues et pointues"),
	# Jamais vert (consigne de l'auteur, 09/10).
	"ogre": ("Une ogresse", "Un ogre",
			 "bien plus grand{e} et massi{ve} qu'un humain, peau épaisse au teint humain, jamais verte ni gris-vert, parfois de petits crocs pointant de la lèvre inférieure — un humain au même plan lui arrive à la poitrine"),
	"humain": ("Une humaine", "Un humain", ""),
	# Visage HUMAIN pour les deux (revue du 19/12 : têtes de chat, diables rouges) ; mêmes mots que les nuits.
	"felin": ("Une Féline", "Un Félin",
			  "au corps et au visage entièrement humains — nez, bouche et peau humains, sans fourrure ni museau —, aux "
			  "oreilles de chat pointues posées haut sur le crâne, à la longue queue de chat et aux yeux félins"),
	"oni": ("Une Oni", "Un Oni",
			"au visage entièrement humain, aux traits ordinaires et à l'expression naturelle, au teint humain à peine "
			"bleuté ou grisé, avec deux cornes nettes sur le front — ni diable, ni démon, ni ogre"),
}
# Lot de Lutecia (10/10) : des tenanciers trop vieux par défaut (consigne de l'auteur) — huit âges
# ADULTES, la vieillesse n'en est plus qu'un ; plus de « très âgé » ni de « voûté », un seul gris.
AGES = ["d'une vingtaine d'années", "jeune adulte", "d'une trentaine d'années", "dans la force de l'âge",
		"d'une quarantaine d'années", "d'âge mûr", "grisonnant{e}, la cinquantaine", "âgé{e}"]
CORPS = ["maigre", "sec{he}", "de corpulence ordinaire", "solide", "fort{e}", "bedonnant{e}",
		 "élancé{e}", "trapu{e}"]
ALLURES = ["le regard vif", "l'air bourru", "le sourire facile", "l'œil méfiant", "l'air las mais aimable",
		   "le regard franc", "l'air rusé"]
CHEVEUX = ["aux cheveux noirs", "aux cheveux châtains", "aux cheveux roux", "aux cheveux blonds",
		   "aux cheveux gris", "aux cheveux bouclés", "au crâne rasé", "aux cheveux tressés",
		   "aux cheveux courts"]

# Métier : (qui il est, objet présenté, tenue, décor) — 10 VARIANTES par métier dans
# dev/gabarits_metiers.py (consigne de l'auteur, 10/10). `METIERS` garde la forme d'avant (1re
# variante) pour les appelants qui ne lisent que « qui » ou les clés.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils import images_relais  # noqa: E402
from gabarits_metiers import (  # noqa: E402
	BATIMENT_GRANDE_MAISON, FACADE as FACADE_VARIANTES, PORTRAIT as PORTRAIT_VARIANTES)
from dumps import dernier_dump as _dump_le_plus_recent  # noqa: E402

METIERS = {cat: (qui, *variantes[0]) for cat, (qui, variantes) in PORTRAIT_VARIANTES.items()}
NB_VARIANTES = 10


# Variante IMPOSÉE quand l'enseigne dit déjà la marchandise (grands ateliers de Reykjavik, 11/12) :
# le tirage donnait de la tabletterie d'os aux « Grands Volants » et de simples arcs aux Ulfheðnar.
VARIANTE_PAR_LIEU = {
	"lieu:le_cuir_des_dragons_tombes_de_l_esja": 0,          # grandes peaux écailleuses
	"lieu:l_arsenal_des_ulfhednar_d_arnarholl": 7,           # équipement des chasseurs en peau de loup
	"lieu:le_vadmal_et_l_eider_des_laveuses": 3,             # vadmal et duvet d'eider
	"lieu:le_cabinet_des_grands_volants_de_l_etang": 0,      # crânes et ailes de bêtes volantes
}


def variante_de(lid):
	"""PURE. Indice de variante de métier d'un lieu : `VARIANTE_PAR_LIEU`, sinon graine propre au
	lieu, stable d'un rejeu à l'autre."""
	if lid in VARIANTE_PAR_LIEU:
		return VARIANTE_PAR_LIEU[lid]
	return zlib.crc32(("variante|" + str(lid)).encode()) % NB_VARIANTES

# Style d'Auxerre (§0.1), préféré par l'auteur au photoréaliste du lot de Rhemi (09/10) : même
# rendu que les façades, où ce portrait part en référence.
STYLE_FR = ("Illustration de fantasy médiévale semi-réaliste, dans le style d'un RPG narratif 2D haut de "
			"gamme : peinture numérique détaillée, lumière naturelle chaude, palette chaude et terreuse "
			"relevée de touches de couleurs vives, proportions crédibles ; pas une photographie. Image "
			"entièrement dépourvue d'écriture : aucun nom, aucune lettre, aucune signature, aucun "
			"monogramme, aucun filigrane, aucune enseigne lisible. Bouteilles, bocaux, pots, tonneaux, "
			# Lot des caves (10/10) : « Moutarde d'Auxerre » sur un bocal, étiquettes de bouteilles.
			"caisses et papiers ne portent aucune étiquette écrite ; aucun écriteau, aucune pancarte ni "
			"aucun panneau au mur ou au-dessus d'une porte.")
# §0.2 (phrase de l'auteur, telle quelle) + la variété de la foule d'Auxerre : sans elle, des
# figurants identiques (lot de Rhemi, 09/10). Ogres jamais verts. Répartition ÉGALE entre les cinq
# Lignées (consigne de l'auteur, 10/10) : avec un tenancier humain, le modèle peuplait la rue d'humains.
# Félins et Oni : minorité visible, après les cinq (Auteur, 11/12/2026).
FOULE_FR = ("Des ogres, des nains, des hobbits, des elfes et des humains vaquent à leur occupation, "
			"en proportions égales : à peu près autant d'ogres que de nains, de hobbits, d'elfes et "
			"d'humains, bien mêlés — les humains ne sont pas plus nombreux que les autres, même si le "
			"tenancier est humain. Chacun est différent par l'âge, la carrure, les cheveux et la tenue : "
			"elfes bruns, roux, noirs, argentés ou blonds, en robe, cape de voyage ou cuir ; nains barbus, "
			"naines imberbes aux cheveux tressés, en armure, tablier ou habit de marchand ; hobbits ronds ou "
			"fluets, jeunes ou ridés, en gilets colorés ; ogres aux teints humains, burinés, rougeauds ou "
			"hâlés, jamais verts ni gris-vert — ce ne sont ni des orcs ni des trolls ; certains ont de petits "
			"crocs pointant de la lèvre inférieure ; humains de toutes origines, aventuriers, gardes, marchands, pèlerins. Tout le monde, "
			"elfes compris, a un teint de peau humain naturel. Parmi eux passent aussi quelques Félins, aux "
			"oreilles et à la queue de chat, aux yeux félins, au visage humain sans fourrure ni museau, et quelques Oni, "
			"des personnes au visage humain ordinaire avec des cornes sur le front, au teint parfois à peine bleuté "
			"ou grisé, jamais des diables ; ils sont bien moins nombreux que les autres.")


# Créativité laissée au modèle (consigne de l'auteur, 10/10) : les exemples du métier ne sont pas
# une tenue de rigueur, sinon deux tenanciers du même métier se ressemblent trait pour trait.
LIBERTE_FR = ("Compose librement le cadrage, la lumière, la posture, les accessoires et les couleurs : "
			  "ce tenancier doit avoir une allure qui n'appartient qu'à lui, jamais une tenue type du métier.")
LIBERTE = ("Compose the framing, light, colors and details freely: this shop should have a character of "
		   "its own, never a stock look shared by every shop of the trade.")


# Taille de chaque Lignée en fraction d'un humain (repères du §2 : un nain arrive à la taille d'un
# humain, un hobbit est dépassé de deux têtes, un ogre fait une tête et demie de plus).
TAILLES = {"humain": 1.0, "elfe": 1.05, "nain": 0.6, "hobbit": 0.5, "ogre": 1.6, "felin": 1.0, "oni": 1.0}
CLIENTS = {"humain": "un client humain", "elfe": "un client elfe", "nain": "un client nain",
		   "hobbit": "un client hobbit", "ogre": "un client ogre au teint humain, jamais vert",
		   "felin": "un client félin aux oreilles et à la queue de chat, au visage humain",
		   "oni": "un client oni aux deux cornes sur le front, au visage humain"}


def _fois(x):
	return f"{x:.1f}".replace(".", ",")


def client_de(lid):
	"""PURE. Lignée du client posté à côté d'un petit tenancier : graine propre au lieu,
	Félins et Oni minoritaires."""
	return lignees.tirer(random.Random(zlib.crc32(("client|" + str(lid)).encode())))


def comparatif_client(race, client, f):
	"""PURE. Phrase d'échelle CONCRÈTE (consigne de l'auteur, 10/10 : hobbit peint à taille humaine) :
	un client de lignée `client` debout à côté du tenancier, les deux tailles en fois celle d'un
	humain, puis le repère visible (où arrive la tête du plus petit)."""
	t, c = TAILLES.get(race, 1.0), TAILLES.get(client, 1.0)
	pres, qui = ("d'elle", "la tenancière") if f else ("de lui", "le tenancier")
	debut = (f"Juste à côté {pres}, debout au comptoir, se tient {CLIENTS[client]} : {qui} mesure "
			 f"environ {_fois(t)} fois la taille d'un humain, le client environ {_fois(c)} fois")
	if abs(t - c) < 0.05:
		return debut + " — ils sont donc exactement de la même taille. "
	de_qui = "de la tenancière" if f else "du tenancier"
	petit, grand, r = (de_qui, "du client", t / c) if t < c else ("du client", de_qui, c / t)
	repere = ("à mi-cuisse" if r <= 0.35 else "à la ceinture" if r <= 0.6 else
			  "à la poitrine" if r <= 0.85 else "aux épaules")
	return debut + f" : la tête {petit} arrive {repere} {grand}, pas plus haut. "


def _accord(texte, f):
	return (texte.replace("{e}", "e" if f else "").replace("{he}", "he" if f else "")
			.replace("{ve}", "ve" if f else "f").replace("{il}", "elle" if f else "il")
			.replace("{a}", "a" if f else "")
			# Les naines n'ont JAMAIS de barbe (consigne de l'auteur, 10/10).
			.replace("{imberbe}", ", visage parfaitement imberbe, sans aucune barbe" if f else ""))


def tirage_tenancier(rng):
	"""PURE. Traits d'un tenancier, gabarits français NON accordés : [âge, corps, cheveux, allure].
	Servent au portrait ET, traduits (`traits_en`), à la façade — c'est la même personne."""
	return [rng.choice(AGES), rng.choice(CORPS), rng.choice(CHEVEUX), rng.choice(ALLURES)]


TENUE_FR = "Tenue de travail usée et crédible"


def prompt_tenancier(race, sexe, categorie, cite_nom, tirage, variante=0, client=None, gabarit=None, visage=None):
	"""PURE. Prompt du gabarit §2 pour un tenancier (aucun nom propre) ; `variante` choisit
	l'exemple d'objet, de tenue et de décor du métier. `gabarit` (écrit pour CE lieu) les remplace ;
	`visage` : ton de la tenue et du lieu, propre au quartier."""
	f = sexe == "F"
	une_f, un_m, marqueur = LIGNEES.get(race, LIGNEES["humain"])
	if gabarit:
		qui, objet, tenue, decor = (gabarit[k] for k in ("qui", "objet", "tenue", "decor"))
	else:
		qui, variantes = PORTRAIT_VARIANTES[categorie]
		objet, tenue, decor = variantes[variante % len(variantes)]
	visage = visage or {}
	corps = ", ".join(_accord(t, f) for t in tirage)
	il = "Elle" if f else "Il"
	sujet = (une_f if f else un_m) + (f" {corps}" if corps else "") + (f", {_accord(marqueur, f)}" if marqueur else "")
	# Lot de Lutecia (10/10) : des tenanciers trop vieux, SURTOUT les humains — sans repère de lignée,
	# le modèle les vieillit (consigne de l'auteur). L'âge tiré est donc redit, en interdiction.
	age = (f"Son âge — {_accord(tirage[0], f)} — doit se lire clairement : ne le vieillis pas, aucune "
		   f"ride ni aucun cheveu blanc que cet âge ne justifie pas. ") if tirage else ""
	# Lot de Chartres (10/10) : hobbit et naine peints à taille humaine DANS leur boutique — le seul
	# repère « un humain au même plan » ne suffit pas sans humain à côté (pendant de la façade).
	echelle = ""
	if race in ("hobbit", "nain"):
		echelle = (f"Garde sa petite taille dans la boutique : le comptoir lui arrive à la poitrine, le "
				   f"mobilier et les outils sont faits pour des humains et paraissent grands à côté "
				   f"{"d'elle" if f else "de lui"}, et tout humain présent {'la' if f else 'le'} dépasse nettement. "
				   f"{il} n'a PAS une taille humaine : debout, {il.lower()} n'arrive qu'à la hauteur d'un "
				   f"enfant humain de {'dix' if race == 'nain' else 'huit'} ans. ")
		if client in TAILLES:
			echelle += comparatif_client(race, client, f)
	return (f"Portrait illustré d'un personnage de fantasy médiévale, format paysage large. "
			# Pas de « Telluris » : le mot finissait peint en enseigne (essai des façades, 08/10).
			# Ni le nom de la cité : « Caves de Reims » et « LUTECIA TRADE CO. » peints en écriteau (lot des
			# caves, 10/10) — `cite_nom` reste dans la signature pour les appelants.
			f"{sujet}. {age}{il} {qui} dans une cité fortifiée d'un monde médiéval fantastique. "
			# Lot de Lutecia (10/10) : des tenanciers peints au milieu de la rue (consigne de l'auteur).
			f"La scène se passe À L'INTÉRIEUR de sa boutique, jamais dans la rue : {il.lower()} se tient "
			f"derrière son comptoir, légèrement décalé{'e' if f else ''} du centre, et regarde droit vers le "
			f"spectateur avec l'assurance d'un{'e' if f else ''} commerçant{'e' if f else ''} ; "
			f"{il.lower()} lui présente un produit de son métier — {objet}, par exemple, ou tout autre qui "
			f"te paraît plus parlant. {echelle}{visage.get('tenue_fr', TENUE_FR)}, à inventer : on pourrait y voir "
			f"{tenue}, mais rien n'est imposé. Tout autour, l'intérieur de la boutique, par exemple : {decor}. "
			f"{visage.get('ambiance_fr', '')}{LIBERTE_FR} "
			f"La rue n'apparaît qu'au fond, petite, à travers la porte ou la vitrine. "
			f"{FOULE_FR} {STYLE_FR}")


# ══ Façade de boutique ou d'auberge (§1 bis, en anglais) ═══════════════════════════

# Métier : (boutique, marchandises exposées), 10 variantes de marchandises (dev/gabarits_metiers.py).
# Mêmes catégories que `METIERS` (verrouillé par test).
METIERS_EN = {cat: (boutique, variantes[0]) for cat, (boutique, variantes) in FACADE_VARIANTES.items()}

# Toponymes d'enseigne → décor de la rue (`{precision_lieu}` + `{repere_cite}` du §1). Clés =
# `TOPONYMES_PAR_LIEU[cite]` (verrouillé par test). Repères réels, aucun symbole religieux.
QUARTIERS_EN = {
	"lieu:rhemi": {
		"du Sacre": "on the square in front of the great gothic cathedral of Reims, its towers rising behind",
		"de la Vesle": "on a quay along the river Vesle, water and a stone bridge nearby",
		"des Coteaux": "on a sloping street of Reims, vineyard hills visible in the distance beyond the ramparts",
		"de la Porte de Mars": ("beside the Porte de Mars, an ancient Roman triumphal arch: three round "
								"classical arches with carved columns, Roman and not gothic"),
		"du Chapitre": "in a narrow lane of old canons' houses at the foot of the gothic cathedral of Reims",
		"des Crayères": "near the entrances of chalk cellars dug into white chalk",
		"du Vieux Cloître": "beside the arcades of an old romanesque cloister",
	},
	"lieu:lutecia": {
		"de la Seine": "on a quay along the river Seine, barges moored at the bank and a stone bridge nearby",
		"du Parvis": ("on the wide square in front of the great gothic cathedral of Notre-Dame on its island, "
					  "its two square towers rising behind"),
		"des Halles": "beside the great covered market halls, crowded with stalls, carts and porters",
		"de la Cité": "in a narrow lane of the island in the middle of the Seine, tall timber-framed houses packed close",
		"du Petit-Pont": "at the foot of a short stone bridge lined with houses, crossing an arm of the Seine",
		"des Écoles": "in a steep street of the schools quarter on the left bank, scholars in long robes carrying books",
		"de la Grève": "on a sloping riverside square of sand and gravel, boats unloading wood and grain on the bank",
		"du Palais": "beside the royal palace on the island, its round towers with pointed roofs rising behind",
		"des Faubourgs": "in a street just outside the city ramparts, gardens and orchards between the houses",
		"de la Montagne": "on a steep hill street climbing above the left bank, old stone walls at the top",
	},
	"lieu:chartres": {
		"de la Porte Guillaume": ("beside the Porte Guillaume, a fortified city gate flanked by two round "
								  "towers, its bridge crossing the river Eure"),
		"de l'Eure": "on a quay along the river Eure, wash-houses and small wooden footbridges over the water",
		"de la Basse-Ville": ("in a steep lane of the lower town, stone stairways climbing toward the "
							  "great cathedral of Chartres on its hill"),
		"du Cloître": ("in the close at the foot of the great gothic cathedral of Chartres, its two "
					   "mismatched spires, one plain and one ornate, rising behind"),
		"du Tertre": "on a steep stepped street running down the hillside, roofs of the lower town below",
		"de Saint-André": "beside a large old romanesque church on the bank of the river Eure",
		"du Pont Bouju": "beside an old stone bridge with low arches over the river Eure",
		"des Épars": "on a wide market square at the edge of the town, near the ramparts",
	},
	"lieu:auxerre": {
		"du Rempart": "in a street running along the inner side of the town ramparts, a round tower nearby",
		"de l'Yonne": ("on a quay along the river Yonne, the town climbing the hillside behind, "
					   "crowned by a great gothic cathedral"),
		"de Sainte-Colombe": "in a quiet lane of old stone houses near a small romanesque chapel",
		"du Pont": "at the foot of an old stone bridge with low arches crossing the river Yonne",
		"de Saint-Germain": "beside the high walls and bell tower of an old romanesque abbey above the river",
		"du Vieux Quai": "on an old wharf of the Yonne, barrels and timber unloaded from river boats",
		"de la Tour de l'Horloge": ("beside a tall old gate tower with a large ornate clock face, "
									"the street passing under its arch"),
		"des Fossés": "on a street following the old filled-in moat at the foot of the ramparts",
		"du Faubourg": "in a street just outside the town walls, vineyards on the slopes beyond the houses",
	},
	# Orléans (11/11/2026) : toponymes des enseignes de dev/gen_orleans_magasins.py — lore
	# docs/lore/cites/20261111_histoire_d_orleans.md (Martroi et halage retenus par l'auteur).
	"lieu:orleans": {
		"du Martroi": "on the Martroi, the great central market square of Orléans, busy with carts and stalls",
		"du Châtelet": ("near the Châtelet, the old fortified harbour of the right bank of the wide sandy river "
						"Loire, warehouses and moored flat-bottomed barges"),
		"de la Porte Bannier": "beside the northern city gate, a fortified gate with round towers on the road to the wheat plains",
		"de la Porte de Bourgogne": "beside the eastern city gate, a fortified gate flanked by two round towers, laden carts passing",
		"de Bourgogne": "in a street near the eastern city gate, laden carts of cloth bales passing",
		"de la Loire": "on a quay along the wide sandy river Loire, sandbanks and flat-bottomed barges with square sails",
		"des Quais": "on the busy river quays of the Loire, barrels, salt sacks and timber unloaded from barges",
		"du Halage": ("by the towpath along the Loire, draught horses and haulers towing a barge upstream "
					  "with long ropes"),
		"de Halage": "by the towpath along the Loire, draught horses in harness resting near the bank",
		"du Vieux Pont": "at the foot of the old stone bridge with many arches crossing the wide river Loire, houses on its piers",
		"des Turcies": "on a street running along the top of a long earthen levee holding back the Loire, willows below",
		"de Sainte-Croix": ("near the great gothic cathedral of Sainte-Croix with its two openwork square towers, "
							"enclosed by a low fortified wall"),
		"des Tourelles": ("near the southern end of the old bridge, a small square fort with two round towers "
						  "standing in the river"),
		"des Grèves": "on a riverside of sand and gravel banks of the Loire, herons and reeds",
		"de Genabum": "in an old lane of the oldest quarter by the river, low ancient stone houses",
		"des Gabarres": "on a quay where flat-bottomed river barges with square sails are loaded and unloaded",
		"des Gabarriers": "near the boatyards on the Loire, river barges being built on the bank",
	},
	# Carte towns/reykjavík_capital.webp : port au nord, étang à l'est, la tour au centre, l'Esja en face.
	"lieu:reykjavik": {
		"de la Baie": ("on the waterfront of a wide northern bay, fishing boats and longships drawn up on black "
					   "volcanic shingle, snow-capped mountains across the grey water"),
		"des Fumées": ("in a lane where plumes of white steam rise from hot vents between the houses, the air "
					   "hazy and warm, wet black cobbles"),
		"du Port": ("by the harbour, wooden jetties, stacked barrels of salt fish, wooden racks hung with drying "
					"cod, moored longships"),
		"de l'Étang": ("beside the town pond, calm grey water with eider ducks and swans, the houses reflected in "
					   "it"),
		"des Sources": ("near the steaming hot pools where townsfolk bathe and wash, stone-edged basins wreathed in "
						"vapour"),
		"de la Tour": ("on the hill at the foot of the great watchtower of the city, a very tall stepped spire of "
					   "grey basalt columns rising above the roofs, with no religious symbol"),
		"d'Arnarhóll": "at the foot of a grassy green knoll overlooking the harbour, eagles circling above",
		"d'Örfirisey": ("on the small island of the outer harbour joined to the town by a causeway, fish sheds "
						"and boathouses"),
		"de l'Esja": ("in a street on the edge of the town facing the bay, the long flat-topped mountain across "
					  "the water filling the background"),
		"des Laveuses": ("on the road leading out to the hot springs, townsfolk carrying baskets of laundry, a "
						 "plume of steam at the end of the street"),
	},
	# Carte towns/nidaros_city01.webp : fjord au nord, la rivière en boucle, la nef de pierre au sud, Hlaðir à l'est.
	"lieu:nidaros": {
		"de Skipakrók": ("by the harbour of a deep fjord, longships moored at wooden jetties, a great unfinished "
						 "longship hull on its slipway nearby"),
		"d'Eyrar": "near a grassy point at the river mouth, a ring of standing stones overlooking the fjord",
		"de Hlaðir": "outside the town near a wooden palisade surrounding a jarl's great hall, fields and moored boats",
		"du Kaupang": "on the main market street, stalls of furs, whetstones, antler combs and dried fish",
		"de la Nið": "on the bank of a cold clear river, salmon nets drying and a wooden bridge nearby",
		"de Nidarhólmr": "on the shore facing a small rocky island in the middle of the fjord",
		"de la Nef": ("at the foot of a tall nave of grey stone, the only stone building of the town, with no religious "
					  "symbol"),
	},
}

# Architecture d'une cité dont les maisons ne sont PAS de pierre et colombages (Auteur, 05/12 : façades
# islandaises à Reykjavik). Cité absente ⇒ `ARCHITECTURE_DEFAUT`, le gabarit d'avant mot pour mot.
ARCHITECTURE_DEFAUT = {
	"maison": "built of stone and timber framing",
	"mur": "stone and timber",
	"auberge": "a tall stone and timber-framed building with bare facade beams",
	"style": "Every building is medieval, stone and timber-framed; nothing modern.",
	"local": "",
}
ARCHITECTURE_EN = {
	"lieu:reykjavik": {
		"maison": ("built of dark grey basalt stone and black tarred timber, with carved wooden gable boards "
				   "and a steep roof covered with thick green turf"),
		"mur": "dark basalt stone and black tarred timber",
		"auberge": ("a long, tall building of dark basalt stone and black tarred timber with a steep roof of "
					"thick green turf, carved gable boards and bare facade beams"),
		"style": ("Every building is medieval and northern: dark basalt stone, black tarred timber and steep "
				  "roofs of thick green turf; no timber framing with white plaster, no roof tiles; nothing modern."),
		"local": ("Like every house of this northern city, it is built of dark basalt stone and black tarred "
				  "timber under steep roofs of thick green turf. "),
		# Mêmes libellés que `ETATS_MAISON` (le filtre des états dépréciatifs les lit).
		"etats": [
			("neuve", "The house is recent and well kept: freshly tarred black timbers, a new roof of bright green turf."),
			("vieille", "The house is old and weathered: worn steps, sagging gables, the turf roof shaggy with long grass."),
			("fleurie", "Wildflowers bloom in the turf roof and along the foot of the wall."),
			("lierre", "Grey and orange lichen covers the basalt of a whole side of the facade."),
			("travaux", "The roof is being re-turfed: a ladder against the wall, squares of fresh turf stacked by "
						"the door, planks waiting."),
			("prospère", "The house looks prosperous: gable boards carved with intertwined beasts and painted, "
						 "a polished brass door knocker."),
			("modeste", "The house is modest and patched: mended shutters, a plank nailed over a crack, the turf "
						"roof patched in places."),
		],
	},
}


# Cité à plusieurs VISAGES (Auteur, 25/12 : Rome sainte, ivre, du peuple) : chaque toponyme en porte un, qui
# prime sur l'architecture de la cité (dev/gabarits_rome.py). Cité absente ⇒ un seul visage, rien ne change.
from gabarits_rome import (  # noqa: E402
	CITE as ROME, GABARITS as GABARITS_LIEU, QUARTIERS as QUARTIERS_ROME, VISAGES as VISAGES_ROME)
QUARTIERS_EN[ROME] = {t: decor for t, (_, decor) in QUARTIERS_ROME.items()}
VISAGES = {ROME: VISAGES_ROME}
VISAGE_DU_QUARTIER = {ROME: {t: v for t, (v, _) in QUARTIERS_ROME.items()}}


def visage_de(cite, quartier):
	"""PURE. Le bloc du visage que porte ce quartier, {} pour une cité d'un seul tenant."""
	return VISAGES.get(cite, {}).get(VISAGE_DU_QUARTIER.get(cite, {}).get(quartier), {})


def architecture(cite, quartier=None):
	"""PURE. Bloc d'architecture de `cite` (repli : le gabarit pierre et colombages), visage du quartier compris."""
	return {**ARCHITECTURE_DEFAUT, **ARCHITECTURE_EN.get(cite, {}), **visage_de(cite, quartier)}


def style_en(cite, quartier=None):
	"""PURE. `STYLE` dont la phrase d'architecture suit la cité."""
	return STYLE.replace(ARCHITECTURE_DEFAUT["style"], architecture(cite, quartier)["style"])

# Lignée : (homme, femme, repère d'échelle) — repère reconnaissable, jamais une règle de corps.
LIGNEES_EN = {
	# Échelle VISIBLE : en photoréaliste, « plus petit » seul ne suffit pas (essai du 09/10 : un
	# nain rendu en humain trapu) — on le compare aux humains qui passent.
	"nain": ("a dwarf man", "a dwarf woman", "so short that the head only reaches the waist of the humans walking past, large head and hands for the size"),
	"hobbit": ("a halfling man", "a halfling woman", "a grown adult with an adult face, barely reaching the hips of the humans around, barefoot with large hairy feet"),
	"elfe": ("an elf man", "an elf woman", "ears only slightly elongated to a subtle point"),
	"ogre": ("an ogre man", "an ogress woman", "towering head and shoulders above the humans around, massive, thick skin of an ordinary fair, rosy or tanned human tone, dressed in work clothes"),
	"humain": ("a human man", "a human woman", ""),
	"felin": ("a cat-folk man", "a cat-folk woman", "a fully human face and body with human skin, no fur and no muzzle, pointed cat ears high on the head, a long cat tail and feline eyes"),
	"oni": ("an oni man", "an oni woman", "a fully human ordinary face with a natural expression, human skin with a barely bluish or greyish tint, two clear horns on the forehead, not a devil nor a demon nor an ogre"),
}

# Traduction des gabarits de `tirage_tenancier` (NON accordés : la façade est en anglais).
TRAITS_EN = {
	"jeune": "young",
	"dans la force de l'âge": "in the prime of life",
	"d'âge mûr": "middle-aged",
	"âgé{e}": "old",
	"très âgé{e}": "very old",
	"d'une vingtaine d'années": "in their twenties",
	"jeune adulte": "young adult",
	"d'une trentaine d'années": "in their thirties",
	"d'une quarantaine d'années": "in their forties",
	"grisonnant{e}, la cinquantaine": "greying, about fifty",
	"élancé{e}": "slender",
	"trapu{e}": "stocky",
	"aux cheveux bouclés": "curly hair",
	"aux cheveux courts": "short hair",
	"maigre": "skinny",
	"sec{he}": "wiry",
	"de corpulence ordinaire": "of average build",
	"solide": "sturdy",
	"fort{e}": "strong",
	"bedonnant{e}": "pot-bellied",
	"voûté{e}": "stooped",
	"aux cheveux noirs": "black hair",
	"aux cheveux châtains": "brown hair",
	"aux cheveux roux": "red hair",
	"aux cheveux blonds": "blond hair",
	"aux cheveux gris": "grey hair",
	"aux cheveux blancs": "white hair",
	"au crâne rasé": "shaved head",
	"aux cheveux tressés": "braided hair",
	"le regard vif": "sharp eyes",
	"l'air bourru": "gruff look",
	"le sourire facile": "easy smile",
	"l'œil méfiant": "wary eyes",
	"l'air las mais aimable": "tired but kindly look",
	"le regard franc": "frank gaze",
	"l'air rusé": "cunning look",
}

# §0.2 et §0.1 traduits ; la consigne « aucun texte » DOIT être ici (pas de prompt négatif).
# Chaque lignée avec un trait VISIBLE : la phrase nue ne donnait que des humains.
# Essai du 09/10 : « long pointed ears » → des oreilles en cornes ; « tiny halflings » → un bambin.
# Lot de Rhemi (09/10) : « as in the Lord of the Rings films » → costumes de film en série (hobbits
# tous en gilet vert, elfes tous blonds, ogres tous chauves torse nu). L'auteur préfère la foule
# d'Auxerre : chaque passant DIFFÉRENT — d'où les variations explicites par lignée.
# Répartition ÉGALE entre les cinq Lignées (consigne de l'auteur, 10/10) — cf. FOULE_FR.
# Combien de monde : `animation_rue` (consigne de l'auteur, 11/11 : « toujours un nombre important
# de personnes ») — FOULE ne dit plus que QUI passe, jamais combien.
FOULE = ("The people in the street are ogres, dwarves, halflings, elves and humans going about their business, "
		 "in EQUAL numbers: roughly as many ogres as dwarves, halflings, elves and humans, "
		 "evenly mixed — humans are no more numerous than any other people, even when the shopkeeper is "
		 "human. Every passer-by is different in age, build, hair and outfit, never the same costume "
		 "twice: elves with fine faces and slightly pointed ears, with dark, auburn, black, silver or fair "
		 "hair, in rich robes, travel cloaks or elegant leather armor; dwarves only waist-high to the "
		 "humans, the men with red, black, grey or white beards, the women always beardless with braided "
		 "hair, in plate armor, smith's aprons or merchant clothes; halflings the height of a human child "
		 "but grown adults with adult faces, plump or slim, young or wrinkled, barefoot with curly hair, in "
		 "colorful waistcoats and skirts; "
		 # Jamais verts (consigne de l'auteur, 09/10), dit en POSITIF : nommer la couleur interdite la faisait peindre
		 # (constat du 23/12, revu à Rome le 25/12).
		 "huge ogres, massive people with human faces and the very same skin as the humans — fair, rosy, tanned or "
		 "dark brown —, some with small tusks jutting up from the lower lip, in tunics, furs "
		 "or armor, towering over the crowd; humans of every origin: adventurers, guards, merchants, "
		 "pilgrims, peasants. Everyone, elves included, has a natural human skin tone. Everyone wears "
		 "medieval clothing; nothing modern. A few cat-folk also pass by — human in every way, face included, "
		 "no fur and no muzzle, but for cat ears, a cat tail and feline eyes — and a few oni, ordinary people with "
		 "human faces and one or more horns on the forehead, skin sometimes barely bluish or greyish, never "
		 "devils; they are far fewer than the others.")

# Animation de la rue, tirée par lieu (consigne de l'auteur, 11/11 : les façades se ressemblent, la
# rue est TOUJOURS bondée). Poids : les rues calmes l'emportent, la cohue devient l'exception.
ANIMATIONS_RUE = [
	(2, "presque déserte", "The street is almost empty at this hour: only two or three people in the whole "
						   "image besides the shopkeeper, wide stretches of bare cobblestones, a cat or a few "
						   "pigeons. The few people present still belong to different peoples."),
	(3, "calme", "The street is quiet: five or six passers-by at most, spaced well apart, someone lingering "
				 "or chatting, plenty of empty pavement between them."),
	(3, "passante", "Moderate traffic: about a dozen people, walking past in ones and twos or in a small group, "
					"the pavement clearly visible between them; nobody crowds the shop window."),
	(2, "animée", "A busy street with a steady flow of passers-by heading somewhere, carrying loads or "
				  "leading an animal, but the cobblestones still show between the groups."),
	(1, "bondée", "A packed market-day crowd fills the street from side to side, people jostling past the shop."),
]


def animation_rue(cle):
	"""PURE. (libellé, phrase) de l'animation de la rue : graine propre au lieu, stable d'un rejeu à l'autre."""
	rng = random.Random(zlib.crc32(("rue|" + str(cle)).encode()))
	_, libelle, phrase = rng.choices(ANIMATIONS_RUE, weights=[p for p, _, _ in ANIMATIONS_RUE])[0]
	return libelle, phrase


# Trois axes de variété retenus par l'auteur (11/11) : point de vue, petite scène de rue, état de la
# maison — chacun tiré par lieu, graine propre à l'axe. Les points de vue restent compatibles avec
# la façade VUE DE FACE aux pans latéraux murés (lot des caves, 10/10) : jamais une maison d'angle.
POINTS_DE_VUE = [
	("face, hauteur d'yeux", "Viewpoint: at eye level from the opposite side of the street, the house facing the viewer."),
	("surplomb", "Viewpoint: slightly from above, as if seen from an upper window across the street, the cobbles "
				 "and the heads of the passers-by visible below."),
	("contre-plongée", "Viewpoint: a low angle from the cobblestones, the upper floors and the roof rising "
					   "against the sky."),
	("rue à droite", "Viewpoint: the house on the left part of the image, the street receding into the distance on "
					 "the right, with the neighbouring houses in perspective."),
	("rue à gauche", "Viewpoint: the house on the right part of the image, the street receding into the distance on "
					 "the left, with the neighbouring houses in perspective."),
	("entre deux maisons", "Viewpoint: from a little further back, the house framed between the walls of its two "
						   "neighbours, a strip of sky above."),
]
SCENES_RUE = [
	("livraison", "One small scene in the street, and only one: a cart being unloaded, sacks and crates passed "
				  "from hand to hand."),
	("patrouille", "One small scene in the street, and only one: two town guards walking their round, spears on "
				   "their shoulders."),
	("enfants", "One small scene in the street, and only one: children playing, chasing a hoop or each other."),
	("chien", "One small scene in the street, and only one: a dog asleep in a patch of sun by the doorstep."),
	("porteur d'eau", "One small scene in the street, and only one: a water carrier with two buckets hanging "
					  "from a yoke."),
	("colporteur", "One small scene in the street, and only one: a street hawker with a tray of small wares "
				   "calling out to passers-by."),
	("dispute", "One small scene in the street, and only one: two neighbours arguing loudly, hands raised."),
	("oies", "One small scene in the street, and only one: a goose girl driving a few geese along the cobbles."),
	("musicien", "One small scene in the street, and only one: a wandering musician playing a fiddle by a wall."),
	("mule", "One small scene in the street, and only one: a stubborn mule refusing to move, its owner pulling "
			 "on the halter."),
]
ETATS_MAISON = [
	("neuve", "The house is recent and well kept: fresh whitewash between clean timbers, new roof tiles."),
	("vieille", "The house is old and weathered: sagging beams, worn steps, moss on the roof tiles, a slight lean."),
	("fleurie", "Flower boxes overflow from the windows and a climbing plant frames the door."),
	("lierre", "Ivy climbs over a whole side of the facade up to the roof."),
	("travaux", "The upper floor is under repair: a wooden scaffolding and a ladder against the wall, fresh "
				"stones and planks waiting."),
	("prospère", "The house looks prosperous: carved and painted beams, small leaded windows, a polished "
				 "brass door knocker."),
	("modeste", "The house is modest and patched: mended shutters, mismatched tiles, a plank nailed over a crack."),
]


# Grands magasins et grands ateliers (consigne de l'auteur, 11/11) : jamais un état dépréciatif
# (« modeste et rapiécé » tiré pour Les Halles du Martroi). Grands = catégories de
# `LIEU_CATEGORIES_FUSION`, RELUES dans models/character_stats.py (jamais recopiées).
ETATS_DEPRECIATIFS = {"vieille", "modeste"}
from gen_spec_rhemi import constantes_source  # noqa: E402
CATEGORIES_GRANDES = frozenset(constantes_source(
	os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models", "character_stats.py"),
	{"LIEU_CATEGORIES_FUSION"})["LIEU_CATEGORIES_FUSION"])


def tirage_axe(axe, options, cle):
	"""PURE. (libellé, phrase) d'un axe de variété : graine propre à l'axe ET au lieu, stable d'un rejeu
	à l'autre (deux axes ne tirent jamais du même hasard)."""
	return random.Random(zlib.crc32(f"{axe}|{cle}".encode())).choice(options)


def variete_facade(cle, categorie=None, cite=None, quartier=None):
	"""PURE. Point de vue, scène de rue, état de la maison, densité — dans cet ordre, en une phrase.
	Grand magasin ou grand atelier (`CATEGORIES_GRANDES`) : aucun état dépréciatif. États de la maison
	propres à la cité s'il y en a (`ARCHITECTURE_EN[cite]["etats"]`)."""
	archi = architecture(cite, quartier)
	tous = archi.get("etats") or ETATS_MAISON
	etats = ([e for e in tous if e[0] not in ETATS_DEPRECIATIFS] if categorie in CATEGORIES_GRANDES
			 else tous)
	return " ".join(tirage_axe(axe, opts, cle)[1] for axe, opts in
					(("vue", POINTS_DE_VUE), ("scene", archi.get("scenes") or SCENES_RUE), ("etat", etats))) \
		+ " " + animation_rue(cle)[1]


# Échelle de la scène (consigne de l'auteur, 11/11 : le tenancier peint bien plus grand que tout le
# monde, pire en nain ou en hobbit) : le portrait joint est un GROS PLAN, le modèle en gardait la
# taille et posait le tenancier au premier plan. Repère absolu (un humain = un tiers de l'image) +
# taille de la lignée + interdiction d'être la plus grande figure.
FRACTIONS_IMAGE = {2: "half", 3: "a third", 4: "a quarter", 5: "a fifth", 6: "a sixth"}
PEUPLES_EN = {"humain": "a human", "elfe": "an elf", "nain": "a dwarf", "hobbit": "a halfling", "ogre": "an ogre",
			  "felin": "a cat-folk", "oni": "an oni"}


def echelle_scene(race):
	"""PURE. Phrase d'échelle de la façade : le tenancier à la taille de sa lignée, jamais grandi par
	la référence. `race` None (portrait existant de lignée inconnue) : la règle générale seule."""
	texte = ("Image 1 is a close-up portrait used ONLY to recognize the shopkeeper: do not copy its framing "
			 "or its scale. In this scene everyone is drawn at true scale: a human standing at the shop "
			 "front is about a third of the image height. ")
	if race in TAILLES and race in PEUPLES_EN:
		t = TAILLES[race]
		taille = ("as tall as a human" if abs(t - 1) < 0.1 else
				  f"about {t:.1f} times the height of a human")
		texte += (f"The shopkeeper, being {PEUPLES_EN[race]}, is {taille}, so standing they would be about "
				  f"{FRACTIONS_IMAGE[max(2, min(6, round(3 / t)))]} of the image height. ")
	return texte + ("The shopkeeper is NOT drawn larger than the people around: their head is no bigger than "
					"the heads of the passers-by at the same distance, passers-by nearer the viewer look "
					"bigger than the shopkeeper, and the shopkeeper is never the largest figure in the image. "
					"The shopkeeper works in the middle ground, set back at the shop front, never in the "
					"foreground of the street. ")
# Style d'Auxerre (§0.1), préféré par l'auteur au photoréaliste du lot de Rhemi (09/10).
STYLE = ("Detailed semi-realistic medieval fantasy illustration in the style of a high-end narrative 2D "
		 "RPG: rich digital painting, warm natural light, warm earthy palette with touches of vivid color "
		 "in clothes, awnings and banners, believable proportions, lots of lively detail. Not a photograph. "
		 "Every building is medieval, stone and timber-framed; nothing modern. "
		 "No text anywhere in the image: no letters, no inscription, no readable sign, no lettering on "
		 "banners or awnings, no logo, no signature, no watermark. Bottles, jars, pots, barrels, crates and "
		 "papers carry no written label at all; no plaque, placard or board on any wall or above any door.")

# Auberges dont l'enseigne ne finit pas par un toponyme (`quartier_de` lit les autres).
QUARTIERS_AUBERGES = {
	"lieu:au_bon_vigneron": "des Coteaux",
	"lieu:la_crayere": "des Crayères",
	"lieu:aux_deux_fleches": "du Cloître",
	"lieu:le_relais_de_l_eure": "de l'Eure",
	"lieu:au_grenier_de_beauce": "de la Porte Guillaume",
	"lieu:la_halte_des_pelerins": "de la Basse-Ville",
	"lieu:au_passeur_de_loire": "de la Loire",
	"lieu:la_gabarre_amarree": "des Gabarres",
	"lieu:l_auberge_du_huit_mai": "du Martroi",
	"lieu:a_l_etendard_de_dunois": "de la Porte Bannier",
}


def traits_en(tirage):
	"""PURE. Les traits du portrait, en anglais, pour la façade (inconnus ignorés)."""
	return [TRAITS_EN[t] for t in tirage or [] if t in TRAITS_EN]


def quartier_de(label, cite):
	"""PURE. Le toponyme d'enseigne qui termine `label` (le plus long gagne), ou None."""
	for t in sorted(QUARTIERS_EN.get(cite, {}), key=len, reverse=True):
		if (label or "").endswith(" " + t):
			return t
	return None


def prompt_magasin(categorie, race, sexe, traits, cite, cite_nom, label, variante=0, lid=None, gabarit=None):
	"""PURE. Prompt du gabarit §1 bis, en phrases. Ni le nom de la boutique ni celui du tenancier.
	Le tenancier EST la personne de l'image 1 (son portrait, joint en référence) ; lignée et traits
	— ceux qui ont servi à générer ce portrait — ne font que la confirmer."""
	if gabarit:
		boutique, marchandises = gabarit["boutique"], gabarit["marchandises"]
	else:
		boutique, variantes = FACADE_VARIANTES[categorie]
		marchandises = variantes[variante % len(variantes)]
	batiment = (gabarit or {}).get("batiment") or BATIMENT_GRANDE_MAISON.get(categorie)
	t = quartier_de(label, cite)
	lieu = QUARTIERS_EN[cite][t] if t else f"in a street of the walled city of {cite_nom}"
	# Boutique HORS LES MURS (`HORS_LES_MURS`) : son hameau remplace la rue de la cité.
	situation = (f"near the city of {cite_nom}, {HORS_LES_MURS[lid]}" if lid in HORS_LES_MURS
				 else f"in the city of {cite_nom}, {lieu}")
	# `race` None : tenancier d'un portrait EXISTANT dont on ignore la lignée (mode doublons) — la
	# référence seule le décrit, toute précision risquerait de la contredire.
	if race:
		homme, femme, repere = LIGNEES_EN.get(race, LIGNEES_EN["humain"])
		desc = [homme if sexe == "M" else femme] + list(traits) + ([repere] if repere else [])
		if race == "nain" and sexe == "F":   # jamais de barbe (consigne de l'auteur, 10/10)
			desc.append("completely beardless smooth face, no beard at all")
	else:
		desc = list(traits)
	tenancier = f" ({', '.join(desc)})" if desc else ""
	# L'âge tiré pour le portrait est redit (consigne de l'auteur, 10/10 : tenanciers vieillis).
	if traits:
		tenancier += "; the shopkeeper looks exactly the age stated, never older"
	# Petites lignées : sans humain à côté, le modèle les grandissait à l'intérieur de la boutique
	# (hobbit de « La Besogne des Halles », 10/10) — l'échelle doit tenir AUSSI derrière le comptoir.
	echelle = ""
	if race in ("hobbit", "nain"):
		echelle = (" Keep the shopkeeper's small size inside the shop too: the counter reaches the "
				   "shopkeeper's chest, the furniture and tools are made for humans and look large "
				   "next to the shopkeeper, and any human customer at the window is twice as tall.")
	echelle = " " + echelle_scene(race) + echelle.lstrip()
	rue = variete_facade(lid or label, categorie, cite, t)
	archi = architecture(cite, t)
	# Grande maison : un grand bâtiment (`BATIMENT_GRANDE_MAISON`), pas la maison-boutique d'un
	# seul comptoir — mêmes garde-fous de tenancier, d'écriture, de foule et de style.
	if batiment:
		return (f"The person shown in image 1 is the shopkeeper: keep exactly the same face, hair, facial hair, "
				f"body, skin and clothes as in image 1{tenancier}, but NOT the same pose or expression. "
				f"Do not reuse the background of image 1. Show this shopkeeper at work at the main entrance "
				f"of a medieval fantasy {boutique} {situation}, busy with the trade, absorbed in the task, "
				f"not looking at the camera, not posing, not presenting anything to the viewer. "
				f"The building is {batiment}. {archi['local']}It is one large permanent building, "
				f"much bigger than an ordinary shop, and fills about 80% of the image, seen from the street "
				f"at a slight angle so that its full size reads at once. The shopkeeper stands in the "
				f"middle ground at a counter or table just inside the main entrance, clearly visible and "
				f"recognizable, while clerks, porters and workers are busy behind. "
				f"No hanging shop sign, no signboard, no name board or plaque on the building. "
				f"The goods of the house are displayed and handled everywhere through its open doors and "
				f"arches, and are immediately recognizable — for instance {marchandises}, or any other "
				f"goods of the trade you find more telling. {LIBERTE}"
				f"{echelle} {rue} {FOULE} {style_en(cite, t)}")
	# Le portrait le montre face à nous, souriant, qui vend ; la boutique le montre AU TRAVAIL :
	# lot du 09/10, la pose du portrait était recopiée (consigne de l'auteur).
	return (f"The person shown in image 1 is the shopkeeper: keep exactly the same face, hair, facial hair, "
			f"body, skin and clothes as in image 1{tenancier}, but NOT the same pose or expression. "
			f"Do not reuse the background of image 1. Show this shopkeeper at work in the ground-floor "
			f"shop of a medieval fantasy {boutique} {situation}, "
			f"busy with the trade, absorbed in the task, not looking at the camera, not posing, not "
			# « open front and market stall » donnait de toutes petites échoppes (lot de Chartres, 10/10).
			f"presenting anything to the viewer. The shop is a solid, permanent town house of two or "
			f"three storeys, {archi['maison']}, with its own walls, roof and upper "
			f"floors — never a market stall, booth, tent, cart or makeshift lean-to. It fills about 80% "
			# Lot des caves (10/10) : la vue de trois-quarts donnait encore des maisons d'angle ouvertes
			# sur deux rues, une banne sur chaque pan — vue de face, pans latéraux murés.
			f"of the image, seen from the street facing the viewer or at a slight angle, never as a "
			f"corner building with two street sides. The side walls of the house are closed masonry with "
			f"no opening, no counter and no awning; at most ONE awning, over the single shop window. "
			# Lot de Lutecia (10/10) : boutiques ouvertes sur deux pans de mur (consigne de l'auteur).
			f"Its street wall stays a real wall of {archi['mur']} with a door and ONE shop window "
			f"whose wooden shutter is folded down to serve as the sales counter; the shopkeeper works "
			f"behind that window or just inside the open door. Never two open walls, never a corner "
			f"shop open on two sides, never a front entirely open onto the street. "
			# Lot de Lutecia (10/10) : un faux nom peint sur l'écriteau de « L'Herbier de la Grève ».
			f"No hanging shop sign, no signboard, no name board or plaque above the door or window. "
			f"The goods are displayed on shelves, racks and counters seen through the window and the "
			f"door, and on the shutter counter, and are immediately recognizable — for instance "
			f"{marchandises}, or any other goods of the trade you find more telling. {LIBERTE}"
			f"{echelle} {rue} {FOULE} {style_en(cite, t)}")


# Lieux HORS LES MURS : leur décor remplace la rue de la cité (consigne de l'auteur, 10/10 :
# « Le Relais de l'Eure » est un relais de hameau, pas une auberge de ville).
HORS_LES_MURS = {
	"lieu:le_relais_de_l_eure": ("in a small hamlet outside the walls of Chartres, on the road along the "
								 "river Eure: a handful of farmhouses, a stone well, fields and a few trees "
								 "around, the city's ramparts and the two cathedral spires far in the distance"),
	# Même hameau que le relais (consigne de l'auteur, 10/10).
	"lieu:le_sabot_ferre_de_la_basse_ville": (
		"in the same small hamlet outside the walls of Chartres as the roadside coaching inn, on the "
		"road along the river Eure: the inn's stable yard nearby, a few farmhouses, fields and paddocks, "
		"the city's ramparts and the two cathedral spires far in the distance"),
	# Devant une porte de rempart, côté extérieur (consigne de l'auteur, 10/10).
	"lieu:le_sabot_du_tertre": (
		"just outside a fortified gate of Chartres, outside the city walls: the gate flanked by two round "
		"towers rises right behind the stable, the ramparts stretch away on both sides, the road runs in "
		"through the gate, and the cathedral spires rise above the walls"),
}


AUBERGE_SCENE = ("wide open door and windows revealing a warm firelit common room with long tables, travelers "
				 "eating and drinking, barrels and benches outside the door, a stable yard to one side")


def prompt_auberge(cite, cite_nom, quartier, lid=None):
	"""PURE. Façade d'auberge (§1 bis sans tenancier : aucun PNJ n'y est posté). Aucun nom propre.
	`lid` dans `HORS_LES_MURS` : relais de hameau, hors de la cité."""
	if lid in HORS_LES_MURS:
		cadre = f"a roadside coaching inn {HORS_LES_MURS[lid]}"
	else:
		lieu = QUARTIERS_EN.get(cite, {}).get(quartier) or f"in a street of the walled city of {cite_nom}"
		cadre = f"inn and tavern in the city of {cite_nom}, {lieu}"
	archi = architecture(cite, quartier)
	return (f"The front of a large medieval fantasy {cadre}. The inn "
			# Pas d'enseigne : « a hanging sign showing only a painted emblem » → faux texte peint ; sans
			# enseigne, il l'a écrit sur un bandeau de façade (essais du 09/10).
			f"fills about 80% of the image, seen from the street in a three-quarter view: "
			f"{archi['auberge']} — no hanging sign, no signboard, no name board "
			f"or plaque above the door —, {archi.get('auberge_scene', AUBERGE_SCENE)}. "
			f"{variete_facade(lid or quartier or cite, None, cite, quartier)} {FOULE} {style_en(cite, quartier)}")


# ══ Lot ═══════════════════════════════════════════════════════════════════════════

def requete_gemini(prompt, image_b64=None, mime="image/jpeg"):
	"""PURE. Corps `generateContent` : l'image jointe AVANT le texte (c'est l'« image 1 » du prompt)."""
	parts = ([{"inlineData": {"mimeType": mime, "data": image_b64}}] if image_b64 else []) + [{"text": prompt}]
	return {"contents": [{"parts": parts}],
			"generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": RATIO}}}


def entrees_de_cite(lieux, cite, cite_nom, sauf=()):
	"""PURE. (entrées du manifeste, lieux ignorés) pour les boutiques et auberges de `cite`.
	Lignée et sexe lus sur le portrait générique actuel ; traits tirés par une graine propre au
	lieu (re-préparer redonne les mêmes, quel que soit le contenu de la cité)."""
	entrees, ignores = [], []
	for lid, lieu in sorted(lieux.items()):
		if lieu.get("lieu_parent") != cite or lid in sauf:
			continue
		cat, label = lieu.get("categorie"), lieu.get("label")
		if cat == "auberge" and lieu.get("image"):
			q = QUARTIERS_AUBERGES.get(lid) or quartier_de(label, cite)
			entrees.append({"key": lid, "categorie": cat, "quartier": q, "portrait": None,
							"image": {"base": base_image(lieu["image"], cite), "prompt": prompt_auberge(cite, cite_nom, q, lid)}})
			continue
		pnj = (lieu.get("pnj") or [{}])[0]
		m = PORTRAIT_GENERIQUE.match(str(pnj.get("portrait") or ""))
		gabarit = GABARITS_LIEU.get(lid)
		if not m or not (gabarit or cat in METIERS) or not lieu.get("image"):
			ignores.append(f"{lid} ({cat}, portrait {pnj.get('portrait') or '—'}, image {lieu.get('image') or '—'})")
			continue
		race = "humain" if m.group(1) == "humaine" else m.group(1)
		sexe = m.group(2).upper()
		tirage = tirage_tenancier(random.Random(zlib.crc32(lid.encode())))
		v = variante_de(lid)
		entrees.append({
			"key": lid, "categorie": cat, "race": race, "sexe": sexe, "tenancier": pnj.get("nom"),
			"quartier": quartier_de(label, cite), "tirage": tirage, "variante": v,
			"portrait": {"base": f"marchand_{race}_{sexe.lower()}_{cat}",
						 "prompt": prompt_tenancier(race, sexe, cat, cite_nom, tirage, v, client_de(lid), gabarit,
												   visage_de(cite, quartier_de(label, cite)))},
			"image": {"base": base_image(lieu["image"], cite),
					  "prompt": prompt_magasin(cat, race, sexe, traits_en(tirage), cite, cite_nom, label, v, lid,
											   gabarit)},
		})
	return entrees, ignores


def _entree_refaite(lid, lieu, cite, cite_nom, refaire_por, refaire_img, conserves):
	"""PURE. Entrée du manifeste pour UNE boutique dont on refait le portrait et/ou la façade ; la
	partie gardée est inscrite dans `conserves` (fichier actuel, jamais régénéré). Lignée et sexe :
	ceux du portrait générique s'il l'était, sinon tirés par une graine propre au lieu (`lignees.POIDS` :
	cinq à parts égales, Félins et Oni minoritaires) quand le portrait est refait, inconnus sinon."""
	pnj = (lieu.get("pnj") or [{}])[0]
	cat, label, por = lieu.get("categorie"), lieu.get("label"), pnj.get("portrait") or ""
	rng = random.Random(zlib.crc32(lid.encode()))
	tirage = tirage_tenancier(rng)
	m = PORTRAIT_GENERIQUE.match(por)
	race = ("humain" if m.group(1) == "humaine" else m.group(1)) if m else None
	sexe = m.group(2).upper() if m else None
	if refaire_por and not m:
		race, sexe = lignees.tirer(rng), rng.choice("MF")
	if not refaire_por:
		conserves["portraits"][lid] = por
	if not refaire_img:
		conserves["images"][lid] = lieu.get("image")
	v = variante_de(lid)
	return {"key": lid, "categorie": cat, "race": race, "sexe": sexe, "tenancier": pnj.get("nom"),
			"quartier": quartier_de(label, cite), "tirage": tirage if refaire_por else None, "variante": v,
			"doublon": [x for x, oui in (("portrait", refaire_por), ("image", refaire_img)) if oui],
			"portrait": {"base": f"marchand_{race or 'humain'}_{(sexe or 'm').lower()}_{cat}",
						 "prompt": prompt_tenancier(race, sexe, cat, cite_nom, tirage, v, client_de(lid))
						 if refaire_por else None},
			"image": {"base": base_image(lieu.get("image"), cite),
					  "prompt": prompt_magasin(cat, race, sexe, traits_en(tirage) if refaire_por else [],
											   cite, cite_nom, label, v, lid)}}


def entrees_a_refaire(lieux, cite, cite_nom, cles, ecraser=False, facade_seule=False):
	"""PURE. (entrées, conservés, ignorés) pour des boutiques DÉSIGNÉES (revue de l'auteur) : la
	façade est toujours refaite ; le portrait aussi s'il n'est pas un portrait de marchand
	(`marchand_*`) — un guerrier ou un clerc pris dans le fonds des personnages.
	`ecraser` (demande EXPLICITE de l'auteur, 10/10 : naine barbue, hobbit à taille humaine) :
	portrait ET façade refaits, et réécrits SOUS LEURS NOMS ACTUELS (`ecrase`) — seule exception à
	« jamais d'écrasement », le lieu n'a alors rien à réimporter. `facade_seule` : seule la façade
	est écrasée, le portrait est gardé et joint (règle ordinaire pour un portrait non marchand)."""
	entrees, ignores = [], []
	conserves = {"portraits": {}, "images": {}}
	for lid in sorted(cles):
		lieu = lieux.get(lid)
		if not lieu or lieu.get("lieu_parent") != cite:
			ignores.append(f"{lid} (absent de {cite})")
			continue
		if lieu.get("categorie") == "auberge":
			# Pas de tenancier : seule la façade est refaite, au prochain nom libre (l'ancienne reste).
			q = QUARTIERS_AUBERGES.get(lid) or quartier_de(lieu.get("label"), cite)
			entrees.append({"key": lid, "categorie": "auberge", "quartier": q, "portrait": None,
							"doublon": ["image"],
							"image": {"base": base_image(lieu.get("image"), cite),
									  "prompt": prompt_auberge(cite, cite_nom, q, lid)}})
			continue
		if lieu.get("categorie") not in METIERS:
			ignores.append(f"{lid} ({lieu.get('categorie')} : métier sans gabarit)")
			continue
		por = str(((lieu.get("pnj") or [{}])[0]).get("portrait") or "")
		refait_por = (ecraser and not facade_seule) or not por.startswith("marchand_")
		e = _entree_refaite(lid, lieu, cite, cite_nom, refait_por, True, conserves)
		if ecraser:
			e["ecrase"] = {"image": lieu.get("image")} | ({"portrait": por} if refait_por else {})
		entrees.append(e)
	return entrees, conserves, ignores


def entrees_doublons(lieux, cite, cite_nom):
	"""PURE. (entrées, conservés, ignorés) pour les boutiques de `cite` dont la FAÇADE ou le
	PORTRAIT est un doublon — fichier aussi posé sur un autre lieu, n'importe où.

	Le PROPRIÉTAIRE d'un fichier partagé le garde : un lieu hors de `cite` d'abord (Auxerre a
	précédé Lutecia : c'est la copie qu'on remplace), sinon le premier de `cite` par id. Tous les
	autres porteurs de `cite` sont refaits — seulement la partie en doublon :
	  · portrait refait → façade refaite aussi seulement si elle est elle-même en doublon ;
	  · façade seule → elle joint le portrait EXISTANT (`conserves["portraits"]`), sans redire
	    des traits qu'on ignore ;
	  · portrait seul → la façade existante est gardée (`conserves["images"]`).
	Seuls les marchands (`pnj:marchand_*`) : un portrait de PNJ nommé n'est pas un doublon à
	refaire. Lignée et sexe d'un portrait refait : ceux du portrait générique s'il l'était,
	sinon tirés par une graine propre au lieu (c'est un nouveau tenancier)."""
	usage_img, usage_por = {}, {}
	for lid, lieu in lieux.items():
		if lieu.get("image"):
			usage_img.setdefault(lieu["image"], []).append(lid)
		for p in lieu.get("pnj") or []:
			if p.get("portrait"):
				usage_por.setdefault(p["portrait"], []).append(lid)

	def proprietaire(porteurs):
		hors = sorted(p for p in porteurs if (lieux.get(p) or {}).get("lieu_parent") != cite)
		return hors[0] if hors else sorted(porteurs)[0]

	def doublon(usage, fichier, lid):
		porteurs = usage.get(fichier) or []
		return len(porteurs) > 1 and proprietaire(porteurs) != lid

	entrees, ignores = [], []
	conserves = {"portraits": {}, "images": {}}
	for lid, lieu in sorted(lieux.items()):
		if lieu.get("lieu_parent") != cite:
			continue
		pnj = (lieu.get("pnj") or [{}])[0]
		if not str(pnj.get("character") or "").startswith("pnj:marchand_"):
			continue
		cat, label, por = lieu.get("categorie"), lieu.get("label"), pnj.get("portrait") or ""
		refaire_img = doublon(usage_img, lieu.get("image"), lid)
		refaire_por = bool(por) and doublon(usage_por, por, lid)
		if not (refaire_img or refaire_por):
			continue
		if cat not in METIERS:
			ignores.append(f"{lid} ({cat} : métier sans gabarit)")
			continue
		entrees.append(_entree_refaite(lid, lieu, cite, cite_nom, refaire_por, refaire_img, conserves))
	return entrees, conserves, ignores


def prompt_tenancier_depuis_facade(race, sexe, categorie, cite_nom):
	"""PURE. Portrait (§2) du tenancier VISIBLE sur une façade déjà générée, jointe en image 1 :
	la façade est gardée pour un lieu ultérieur (consigne de l'auteur, 10/10), il lui faut son
	marchand. Mêmes règles que `prompt_tenancier` ; les traits sont ceux de l'image, pas tirés."""
	f = sexe == "F"
	return (f"La personne au travail dans la boutique de l'image 1 est le sujet de ce portrait : garde "
			f"exactement son visage, ses cheveux, sa carrure, sa peau et sa tenue, mais PAS sa pose, et ne "
			f"reprends pas le décor de l'image 1. " + prompt_tenancier(race, sexe, categorie, cite_nom, []))


def requetes_faisables(man):
	"""PURE. [(clé du lot, entrée, genre)] de ce qui peut partir MAINTENANT : un portrait
	manquant ; une façade manquante dont le portrait existe (ou qui n'en a pas : auberge)."""
	sortie = []
	for e in man["entrees"]:
		k = e["key"]
		if e.get("portrait") and k not in man["portraits"]:
			sortie.append((f"portrait|{k}", e, "portrait"))
		if k not in man["images"] and (not e.get("portrait") or k in man["portraits"]):
			sortie.append((f"image|{k}", e, "image"))
	return sortie


def image_de_reponse(reponse):
	"""PURE. La première partie `inlineData` d'une réponse `generateContent`, ou None."""
	return next((p for c in (reponse or {}).get("candidates", [])
				 for p in (c.get("content") or {}).get("parts", []) if "inlineData" in p), None)


# Image ratée par le GPU (NaN dans le sampler) : gris uniforme ou bruit pur. Étalonné le 08/10 :
# bonnes images (générées ou de `towns/`) écart-type 50-78, écart entre voisins 5-10 ; gris
# uniforme écart-type 4,5 ; bruit écart entre voisins ~45.
SEUIL_ECART_TYPE, SEUIL_VOISINS = 15, 25


def image_degeneree(ecart_type, ecart_voisins):
	"""PURE. Motif du rejet d'une image (écart-type et écart moyen entre pixels voisins, en
	niveaux de gris 0-255), ou None si elle est plausible."""
	if ecart_type < SEUIL_ECART_TYPE:
		return "uniforme"
	if ecart_voisins > SEUIL_VOISINS:
		return "bruit"
	return None


def base_image(image, cite):
	"""PURE. `archerie_europe01.png` → `archerie_europe_rhemi` (cf. `auberge_europe_lutecia*`)."""
	tige = re.sub(r"\d*$", "", os.path.splitext(image or "")[0]).rstrip("_")
	suffixe = f"_{cite.split(':', 1)[-1]}"
	# Image déjà générée pour la cité (`…_lutecia01.jpg`) : sans ce garde, `…_lutecia_lutecia`.
	return tige if tige.endswith(suffixe) else tige + suffixe


def nom_libre(dossier, base, ext, pris=()):
	"""Prochain `base01.ext`, `base02.ext`… dont le NOM SANS EXTENSION est absent du disque ET
	de `pris` : `…01.png` existant interdit aussi `…01.jpg` (jamais d'écrasement, jamais deux
	fichiers au même nom)."""
	tiges = {os.path.splitext(f)[0] for f in os.listdir(dossier)} | {os.path.splitext(p)[0] for p in pris}
	n = 1
	while f"{base}{n:02d}" in tiges:
		n += 1
	return f"{base}{n:02d}{ext}"


# ── E/S ─────────────────────────────────────────────────────────────────────────

def _slug(cite):
	return cite.split(":", 1)[-1]


def _docs(chemin):
	with open(chemin, encoding="utf-8") as f:
		d = json.load(f)
	return d["docs"] if isinstance(d, dict) and "docs" in d else d


def _cle():
	k = os.environ.get("GEMINI_API_KEY")
	if not k and sys.platform == "win32":
		import winreg
		with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as h:
			k = winreg.QueryValueEx(h, "GEMINI_API_KEY")[0]
	if not k:
		raise SystemExit("ERREUR : GEMINI_API_KEY absente.")
	return k


def _http(url, corps=None, entetes=None, methode=None, brut=False):
	donnees = corps if isinstance(corps, (bytes, type(None))) else json.dumps(corps).encode()
	h = {"x-goog-api-key": _cle(), **({"Content-Type": "application/json"} if donnees and not brut else {}),
		 **(entetes or {})}
	req = urllib.request.Request(url, data=donnees, headers=h, method=methode or ("POST" if donnees else "GET"))
	try:
		with urllib.request.urlopen(req, timeout=300) as r:
			return r.headers, r.read()
	except urllib.error.HTTPError as e:
		raise SystemExit(f"HTTP {e.code} : {e.read().decode('utf-8', 'replace')[:800]}")


def _dossier(cite):
	d = os.path.join(RACINE, "dev", "batch", _slug(cite), "images")
	os.makedirs(d, exist_ok=True)
	return d


def _chemin_manifeste(cite):
	return os.path.join(_dossier(cite), "manifeste.json")


def _chemin_requetes(cite):
	return os.path.join(_dossier(cite), "requetes.jsonl")


def _manifeste(cite, nouveau=None):
	chemin = _chemin_manifeste(cite)
	if nouveau is not None:
		with open(chemin, "w", encoding="utf-8") as f:
			json.dump(nouveau, f, ensure_ascii=False, indent="\t")
		return nouveau
	if not os.path.exists(chemin):
		raise SystemExit("ERREUR : lancer d'abord `preparer`.")
	with open(chemin, encoding="utf-8") as f:
		return json.load(f)


def _portrait_b64(chemin):
	"""Portrait du tenancier ramené à ~1 Mpx en JPEG puis base64 : bruts, les 62 portraits
	(~1,2 Mo chacun) gonflaient le JSONL du lot sans rien apporter à la référence."""
	from PIL import Image
	im = Image.open(images_relais.chemin(chemin)).convert("RGB")
	r = (1_000_000 / (im.width * im.height)) ** 0.5
	if r < 1:
		im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
	tampon = io.BytesIO()
	im.save(tampon, "JPEG", quality=90)
	return base64.b64encode(tampon.getvalue()).decode("ascii")


def _requete(e, genre, chemin_portrait=None):
	"""Corps de la requête : le portrait seul, ou la façade qui joint `chemin_portrait` (auberge : rien)."""
	if genre == "portrait":
		return requete_gemini(e["portrait"]["prompt"])
	return requete_gemini(e["image"]["prompt"], _portrait_b64(chemin_portrait) if chemin_portrait else None)


def _ecrire_requetes(cite, man):
	"""Réécrit requetes.jsonl avec ce qui peut partir maintenant ; rend le nombre de requêtes."""
	faisables = requetes_faisables(man)
	with open(_chemin_requetes(cite), "w", encoding="utf-8") as f:
		for cle, e, genre in faisables:
			nom = man["portraits"].get(e["key"]) if genre == "image" else None
			requete = _requete(e, genre, os.path.join(DOSSIER_PNJ, nom) if nom else None)
			f.write(json.dumps({"key": cle, "request": requete}, ensure_ascii=False) + "\n")
	return len(faisables)


def _resume_lot(cite, man):
	faisables = requetes_faisables(man)
	n_p = sum(1 for _, _, g in faisables if g == "portrait")
	n_i = len(faisables) - n_p
	attente = sum(1 for e in man["entrees"] if e.get("portrait") and e["key"] not in man["portraits"]
				  and e["key"] not in man["images"])
	unit = EUR_PAR_IMAGE_INTERACTIF * REMISE_BATCH
	print(f"Prochain lot : {n_p} portrait(s) + {n_i} façade(s) → {os.path.relpath(_chemin_requetes(cite), RACINE)}"
		  f" ; ≈ {len(faisables) * unit:.2f} €")
	if attente:
		print(f"  puis {attente} façade(s) de boutique, au lot suivant (≈ {attente * unit:.2f} €) :"
			  " elles joignent le portrait de leur tenancier.")


def _mesures(octets):
	"""(écart-type, écart moyen entre voisins horizontaux) de l'image en niveaux de gris."""
	from PIL import Image, ImageChops, ImageStat
	g = Image.open(io.BytesIO(octets)).convert("L")
	w, h = g.size
	voisins = ImageChops.difference(g.crop((0, 0, w - 1, h)), g.crop((1, 0, w, h)))
	return ImageStat.Stat(g).stddev[0], ImageStat.Stat(voisins).mean[0]


def _ecrire_image(dossier, base, part, pris, nom_force=None):
	"""Écrit l'image d'une réponse Gemini sous le prochain nom libre — ou sous `nom_force` (mode
	`--ecraser`, qui REMPLACE le fichier) ; (nom, None) ou (None, motif)."""
	octets = base64.b64decode(part["inlineData"]["data"])
	rejet = image_degeneree(*_mesures(octets))
	if rejet:
		return None, f"image {rejet}"
	ext = ".jpg" if "jpeg" in part["inlineData"].get("mimeType", "") else ".png"
	nom = nom_force or nom_libre(dossier, base, ext, pris)
	with open(os.path.join(dossier, nom), "wb") as f:
		f.write(octets)
	return nom, None


def soumettre_lot(chemin_jsonl, modele, nom_affiche):
	"""Envoie un fichier de requêtes JSONL à l'API batch (PAYANT) ; rend le nom du lot."""
	octets = open(chemin_jsonl, "rb").read()
	h, _ = _http(f"{API}/upload/v1beta/files", {"file": {"display_name": nom_affiche}}, {
		"X-Goog-Upload-Protocol": "resumable", "X-Goog-Upload-Command": "start",
		"X-Goog-Upload-Header-Content-Length": str(len(octets)),
		"X-Goog-Upload-Header-Content-Type": "application/jsonl"})
	_, rep = _http(h["x-goog-upload-url"], octets, {"X-Goog-Upload-Offset": "0",
												   "X-Goog-Upload-Command": "upload, finalize"}, brut=True)
	fichier = json.loads(rep)["file"]["name"]
	_, rep = _http(f"{API}/v1beta/models/{modele}:batchGenerateContent",
				   {"batch": {"display_name": nom_affiche, "input_config": {"file_name": fichier}}})
	return json.loads(rep)["name"]


def statut_lot(lot):
	_, rep = _http(f"{API}/v1beta/{lot}")
	return json.loads(rep)


# L'API répond `BATCH_STATE_*` (constaté le 08/10/2026) ; la doc écrit `JOB_STATE_*`.
ETATS_REUSSIS = ("BATCH_STATE_SUCCEEDED", "JOB_STATE_SUCCEEDED")
ETATS_ECHOUES = ("BATCH_STATE_FAILED", "BATCH_STATE_CANCELLED", "BATCH_STATE_EXPIRED",
				 "JOB_STATE_FAILED", "JOB_STATE_CANCELLED", "JOB_STATE_EXPIRED")


def reponses_lot(lot):
	"""[(clé, partie inlineData | None, ligne brute)] d'un lot terminé ; SystemExit sinon."""
	s = statut_lot(lot)
	meta = s.get("metadata") or {}
	if meta.get("state") not in ETATS_REUSSIS and not s.get("done"):
		raise SystemExit(f"Lot pas terminé : {meta.get('state')}")
	rep = (s.get("response") or {}).get("responsesFile") or ((meta.get("output") or {}).get("responsesFile"))
	if not rep:
		raise SystemExit("Aucun fichier de réponses : " + json.dumps(s)[:600])
	_, brut = _http(f"{API}/download/v1beta/{rep}:download?alt=media")
	sortie = []
	for ligne in brut.decode("utf-8").splitlines():
		if ligne.strip():
			r = json.loads(ligne)
			sortie.append((r.get("key"), image_de_reponse(r.get("response")), r))
	return sortie


# ── Suivi d'un lot, commun aux scripts d'images (compter → avancer) ─────────────
# Manifeste d'un lot : {modele, batch: lot en cours | None, lots: [soldés], images: {clé: fichier}, echecs: […]}.

def manifeste_lot(chemin, nouveau=None, defaut=None):
	"""Lit le manifeste (créé depuis `defaut` au premier appel), ou écrit `nouveau`. Renvoie l'état courant."""
	os.makedirs(os.path.dirname(chemin), exist_ok=True)
	if nouveau is None and os.path.exists(chemin):
		with open(chemin, encoding="utf-8") as f:
			return json.load(f)
	if nouveau is None:
		nouveau = defaut if defaut is not None else {
			"modele": MODELE_GEMINI, "batch": None, "lots": [], "images": {}, "echecs": []}
	with open(chemin, "w", encoding="utf-8") as f:
		json.dump(nouveau, f, ensure_ascii=False, indent="\t")
	return nouveau


def solder_lot(man, enregistrer):
	"""Le lot en cours est réglé (récupéré ou en échec) : le prochain `avancer` peut en soumettre un autre."""
	man["lots"].append(man["batch"])
	man["batch"] = None
	enregistrer(man)


def lot_a_recuperer(man, enregistrer) -> bool:
	"""Le lot en cours est-il terminé avec succès ? Dit son état ; un lot en échec est soldé (ses requêtes
	repartiront), un lot en cours laissé tel quel."""
	statut = statut_lot(man["batch"])
	meta = statut.get("metadata") or statut
	etat = meta.get("state")
	print(man["batch"], "→", etat, "|", meta.get("batchStats"))
	if etat in ETATS_ECHOUES:
		print("⚠ Lot en échec : ses requêtes repartiront au prochain `avancer`.")
		solder_lot(man, enregistrer)
		return False
	if etat not in ETATS_REUSSIS and not statut.get("done"):
		print("En cours : rejouer `avancer` plus tard.")
		return False
	return True


def annoncer_cout(reste, total, precision=""):
	"""« n/total image(s) à générer ; en lot ≈ … € » : à dire AVANT de soumettre (CLAUDE.md § 22)."""
	unit = EUR_PAR_IMAGE_INTERACTIF * REMISE_BATCH
	print(f"{reste}/{total} image(s) à générer{precision} ; en lot ≈ {reste * unit:.2f} € ({unit:.3f} €/image)")


def refaire_cles(man, cles, connues, enregistrer):
	"""Remet des images à générer ; l'ancien fichier reste noté dans `remplacees`."""
	inconnues = [c for c in cles if c not in connues]
	if inconnues:
		raise SystemExit(f"ERREUR : clé(s) inconnue(s) : {', '.join(inconnues)}")
	if man.get("batch"):
		raise SystemExit("ERREUR : un lot est en cours ; le terminer d'abord (`avancer`).")
	for c in cles:
		ancien = man["images"].pop(c, None)
		if ancien:
			man.setdefault("remplacees", []).append({"cle": c, "fichier": ancien})
	enregistrer(man)
	print(f"{len(cles)} clé(s) à refaire : {', '.join(cles)}")


def recuperer_illustrations(man, dossiers, anciennes, enregistrer):
	"""Écrit en WebP les images d'un lot terminé, chacune dans `dossiers[clé]` ; image dégénérée refusée, fichier
	remplacé rangé dans `anciennes`. Solde le lot."""
	import io
	import shutil

	from PIL import Image
	os.makedirs(anciennes, exist_ok=True)
	ecrites, erreurs = 0, []
	for cle, part, r in reponses_lot(man["batch"]):
		if cle not in dossiers or cle in man["images"]:
			continue
		if not part:
			erreurs.append(f"{cle} : {json.dumps(r.get('error') or r, ensure_ascii=False)[:300]}")
			man["echecs"].append({"cle": cle, "lot": man["batch"]})
			continue
		octets = base64.b64decode(part["inlineData"]["data"])
		rejet = image_degeneree(*_mesures(octets))
		if rejet:
			erreurs.append(f"{cle} : image {rejet}")
			man["echecs"].append({"cle": cle, "motif": rejet, "lot": man["batch"]})
			continue
		cible = os.path.join(dossiers[cle], cle + ".webp")
		if os.path.exists(cible):
			n = 1
			while os.path.exists(os.path.join(anciennes, f"{cle}_v{n}.webp")):
				n += 1
			shutil.move(cible, os.path.join(anciennes, f"{cle}_v{n}.webp"))
		Image.open(io.BytesIO(octets)).convert("RGB").save(cible, "WEBP", quality=85)
		man["images"][cle] = cle + ".webp"
		ecrites += 1
		print("  ✓", cle + ".webp")
	solder_lot(man, enregistrer)
	print(f"{ecrites} image(s) écrite(s), {len(erreurs)} échec(s), {len(man['images'])}/{len(dossiers)} au total")
	for e in erreurs:
		print("  ✗", e)


# ── ComfyUI (repli local, façades seulement) ────────────────────────────────────

COMFY = "http://127.0.0.1:8188"
# FLUX.2 Klein 4B distillé, graphe du modèle officiel ComfyUI `image_flux2_klein_image_edit_4b_
# distilled` : le PORTRAIT du tenancier part en image de référence (`ReferenceLatent`), pour que
# ce soit bien LE marchand de la boutique. Écartés : DreamShaper XL (08/10, lignées ignorées,
# foule absente) et Z-Image Turbo (09/10, bon rendu mais sans image de référence possible).
# Poids fp8 (~4 Go) : l'iGPU plafonne à 14,4 Go et annonce 0 Go libre dès qu'on en tient ~10
# (`torch.cuda.mem_get_info`, mesuré le 08/10).
MODELE_COMFY = "flux-2-klein-4b-fp8.safetensors"
ENCODEUR = "qwen_3_4b_fp8_mixed.safetensors"
VAE = "flux2-vae.safetensors"
# 16:9, la taille des images de `towns/`.
LARGEUR, HAUTEUR = 1408, 768
PAS, CFG, SAMPLER = 4, 1.0, "euler"


def _comfy(chemin, corps=None):
	req = urllib.request.Request(COMFY + chemin, data=json.dumps(corps).encode() if corps is not None else None,
								 headers={"Content-Type": "application/json"} if corps is not None else {})
	with urllib.request.urlopen(req, timeout=30) as r:
		return r.read()


def _liberer():
	"""Décharge modèles et mémoire de ComfyUI. ⚠️ Sur la Radeon 890M (mémoire partagée), la
	mémoire n'est pas rendue entre deux images : la suivante sortait en bruit ou en gris (NaN),
	ou échouait en « Not enough memory … Have: 0.0GB free ». Constaté le 08/10."""
	_comfy("/free", {"unload_models": True, "free_memory": True})


def _envoyer_portrait(nom):
	"""Dépose le portrait du tenancier dans le dossier `input/` de ComfyUI ; rend son nom là-bas."""
	with open(images_relais.chemin(os.path.join(DOSSIER_PNJ, nom)), "rb") as f:
		octets = f.read()
	borne = "----telluris" + zlib.crc32(octets).__format__("x")
	corps = (f"--{borne}\r\nContent-Disposition: form-data; name=\"overwrite\"\r\n\r\ntrue\r\n"
			 f"--{borne}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{nom}\"\r\n"
			 f"Content-Type: application/octet-stream\r\n\r\n").encode() + octets + f"\r\n--{borne}--\r\n".encode()
	req = urllib.request.Request(COMFY + "/upload/image", data=corps,
								 headers={"Content-Type": f"multipart/form-data; boundary={borne}"})
	with urllib.request.urlopen(req, timeout=60) as r:
		return json.loads(r.read())["name"]


def _workflow(prompt, graine, portrait):
	return {
		"1": {"class_type": "UNETLoader", "inputs": {"unet_name": MODELE_COMFY, "weight_dtype": "default"}},
		"2": {"class_type": "CLIPLoader", "inputs": {"clip_name": ENCODEUR, "type": "flux2", "device": "default"}},
		"3": {"class_type": "VAELoader", "inputs": {"vae_name": VAE}},
		"4": {"class_type": "LoadImage", "inputs": {"image": portrait}},
		"5": {"class_type": "ImageScaleToTotalPixels", "inputs": {"image": ["4", 0], "upscale_method": "nearest-exact",
			"megapixels": 1.0, "resolution_steps": 1}},
		"6": {"class_type": "VAEEncode", "inputs": {"pixels": ["5", 0], "vae": ["3", 0]}},
		"7": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["2", 0]}},
		"8": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["7", 0]}},
		"9": {"class_type": "ReferenceLatent", "inputs": {"conditioning": ["7", 0], "latent": ["6", 0]}},
		"10": {"class_type": "ReferenceLatent", "inputs": {"conditioning": ["8", 0], "latent": ["6", 0]}},
		"11": {"class_type": "CFGGuider", "inputs": {"model": ["1", 0], "positive": ["9", 0], "negative": ["10", 0], "cfg": CFG}},
		"12": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": SAMPLER}},
		"13": {"class_type": "Flux2Scheduler", "inputs": {"steps": PAS, "width": LARGEUR, "height": HAUTEUR}},
		"14": {"class_type": "RandomNoise", "inputs": {"noise_seed": graine}},
		"15": {"class_type": "EmptyFlux2LatentImage", "inputs": {"width": LARGEUR, "height": HAUTEUR, "batch_size": 1}},
		"16": {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["14", 0], "guider": ["11", 0],
			"sampler": ["12", 0], "sigmas": ["13", 0], "latent_image": ["15", 0]}},
		"17": {"class_type": "VAEDecode", "inputs": {"samples": ["16", 0], "vae": ["3", 0]}},
		"18": {"class_type": "SaveImage", "inputs": {"images": ["17", 0], "filename_prefix": "telluris_magasin"}},
	}


# ── Étapes ──────────────────────────────────────────────────────────────────────

def _lieux(source=None):
	"""Lieux du dump le plus récent, ÉCRASÉS par ceux de `source` (export `/admin/exports` plus
	frais) : l'import est un PUT complet, il doit repartir de l'état réellement en base."""
	lieux = {d["_id"]: d for d in _docs(_dump_le_plus_recent()) if d.get("type") == "lieu"}
	if source:
		lieux.update({d["_id"]: d for d in _docs(source) if d.get("type") == "lieu"})
	return lieux


def lignee_du_tenancier(lieu, entree=None):
	"""PURE. (race, sexe) du tenancier : celle de l'entrée du manifeste si son portrait est
	refait, sinon lue sur le portrait générique ; None si inconnue."""
	if entree and "portrait" in (entree.get("doublon") or ["portrait"]) and entree.get("race"):
		return entree["race"], entree["sexe"]
	m = PORTRAIT_GENERIQUE.match(str(((lieu.get("pnj") or [{}])[0]).get("portrait") or ""))
	if not m:
		return None
	return ("humain" if m.group(1) == "humaine" else m.group(1)), m.group(2).upper()


def noms_manquants(lieux, cite, entrees, repertoire, tirer_nom):
	"""PURE (`tirer_nom` injecté). {lieu: nom} pour chaque marchand de `cite` sans `nom` :
	prénom + nom du répertoire du recrutement selon sa lignée, graine propre au lieu, jamais un
	nom déjà porté par un PNJ d'un lieu. Les tenanciers de lignée inconnue sont rendus à part."""
	par_cle = {e["key"]: e for e in entrees}
	pris = {p.get("nom") for l in lieux.values() for p in (l.get("pnj") or []) if p.get("nom")}
	noms, inconnus = {}, []
	for lid, lieu in sorted(lieux.items()):
		pnj = (lieu.get("pnj") or [{}])[0]
		if (lieu.get("lieu_parent") != cite or pnj.get("nom")
				or not str(pnj.get("character") or "").startswith("pnj:marchand_")):
			continue
		lignee = lignee_du_tenancier(lieu, par_cle.get(lid))
		if not lignee:
			inconnus.append(lid)
			continue
		noms[lid] = tirer_nom(lignee[0], lignee[1], random.Random(zlib.crc32(("nom|" + lid).encode())),
							  repertoire, pris)
	return noms, inconnus


def lieux_du_lot(docs_lot, cite):
	"""PURE. Ids des lieux de `cite` dans un import de boutiques (`--lot`)."""
	return {d["_id"] for d in docs_lot
			if isinstance(d, dict) and d.get("type") == "lieu" and d.get("lieu_parent") == cite}


def preparer(cite, sauf, doublons=False, refaire=(), source=None, ecraser=False, facade_seule=False,
			 lot=None):
	lieux = _lieux(source)
	# Boutiques pas encore importées : complétées depuis l'import du peuplement (le dump prime).
	# `lot` (un import d'ajouts à une cité déjà peuplée) restreint AUSSI le lot à ses boutiques :
	# sans cela, une cité sans manifeste régénérerait toutes les siennes.
	imp = lot or os.path.join(RACINE, "jsons", f"{_slug(cite)}_magasins_a_importer.json")
	seulement = None
	if os.path.exists(imp):
		docs_imp = _docs(imp)
		for d in docs_imp:
			if d.get("type") == "lieu":
				lieux.setdefault(d["_id"], d)
		if lot:
			seulement = lieux_du_lot(docs_imp, cite)
	elif lot:
		raise SystemExit(f"ERREUR : {lot} introuvable.")
	cite_nom = (lieux.get(cite) or {}).get("label") or NOMS_CITES.get(cite) or _slug(cite).capitalize()
	if seulement is not None:
		if not seulement:
			raise SystemExit(f"Aucune boutique de {cite} dans {lot}.")
		sauf = set(sauf) | {k for k, v in lieux.items() if v.get("lieu_parent") == cite and k not in seulement}
	conserves = {"portraits": {}, "images": {}}
	if doublons or refaire:
		entrees, conserves, ignores = (entrees_doublons(lieux, cite, cite_nom) if doublons
									   else ([], {"portraits": {}, "images": {}}, []))
		# `--refaire` l'emporte : l'entrée désignée REMPLACE celle des doublons.
		e_r, c_r, i_r = entrees_a_refaire(lieux, cite, cite_nom, refaire, ecraser, facade_seule)
		entrees = [e for e in entrees if e["key"] not in refaire] + e_r
		for genre in conserves:
			conserves[genre] = {k: v for k, v in conserves[genre].items() if k not in refaire} | c_r[genre]
		ignores += i_r
		entrees = [e for e in entrees if e["key"] not in sauf]
	else:
		entrees, ignores = entrees_de_cite(lieux, cite, cite_nom, sauf)
	ancien = {}
	if os.path.exists(_chemin_manifeste(cite)):
		ancien = _manifeste(cite)
		if ancien.get("batch"):
			raise SystemExit(f"Lot en cours : {ancien['batch']} — `recuperer` avant de re-préparer.")
	cles = {e["key"] for e in entrees}
	# Une boutique à REFAIRE perd ce qu'un lot précédent lui avait généré : la partie refaite
	# repart, la partie gardée revient au fichier actuel (`conserves`).
	for genre in ("portraits", "images"):
		for k in refaire:
			(ancien.get(genre) or {}).pop(k, None)
	# Tenancier dont la Lignée ou le sexe a changé depuis : son portrait ET sa façade repartent.
	for e in entrees:
		m = PORTRAIT_GENERIQUE.match((ancien.get("portraits") or {}).get(e["key"]) or "")
		if m and e.get("race") and (m.group(1).replace("humaine", "humain"), m.group(2).upper()) != (e["race"], e["sexe"]):
			for genre in ("portraits", "images"):
				(ancien.get(genre) or {}).pop(e["key"], None)
	# Images déjà générées conservées : seules les manquantes repartent. Mode doublons : la partie
	# qui n'est PAS en doublon compte comme acquise (fichier actuel), donc jamais régénérée.
	man = {"cite": cite, "modele": MODELE_GEMINI, "entrees": entrees, "batch": None, "source": source,
		   "portraits": {**{k: v for k, v in conserves["portraits"].items() if k in cles},
						 **{k: v for k, v in (ancien.get("portraits") or {}).items() if k in cles}},
		   "images": {**{k: v for k, v in conserves["images"].items() if k in cles},
					  **{k: v for k, v in (ancien.get("images") or {}).items() if k in cles}},
		   "lots": ancien.get("lots") or []}
	_ecrire_requetes(cite, man)
	_manifeste(cite, man)
	n_aub = sum(1 for e in entrees if not e.get("portrait"))
	print(f"{len(entrees)} lieux préparés ({len(entrees) - n_aub} boutique(s), {n_aub} auberge(s))"
		  f" → {os.path.relpath(_chemin_manifeste(cite), RACINE)}"
		  f" ({len(man['portraits'])} portrait(s), {len(man['images'])} façade(s) déjà générés)")
	_resume_lot(cite, man)
	for i in ignores:
		print("  ignoré :", i)


def soumettre(cite):
	man = _manifeste(cite)
	if man.get("batch"):
		raise SystemExit(f"Déjà soumis : {man['batch']} — `etat` pour suivre.")
	n = _ecrire_requetes(cite, man)
	if not n:
		raise SystemExit("Rien à soumettre : toutes les images sont générées — `appliquer`.")
	man["batch"] = soumettre_lot(_chemin_requetes(cite), man["modele"], f"images-{cite}-{len(man['lots']) + 1}")
	_manifeste(cite, man)
	print(f"Lot soumis ({n} requête(s)) :", man["batch"])


def etat(cite):
	man = _manifeste(cite)
	if not man.get("batch"):
		raise SystemExit("Aucun lot en cours.")
	s = statut_lot(man["batch"])
	meta = s.get("metadata") or s
	print(man["batch"], "→", meta.get("state"), "| stats :", meta.get("batchStats"))
	return meta.get("state"), s.get("done")


def recuperer(cite):
	"""Écrit portraits (pnj/) et façades (towns/) du lot, CLÔT le lot (`lots`) et réécrit
	requetes.jsonl avec la suite : les façades dont le portrait vient d'arriver, et les échecs."""
	man = _manifeste(cite)
	if not man.get("batch"):
		raise SystemExit("Aucun lot en cours.")
	par_cle = {e["key"]: e for e in man["entrees"]}
	ecrites, erreurs = 0, []
	for cle, part, r in reponses_lot(man["batch"]):
		genre, _, lid = (cle or "").partition("|")
		e = par_cle.get(lid)
		cible = {"portrait": man["portraits"], "image": man["images"]}.get(genre)
		if e is None or cible is None or lid in cible:
			continue
		if not part:
			erreurs.append(f"{cle} : {json.dumps(r.get('error') or r)[:200]}")
			continue
		dossier = DOSSIER_PNJ if genre == "portrait" else DOSSIER_TOWNS
		nom, motif = _ecrire_image(dossier, e[genre]["base"], part, set(cible.values()),
								   (e.get("ecrase") or {}).get(genre))
		if not nom:
			erreurs.append(f"{cle} : {motif}")
			continue
		cible[lid] = nom
		ecrites += 1
	man["lots"].append(man["batch"])
	man["batch"] = None
	_ecrire_requetes(cite, man)
	_manifeste(cite, man)
	print(f"{ecrites} image(s) écrite(s) ; {len(erreurs)} échec(s) — "
		  f"{len(man['portraits'])} portrait(s), {len(man['images'])}/{len(man['entrees'])} façade(s)")
	for e in erreurs:
		print("  ✗", e)
	_resume_lot(cite, man)


def avancer(cite):
	"""L'étape suivante, quelle qu'elle soit : soumettre (PAYANT), suivre, récupérer puis
	resoumettre la suite. À rejouer jusqu'à « terminé »."""
	man = _manifeste(cite)
	if man.get("batch"):
		state, done = etat(cite)
		if state in ETATS_ECHOUES:
			print("⚠ Lot en échec : retiré, ses requêtes repartiront au prochain `avancer`.")
			man["lots"].append(man["batch"])
			man["batch"] = None
			_manifeste(cite, man)
			return
		if state not in ETATS_REUSSIS and not done:
			print("En cours — rejouer `avancer` plus tard.")
			return
		recuperer(cite)
		man = _manifeste(cite)
	if requetes_faisables(man):
		soumettre(cite)
	else:
		print("Terminé : toutes les images sont générées — `appliquer`.")


def essai(cite, seulement, limite):
	"""Gemini INTERACTIF (~0,04 €/image) dans dev/batch/<cite>/images/essais/ : ni pnj/, ni towns/,
	ni le manifeste ne bougent — pour juger les gabarits avant de payer le lot. Une boutique coûte
	deux images : son portrait, puis sa façade qui le joint."""
	man = _manifeste(cite)
	dossier = os.path.join(_dossier(cite), "essais")
	os.makedirs(dossier, exist_ok=True)
	a_faire = [e for e in man["entrees"] if not seulement or e["key"] in seulement]
	if limite:
		a_faire = a_faire[:limite]
	def _refait_portrait(e):
		return bool(e.get("portrait")) and "portrait" in (e.get("doublon") or ["portrait"])

	n = sum(2 if _refait_portrait(e) else 1 for e in a_faire)
	print(f"{n} essai(s), ≈ {n * EUR_PAR_IMAGE_INTERACTIF:.2f} €")

	def _un(requete, base):
		t0 = time.time()
		_, rep = _http(f"{API}/v1beta/models/{man['modele']}:generateContent", requete)
		part = image_de_reponse(json.loads(rep))
		if not part:
			print(f"  ✗ {base} : {rep.decode('utf-8', 'replace')[:300]}", flush=True)
			return None
		nom, motif = _ecrire_image(dossier, base, part, ())
		print(f"  {nom or '✗ ' + motif} ({time.time() - t0:.0f} s)", flush=True)
		return nom

	for e in a_faire:
		print(e["key"])
		chemin = None
		if _refait_portrait(e):
			portrait = _un(_requete(e, "portrait"), e["portrait"]["base"])
			if not portrait:
				continue
			chemin = os.path.join(dossier, portrait)
		elif man["portraits"].get(e["key"]):   # portrait conservé : c'est lui que la façade joint
			chemin = os.path.join(DOSSIER_PNJ, man["portraits"][e["key"]])
		_un(_requete(e, "image", chemin), e["image"]["base"])


def generer(cite, seulement, limite, essai=False):
	"""Façades par ComfyUI, pour les boutiques dont le portrait est récupéré. `essai` : écrit dans
	dev/batch/<cite>/images/essais/, sans toucher au manifeste ni à `towns/`."""
	man = _manifeste(cite)
	if man.get("batch"):
		raise SystemExit(f"Lot en cours : {man['batch']} — `recuperer` d'abord.")
	try:
		_comfy("/system_stats")
	except (urllib.error.URLError, OSError):
		raise SystemExit(f"ERREUR : ComfyUI injoignable sur {COMFY} — lancer "
						 "C:\\ComfyUI_windows_portable\\run_telluris.bat.")
	_liberer()
	dossier = DOSSIER_TOWNS
	if essai:
		dossier = os.path.join(_dossier(cite), "essais")
		os.makedirs(dossier, exist_ok=True)
	a_faire = [e for e in man["entrees"] if e["key"] in man["portraits"]
			   and (essai or e["key"] not in man["images"]) and (not seulement or e["key"] in seulement)]
	if limite:
		a_faire = a_faire[:limite]
	print(f"{len(a_faire)} image(s) à générer")
	for i, e in enumerate(a_faire, 1):
		t0 = time.time()
		wf = _workflow(e["image"]["prompt"], zlib.crc32(e["key"].encode()), _envoyer_portrait(man["portraits"][e["key"]]))
		pid = json.loads(_comfy("/prompt", {"prompt": wf}))["prompt_id"]
		while True:
			h = json.loads(_comfy(f"/history/{pid}")).get(pid)
			if h:
				break
			time.sleep(2)
		_liberer()
		if (h.get("status") or {}).get("status_str") != "success":
			print(f"  ✗ {e['key']} : {json.dumps((h.get('status') or {}).get('messages', [])[-1:])[:400]}")
			continue
		im = next(im for o in h["outputs"].values() for im in o.get("images", []))
		png = _comfy("/view?" + urllib.parse.urlencode(
			{"filename": im["filename"], "subfolder": im.get("subfolder", ""), "type": im.get("type", "output")}))
		rejet = image_degeneree(*_mesures(png))
		if rejet:
			print(f"  ✗ {e['key']} : image {rejet} (GPU), non écrite — relancer `generer`", flush=True)
			continue
		nom = nom_libre(dossier, e["image"]["base"], ".png", () if essai else set(man["images"].values()))
		with open(os.path.join(dossier, nom), "wb") as f:
			f.write(png)
		if not essai:
			man["images"][e["key"]] = nom
			_ecrire_requetes(cite, man)
			_manifeste(cite, man)
		print(f"  [{i}/{len(a_faire)}] {nom} ← {e['key']} ({time.time() - t0:.0f} s)", flush=True)


def _repertoire_noms():
	"""Répertoire du recrutement et tirage de dev/gen_spec_rhemi.py (même règle que Rhemi et
	Chartres : prénom mutualisé compris), relus du SOURCE sans importer `utils` (base)."""
	sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
	from gen_spec_rhemi import constantes_source, tirer_nom
	rep = constantes_source(os.path.join(RACINE, "utils", "recrutement.py"),
							{"PRENOMS", "NOMS", "PRENOM_RACE_MUTUALISEE", "PRENOM_MUTUALISE_PROBA"})
	return rep, tirer_nom


def portrait_facade(cite, facade, race, sexe, categorie):
	"""Gemini INTERACTIF (~0,04 €) : portrait du tenancier d'une façade de `towns/` GARDÉE pour un
	lieu ultérieur. Écrit dans `pnj/` (prochain nom libre) et inscrit la paire dans
	dev/batch/<cite>/images/reserve.json — aucun lieu n'y est rattaché, aucun import."""
	chemin = images_relais.chemin(os.path.join(DOSSIER_TOWNS, facade))
	if not chemin:
		raise SystemExit(f"ERREUR : {facade} absente de towns/.")
	cite_nom = (_lieux().get(cite) or {}).get("label") or NOMS_CITES.get(cite) or _slug(cite).capitalize()
	requete = requete_gemini(prompt_tenancier_depuis_facade(race, sexe.upper(), categorie, cite_nom),
							 _portrait_b64(chemin))
	_, rep = _http(f"{API}/v1beta/models/{MODELE_GEMINI}:generateContent", requete)
	part = image_de_reponse(json.loads(rep))
	if not part:
		raise SystemExit(f"✗ {rep.decode('utf-8', 'replace')[:300]}")
	nom, motif = _ecrire_image(DOSSIER_PNJ, f"marchand_{race}_{sexe.lower()}_{categorie}", part, ())
	if not nom:
		raise SystemExit(f"✗ {motif}")
	fichier = os.path.join(_dossier(cite), "reserve.json")
	reserve = json.load(open(fichier, encoding="utf-8")) if os.path.exists(fichier) else []
	reserve.append({"facade": facade, "portrait": nom, "race": race, "sexe": sexe.upper(),
					"categorie": categorie, "cite": cite})
	with open(fichier, "w", encoding="utf-8") as f:
		json.dump(reserve, f, ensure_ascii=False, indent="\t")
	print(f"{nom} ← {facade} (réserve : {os.path.relpath(fichier, RACINE)})")


def appliquer(cites, source=None):
	"""UN SEUL import pour toutes les `cites` (liste ou chaîne « a,b ») — consigne de l'auteur
	(10/10) : le moins de fichiers à importer possible. `pnj[0].portrait`, `image` et — marchand de
	la cité qui n'en a pas — `pnj[0].nom`, sur des lieux relus de `source` (export frais) sinon du
	dump le plus récent. ⚠️ PUT complet : un doc relu trop vieux écraserait les stocks d'entre-temps."""
	cites = [c for c in (cites.split(",") if isinstance(cites, str) else cites) if c]
	sortie = []
	for cite in cites:
		sortie += _maj_de_cite(cite, source)
	nom = (f"images_magasins_{_slug(cites[0])}_a_importer.json" if len(cites) == 1
		   else "images_magasins_a_importer.json")
	chemin = os.path.join(RACINE, "jsons", nom)
	with open(chemin, "w", encoding="utf-8") as f:
		json.dump(sortie, f, ensure_ascii=False, indent="\t")
		f.write("\n")
	print(f"{len(sortie)} lieu(x) → {os.path.relpath(chemin, RACINE)}")


def _maj_de_cite(cite, source=None):
	"""Les lieux mis à jour d'une cité (cf. `appliquer`)."""
	man = _manifeste(cite)
	source = source or man.get("source")
	lieux = _lieux(source)
	cite_lieux = {k: v for k, v in lieux.items() if v.get("lieu_parent") == cite}
	# Portraits et façades du manifeste posés AVANT de nommer : la lignée se lit sur le portrait.
	maj = {}
	for cle in sorted(set(man["portraits"]) | set(man["images"])):
		if cle not in lieux:
			continue
		doc = json.loads(json.dumps(lieux[cle]))
		if cle in man["portraits"]:
			doc["pnj"][0]["portrait"] = man["portraits"][cle]
		if cle in man["images"]:
			doc["image"] = man["images"][cle]
		maj[cle] = doc
	repertoire, tirer = _repertoire_noms()
	noms, inconnus = noms_manquants({**lieux, **maj}, cite, man["entrees"], repertoire, tirer)
	for lid, nom in noms.items():
		doc = maj.get(lid) or json.loads(json.dumps(lieux[lid]))
		doc["pnj"][0]["nom"] = nom
		maj[lid] = doc
	absents = sorted((set(man["portraits"]) | set(man["images"])) - set(lieux))
	sortie = [maj[k] for k in sorted(maj)]
	print(f"source : {os.path.relpath(source, RACINE) if source else 'dump le plus récent'} "
		  f"({len(cite_lieux)} lieux de la cité) ; {len(noms)} nom(s) de tenancier ajouté(s)")
	for lid in inconnus:
		print(f"  ⚠ {lid} : lignée du tenancier inconnue, pas de nom")
	if absents:
		print(f"⚠ {cite} : {len(absents)} lieu(x) absents du dump : exporter un dump puis relancer.")
	return sortie


def main():
	try:
		sys.stdout.reconfigure(encoding="utf-8", errors="replace")
	except Exception:
		pass
	p = argparse.ArgumentParser()
	p.add_argument("etape", choices=["preparer", "avancer", "essai", "soumettre", "etat", "recuperer",
									 "generer", "appliquer", "portrait_facade"])
	p.add_argument("--cite", required=True, help="ex. lieu:chartres ; appliquer : plusieurs, séparées par des virgules → UN fichier")
	p.add_argument("--sauf", default="", help="lieux à exclure, séparés par des virgules")
	p.add_argument("--seulement", default="", help="ne générer que ces lieux, séparés par des virgules")
	p.add_argument("--limite", type=int, default=0, help="nombre maximal de lieux à générer")
	p.add_argument("--essai", action="store_true", help="générer dans dev/batch/<cite>/images/essais/")
	p.add_argument("--facade", default="", help="portrait_facade : image de towns/ dont on tire le tenancier")
	p.add_argument("--race", default="", help="portrait_facade : lignée du tenancier (humain, elfe, nain, hobbit, ogre, felin, oni)")
	p.add_argument("--sexe", default="", help="portrait_facade : M ou F")
	p.add_argument("--categorie", default="", help="portrait_facade : métier (clé de METIERS)")
	p.add_argument("--source", default="",
				   help="preparer/appliquer : export de lieux plus frais que le dump (il le remplace pour ces lieux)")
	p.add_argument("--facade-seule", action="store_true",
				   help="preparer --refaire --ecraser : n'écraser que la façade, garder le portrait")
	p.add_argument("--ecraser", action="store_true",
				   help="preparer --refaire : portrait ET façade refaits, réécrits sous leurs noms actuels")
	p.add_argument("--refaire", default="",
				   help="preparer : boutiques à refaire (façade ; portrait aussi s'il n'est pas marchand_*), séparées par des virgules")
	p.add_argument("--lot", default="",
				   help="preparer : import de boutiques à ajouter (ex. jsons/caves_negoces_a_importer.json) — seules les siennes sont préparées")
	p.add_argument("--doublons", action="store_true",
				   help="preparer : seulement les façades/portraits de marchands partagés avec un autre lieu")
	a = p.parse_args()
	if a.etape == "preparer":
		preparer(a.cite, {s for s in a.sauf.split(",") if s}, a.doublons,
				 {s for s in a.refaire.split(",") if s}, a.source or None, a.ecraser, a.facade_seule,
				 a.lot or None)
	elif a.etape == "essai":
		essai(a.cite, {s for s in a.seulement.split(",") if s}, a.limite)
	elif a.etape == "portrait_facade":
		if a.race not in LIGNEES or a.sexe.upper() not in ("M", "F") or a.categorie not in METIERS:
			raise SystemExit("ERREUR : --race, --sexe (M/F) et --categorie (clé de METIERS) requis.")
		portrait_facade(a.cite, a.facade, a.race, a.sexe, a.categorie)
	elif a.etape == "generer":
		generer(a.cite, {s for s in a.seulement.split(",") if s}, a.limite, a.essai)
	else:
		if a.etape == "appliquer":
			appliquer(a.cite, a.source or None)
		else:
			{"avancer": avancer, "soumettre": soumettre, "etat": etat, "recuperer": recuperer}[a.etape](a.cite)


if __name__ == "__main__":
	main()

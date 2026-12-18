# utils/auberge.py
# Tavernes : ce qu'on FAIT dans une auberge — s'asseoir à une table et s'y parler, épingler
# une annonce au tableau d'information, et passer la nuit.
#
# ⚠️ C'est le PREMIER canal entre JOUEURS du jeu (les docs `character:*` sont cloisonnés par
# la garde d'appartenance de `get_selected_character`). Tout ce qui vient d'un joueur est donc
# BORNÉ ici et ÉCHAPPÉ au rendu — Convention §9. ⚠️ `nettoyer_ligne`/`nettoyer_texte`
# n'échappent RIEN : échapper au serveur ET au client produirait un double échappement.
#
# ⚠️ La nuit n'AVANCE aucune horloge : le calendrier est CALCULÉ sur l'epoch réel, le même
# pour tous (`utils/calendrier.py`). Elle est en revanche BORNÉE par lui : une nuit par jour
# de Telluris et par personnage, et le monde partagé (étals, recrues) ne tourne qu'à la
# PREMIÈRE nuit d'un jour dans une cité (doc d'état `nuit_cite:*`). Les messages périment PARESSEUSEMENT
# sur l'epoch réel, comme les offres de quêtes — aucun tick de fond, ici pas plus qu'ailleurs.
#
# Logique pure : accès base injectés (`find_docs_fn`/`get_doc_fn`/`delete_doc_fn`), on MUTE
# sans sauver — l'appelant persiste. World-vars lues VIA le module `character_stats`, jamais
# en `from … import` (la valeur serait figée à l'import, le réglage à chaud sans effet).

import re
import time
import uuid

from models import character_stats
from models.character_stats import BaseStats, compute_derived_stats
from utils.characters import sync_equipment_bonus, item_ref_id, item_sous_categorie
from utils.consommables import caracts_avec_buffs
from utils import expedition
from utils import calendrier
from utils.animations import est_son

TYPE_TABLE = "table"
TYPE_MESSAGE = "message"

SUPPORT_TABLE = "table"
SUPPORT_TABLEAU = "tableau"

# Sous-catégories exigées pour épingler une annonce, et celles qui se DÉPENSENT. La
# distinction est déjà dans la donnée et on ne fait que la suivre : `item:Papier` et
# `item:Encre` sont des `composant` — ils partent avec l'avis —, `item:Plume_d_oie` est un
# `outil`, il sert et ressert. Écrire coûte donc quelque chose à chaque fois, et le
# scriptorium (qui produit le papier et approvisionne l'encre) y gagne un débouché.
# ⚠️ `FOURNITURES_CONSOMMEES` doit rester un SOUS-ENSEMBLE de `FOURNITURES_ANNONCE` : on ne
# dépense que ce qu'on a d'abord exigé.
FOURNITURES_ANNONCE = ("papier", "encre", "plume_a_ecrire")
FOURNITURES_CONSOMMEES = ("papier", "encre")

# Nombre de lignes du log de la nuit. Assez pour couvrir l'attente des dizaines d'étals,
# assez peu pour ne pas lasser à la troisième nuit. ⚠️ Ici et non dans le router : `/play`
# sert le même log au bouton de la sidebar, les deux doivent tirer le même nombre de lignes.
NUIT_LOG_LIGNES = 7

# Repli du log de la nuit. ⚠️ Le champ `nuit_messages` du doc `lieu:*` PRIME (cf.
# `messages_nuit`) : le défaut de code rend la mécanique jouable sans aucun import, la donnée
# donne ensuite sa couleur à chaque auberge.
MESSAGES_NUIT = [
	"On pousse les bancs contre le mur ; la salle se vide par petits groupes.",
	"Le feu tombe en braises et personne ne le relance.",
	"Quelqu'un chante faux dans l'escalier, puis se tait.",
	"La paillasse sent le foin sec et la fumée froide.",
	"Dehors, une charrette passe sur les pavés et s'éloigne.",
	"Un convive ronfle derrière la cloison.",
	"Les volets battent une fois, deux fois, et se calment.",
	"Le tenancier compte sa recette à voix basse.",
	"On tire l'eau du puits dans la cour ; le seau cogne la margelle.",
	"Les premiers chariots des étals roulent vers la place, avant l'aube.",
	"Une odeur de pain chaud monte des cuisines.",
	"Le jour se lève gris sur les toits ; la nuit vous a lavé les jambes.",
	"Le dernier client éteint sa chandelle et monte l'escalier.",
	"Une chaise grince dans la salle commune, puis tout redevient silencieux.",
	"Le bois humide crépite faiblement dans l'âtre.",
	"Une porte se ferme doucement à l'autre bout du couloir.",
	"On entend les pas lourds du tenancier vérifier les chambres.",
	"Une odeur de bière renversée flotte encore près du comptoir.",
	"Quelqu'un tousse derrière une cloison avant de retomber dans le sommeil.",
	"Le vent siffle sous la porte et fait trembler la flamme de votre bougie.",
	"Un cheval tape du sabot dans l'écurie située sous la fenêtre.",
	"Les chaînes d'une armure suspendue tintent lorsque quelqu'un passe dans le couloir.",
	"Un rat détale sous les planches avant de disparaître dans l'ombre.",
	"Le plancher craque régulièrement sous les pas du tenancier qui fait sa ronde.",
	"Dans la chambre voisine, on chuchote encore avant que les voix ne s'éteignent.",
	"Une odeur de soupe refroidie flotte dans l'escalier.",
	"Quelqu'un descend chercher de l'eau, puis remonte en faisant grincer les marches.",
	"Une bûche s'effondre dans l'âtre avec un bref nuage d'étincelles.",
	"Les chevaux soufflent doucement dans l'écurie tandis que la nuit avance.",
	"Un volet mal fermé claque contre son battant avant d'être finalement attaché.",
	"Au loin, une cloche sonne l'heure et réveille brièvement les dormeurs.",
	"Le ronflement d'un voyageur traverse les murs trop fins de l'auberge.",
	"Une goutte tombe régulièrement d'une gouttière sur la pierre de la cour.",
	"Le tenancier range les dernières chopes avant de monter se coucher.",
	"Une faible lumière filtre sous la porte de la cuisine, puis disparaît.",
	"Les premières voix du matin montent de la rue tandis que l'auberge s'éveille.",
]
MESSAGES_NUIT_LOGEMENT = [
	"Le feu s'éteint lentement dans l'âtre tandis que la maison plonge dans le silence.",
	"Le vent fait craquer quelques poutres avant que tout redevienne calme.",
	"Une goutte tombe quelque part dans la maison, à intervalles réguliers.",
	"Les volets claquent doucement sous une rafale, puis se taisent.",
	"Le bois du plancher travaille dans la nuit et fait craquer les murs.",
	"Une tuile glisse légèrement sur le toit avant de se stabiliser.",
	"On entend la pluie commencer à tomber contre les fenêtres.",
	"Le vent siffle dans une fente de la fenêtre et fait vaciller la flamme.",
	"Une braise éclate dans l'âtre et projette quelques étincelles.",
	"Les dernières braises rougissent encore avant de disparaître.",
	"Un courant d'air traverse la pièce lorsque la cheminée tire soudainement.",
	"Quelque chose gratte derrière une cloison, puis le bruit cesse.",
	"Un oiseau nocturne appelle au loin, derrière les maisons.",
	"Les bruits de la rue s'éteignent peu à peu jusqu'à laisser place au silence.",
	"Une charrette passe devant la maison et fait vibrer légèrement les vitres.",
	"Des pas résonnent dans la rue, puis s'éloignent rapidement.",
	"Une porte claque au loin et réveille brièvement les dormeurs.",
	"Le silence de la nuit n'est interrompu que par le tic-tac discret d'une horloge.",
	"Une vieille poutre craque au-dessus de vous avant de retrouver son calme.",
	"Le logement semble différent dans l'obscurité, plus vaste et plus silencieux.",
	"Une faible odeur de cendre froide flotte encore dans la pièce.",
	"Le froid s'infiltre lentement par les interstices des fenêtres.",
	"Les couvertures retiennent enfin la chaleur accumulée pendant la soirée.",
	"Le sommeil vous gagne tandis que les derniers bruits de la maison disparaissent.",
	"Un rêve vous emporte alors que le feu n'est plus qu'une lueur rouge.",
	"Au milieu de la nuit, le vent se lève et fait trembler les volets.",
	"Une pluie fine tambourine contre le toit pendant quelques instants.",
	"Le silence est si profond que vous entendez votre propre respiration.",
	"Une souris traverse discrètement la pièce avant de disparaître sous un meuble.",
	"Une odeur de bois, de pierre et de feu froid accompagne votre sommeil.",
	"Le logement reste immobile tandis que la nuit avance lentement.",
	"Une chouette hulule quelque part au-delà des fenêtres.",
	"Le ciel s'éclaircit à peine derrière les volets encore fermés.",
	"Les premières lueurs de l'aube passent entre les battants des volets.",
	"Un coq chante au loin et annonce la fin de la nuit.",
	"Les premiers bruits de la rue commencent à revenir autour de la maison.",
	"Une lumière grise entre peu à peu dans la pièce tandis que vous émergez du sommeil.",
	"Le jour se lève sur votre logement, calme et silencieux après la nuit.",
	"Une poutre semble gémir sous le poids du toit avant que la maison ne retrouve son calme.",
	"Le bois refroidi de l'âtre laisse échapper un petit craquement sec.",
	"Un souffle froid descend de l'escalier et traverse la pièce sans bruit.",
	"Les rideaux bougent légèrement malgré les fenêtres fermées.",
	"Une branche frotte contre le mur extérieur au rythme du vent.",
	"Le toit laisse entendre quelques petits craquements tandis que la température baisse.",
	"Un bruit sourd résonne dans la maison, sans que personne ne semble se réveiller.",
	"Une goutte tombe du rebord d'une fenêtre et éclabousse le sol.",
	"Le vent s'engouffre sous la porte et fait frissonner la flamme d'une chandelle.",
	"Une chandelle oubliée achève de se consumer et laisse la pièce dans l'obscurité.",
	"Une faible lueur de lune dessine les contours des meubles à travers les volets.",
	"Les ombres des branches dansent un instant sur le mur avant de disparaître.",
	"Une odeur de terre humide entre par une fenêtre mal fermée.",
	"Quelqu'un tousse dans une maison voisine, puis la nuit reprend ses droits.",
	"Un chien aboie une seule fois dans la rue avant de se rendormir.",
	"Des sabots frappent brièvement les pavés, puis leur écho s'éloigne.",
	"Un garde appelle au loin dans la rue, sa voix étouffée par les maisons.",
	"Le tintement lointain d'une cloche marque une heure de plus dans la nuit.",
	"Une fenêtre s'ouvre quelque part dans le voisinage, puis se referme presque aussitôt.",
	"Une voix murmure derrière un mur avant de s'éteindre dans le silence.",
	"Le logement craque doucement comme s'il s'éveillait avant de replonger dans le sommeil.",
	"Le vent tourne autour de la maison et fait gémir la cheminée.",
	"Quelques gouttes frappent le rebord de pierre de la fenêtre.",
	"Une bourrasque soulève la poussière froide déposée près de la porte.",
	"Le parfum du repas du soir persiste encore faiblement dans la pièce.",
	"Une odeur de soupe refroidie et de bois brûlé flotte encore dans l'air.",
	"Le linge suspendu près de l'âtre a refroidi pendant la nuit.",
	"Les meubles projettent de longues silhouettes dans la faible lumière.",
	"Une toile d'araignée tremble doucement dans un courant d'air.",
	"Le plancher froid craque sous un mouvement à l'étage, puis tout redevient immobile.",
	"Un bruit de vaisselle vient de la pièce voisine avant de disparaître.",
	"Le vent soulève quelques feuilles mortes qui raclent contre la porte.",
	"Une branche frappe trois fois contre le volet avant que le vent ne l'emporte ailleurs.",
	"Une pluie plus forte réveille brièvement la maison avant de s'apaiser.",
	"Le tonnerre gronde très loin, sans que l'orage ne semble se rapprocher.",
	"Une éclaircie laisse entrer un mince rayon de lune entre deux nuages.",
	"Le silence revient après une courte rafale qui a fait vibrer toute la maison.",
	"Le feu éteint laisse derrière lui une chaleur faible mais encore perceptible.",
	"Les pierres de l'âtre diffusent leurs dernières traces de chaleur dans la pièce.",
	"Le froid de l'aube commence à remplacer doucement la chaleur de la nuit.",
	"Une première lumière rosée apparaît derrière les volets.",
	"Les bruits d'un voisin qui se lève annoncent que la nuit touche à sa fin.",
	"Une porte s'ouvre dans la rue et laisse entrer un bref éclat de voix.",
	"Un marchand prépare déjà son étal quelque part dans le quartier.",
	"Des pas pressés commencent à résonner dans les rues encore désertes.",
	"Une cloche sonne au loin et marque le début d'une nouvelle journée.",
	"Les oiseaux commencent à chanter timidement derrière les toits.",
	"Le logement s'emplit peu à peu des bruits familiers du matin.",
	"Une odeur de pain chaud commence à flotter depuis une maison voisine.",
	"Le jour gagne lentement la pièce et repousse les dernières ombres.",
	"Le silence nocturne disparaît peu à peu sous les premiers bruits du quartier.",
	"Après plusieurs heures de calme, la maison recommence doucement à vivre.",
	
	"Pourquoi les monstres existent-ils dans un monde où les hommes cherchent simplement à vivre en paix ?",
    "Qui étaient réellement les trois frères qui ont découvert les premiers portails ?",
    "Comment les anciens ont-ils appris à créer des portails sans disposer des connaissances que possèdent les Architectes aujourd'hui ?",
    "Pourquoi certains anciens portails sont-ils encore parfaitement stables après tant de générations ?",
    "Qu'est-ce qui a réellement provoqué la grande vague de mana ?",
    "Pourquoi personne ne sait-il d'où venait la grande vague de mana ?",
    "Pourquoi les cristaux de mana sont-ils si rares en dehors des donjons ?",
    "D'où vient réellement la magie qui traverse Telluris ?",
    "Pourquoi certains monstres semblent-ils exister depuis bien avant les premiers donjons ?",
    "Comment les premiers hommes ont-ils survécu avant l'existence des cités fortifiées ?",
    "Pourquoi les différentes Lignées d'Anthropes sont-elles si différentes alors qu'elles peuvent toutes avoir des enfants ensemble ?",
    "Pourquoi les anciennes cartes comportent-elles autant de régions que personne ne semble avoir explorées ?",
    "Que savent réellement les Templiers sur ce qui se trouve derrière les portails qu'ils gardent ?",
    "Pourquoi les Architectes gardent-ils certains savoirs sur les portails aussi secrets ?",
    "D'où vient la magie Sainte que les Paladins utilisent pour soigner les blessés ?",
    "Pourquoi les peuples de Telluris racontent-ils des histoires si différentes sur les dieux ?",
    "Les dieux interviennent-ils réellement dans la vie des Anthropes, ou est-ce seulement ce que nous voulons croire ?",
    "Pourquoi certains anciens récits parlent-ils de royaumes qui ne figurent sur aucune carte de Telluris ?",
    "Que pensent réellement les Templiers lorsqu'ils voient quelque chose sortir d'un portail qu'ils ne comprennent pas ?",
    "Pourquoi certains donjons semblent-ils obéir à des règles différentes de celles de notre monde ?",
    "Comment peut-on être certain que les frontières connues de Telluris sont réellement les limites du monde ?",
    "Pourquoi trouve-t-on parfois dans les ruines des objets dont personne ne comprend l'usage ?",
    "Qui a construit les premières cités et pourquoi ont-elles été établies à ces endroits précis ?",
    "Pourquoi les anciens récits parlent-ils parfois de choses que personne ne peut plus expliquer aujourd'hui ?",
    "Est-ce que les Architectes comprennent réellement les portails, ou savent-ils seulement reproduire ce que les anciens leur ont transmis ?",
]

def now_epoch() -> int:
	"""Epoch entier — miroir de `montures.now_epoch`. Local et non emprunté à `utils.quetes`
	(sa `now_epoch` est la source unique du jeu) : ce module doit rester léger, et importer
	`quetes` tirerait bois + expedition + recrutement + marche derrière lui."""
	return int(time.time())


def lieu_est_taverne(lieu_doc: dict) -> bool:
	"""Une taverne = `categorie: "auberge"` OU tag `"taverne"`. Miroir exact de
	`montures.lieu_vend_montures` : le OU évite toute migration et permet d'ouvrir la salle
	commune à un autre lieu (une salle de guilde, une halte) sans une ligne de code."""
	if not lieu_doc:
		return False
	return (lieu_doc.get("categorie") == "auberge"
			or "taverne" in (lieu_doc.get("tags") or []))


# Musique d'ambiance des tavernes : TOUT fichier jouable du sous-dossier (celui de la RÉGION du
# lieu, `taverne/<region>/`, sinon la racine), tiré au hasard par le client
# (`demarrerMusique({fichiers})`, scripts/sons.js). Ajouter un morceau = déposer le fichier, rien d'autre.
# Volume sous celui d'un donjon (0,5) : la salle commune se lit.
MUSIQUE_TAVERNE_DOSSIER = "taverne"
MUSIQUE_TAVERNE_VOLUME = 0.35


_REGION_DOSSIER = re.compile(r"^[a-z0-9_]+$")


def _sons_du_dossier(dossier: str, lister_fn) -> list[str]:
	"""Fichiers jouables DIRECTEMENT dans `dossier` (relatif à la sonothèque), triés ; les
	sous-dossiers régionaux de la racine sont écartés par `est_son` (pas d'extension de son)."""
	try:
		noms = lister_fn(dossier) or []
	except OSError:
		return []
	return sorted(f"{dossier}/{n}" for n in noms
		if n and not n.startswith(".") and "/" not in n and "\\" not in n and est_son(n))


def musique_taverne(lieu_doc: dict, lister_fn, region: str | None = None) -> dict | None:
	"""`{fichiers: ["taverne/…", …], volume}` pour une taverne, sinon None (lieu non taverne,
	dossier absent ou sans fichier jouable). `lister_fn(dossier)` → noms d'un dossier relatif à
	la sonothèque (injecté : pur). LOCALISÉE : une taverne de la région `region` (clé de
	`rules:regions`, `zones.region_de`) joue `taverne/<region>/` s'il a un fichier jouable,
	sinon la RACINE de `taverne/` (répertoire commun). Pas de mélange : la région remplace."""
	if not lieu_est_taverne(lieu_doc):
		return None
	fichiers = []
	if region and _REGION_DOSSIER.match(region):
		fichiers = _sons_du_dossier(f"{MUSIQUE_TAVERNE_DOSSIER}/{region}", lister_fn)
	fichiers = fichiers or _sons_du_dossier(MUSIQUE_TAVERNE_DOSSIER, lister_fn)
	if not fichiers:
		return None
	return {"fichiers": fichiers, "volume": MUSIQUE_TAVERNE_VOLUME}


# ── Bornage des saisies joueur ──────────────────────────────────────────────────
# ⚠️ On BORNE, on n'ÉCHAPPE PAS (Convention §9). `<`, `&`, `'` traversent intacts ; c'est
# `escapeHtml` au rendu qui les neutralise. Calqués sur `recrutement.nettoyer_nom_compagnie`.

def nettoyer_ligne(brut, max_len: int) -> str:
	"""Borne une saisie d'UNE ligne : coercition `str`, retrait des non-imprimables (dont
	les zero-width), écrasement des blancs en espaces simples, troncature dure.
	Rend `""` s'il ne reste rien — à l'appelant d'en faire un 422."""
	texte = "" if brut is None else str(brut)
	texte = "".join(" " if c in "\t\n\r\f\v" else c
					for c in texte if c.isprintable() or c in "\t\n\r\f\v")
	return " ".join(texte.split())[:max(0, int(max_len or 0))]


def nettoyer_texte(brut, max_len: int, max_lignes: int = 20) -> str:
	"""Borne une saisie MULTI-LIGNE (une annonce de 800 signes en est une) en PRÉSERVANT les
	sauts de ligne — c'est toute la différence avec `nettoyer_ligne`, qui les écraserait.
	Chaque ligne est normalisée séparément, les lignes vides consécutives sont réduites à une
	seule, et le tout est borné en nombre de lignes PUIS en longueur totale."""
	texte = "" if brut is None else str(brut)
	texte = texte.replace("\r\n", "\n").replace("\r", "\n")
	lignes: list[str] = []
	for brute in texte.split("\n"):
		ligne = nettoyer_ligne(brute, max_len)
		if ligne:
			lignes.append(ligne)
		elif lignes and lignes[-1]:
			lignes.append("")          # une seule ligne vide de séparation, jamais deux
	while lignes and not lignes[-1]:
		lignes.pop()
	return "\n".join(lignes[:max(1, int(max_lignes or 1))])[:max(0, int(max_len or 0))]


def nom_affichable(character: dict) -> str:
	"""Le nom que le message portera aux yeux des AUTRES joueurs. ⚠️ Dénormalisé à
	l'écriture, et ce n'est pas une commodité : relire le `character:*` de l'auteur au rendu
	serait N lectures par sondage ET buterait sur la garde d'appartenance (on n'a pas le
	droit de lire le personnage d'un autre joueur). Re-borné ici par ceinture — le champ est
	déjà borné à la création du personnage."""
	brut = f"{(character or {}).get('prenom', '')} {(character or {}).get('nom', '')}"
	return nettoyer_ligne(brut, 61) or "Un inconnu"


def portrait_de(character: dict) -> dict:
	"""Le portrait que le message portera — miroir de `nom_affichable`, et dénormalisé pour
	les MÊMES deux raisons : relire le `character:*` de l'auteur à chaque sondage serait N
	lectures d'un type EXCLU du cache de requête, et on n'a pas le droit de lire le
	personnage d'un autre joueur.

	Le cadrage voyage avec (`portrait_zoom`, `portrait_translate`) : un avatar de chat doit
	montrer le cadrage que le joueur s'est choisi, pas sa silhouette entière. ⚠️ Côté client,
	cela n'a d'effet que parce que la carte passe `cadre: true` — une carte en lecture seule
	jette le cadrage par défaut (cf. `makePortraitViewport.setSujet`).

	⚠️ Clés ABSENTES quand le personnage n'a pas de portrait : `nouveau_message` ne les pose
	alors pas, et le client retombe sur la silhouette générique. Aucune migration — les
	messages déjà en base restent lisibles."""
	image = (character or {}).get("image") or ""
	if not image:
		return {}
	out = {"auteur_image": image}
	zoom = (character or {}).get("portrait_zoom")
	if zoom is not None:
		out["auteur_zoom"] = zoom
	translate = (character or {}).get("portrait_translate")
	# ⚠️ `portrait_translate` est un DICT {x, y} (cf. update_character_portrait), pas la
	# chaîne CSS : c'est `defaultOffset` qui en dérive l'offset, en valeur absolue.
	if isinstance(translate, dict):
		out["auteur_translate"] = {"x": translate.get("x", 0), "y": translate.get("y", 0)}
	return out


# ── Lecture de la salle ─────────────────────────────────────────────────────────
# ⚠️ `find_docs` renvoie None sur exception (db/config.py) : toujours `or []`. Il n'expose ni
# `sort` ni `skip` — le tri se fait ici, en Python.

def tables_du_lieu(lieu_id: str, find_docs_fn) -> list:
	"""Tables d'une auberge, par numéro croissant. Servi par l'index `["type","lieu"]`."""
	docs = find_docs_fn({"type": TYPE_TABLE, "lieu": lieu_id}) or []
	return sorted(docs, key=lambda t: int(t.get("numero", 0) or 0))


def messages_du_lieu(lieu_id: str, find_docs_fn) -> list:
	"""TOUS les messages d'une auberge — table ET tableau — du plus ancien au plus récent.
	Une seule requête pour les deux supports : l'index porte sur `(type, lieu)`, pas sur le
	support, et le panneau a de toute façon besoin des deux à chaque sondage."""
	docs = find_docs_fn({"type": TYPE_MESSAGE, "lieu": lieu_id}) or []
	return sorted(docs, key=lambda m: int(m.get("cree_at", 0) or 0))


def de_support(messages: list, support: str, table_id: str | None = None) -> list:
	"""Filtre par support, et par table quand elle est précisée."""
	out = [m for m in messages or [] if m.get("support") == support]
	if table_id is not None:
		out = [m for m in out if m.get("table") == table_id]
	return out


# ── Péremption PARESSEUSE ───────────────────────────────────────────────────────

def message_perime(message: dict, now: int) -> bool:
	"""Un message de TABLE meurt au bout d'`AUBERGE_MESSAGE_DUREE_SECONDES`. ⚠️ Une annonce
	du TABLEAU n'expire JAMAIS : elle ne part qu'à la main. C'est ce qui distingue le
	tableau, durable, des tables, éphémères. Repli sans `expire_at` : `cree_at` + durée."""
	if (message or {}).get("support") != SUPPORT_TABLE:
		return False
	echeance = message.get("expire_at")
	if echeance is None:
		echeance = (int(message.get("cree_at", 0) or 0)
					+ int(character_stats.AUBERGE_MESSAGE_DUREE_SECONDES))
	return int(now) >= int(echeance)


def purger_messages_perimes(messages: list, now: int, delete_doc_fn=None) -> list:
	"""Retire les messages échus et renvoie ceux qui restent. Calqué sur
	`quetes.purger_offres_perimees` : le doc est SUPPRIMÉ, personne ne le référence."""
	restants = []
	for m in messages or []:
		if message_perime(m, now):
			if delete_doc_fn:
				delete_doc_fn(m)
		else:
			restants.append(m)
	return restants


def messages_en_trop(messages: list, maximum: int | None = None) -> list:
	"""Les messages d'une table AU-DELÀ du plafond, les plus ANCIENS d'abord — ce sont eux
	qui sautent. `messages` est supposé trié par `cree_at` (cf. `messages_du_lieu`)."""
	plafond = int(character_stats.AUBERGE_TABLE_MESSAGES_MAX if maximum is None else maximum)
	surplus = len(messages or []) - max(0, plafond)
	return list(messages or [])[:surplus] if surplus > 0 else []


# ── Tables ──────────────────────────────────────────────────────────────────────

def table_du_personnage(tables: list, character_id: str) -> dict | None:
	"""La table où ce personnage est assis, ou None. Un personnage n'occupe QU'UNE table à la
	fois : c'est `asseoir` qui tient l'invariante."""
	return next((t for t in tables or []
				 if character_id in (t.get("participants") or [])), None)


def table_fermee_pour(table: dict, character_id: str) -> bool:
	"""True si ce personnage a DORMI depuis qu'il s'est assis là : la nuit l'a versé dans
	`anciens`, la table ne lui est plus accessible. Les autres convives, eux, la voient
	toujours — la soirée ne s'achève que pour celui qui est monté se coucher."""
	return character_id in ((table or {}).get("anciens") or [])


def nouvelle_table(lieu_id: str, tables: list, now: int | None = None) -> dict | None:
	"""Ouvre une table. `numero` = 1 + le plus grand présent (jamais un trou réutilisé : deux
	tables successives ne doivent pas porter le même nom dans la mémoire des joueurs).
	None si la salle est pleine — `AUBERGE_TABLES_MAX`."""
	if len(tables or []) >= int(character_stats.AUBERGE_TABLES_MAX):
		return None
	instant = now_epoch() if now is None else int(now)
	numero = 1 + max([int(t.get("numero", 0) or 0) for t in tables or []] or [0])
	return {
		"_id": f"{TYPE_TABLE}:{uuid.uuid4().hex[:12]}",
		"type": TYPE_TABLE,
		"lieu": lieu_id,
		"numero": numero,
		"participants": [],
		"anciens": [],
		"noms": {},
		"cree_at": instant,
		"activite_at": instant,
	}


def asseoir(table: dict, character: dict, now: int | None = None) -> tuple[bool, str]:
	"""Assoit un personnage à `table`. Mute sans sauver ; renvoie `(ok, raison)`.

	⚠️ Ne lève PLUS de la table précédente — c'est `quitter_tables` qui s'en charge, parce
	que partir emporte désormais les messages : les deux gestes ne peuvent plus être le même.

	Pose `character["taverne_table"]` : c'est le marqueur qui permettra de le relever quand il
	sortira de l'auberge, sans coûter un `find_docs` à chaque pas de chaque joueur.

	Pose aussi son nom dans `noms` : c'est ce qui permettra aux AUTRES convives de lire qui est
	attablé. ⚠️ Dénormalisé pour les mêmes deux raisons qu'`auteur_nom` sur un message — relire
	le `character:*` de chaque participant à chaque sondage serait N lectures d'un type exclu du
	cache de requête, ET on n'a pas le droit de lire le personnage d'un autre joueur."""
	character_id = (character or {}).get("_id", "")
	if not table:
		return False, "Cette table n'existe plus."
	if table_fermee_pour(table, character_id):
		return False, "Vous avez quitté cette table au petit matin ; elle ne vous est plus ouverte."
	participants = list(table.get("participants") or [])
	if character_id not in participants:
		participants.append(character_id)
	table["participants"] = participants
	noms = dict(table.get("noms") or {})
	noms[character_id] = nom_affichable(character)
	table["noms"] = noms
	table["activite_at"] = now_epoch() if now is None else int(now)
	character["taverne_table"] = table.get("_id", "")
	return True, ""


def quitter_tables(character: dict, tables: list, messages: list,
				   sauf: str | None = None, definitif: bool = False) -> tuple[list, list]:
	"""Lève le personnage des tables où il est assis — `(tables_modifiees, messages_a_supprimer)`.

	⚠️ **SES MESSAGES MEURENT AVEC SA PRÉSENCE** : une conversation appartient à ceux qui sont
	attablés, et laisser ses propos derrière soi les ferait lire à des convives à qui l'on ne
	peut plus répondre.

	`sauf` épargne une table (celle où l'on vient s'asseoir : sans quoi se rasseoir chez soi
	effacerait ce qu'on vient d'y dire). `definitif` (la nuit) verse en plus dans `anciens` :
	la table ne sera plus jamais montrée à ce personnage.

	Mute sans sauver — l'appelant persiste et supprime."""
	character_id = (character or {}).get("_id", "")
	modifiees, a_supprimer = [], []
	for table in tables or []:
		tid = table.get("_id")
		if sauf is not None and tid == sauf:
			continue
		if character_id not in (table.get("participants") or []):
			continue
		table["participants"] = [p for p in (table.get("participants") or [])
								 if p != character_id]
		# Le nom part avec la présence : plus personne ne doit lire dans la tête de cette
		# table quelqu'un qui n'y est plus. ⚠️ Il ne suit PAS dans `anciens`, qui ne sert qu'au
		# filtrage de visibilité et n'affiche rien.
		noms = dict(table.get("noms") or {})
		if noms.pop(character_id, None) is not None:
			table["noms"] = noms
		if definitif:
			anciens = list(table.get("anciens") or [])
			if character_id not in anciens:
				anciens.append(character_id)
			table["anciens"] = anciens
		modifiees.append(table)
		a_supprimer += [m for m in messages or []
						if m.get("support") == SUPPORT_TABLE and m.get("table") == tid
						and m.get("auteur") == character_id]
		if (character or {}).get("taverne_table") == tid:
			character.pop("taverne_table", None)
	return modifiees, a_supprimer


def table_vide(table: dict) -> bool:
	"""Une table où PERSONNE n'est assis n'existe plus : elle est supprimée, avec tout ce
	qu'elle porte encore.

	⚠️ Ce n'est plus « ni participant NI message » : des propos flottant dans une salle
	déserte n'ont aucun sens, et l'ancien critère faisait survivre indéfiniment une table que
	tout le monde avait quittée. C'est aussi ce qui fait disparaître `anciens` avec elle —
	la liste ne grossit jamais sans borne."""
	return not ((table or {}).get("participants") or [])


def noms_attables(table: dict) -> list:
	"""Les noms des personnes ASSISES à cette table, dans leur ordre d'arrivée — source unique
	de ce que la salle lit dans la tête d'une table.

	⚠️ L'ordre vient de `participants` et jamais des clés de `noms` : c'est `participants` qui
	porte l'ordre d'arrivée, le dict n'est qu'un répertoire.

	⚠️ Un participant dont le nom n'est pas connu est **OMIS** (table déjà en base, assise avant
	que le champ n'existe) : aucune migration, et c'est cette liste plus courte que le nombre
	d'occupants qui fait retomber le client sur son ancien « N attablé(s) »."""
	noms = (table or {}).get("noms") or {}
	sortie = []
	for pid in (table or {}).get("participants") or []:
		nom = noms.get(pid)
		if nom:
			sortie.append(nom)
	return sortie


def rafraichir_mon_nom(tables: list, character: dict) -> list:
	"""Répare À LA LECTURE le nom du personnage COURANT sur les tables où il est assis —
	rend les tables modifiées, mute sans sauver.

	⚠️ Sans cette réparation, `asseoir` n'écrit le nom que de CELUI QUI S'ASSIED : quelqu'un
	déjà attablé avant que le champ n'existe n'aurait **jamais** été rattrapé, et sa table
	serait restée à moitié muette jusqu'à ce qu'il se relève. C'est le même remède qu'ailleurs
	dans le projet (`slots_effectifs` → `_reparer_obligatoires`) : aucune migration, on répare
	au moment où quelqu'un regarde.

	⚠️ On ne peut réparer QUE le sien : le nom d'autrui demanderait de lire son `character:*`,
	ce que la garde d'appartenance interdit. Chaque convive répare le sien en ouvrant la salle,
	donc une table héritée se recompose d'elle-même en une visite par personne.

	⚠️ Ne rend une table que si elle a VRAIMENT changé : appelée sur le chemin du sondage
	(toutes les 4 s), elle ne doit écrire qu'une fois."""
	character_id = (character or {}).get("_id", "")
	if not character_id:
		return []
	nom = nom_affichable(character)
	modifiees = []
	for table in tables or []:
		if character_id not in (table.get("participants") or []):
			continue
		if (table.get("noms") or {}).get(character_id) == nom:
			continue
		noms = dict(table.get("noms") or {})
		noms[character_id] = nom
		table["noms"] = noms
		modifiees.append(table)
	return modifiees


# ── Écriture ────────────────────────────────────────────────────────────────────

def nouveau_message(lieu_id: str, character: dict, texte: str,
					support: str = SUPPORT_TABLE, table_id: str | None = None,
					now: int | None = None) -> dict:
	"""Construit le doc message. `texte` est supposé DÉJÀ borné par l'appelant (c'est lui qui
	sait s'il s'agit d'une ligne de table ou d'une annonce multi-ligne, et qui doit lever le
	422 sur un texte vide)."""
	instant = now_epoch() if now is None else int(now)
	doc = {
		"_id": f"{TYPE_MESSAGE}:{uuid.uuid4().hex[:16]}",
		"type": TYPE_MESSAGE,
		"lieu": lieu_id,
		"support": support,
		"auteur": (character or {}).get("_id", ""),
		"auteur_nom": nom_affichable(character),
		**portrait_de(character),
		"texte": texte,
		"cree_at": instant,
	}
	if support == SUPPORT_TABLE:
		doc["table"] = table_id
		doc["expire_at"] = instant + int(character_stats.AUBERGE_MESSAGE_DUREE_SECONDES)
	return doc


def fournitures_presentes(get_doc_fn, porteurs: list) -> dict:
	"""Quelles fournitures d'écriture sont là — `{sous_categorie: bool}`. On rend le DÉTAIL et
	pas un simple booléen : le refus doit pouvoir dire ce qui manque, sinon le joueur ne sait
	pas quoi acheter."""
	return {sc: expedition.porteur_avec_sous_categorie(get_doc_fn, porteurs, sc)
			for sc in FOURNITURES_ANNONCE}


def manquantes_de(presentes: dict) -> list:
	"""Les sous-catégories qui font défaut, dans l'ordre de `FOURNITURES_ANNONCE`, à partir
	d'un relevé DÉJÀ FAIT. Source unique du « ce qui manque » : `fournitures_manquantes` la
	rejoue après son propre scan, `ecrivain_view` la rejoue sur le sien — sans elle, décrire
	un écrivain coûterait DEUX parcours de son sac et de ses slots pour la même réponse."""
	return [sc for sc in FOURNITURES_ANNONCE if not (presentes or {}).get(sc)]


def fournitures_manquantes(get_doc_fn, porteurs: list) -> list:
	"""Les sous-catégories qui font défaut, dans l'ordre de `FOURNITURES_ANNONCE`."""
	return manquantes_de(fournitures_presentes(get_doc_fn, porteurs))


# ── Qui tient la plume ──────────────────────────────────────────────────────────
# Écrire n'est pas un privilège du personnage principal : un compagnon qui a son papier, son
# encre et sa plume peut épingler son propre avis, et c'est SA signature (nom et portrait
# dénormalisés par `nouveau_message`) que le tableau portera.

def ecrivains(character: dict, get_doc_fn=None) -> list:
	"""Qui peut prendre la plume : le principal EN TÊTE, puis ses compagnons.

	⚠️ `expedition.membres` et JAMAIS `recrutement.porteurs_effectifs` (Convention §7) : une
	monture PORTE le papier, elle ne l'écrit pas. C'est exactement la distinction « qui agit »
	vs « qui porte » — et l'ordre compte, le joueur ouvre la liste.

	⚠️ Le principal y figure comme le MÊME dict que celui reçu, pas une relecture : l'appelant
	qui mute l'écrivain choisi et le repasse ensuite au payload ne manipule qu'un seul objet
	par document (deux dicts d'un même doc, ce sont deux `save_doc` sur le même `_rev`)."""
	return expedition.membres(character, get_doc_fn)


def ecrivain_view(get_doc_fn, porteur: dict, principal: dict) -> dict:
	"""Vue client d'un écrivain possible — ce qu'il faut pour l'offrir au choix ET pour dire
	pourquoi il ne peut pas écrire.

	⚠️ L'`id` du PRINCIPAL n'est jamais publié : il vaut `""`, et c'est la convention du
	`compagnon_id` (absent ⇒ le principal). Un `_id` de personnage s'écrit
	`character:user:<email>_<uuid>` — le tenir hors des payloads est la règle de ce module,
	même quand celui-ci ne part qu'à son propre propriétaire."""
	presentes = fournitures_presentes(get_doc_fn, [porteur])
	manquantes = manquantes_de(presentes)
	return {
		"id": "" if porteur is principal else (porteur or {}).get("_id", ""),
		"nom": nom_affichable(porteur),
		"compagnon": porteur is not principal,
		"fournitures": presentes,
		"manquantes": manquantes,
		"peut_ecrire": not manquantes,
	}


def _emplacement_fourniture(get_doc_fn, porteur: dict, sous_categorie: str):
	"""Où se trouve le PREMIER exemplaire : `("inventaire", index)`, `("slots", nom)`, ou
	None. Même parcours et même prédicat que `expedition.porteur_avec_sous_categorie` —
	c'est délibéré : le contrôle et la dépense doivent voir exactement la même chose, sinon
	l'annonce serait acceptée puis rien ne serait retiré, et écrire redeviendrait gratuit."""
	besoin = str(sous_categorie or "").lower()
	if not besoin:
		return None
	def _est(ref):
		item_id = item_ref_id(ref)
		if not item_id:
			return False
		doc = get_doc_fn(item_id)
		return bool(doc) and str(item_sous_categorie(doc) or "").lower() == besoin
	for i, ref in enumerate((porteur or {}).get("inventaire", []) or []):
		if _est(ref):
			return ("inventaire", i)
	for nom, ref in ((porteur or {}).get("slots", {}) or {}).items():
		if ref and _est(ref):
			return ("slots", nom)
	return None


def retirer_fournitures(get_doc_fn, character: dict, sous_categories=None) -> tuple[bool, list]:
	"""Dépense UN exemplaire de chaque sous-catégorie — `(ok, retirees)`. Mute le personnage
	sans le sauver ; l'appelant persiste.

	⚠️ TOUT OU RIEN : on repère d'abord les emplacements, on ne retire qu'ensuite. Retirer au
	fil de l'eau amputerait le sac du papier avant de découvrir qu'il n'y a pas d'encre.

	⚠️ Les index d'inventaire SE DÉCALENT à chaque retrait : on supprime du plus grand au
	plus petit, sinon le second retrait ne porterait pas sur l'item repéré."""
	voulues = tuple(FOURNITURES_CONSOMMEES if sous_categories is None else sous_categories)
	emplacements = []
	for sc in voulues:
		place = _emplacement_fourniture(get_doc_fn, character, sc)
		if place is None:
			return False, []
		emplacements.append(place)

	inventaire = list(character.get("inventaire", []) or [])
	for i in sorted([c for src, c in emplacements if src == "inventaire"], reverse=True):
		inventaire.pop(i)
	character["inventaire"] = inventaire

	# Branche morte avec le contenu actuel (papier et encre ont `slots: []`, donc
	# `equip_item` les refuse) mais tenue par cohérence avec le contrôle, qui scanne les
	# slots : le jour où un encrier s'accrochera à la ceinture, la dépense suivra.
	if any(src == "slots" for src, _ in emplacements):
		slots = dict(character.get("slots", {}) or {})
		for src, cle in emplacements:
			if src == "slots":
				slots[cle] = None
		character["slots"] = slots
		sync_equipment_bonus(character)      # un slot vidé périme l'agrégat dénormalisé
	return True, list(voulues)


# ── La nuit ─────────────────────────────────────────────────────────────────────

def cout_nuit(lieu_doc: dict | None = None, facteur: float = 1.0) -> int:
	"""Prix de la chambre. `AUBERGE_NUIT_COUT_CUIVRE` — 0 = gratuit, sans toucher au code.
	`facteur` : auberges pleines pendant une grande fête de la cité
	(`calendrier.facteur_auberge`, calculé par l'appelant qui lit les événements)."""
	return max(0, int(round(int(character_stats.AUBERGE_NUIT_COUT_CUIVRE) * max(1.0, float(facteur)))))


def messages_nuit(lieu_doc: dict | None, nombre: int = 6, rand_fn=None,
				  chez_soi: bool = False) -> list:
	"""Le log de la nuit : `nombre` lignes tirées sans répétition. Le champ `nuit_messages` du
	doc lieu PRIME sur le défaut de code — patron du projet (défaut de code, donnée qui
	l'emporte), pour qu'une auberge ou un logis puisse raconter sa propre nuit.

	Défaut : `MESSAGES_NUIT_LOGEMENT` quand on dort `chez_soi` (propriété ou chambre louée,
	`proprietes.peut_dormir` — décidé par l'appelant, qui a déjà le lieu en main), sinon
	`MESSAGES_NUIT` : la salle commune qui se vide n'a rien à faire dans sa propre maison."""
	source = [str(m) for m in ((lieu_doc or {}).get("nuit_messages") or []) if str(m).strip()]
	if not source:
		source = list(MESSAGES_NUIT_LOGEMENT if chez_soi else MESSAGES_NUIT)
	voulu = max(1, min(int(nombre or 1), len(source)))
	if rand_fn is None:
		import random
		rand_fn = random.sample
	retenus = set(rand_fn(source, voulu))
	# ⚠️ On restitue l'ORDRE de la liste d'origine : les lignes racontent une nuit qui avance,
	# de la salle qui se vide aux chariots d'avant l'aube. Les rendre dans l'ordre du tirage
	# casserait le récit — on tire QUOI montrer, pas DANS QUEL ORDRE.
	return [m for m in source if m in retenus]


# ── Une nuit par jour de Telluris ───────────────────────────────────────────────
# Personnage : jour absolu de sa dernière nuit, sur son doc. Cité : jour absolu de la dernière
# nuit qui a fait tourner son monde, sur un doc d'ÉTAT à part — jamais sur le doc de la cité,
# que d'autres écritures (flux marchand) touchent dans la même requête.
CHAMP_NUIT = "nuit_jour"
PREFIXE_NUIT_CITE = "nuit_cite:"


def nuit_permise(character: dict | None, now: float) -> bool:
	"""Ce personnage n'a-t-il pas encore dormi en ce jour de Telluris ? Champ absent ⇒ oui."""
	return (character or {}).get(CHAMP_NUIT) != calendrier.jour_absolu(now)


def noter_nuit(character: dict, now: float) -> None:
	character[CHAMP_NUIT] = calendrier.jour_absolu(now)


def nuit_attente_s(character: dict | None, now: float) -> int:
	"""0 si la nuit est permise, sinon les secondes RÉELLES avant minuit de Telluris."""
	if nuit_permise(character, now):
		return 0
	return max(1, int(calendrier.date_telluris(now)["jour_suivant_epoch"]) - int(now))


def etat_nuit_cite_id(cite_id: str) -> str:
	return PREFIXE_NUIT_CITE + str(cite_id or "").split(":", 1)[-1]


def monde_a_tourner(etat: dict | None, now: float) -> bool:
	"""Aucune nuit n'a encore fait tourner cette cité en ce jour de Telluris ?"""
	return (etat or {}).get("jour_abs") != calendrier.jour_absolu(now)


def noter_monde(etat: dict | None, cite_id: str, now: float) -> dict:
	"""Doc d'état à sauver (copie mutée, `_rev` conservé)."""
	doc = dict(etat or {})
	doc.update({"_id": etat_nuit_cite_id(cite_id), "type": "nuit_cite", "cite": cite_id,
				"jour_abs": calendrier.jour_absolu(now)})
	return doc


def reposer(porteur: dict) -> dict:
	"""PV/PM au MAXIMUM. ⚠️ S'applique telle quelle à un `character:*`, un `aventurier:*` et
	un `monture:*` : les trois sont des miroirs du personnage (c'est déjà ce qui permet à
	`_apply_world_turn_regen` de les traiter ensemble).

	⚠️ `effets_actifs` n'est PAS touché : la nuit remet les points, elle ne dissipe pas les
	buffs. Rien à migrer, aucune surprise pour une potion bue avant de monter."""
	equipment = sync_equipment_bonus(porteur)
	stats = caracts_avec_buffs(porteur)
	base = BaseStats(
		v=stats.get("V", 0), f=stats.get("F", 0), r=stats.get("R", 0),
		ag=stats.get("Ag", 0), vol=stats.get("Vol", 0), int_=stats.get("Int", 0),
		cha=stats.get("Cha", 0), ch=stats.get("Ch", 0),
	)
	niveau = ((porteur or {}).get("vocations_niveaux") or {}).get((porteur or {}).get("voc", ""), 0)
	derived = compute_derived_stats(base, niveau=niveau, equipment=equipment)
	porteur["currentPV"] = derived.pv_max
	porteur["currentPM"] = derived.pm_max
	return {"currentPV": derived.pv_max, "pv_max": derived.pv_max,
			"currentPM": derived.pm_max, "pm_max": derived.pm_max}


def fermer_soiree(character: dict, tables: list, messages: list) -> tuple[list, list]:
	"""Fin de soirée d'UN personnage — le cas DÉFINITIF de `quitter_tables`.

	Ses messages de table s'effacent, il quitte les tables où il était assis, et il y est versé
	dans `anciens` : elles ne lui seront **plus jamais montrées**. ⚠️ Les autres convives ne
	perdent rien — la table vit sa vie, seule la soirée du dormeur s'achève. ⚠️ Les annonces
	du TABLEAU survivent : elles ne partent qu'à la main."""
	return quitter_tables(character, tables, messages, definitif=True)


def traiter_deplacement(character: dict, get_doc_fn, save_doc_fn,
						delete_doc_fn, find_docs_fn) -> bool:
	"""Le personnage a bougé : s'il était attablé dans une taverne qu'il vient de QUITTER, il
	se lève — ses messages partent avec lui, et la table s'efface si elle se vide. Renvoie
	True si quelque chose a changé.

	⚠️ Sans ce traitement, rien ne relèverait jamais quelqu'un qui sort simplement de
	l'auberge : les tables ne se videraient donc jamais, et ses propos resteraient affichés à
	des convives à qui il ne peut plus répondre.

    ⚠️ Repose sur le marqueur `character["taverne_table"]`, posé par `asseoir`. Champ absent
	⇒ **sortie immédiate, coût nul** — sans lui il faudrait un `find_docs` à chaque pas de
	chaque joueur pour une situation rare. Miroir de `escorte.traiter_deplacement`, appelé au
	même endroit et pour la même raison : aucun tick de fond n'existe dans le jeu."""
	table_id = (character or {}).get("taverne_table")
	if not table_id:
		return False
	table = get_doc_fn(table_id)
	if not table:
		character.pop("taverne_table", None)      # table déjà effacée : le marqueur ment
		return True
	if table.get("lieu") == character.get("lieu"):
		return False                              # toujours dans la même auberge : il y reste

	lieu_id = table.get("lieu", "")
	tables = tables_du_lieu(lieu_id, find_docs_fn)
	messages = messages_du_lieu(lieu_id, find_docs_fn)
	modifiees, a_supprimer = quitter_tables(character, tables, messages)
	for m in a_supprimer:
		delete_doc_fn(m)
	efface = {m.get("_id") for m in a_supprimer}
	messages = [m for m in messages if m.get("_id") not in efface]
	# ⚠️ Le test de vacuité se fait sur `messages` DÉJÀ amputé : une table qu'il occupait seul
	# doit partir avec tout ce qu'elle portait, pas survivre à ses propres messages morts.
	for t in modifiees:
		if table_vide(t):
			for m in de_support(messages, SUPPORT_TABLE, t.get("_id")):
				delete_doc_fn(m)
			delete_doc_fn(t)
		else:
			save_doc_fn(t)
	character.pop("taverne_table", None)
	return True

"""Lecture du lore en VRAI flux audio (Piper, local) : ce que lit un `<audio>`, le navigateur
le laisse jouer écran verrouillé ou appli en fond — `speechSynthesis`, lui, s'arrête.

Contrat (/admin/lore, `lecteurAudioLore` du template) :
- le client envoie les BLOCS à lire, déjà nettoyés (`lectureNettoyer`), dans l'ordre ;
- la sélection est découpée en TRONÇONS (`plan`) : un premier court pour démarrer vite, puis
  des plus longs ; chaque tronçon = UN fichier audio + l'instant où chaque bloc y commence ;
- génération en fond (un fil par travail, synthèse sérialisée), le client sonde l'état ;
- cache disque par contenu : un tronçon vaut `sha256(voix + ses textes)`, le plan entier
  `sha256(voix + tous les textes)` — un texte inchangé n'est jamais resynthétisé.

Pur sauf `piper_disponible` / `synth_piper` / `encoder_mp3` (adaptateurs injectés dans
`Generateur`) ; état de travaux = état de PROCESS, comme `utils/cadence.py`.
"""

import hashlib
import io
import json
import os
import shutil
import subprocess
import threading
import wave
from pathlib import Path

# Voix françaises de Piper : clé courte → (modèle, locuteur).
VOIX = {
	"siwis": ("fr_FR-siwis-medium", None),
	"tom": ("fr_FR-tom-medium", None),
	"upmc": ("fr_FR-upmc-medium", 0),
}
VOIX_DEFAUT = "siwis"
LIBELLES_VOIX = {"siwis": "Siwis (femme)", "tom": "Tom (homme)", "upmc": "UPMC (femme)"}

# Bornes d'une requête (admin seulement, mais une requête folle occuperait le CPU des heures).
MAX_BLOCS = 5000
MAX_CARACTERES_BLOC = 6000
MAX_CARACTERES = 600_000

# Tronçons : le premier court (le son démarre en quelques secondes), les suivants longs
# (moins de changements de fichier, la génération prend de l'avance).
PREMIER_TRONCON = 400
TRONCON = 5000
SILENCE_ENTRE_BLOCS = 0.45  # secondes

DOSSIER = Path(os.environ.get("LORE_AUDIO_DIR")
			   or Path(__file__).resolve().parent.parent / ".cache" / "lore_audio")


# ── Pur ─────────────────────────────────────────────────────────────────────────

def normaliser(textes, voix):
	"""(textes, voix) validés ; ValueError sinon. Un bloc vide est refusé (le client les écarte)."""
	if voix not in VOIX:
		raise ValueError("voix inconnue")
	if not isinstance(textes, list) or not textes:
		raise ValueError("aucun texte")
	if len(textes) > MAX_BLOCS:
		raise ValueError("trop de blocs")
	out = []
	for t in textes:
		if not isinstance(t, str) or not t.strip():
			raise ValueError("bloc vide")
		t = " ".join(t.split())
		if len(t) > MAX_CARACTERES_BLOC:
			raise ValueError("bloc trop long")
		out.append(t)
	if sum(len(t) for t in out) > MAX_CARACTERES:
		raise ValueError("texte trop long")
	return out, voix


def plan(textes, premier=None, suite=None):
	"""[(début, fin)] : blocs entiers, consécutifs, couvrant tout ; le premier tronçon vise
	`premier` caractères, les autres `suite`. Un bloc plus long que la cible reste seul."""
	premier = PREMIER_TRONCON if premier is None else premier
	suite = TRONCON if suite is None else suite
	tranches, debut, taille = [], 0, 0
	for i, t in enumerate(textes):
		cible = premier if not tranches else suite
		if i > debut and taille + len(t) > cible:
			tranches.append((debut, i))
			debut, taille = i, 0
		taille += len(t)
	tranches.append((debut, len(textes)))
	return tranches


def cle(voix, textes):
	return hashlib.sha256(json.dumps([voix, textes], ensure_ascii=False).encode("utf-8")).hexdigest()[:32]


def assembler(morceaux, framerate, sampwidth=2, silence=SILENCE_ENTRE_BLOCS):
	"""Un WAV mono depuis les PCM des blocs, séparés par `silence` s : (octets, débuts, durée).
	`debuts[j]` = seconde où commence le bloc j dans le fichier — c'est le surlignage."""
	blanc = b"\x00" * (int(framerate * silence) * sampwidth)
	pcm, debuts, frames = bytearray(), [], 0
	for j, m in enumerate(morceaux):
		if j:
			pcm += blanc
			frames += len(blanc) // sampwidth
		debuts.append(round(frames / framerate, 3))
		pcm += m
		frames += len(m) // sampwidth
	buf = io.BytesIO()
	with wave.open(buf, "wb") as w:
		w.setnchannels(1)
		w.setsampwidth(sampwidth)
		w.setframerate(framerate)
		w.writeframes(bytes(pcm))
	return buf.getvalue(), debuts, round(frames / framerate, 3)


def options_client(disponible):
	"""Ce que le template sème pour le lecteur : audio serveur possible ? voix proposées."""
	return {"disponible": bool(disponible), "defaut": VOIX_DEFAUT,
			"voix": [{"cle": k, "libelle": LIBELLES_VOIX.get(k, k)} for k in VOIX]}


def nom_valide(nom):
	"""Nom de fichier servi : `<32 hex>.mp3|.wav` — rien d'autre ne sort du dossier."""
	base, _, ext = nom.partition(".")
	return len(base) == 32 and all(c in "0123456789abcdef" for c in base) and ext in ("mp3", "wav")


# ── Adaptateurs (Piper, ffmpeg) ─────────────────────────────────────────────────

def piper_disponible():
	try:
		import piper  # noqa: F401
		return True
	except Exception:
		return False


_MODELES = {}
_VERROU_MODELES = threading.Lock()


def _modele(voix, dossier):
	"""PiperVoice chargé une fois par process ; téléchargé (Hugging Face) au premier usage."""
	with _VERROU_MODELES:
		if voix in _MODELES:
			return _MODELES[voix]
		from piper import PiperVoice
		nom = VOIX[voix][0]
		rep = Path(dossier) / "voix"
		rep.mkdir(parents=True, exist_ok=True)
		onnx = rep / f"{nom}.onnx"
		if not onnx.exists() or not (rep / f"{nom}.onnx.json").exists():
			from piper.download_voices import download_voice
			download_voice(nom, rep)
		_MODELES[voix] = PiperVoice.load(str(onnx))
		return _MODELES[voix]


def synth_piper(voix, texte, dossier=DOSSIER):
	"""(pcm 16 bits mono, framerate) d'un bloc."""
	modele = _modele(voix, dossier)
	locuteur = VOIX[voix][1]
	buf = io.BytesIO()
	with wave.open(buf, "wb") as w:
		if hasattr(modele, "synthesize_wav"):
			config = None
			if locuteur is not None:
				from piper import SynthesisConfig
				config = SynthesisConfig(speaker_id=locuteur)
			modele.synthesize_wav(texte, w, syn_config=config)
		else:  # piper-tts < 1.3
			modele.synthesize(texte, w, **({"speaker_id": locuteur} if locuteur is not None else {}))
	buf.seek(0)
	with wave.open(buf, "rb") as r:
		return r.readframes(r.getnframes()), r.getframerate()


def encoder_mp3(wav, destination):
	"""MP3 48 kb/s CBR (≈ 21 Mo/h, lu partout) ; sans ffmpeg, le WAV tel quel. → chemin écrit."""
	destination = Path(destination)
	if shutil.which("ffmpeg"):
		sortie = destination.with_suffix(".mp3")
		temp = sortie.with_suffix(".mp3.part")
		subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "wav", "-i", "pipe:0",
						"-ac", "1", "-codec:a", "libmp3lame", "-b:a", "48k", "-f", "mp3", str(temp)],
					   input=wav, check=True, timeout=600)
		temp.replace(sortie)
		return sortie
	sortie = destination.with_suffix(".wav")
	temp = sortie.with_suffix(".wav.part")
	temp.write_bytes(wav)
	temp.replace(sortie)
	return sortie


# ── Travaux (état de process) ───────────────────────────────────────────────────

class Generateur:
	"""Travaux de génération : un fil par plan, synthèse SÉRIALISÉE (un seul CPU occupé).
	Un nouveau plan ABANDONNE les autres travaux en cours (après leur tronçon courant) :
	c'est la page qu'on écoute maintenant qui compte. `prefetch=True` n'abandonne rien."""

	def __init__(self, dossier=DOSSIER, synth_fn=None, encoder_fn=encoder_mp3, demarrer_fn=None):
		self.dossier = Path(dossier)
		self.synth_fn = synth_fn or (lambda voix, texte: synth_piper(voix, texte, self.dossier))
		self.encoder_fn = encoder_fn
		self.demarrer_fn = demarrer_fn or (lambda f: threading.Thread(target=f, daemon=True).start())
		self._travaux = {}
		self._verrou = threading.Lock()
		self._synth = threading.Lock()

	# fichiers
	def _fichier_troncon(self, k):
		for ext in ("mp3", "wav"):
			p = self.dossier / "t" / f"{k}.{ext}"
			if p.exists() and (self.dossier / "t" / f"{k}.json").exists():
				return p
		return None

	def chemin(self, nom):
		if not nom_valide(nom):
			return None
		p = self.dossier / "t" / nom
		return p if p.exists() else None

	def _troncon_pret(self, k):
		p = self._fichier_troncon(k)
		if not p:
			return None
		meta = json.loads((self.dossier / "t" / f"{k}.json").read_text("utf-8"))
		return {"url": p.name, "debuts": meta["debuts"], "duree": meta["duree"]}

	# état
	def etat(self, cle_plan):
		"""Bloc d'état renvoyé au client, ou None si ce plan n'a jamais été demandé."""
		with self._verrou:
			tr = self._travaux.get(cle_plan)
			if tr:
				return {"cle": cle_plan, "etat": tr["etat"], "plan": tr["plan"],
						"troncons": list(tr["troncons"]), "erreur": tr.get("erreur")}
		manifeste = self.dossier / "p" / f"{cle_plan}.json"
		if manifeste.exists():
			m = json.loads(manifeste.read_text("utf-8"))
			troncons = [self._troncon_pret(k) for k in m["troncons"]]
			if all(troncons):
				return {"cle": cle_plan, "etat": "pret", "plan": m["plan"], "troncons": troncons, "erreur": None}
		return None

	def demander(self, textes, voix, prefetch=False):
		"""Lance (ou retrouve) la génération de ce plan → bloc d'état."""
		textes, voix = normaliser(textes, voix)
		cp = cle(voix, textes)
		with self._verrou:
			if not prefetch:
				for c, tr in self._travaux.items():
					if c != cp and tr["etat"] == "en_cours":
						tr["abandon"] = True
			tr = self._travaux.get(cp)
			if tr and tr["etat"] == "en_cours":
				tr["abandon"] = False
				return self.etat(cp)
		deja = self.etat(cp)
		if deja and deja["etat"] == "pret":
			return deja
		tranches = plan(textes)
		cles = [cle(voix, textes[a:b]) for a, b in tranches]
		with self._verrou:
			self._travaux[cp] = {"etat": "en_cours", "plan": [list(t) for t in tranches],
								 "troncons": [self._troncon_pret(k) for k in cles], "abandon": False}
		self.demarrer_fn(lambda: self._generer(cp, voix, textes, tranches, cles))
		return self.etat(cp)

	def _generer(self, cp, voix, textes, tranches, cles):
		try:
			(self.dossier / "t").mkdir(parents=True, exist_ok=True)
			(self.dossier / "p").mkdir(parents=True, exist_ok=True)
			for n, ((a, b), k) in enumerate(zip(tranches, cles)):
				with self._verrou:
					tr = self._travaux[cp]
					if tr["troncons"][n]:
						continue
					if tr["abandon"]:
						tr["etat"] = "abandonne"
						return
				with self._synth:
					morceaux, rate = [], None
					for t in textes[a:b]:
						pcm, fr = self.synth_fn(voix, t)
						if rate is None:
							rate = fr
						morceaux.append(pcm)
					wav, debuts, duree = assembler(morceaux, rate)
					self.encoder_fn(wav, self.dossier / "t" / k)
				(self.dossier / "t" / f"{k}.json").write_text(json.dumps({"debuts": debuts, "duree": duree}), "utf-8")
				with self._verrou:
					self._travaux[cp]["troncons"][n] = self._troncon_pret(k)
			(self.dossier / "p" / f"{cp}.json").write_text(
				json.dumps({"plan": [list(t) for t in tranches], "troncons": cles}), "utf-8")
			with self._verrou:
				self._travaux[cp]["etat"] = "pret"
		except Exception as e:  # voix introuvable, réseau, ffmpeg… : le client repasse au navigateur
			with self._verrou:
				self._travaux[cp]["etat"] = "erreur"
				self._travaux[cp]["erreur"] = str(e)[:300]


GENERATEUR = Generateur()

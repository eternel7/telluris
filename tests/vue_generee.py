# tests/vue_generee.py
# Vue d'un générateur dev/gen_*.py LANCÉ CONTRE LE DUMP, pour les tests qui lisent sa sortie.
#
# Un générateur n'émet que le DELTA (CLAUDE.md §11, §18) : un doc déjà au dump à l'identique — espèce, butin,
# lieu — n'est PAS ressorti. Dès que l'utilisateur importe le fichier puis exporte un nouveau dump, ces docs
# quittent la sortie, et un test qui lisait `DOCS["espece:…"]` casse en KeyError sans que rien n'ait changé.
#
# `VueGeneree(base, docs)` : la sortie du générateur, qui PRIME, et le dump en repli pour toute clé lue
# (`vue[k]`, `vue.get(k)`). L'appartenance (`k in vue`, `len`, itération, `==`) reste celle de la SORTIE seule :
# « le générateur a-t-il émis ce doc ? » et « la régénération est-elle idempotente ? » gardent leur sens.

class VueGeneree(dict):
	def __init__(self, base: dict, docs):
		super().__init__((d["_id"], d) for d in docs)
		self.base = base

	def __missing__(self, cle):
		return self.base[cle]

	def get(self, cle, defaut=None):
		if dict.__contains__(self, cle):
			return dict.__getitem__(self, cle)
		return self.base.get(cle, defaut)

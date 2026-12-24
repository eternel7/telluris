# tests/test_defis_elargis_contenu.py
#
# Contenu de `dev/gen_defis_elargis.py`. Vaut avant comme après l'import du lot (CLAUDE.md
# § 14 bis) : l'état final est `MONDE` = dump + lot.

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dev"))

import gen_defis_elargis as gen  # noqa: E402
import gen_murs_defis  # noqa: E402
from utils import renfort_monstre  # noqa: E402
from utils.capacites_monstre import actives_du_monstre  # noqa: E402
from utils.competences import normaliser_competence  # noqa: E402

BASE = {d["_id"]: d for d in json.load(open(gen.dernier_dump(), encoding="utf-8"))["docs"]
		if isinstance(d, dict) and d.get("_id")}
LOT, ERREURS = gen.construire(BASE)
MONDE = {**BASE, **{d["_id"]: d for d in LOT}}


def test_lot_sans_erreur_et_idempotent():
	assert ERREURS == []
	assert gen.construire(MONDE) == ([], [])


def test_ne_defait_pas_le_lot_des_murs_et_defis():
	docs, erreurs = gen_murs_defis.construire(MONDE)
	assert erreurs == [] and not set(gen.RESISTANCES) & {d["_id"] for d in docs}


def test_les_defis_de_vocation_se_resistent_sur_la_carac_de_la_vocation():
	for cid, malus in gen.RESISTANCES.items():
		eff = normaliser_competence(MONDE[cid])["effets"]
		assert eff["provocation"] and eff["provocation_resistible"], cid
		assert eff["provocation_malus"] == malus, cid
		assert eff["provocation_carac"] == gen.CARAC_VOCATION[MONDE[cid]["vocation"]], cid


def test_les_sorts_qui_attirent_restent_sans_resistance():
	attirent = [d for d in MONDE.values() if d.get("type") == "sort"
				and (d.get("effets") or {}).get("provocation")]
	assert attirent and not any(d["effets"].get("provocation_resistible") for d in attirent)


def test_le_defi_du_chef_est_lancable_et_reserve_aux_chefs_de_front():
	cid = gen.DEFI["_id"]
	assert [c["id"] for c in actives_du_monstre({"competences_monstre": [cid]}, MONDE.get)] == [cid]
	porteurs = {i for i, d in MONDE.items() if i.startswith("espece:") and cid in (d.get("competences") or [])}
	assert porteurs and porteurs == {i for i, d in MONDE.items()
									 if i.startswith("espece:") and gen.lance_le_defi(d)}
	assert cid in renfort_monstre.pool_de({"tags": ["humanoide"]})


def test_une_espece_ne_change_que_de_competences():
	for d in LOT:
		if d["type"] == "espece":
			avant = {k: v for k, v in BASE[d["_id"]].items() if k not in ("_rev", "competences")}
			assert {k: v for k, v in d.items() if k != "competences"} == avant
			assert set(BASE[d["_id"]].get("competences") or []) <= set(d["competences"])

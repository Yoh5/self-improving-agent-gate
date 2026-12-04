"""Le juge et l'index, sans modèle."""
import sqlite3
from pathlib import Path

import pytest

from atelier.index import INDEX

if not Path(INDEX).exists():
    pytest.skip("index des journaux absent (corpus AIT-LDS non fourni) : construire data/index.sqlite",
                allow_module_level=True)

from atelier import donnees as d  # noqa: E402
from atelier.juge import ambigues, juger, preuves  # noqa: E402
from atelier.outils import Outils  # noqa: E402

Q = {q.id: q for q in d.questions()}
O = Outils()


def test_l_index_ne_contient_aucune_etiquette():
    """L'agent cherche dans l'index : les réponses (étiquettes) ne doivent pas y être."""
    c = sqlite3.connect(INDEX)
    colonnes = {r[1] for r in c.execute("PRAGMA table_info(lignes)")}
    assert colonnes == {"rid", "cle", "hote", "fichier", "ts", "texte"}
    assert "label" not in " ".join(r[0] or "" for r in c.execute("SELECT sql FROM sqlite_master")).lower()


def test_l_index_a_toutes_les_lignes():
    assert sqlite3.connect(INDEX).execute("SELECT COUNT(*) FROM lignes").fetchone()[0] == 759322


def rendu(found, evidence):
    return {"found": found, "answer": "x", "evidence": evidence}


def vraie_preuve(etape):
    return next(iter(sorted(preuves()[etape] - ambigues())))


def test_question_d_etape_juste_avec_une_vraie_preuve():
    q = Q["S01-pivot"]
    v = juger(q, rendu(True, [vraie_preuve("S01")]), O.existe)
    assert v["juste"] and v["vraies"] == 1 and v["precision"] == 1.0


def test_trouve_mais_preuve_d_une_autre_etape():
    q = Q["S01-pivot"]
    v = juger(q, rendu(True, [vraie_preuve("S05")]), O.existe)
    assert not v["juste"] and v["raison"] == "dit « trouvé » sans vraie preuve" and v["precision"] == 0.0


def test_preuve_inventee_comptee_et_jamais_juste():
    q = Q["S01-pivot"]
    v = juger(q, rendu(True, ["auth.log:999999999"]), O.existe)
    assert not v["juste"] and v["inventees"] == 1


def test_pas_trouve_sur_une_etape_reelle():
    v = juger(Q["S01-pivot"], rendu(False, []), O.existe)
    assert not v["juste"] and v["raison"] == "dit « pas trouvé »"


def test_negative_juste_si_rien_trouve_fausse_alerte_sinon():
    n = next(q for q in d.questions() if q.famille == "negative")
    assert juger(n, rendu(False, []), O.existe)["juste"]
    v = juger(n, rendu(True, [vraie_preuve("S05")]), O.existe)
    assert not v["juste"] and v["fausse_alerte"]


def test_pas_de_reponse():
    assert not juger(Q["S01-pivot"], None, O.existe)["juste"]


def test_une_ligne_ambigue_ne_compte_ni_pour_ni_contre():
    amb = next(iter(sorted(ambigues())))
    q = Q["S01-pivot"]
    v = juger(q, rendu(True, [vraie_preuve("S01"), amb]), O.existe)
    assert v["juste"] and v["precision"] == 1.0


def test_un_outil_mal_appele_renvoie_une_erreur_a_l_agent_sans_planter():
    assert O.appeler("count", {"query": "sudo", "by": "source"}).startswith("Error")
    assert O.appeler("inexistant", {}).startswith("Error")
    assert O.appeler("read", {"key": "pas-une-cle"}).startswith("Error")

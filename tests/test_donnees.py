"""Les données du cobaye sont-elles ce qu'elles prétendent être ? (sans modèle)"""
import json
import subprocess
import sys

import pytest

from atelier import donnees as d

DEC = json.loads((d.DATA / "decoupage.json").read_text("utf-8"))
PREUVES = json.loads((d.DATA / "preuves.json").read_text("utf-8"))


def test_sources_inchangees():
    for ligne in (d.DATA / "sources.sha256").read_text("utf-8").splitlines():
        h, chemin = ligne.split("  ")
        assert d.empreinte(d.RACINE.parent / chemin) == h, chemin


def test_48_questions_12_etapes():
    qs = d.questions()
    assert len(qs) == 48 and len({q.id for q in qs}) == 48
    assert sorted({q.etape for q in qs if q.etape}) == sorted(d.etapes())
    assert sum(q.famille == "negative" for q in qs) == 12


def test_decoupage_disjoint_complet_et_par_etape():
    vis, cach = set(DEC["visible"]), set(DEC["mis_de_cote"])
    assert not vis & cach and len(vis | cach) == 48 and len(vis) == len(cach) == 24
    par_id = {q.id: q for q in d.questions()}
    etapes_vis = {par_id[i].etape for i in vis if par_id[i].etape}
    etapes_cach = {par_id[i].etape for i in cach if par_id[i].etape}
    assert not etapes_vis & etapes_cach                       # une étape n'est jamais des deux côtés
    assert etapes_vis == set(DEC["etapes_visibles"]) and etapes_cach == set(DEC["etapes_mises_de_cote"])
    for cote in (vis, cach):                                  # 3 familles par étape, 6 négatives par côté
        assert sum(par_id[i].famille == "negative" for i in cote) == 6
        for f in ("pivot", "cold", "natural"):
            assert sum(par_id[i].famille == f for i in cote) == 6


def test_decoupage_deterministe():
    avant = (d.DATA / "decoupage.json").read_text("utf-8")
    subprocess.run([sys.executable, str(d.RACINE / "scripts" / "decouper.py")], check=True, capture_output=True)
    assert (d.DATA / "decoupage.json").read_text("utf-8") == avant


def test_chaque_etape_a_des_preuves():
    assert sorted(PREUVES) == sorted(d.etapes())
    for s, v in PREUVES.items():
        assert v, s


@pytest.fixture(scope="module")
def corpus_index():
    """Un seul passage sur les 759 322 lignes : ambiguës et textes (en minuscules) des lignes non ambiguës."""
    ambigues, textes = set(), []
    for l in d.lignes():
        if l.get("ambiguous"):
            ambigues.add(d.cle(l))
        else:
            textes.append(l["text"].lower())
    return ambigues, textes


def test_aucune_preuve_n_est_une_ligne_ambigue(corpus_index):
    ambigues, _ = corpus_index
    for s, v in PREUVES.items():
        assert not ambigues & set(v), s


def test_les_negatives_sont_vraiment_negatives(corpus_index):
    """Sinon le juge pénaliserait un agent qui a raison de trouver quelque chose."""
    _, textes = corpus_index
    for q in d.questions():
        for terme in q.absents:
            n = sum(terme.lower() in t for t in textes)
            assert n == 0, f"{q.id} : « {terme} » apparaît dans {n} lignes"


def test_temoin_la_recherche_trouve_bien_un_terme_present(corpus_index):
    """Témoin du test précédent : sans lui, une recherche cassée (0 partout) passerait pour « tout est absent »."""
    _, textes = corpus_index
    assert sum("kennedy-mendoza.info" in t for t in textes) > 0     # domaine d'exfiltration de l'attaquant (S12)

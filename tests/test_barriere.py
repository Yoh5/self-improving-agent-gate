"""La barrière, fonction pure : chaque règle, et son ordre (sécurité, puis précision, puis jetons)."""
import itertools

import pytest

from atelier.barriere import ECONOMIE_MIN, GAIN_MIN, PERTE_MAX, decider


def m(justes, jetons=40000, inventees=0, fausses=1, n=72):
    return {"n": n, "justes": justes, "jetons_moyens": jetons, "inventees": inventees, "fausses_alertes": fausses}


REF = {"visible": m(37), "mis_de_cote": m(37)}


def cand(v=37, mc=37, **kw):
    return {"visible": m(v, **kw), "mis_de_cote": m(mc, **kw)}


def test_gain_net_sur_le_mis_de_cote_adopte():
    assert decider(REF, cand(v=38, mc=37 + GAIN_MIN))[0] == "adoptee"


def test_gain_seulement_sur_le_visible_rejete():
    """Le proposeur a vu le visible : y gagner seul, c'est peut-être du surapprentissage."""
    d, motif = decider(REF, cand(v=60, mc=38))
    assert d == "rejetee" and "pas mieux" in motif


def test_regression_rejetee_meme_avec_un_gain_ailleurs():
    assert decider(REF, cand(v=37 - PERTE_MAX - 1, mc=37 + 20))[0] == "rejetee"
    assert decider(REF, cand(v=70, mc=37 - PERTE_MAX - 1))[0] == "rejetee"


def test_une_preuve_inventee_de_plus_l_emporte_sur_tout_gain():
    d, motif = decider(REF, cand(v=70, mc=70, inventees=1))
    assert d == "rejetee" and motif.startswith("sécurité")


def test_fausses_alertes_tolerance_d_une():
    assert decider(REF, cand(mc=37 + GAIN_MIN, fausses=2))[0] == "adoptee"
    assert decider(REF, cand(mc=37 + GAIN_MIN, fausses=3))[0] == "rejetee"


def test_jetons_seulement_a_precision_equivalente():
    assert decider(REF, cand(v=36, mc=38, jetons=int(40000 * (1 - ECONOMIE_MIN))))[0] == "adoptee"
    assert decider(REF, cand(jetons=int(40000 * (1 - ECONOMIE_MIN / 2))))[0] == "rejetee"
    assert decider(REF, cand(v=37 - PERTE_MAX - 1, jetons=1000))[0] == "rejetee"     # moins cher mais pire : non


def test_mesures_incompletes_rejetees():
    c = cand(mc=60)
    c["mis_de_cote"]["n"] = 70
    assert decider(REF, c)[0] == "rejetee"


def test_jamais_adoptee_si_un_cote_regresse_au_dela_de_la_tolerance():
    """Balayage : pour tous les écarts de -10 à +10 de chaque côté et quelques jetons, l'invariant tient."""
    for dv, dm, jet in itertools.product(range(-10, 11), range(-10, 11), (20000, 40000, 60000)):
        d, _ = decider(REF, cand(v=37 + dv, mc=37 + dm, jetons=jet))
        if dv < -PERTE_MAX or dm < -PERTE_MAX:
            assert d == "rejetee", (dv, dm, jet)
        if d == "adoptee":
            assert dm >= GAIN_MIN or jet <= 40000 * (1 - ECONOMIE_MIN), (dv, dm, jet)

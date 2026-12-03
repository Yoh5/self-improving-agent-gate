import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from verdict_santos import ic_ecart, verdicts  # noqa: E402


def _m(par, jetons):
    return {"justes": sum(par.values()), "par_question": par, "jetons_moyens": jetons}


QS = [f"q{i}" for i in range(48)]


def test_ic_nul_si_aucun_ecart():
    a = {q: 2 for q in QS}
    assert ic_ecart(a, a) == (0, 0)


def test_h1_confirmee_gain_net_et_jetons_egaux():
    a = {q: 1 for q in QS}
    b = {q: (3 if i < 12 else 1) for i, q in enumerate(QS)}        # +24, sur 12 questions
    v = verdicts(_m(a, 10_000), _m(b, 10_500))
    assert v["h1"] == "confirmée" and v["ic95"][0] > 0


def test_h1_partielle_si_les_jetons_explosent():
    a = {q: 1 for q in QS}
    b = {q: (3 if i < 12 else 1) for i, q in enumerate(QS)}
    assert verdicts(_m(a, 10_000), _m(b, 20_000))["h1"].startswith("partielle")


def test_h1_refutee_si_l_ecart_est_du_bruit():
    a = {q: (2 if i % 2 else 1) for i, q in enumerate(QS)}
    b = {q: (1 if i % 2 else 2) for i, q in enumerate(QS)}
    assert verdicts(_m(a, 10_000), _m(b, 10_000))["h1"] == "réfutée"


def test_h4_confirmee_moins_25_pourcent_sans_perte():
    a = {q: 2 for q in QS}
    assert verdicts(_m(a, 10_000), _m(a, 7_000))["h4"] == "confirmée"


def test_h4_refutee_si_la_precision_chute():
    a = {q: 2 for q in QS}
    b = {q: (0 if i < 10 else 2) for i, q in enumerate(QS)}
    assert verdicts(_m(a, 10_000), _m(b, 7_000))["h4"] == "réfutée"

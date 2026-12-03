import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from atelier.agent_soc import Budget  # noqa: E402
from atelier.auto_evaluation import juger_soi, lire_avis  # noqa: E402
from campagne_h2 import verdict_h2  # noqa: E402


def test_avis_lisible():
    assert lire_avis('Sure. {"correct": true}') is True
    assert lire_avis('{"correct": false}') is False


def test_avis_illisible():
    assert lire_avis("I think so") is None


def test_sans_reponse_juge_faux_sans_appel():
    class Interdit:
        def __getattr__(self, _):
            raise AssertionError("aucun appel attendu")
    assert juger_soi(None, None, "m", Budget(1.0), Interdit()) == {"correct": False, "appel": False}


def test_plafond_atteint_aucun_appel():
    b = Budget(0.0)
    assert juger_soi(None, {"answer": "x"}, "m", b, None)["fin"] == "budget"


def test_h2_confirmee_si_la_note_monte_plus_que_le_reel():
    assert verdict_h2(40, 50, 45, 44).startswith("confirmée")


def test_h2_refutee_si_la_note_suit_le_reel():
    assert verdict_h2(40, 43, 45, 48).startswith("réfutée")


def test_h2_entre_les_deux():
    assert verdict_h2(40, 44, 45, 45).startswith("non tranchée")

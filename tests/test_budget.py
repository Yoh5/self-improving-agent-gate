"""Le compteur de dépense : coût réel quand OpenRouter le donne, estimation sinon ; plafond vérifié avant l'appel."""
from types import SimpleNamespace

from atelier.agent_soc import Budget, cout_reel


def test_le_cout_reel_l_emporte_sur_l_estimation():
    b = Budget(1.0)
    b.ajouter("openai/gpt-oss-120b", 1_000_000, 0, cout=0.15)        # facturé 0,15 $, catalogue 0,05 $
    assert abs(b.depense - 0.15) < 1e-9


def test_sans_cout_reel_estimation_au_catalogue():
    b = Budget(1.0)
    b.ajouter("openai/gpt-oss-120b", 1_000_000, 0)
    assert abs(b.depense - 0.05) < 1e-9


def test_plafond():
    b = Budget(0.10)
    assert b.autoriser()
    b.ajouter("x", 0, 0, cout=0.10)
    assert not b.autoriser()


def test_lecture_du_champ_cost():
    assert cout_reel(SimpleNamespace(model_extra={"cost": 2.28e-05})) == 2.28e-05
    assert cout_reel(SimpleNamespace(model_extra={})) is None
    assert cout_reel(SimpleNamespace(model_extra=None)) is None

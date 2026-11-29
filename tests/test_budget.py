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


def test_deux_campagnes_ne_tournent_jamais_en_meme_temps(tmp_path):
    import subprocess
    import sys
    from pathlib import Path
    from atelier.verrou import une_seule_campagne
    racine = str(Path(__file__).resolve().parent.parent)
    v = tmp_path / "v.verrou"
    code = "\n".join([
        "import sys, pathlib",
        "sys.path.insert(0, sys.argv[1])",
        "from atelier.verrou import une_seule_campagne, DejaEnCours",
        "try:",
        "    with une_seule_campagne(pathlib.Path(sys.argv[2])): print('PRIS')",
        "except DejaEnCours: print('REFUSE')",
    ])
    with une_seule_campagne(v):
        r = subprocess.run([sys.executable, "-c", code, racine, str(v)], capture_output=True, text=True)
        assert "REFUSE" in r.stdout, r.stdout + r.stderr          # un AUTRE processus est refusé
    r = subprocess.run([sys.executable, "-c", code, racine, str(v)], capture_output=True, text=True)
    assert "PRIS" in r.stdout, r.stdout + r.stderr                # libéré à la sortie : il le prend

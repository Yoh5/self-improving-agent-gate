"""La ligne de commande, sur un registre temporaire (aucun appel de modèle)."""

import pytest

from atelier.cli import main
from atelier.configuration import Configuration, Modification
from atelier.registre import Registre


@pytest.fixture
def reg(tmp_path):
    r = Registre(tmp_path)
    r.initialiser(Configuration(), "Axel")
    r.proposer(Modification("reglages", "regler", {"etapes_max": 25}, "plus d'étapes"), "adoptee",
               {"motif": "précision : mis de côté +8", "visible_justes": 34, "mis_de_cote_justes": 45})
    r.proposer(Modification("consignes", "remplacer", "Long method."), "rejetee",
               {"motif": "régression : -6", "visible_justes": 31, "mis_de_cote_justes": 31})
    r.proposer(Modification("socle", "remplacer", "New base rules."), "adoptee", None)
    return r


def lancer(reg, *args, capsys):
    code = main(["--registre", str(reg.dossier), *args])
    return code, capsys.readouterr().out


def test_statut(reg, capsys):
    code, out = lancer(reg, "statut", capsys=capsys)
    assert code == 0 and "Version courante : v1" in out and "étapes max : 25" in out
    assert "Demandes humaines en attente : 1" in out and "Registre : sain" in out


def test_historique_montre_les_rejets_avec_leur_motif(reg, capsys):
    _, out = lancer(reg, "historique", capsys=capsys)
    assert "rejet" in out and "régression : -6" in out and "précision : mis de côté +8" in out


def test_demandes_puis_approbation_nominative(reg, capsys):
    _, out = lancer(reg, "demandes", capsys=capsys)
    assert "d1 [en_attente]" in out
    code, out = lancer(reg, "approuver", "d1", "--qui", "Axel AHO", capsys=capsys)
    assert code == 0 and "approuvée par Axel AHO" in out
    assert reg.courante()[1].socle == "New base rules."
    _, out = lancer(reg, "demandes", capsys=capsys)
    assert "d1 [approuvée]" in out


def test_revenir_puis_verifier(reg, capsys):
    lancer(reg, "revenir", "v0", "--motif", "test", capsys=capsys)
    assert reg.courante()[1].etapes_max == 15
    code, out = lancer(reg, "verifier", capsys=capsys)
    assert code == 0 and "sain" in out


def test_verifier_echoue_sur_un_registre_retouche(reg, capsys):
    lignes = reg.versions.read_text("utf-8").splitlines()
    lignes[1] = lignes[1].replace("25", "29")
    reg.versions.write_text("\n".join(lignes) + "\n", "utf-8")
    code, out = lancer(reg, "verifier", capsys=capsys)
    assert code == 1 and "chaîne cassée" in out


def test_rapport(reg, capsys, tmp_path):
    f = tmp_path / "r.md"
    code, _ = lancer(reg, "rapport", "--sortie", str(f), capsys=capsys)
    t = f.read_text("utf-8")
    assert code == 0 and "**Version courante : v1**" in t and "1 proposition(s) adoptée(s), 1 rejetée(s)" in t
    assert "| rejet |" in t and "d1 (en_attente)" in t

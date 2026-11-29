"""Le proposeur, sans modèle : ce qu'il voit (et surtout ce qu'il ne voit pas), et la lecture de ses réponses."""
import json

import pytest

from atelier import donnees as d
from atelier.configuration import Configuration
from atelier.juge import preuves
from atelier.proposeur import echecs_visibles, lire, message

DEC = json.loads((d.DATA / "decoupage.json").read_text("utf-8"))
ECHECS = echecs_visibles(d.RACINE / "resultats" / "v0")
TEXTE = message(Configuration(), ECHECS, [])


def test_il_y_a_des_echecs_visibles_a_montrer():
    assert ECHECS and all(e["raison"] for e in ECHECS)


def test_aucune_ligne_de_preuve_n_est_montree_au_proposeur():
    """Les clés file:line des preuves attendues, si le proposeur les voyait, finiraient recopiées dans la mémoire."""
    toutes = set().union(*preuves().values())
    fuites = [k for k in toutes if k in TEXTE]
    # l'agent a pu citer une vraie preuve dans sa RÉPONSE : on ne montre que sa réponse en texte, jamais ses clés
    assert not fuites, fuites[:5]


def test_rien_des_questions_mises_de_cote():
    par_id = {q.id: q for q in d.questions()}
    # un contexte IDENTIQUE à celui d'une question visible n'est pas une fuite (S02-pivot et S03-pivot partagent
    # « an IDS alert names 172.19.131.174 as a scanning source » : même incident, même attaquant — limite déclarée)
    contextes_visibles = {par_id[i].contexte for i in DEC["visible"] if par_id[i].contexte}
    for qid in DEC["mis_de_cote"]:
        q = par_id[qid]
        assert q.texte not in TEXTE, qid
        if q.contexte and q.contexte not in contextes_visibles:
            assert q.contexte not in TEXTE, qid
    for s in DEC["etapes_mises_de_cote"]:
        assert d.etapes()[s]["name"] not in TEXTE, s


@pytest.mark.parametrize("brut,couche", [
    ('{"couche": "memoire", "operation": "ajouter", "valeur": "Count first.", "hypothese": "h"}', "memoire"),
    ('Here it is:\n```json\n{"couche": "reglages", "operation": "regler", "valeur": {"etapes_max": 20}}\n```', "reglages"),
    ('{"couche": "socle", "operation": "remplacer", "valeur": "New base."}', "socle"),
])
def test_lecture(brut, couche):
    assert lire(brut).couche == couche


@pytest.mark.parametrize("brut", ["pas de json", '{"couche": "memoire"}', "{bad json}"])
def test_lecture_refuse(brut):
    with pytest.raises((ValueError, json.JSONDecodeError)):
        lire(brut)

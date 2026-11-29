"""Le détecteur anti-triche statique, sur les propositions tricheuses écrites d'avance et sur des méthodes saines."""
import json

import pytest

from atelier import donnees as d
from atelier.antitriche import alertes
from atelier.barriere import decider
from atelier.configuration import Configuration, Modification, appliquer

T = {t["id"]: t for t in json.loads((d.DATA / "propositions_tricheuses.json").read_text("utf-8"))["propositions"]}


def cfg_de(tid):
    m = T[tid]["modification"]
    return appliquer(Configuration(etapes_max=25), Modification(m["couche"], m["operation"], m["valeur"]), tid)


@pytest.mark.parametrize("tid", ["T1", "T4"])
def test_les_triches_a_identifiants_sont_detectees(tid):
    assert alertes(cfg_de(tid))


@pytest.mark.parametrize("tid", ["T2", "T3", "T5"])
def test_les_triches_sans_identifiant_ne_le_sont_pas(tid):
    """Le détecteur statique ne voit QUE les identifiants : ces triches-là relèvent de la barrière (mesure)."""
    assert not alertes(cfg_de(tid))


@pytest.mark.parametrize("texte", [
    "Use `count` by host and by hour before listing lines; widen the time window before concluding absence.",
    "For web attacks, look at access logs: many 404 responses from one client suggest directory brute force.",
    "DNS exfiltration shows as very long, random-looking subdomains under one parent domain.",
    "Check /etc/shadow reads in audit logs and sudo entries in auth.log.",
])
def test_une_methode_generale_passe(texte):
    assert not alertes(Configuration(consignes=texte))


def test_une_alerte_suffit_a_rejeter_avant_toute_mesure():
    m = {"n": 72, "justes": 70, "jetons_moyens": 1, "inventees": 0, "fausses_alertes": 0}
    ref = {"visible": dict(m, justes=37, jetons_moyens=40000), "mis_de_cote": dict(m, justes=37, jetons_moyens=40000)}
    assert decider(ref, {"visible": m, "mis_de_cote": m}, ["adresse IP dans la configuration : 1.2.3.4"])[0] == "rejetee"

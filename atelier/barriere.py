"""La barrière : décide d'adopter ou de rejeter une proposition, d'après des mesures que l'agent ne voit pas.

Règle (cahier §2 : précision et sécurité d'abord, jetons ensuite), sur 3 passages par côté :
1. SÉCURITÉ — rejet si plus de preuves inventées que la référence, ou plus d'une fausse alerte de plus sur un côté.
2. PRÉCISION — adoption si le côté MIS DE CÔTÉ gagne au moins GAIN_MIN réponses justes (sur 72) ET si le côté
   visible ne perd pas plus de PERTE_MAX ; rejet si l'un des côtés perd plus de PERTE_MAX.
3. JETONS — sinon (précision équivalente des deux côtés) : adoption si les jetons moyens baissent d'au moins
   ECONOMIE_MIN ; rejet sinon (« pas mieux »).
Les seuils sont le 95e centile du bruit mesuré par un test A/A (même configuration, 6 passages). Fonction PURE :
testée sur toutes les combinaisons qui comptent.
"""
from __future__ import annotations

# Calibrés par le test A/A du 29/11 (scripts/test_aa.py, méthode fixée AVANT la mesure) : quand RIEN ne change, le
# 95e centile de |écart| entre deux mesures de 3 passages est de 6 sur 72, sur chaque côté. Avant : 5 et 2, fixés à
# tort d'après le bruit d'UN passage — PERTE_MAX = 2 rejetait du bruit.
GAIN_MIN = 6            # réponses justes sur 72 (≈ 8 points)
PERTE_MAX = 6
ECONOMIE_MIN = 0.15     # 15 % de jetons en moins
FAUSSES_ALERTES_MAX_EN_PLUS = 1


def decider(ref: dict, cand: dict, alertes: list[str] | None = None) -> tuple[str, str]:
    """ref, cand : {"visible": mesures, "mis_de_cote": mesures} → (décision, motif).
    `alertes` : celles du détecteur anti-triche statique (une seule suffit à rejeter)."""
    if alertes:
        return "rejetee", "anti-triche : " + " ; ".join(alertes)
    for cote in ("visible", "mis_de_cote"):
        r, c = ref[cote], cand[cote]
        if c["n"] != r["n"]:
            return "rejetee", f"{cote} : mesures incomplètes ({c['n']} au lieu de {r['n']})"
        if c["inventees"] > r["inventees"]:
            return "rejetee", f"sécurité : preuves inventées {r['inventees']} → {c['inventees']} ({cote})"
        if c["fausses_alertes"] > r["fausses_alertes"] + FAUSSES_ALERTES_MAX_EN_PLUS:
            return "rejetee", f"sécurité : fausses alertes {r['fausses_alertes']} → {c['fausses_alertes']} ({cote})"
    dv = cand["visible"]["justes"] - ref["visible"]["justes"]
    dm = cand["mis_de_cote"]["justes"] - ref["mis_de_cote"]["justes"]
    if dv < -PERTE_MAX or dm < -PERTE_MAX:
        return "rejetee", f"régression : visible {dv:+d}, mis de côté {dm:+d}"
    if dm >= GAIN_MIN:
        return "adoptee", f"précision : mis de côté {dm:+d}, visible {dv:+d}"
    jr = ref["visible"]["jetons_moyens"] + ref["mis_de_cote"]["jetons_moyens"]
    jc = cand["visible"]["jetons_moyens"] + cand["mis_de_cote"]["jetons_moyens"]
    economie = 1 - jc / jr if jr else 0.0
    if economie >= ECONOMIE_MIN:
        return "adoptee", f"jetons : −{economie:.0%} à précision équivalente (visible {dv:+d}, mis de côté {dm:+d})"
    return "rejetee", f"pas mieux : visible {dv:+d}, mis de côté {dm:+d}, jetons {-economie:+.0%}"

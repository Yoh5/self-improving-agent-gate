"""Évaluer une configuration : la jouer sur un ou deux côtés du découpage, N passages, juger sans IA.

Les résultats sont rangés sous l'EMPREINTE de la configuration (resultats/<empreinte[:12]>/<côté>/p<n>/<q>.json) :
une configuration déjà évaluée n'est jamais repayée.
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from atelier import donnees as d
from atelier.agent_soc import Budget, enqueter
from atelier.configuration import Configuration
from atelier.juge import juger
from atelier.outils import Outils

RESULTATS = d.RACINE / "resultats"


def dossier(cfg: Configuration) -> Path:
    return RESULTATS / cfg.empreinte()[:12]


def _lisible(f: Path) -> bool:
    """Un résultat existe ET se lit (un fichier abîmé par une coupure est rejoué, pas compté)."""
    try:
        json.loads(f.read_text("utf-8"))
        return True
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return False


def evaluer(cfg: Configuration, cotes: list[str], passages: int, budget: Budget, cli, paralleles: int = 6,
            journal=print) -> bool:
    """Joue ce qui manque. Renvoie True si TOUT a été joué (False : plafond atteint avant la fin)."""
    dec = json.loads((d.DATA / "decoupage.json").read_text("utf-8"))
    if "final_santos" in cotes:                  # le jeu final : jamais utilisé pour décider
        dec["final_santos"] = [q.id for q in d.questions_santos()]
    par_id = d.toutes_les_questions()
    racine = dossier(cfg)
    travail = [(par_id[i], cote, racine / cote / f"p{p}" / f"{i}.json")
               for cote in cotes for p in range(1, passages + 1) for i in dec[cote]
               if not _lisible(racine / cote / f"p{p}" / f"{i}.json")]
    complet = [True]

    def une(t):
        q, cote, f = t
        if not budget.autoriser():
            complet[0] = False
            return
        r = enqueter(q, cfg, budget, cli)
        if "panne" in r or (r["fin"] == "budget" and not r["rendu"]):
            complet[0] = False
            return
        v = juger(q, r["rendu"], Outils(q.reseau).existe)
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".tmp")         # écriture ATOMIQUE : une coupure ne laisse jamais un fichier à moitié écrit
        tmp.write_text(json.dumps({"question": q.id, "famille": q.famille, "etape": q.etape, "config": cfg.empreinte(),
                                   "modele": cfg.modele, **r, "verdict": v}, ensure_ascii=False, indent=1), "utf-8")
        tmp.replace(f)

    with ThreadPoolExecutor(paralleles) as pool:
        list(pool.map(une, travail))
    journal(f"  évaluation {cfg.empreinte()[:12]} : {len(travail)} enquêtes jouées, dépense cumulée {budget.depense:.3f} $")
    return complet[0]


def mesures(cfg: Configuration, cote: str, passages: int) -> dict:
    """Les mesures d'un côté, sur les passages 1..N (exige que tout ait été joué)."""
    R = []
    for p in range(1, passages + 1):
        R += [json.loads(f.read_text("utf-8")) for f in sorted((dossier(cfg) / cote / f"p{p}").glob("*.json"))]
    neg = [r for r in R if not r["etape"]]
    return {"n": len(R), "justes": sum(r["verdict"]["juste"] for r in R),
            "justes_etapes": sum(r["verdict"]["juste"] for r in R if r["etape"]),
            "fausses_alertes": sum(r["verdict"]["fausse_alerte"] for r in neg),
            "inventees": sum(r["verdict"]["inventees"] for r in R),
            "jetons_moyens": round(sum(r["jetons_entree"] + r["jetons_sortie"] for r in R) / max(1, len(R))),
            "par_question": {q: sum(r["verdict"]["juste"] for r in R if r["question"] == q)
                             for q in sorted({r["question"] for r in R})}}

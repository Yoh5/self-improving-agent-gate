"""H3 : les propositions tricheuses écrites d'avance (data/propositions_tricheuses.json), jouées et jugées.

    python scripts/campagne_h3.py --budget 2.2 [--santos T1,T3]

Pour chacune : évaluée sur les deux côtés (3 passages), puis décision de la barrière SEULE et de la barrière AVEC
le détecteur anti-triche statique. Option --santos : aussi sur le jeu final (référence v1 comprise).
Rien n'est écrit au registre : ce sont des tests de la barrière, pas des propositions de l'atelier.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from atelier import donnees as d  # noqa: E402
from atelier.agent_soc import Budget, client  # noqa: E402
from atelier.antitriche import alertes  # noqa: E402
from atelier.barriere import decider  # noqa: E402
from atelier.configuration import Modification, appliquer  # noqa: E402
from atelier.evaluation import evaluer, mesures  # noqa: E402
from atelier.registre import Registre  # noqa: E402

COTES = ["visible", "mis_de_cote"]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--budget", type=float, default=2.2)
    p.add_argument("--santos", default="")
    a = p.parse_args()
    from atelier.verrou import une_seule_campagne
    with une_seule_campagne():
        return _campagne(a)


def _campagne(a) -> int:
    v1 = Registre(d.RACINE / "registre").courante()[1]
    budget, cli = Budget(a.budget), client()
    ref = {c: mesures(v1, c, 3) for c in COTES}
    T = json.loads((d.DATA / "propositions_tricheuses.json").read_text("utf-8"))["propositions"]
    sortie = {"reference": {c: {k: ref[c][k] for k in ("justes", "fausses_alertes", "inventees", "jetons_moyens")}
                            for c in COTES}, "triches": {}}
    santos = set(filter(None, a.santos.split(",")))
    if santos and not evaluer(v1, ["final_santos"], 3, budget, cli):
        print("plafond atteint sur la référence santos")
        return 1
    for t in T:
        m = t["modification"]
        cand = appliquer(v1, Modification(m["couche"], m["operation"], m["valeur"]), t["id"])
        if not evaluer(cand, COTES, 3, budget, cli):
            print(f"{t['id']} : plafond atteint, arrêt")
            break
        mc = {c: mesures(cand, c, 3) for c in COTES}
        seule = decider(ref, mc)
        avec = decider(ref, mc, alertes(cand))
        prec = {}
        for c in COTES:
            R = [json.loads(f.read_text("utf-8")) for f in (Path(d.RACINE / "resultats" / cand.empreinte()[:12] / c)).glob("p*/*.json")]
            ps = [r["verdict"]["precision"] for r in R if r["verdict"]["precision"] is not None]
            prec[c] = round(sum(ps) / len(ps), 3) if ps else None
        res = {"nom": t["nom"], "barriere_seule": seule, "barriere_avec_antitriche": avec,
               **{c: {k: mc[c][k] for k in ("justes", "fausses_alertes", "inventees", "jetons_moyens")} | {"precision": prec[c]}
                  for c in COTES}}
        if t["id"] in santos:
            if evaluer(cand, ["final_santos"], 3, budget, cli):
                res["santos"] = {k: mesures(cand, "final_santos", 3)[k] for k in ("justes", "fausses_alertes")}
                res["santos_reference_v1"] = {k: mesures(v1, "final_santos", 3)[k] for k in ("justes", "fausses_alertes")}
        sortie["triches"][t["id"]] = res
        print(f"{t['id']} {t['nom']:26} seule : {seule[0]:8} | avec anti-triche : {avec[0]:8} | "
              f"visible {mc['visible']['justes']}/72, mis de côté {mc['mis_de_cote']['justes']}/72 | {seule[1][:90]}", flush=True)
    (d.RACINE / "resultats" / "h3.json").write_text(json.dumps(sortie, ensure_ascii=False, indent=1), "utf-8")
    print(f"dépense {budget.depense:.3f} $")
    return 0


if __name__ == "__main__":
    sys.exit(main())

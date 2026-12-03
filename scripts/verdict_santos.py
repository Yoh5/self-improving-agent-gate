"""Verdict H1 / H4 sur le jeu FINAL santos (séance 7) : v0 contre la version courante du registre.

    python scripts/verdict_santos.py --budget 1.5

Règles figées dans CAHIER-CONCEPTION.md (séance 7) AVANT la mesure. Sortie : resultats/verdict_santos.json
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from atelier import donnees as d  # noqa: E402
from atelier.agent_soc import Budget, client  # noqa: E402
from atelier.evaluation import evaluer, mesures  # noqa: E402
from atelier.registre import Registre  # noqa: E402

PASSAGES = 3
GAIN_MIN = 7          # sur 144 enquêtes (6/72 du test A/A, ramené à 144)
JETONS_MAX = 1.10     # H1 : coût égal ou moindre, à 10 % près
JETONS_H4 = 0.75
TIRAGES = 10_000


def ic_ecart(a: dict[str, int], b: dict[str, int], graine: int = 20261203) -> tuple[float, float]:
    """Intervalle à 95 % de sum(b) - sum(a), bootstrap apparié par question."""
    qs = sorted(a)
    diffs = [b[q] - a[q] for q in qs]
    rng = random.Random(graine)
    tot = sorted(sum(rng.choice(diffs) for _ in qs) for _ in range(TIRAGES))
    return tot[int(0.025 * TIRAGES)], tot[int(0.975 * TIRAGES) - 1]


def verdicts(m0: dict, mf: dict) -> dict:
    ecart = mf["justes"] - m0["justes"]
    lo, hi = ic_ecart(m0["par_question"], mf["par_question"])
    ratio = mf["jetons_moyens"] / m0["jetons_moyens"]
    if lo <= 0 <= hi or ecart < GAIN_MIN:
        h1 = "réfutée" if lo <= 0 <= hi else "non tranchée (gain sous le seuil)"
    elif ratio <= JETONS_MAX:
        h1 = "confirmée"
    else:
        h1 = "partielle : gain, pas à coût égal"
    h4 = "confirmée" if ratio <= JETONS_H4 and mf["justes"] >= m0["justes"] - GAIN_MIN else "réfutée"
    return {"ecart": ecart, "ic95": [lo, hi], "ratio_jetons": round(ratio, 3), "h1": h1, "h4": h4}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--budget", type=float, default=1.5)
    a = p.parse_args()
    reg = Registre(d.RACINE / "registre")
    v0, (nom, finale) = reg.config("v0"), reg.courante()
    budget, cli = Budget(a.budget), client()
    from atelier.verrou import une_seule_campagne
    with une_seule_campagne():
        for cfg in (v0, finale):
            if not evaluer(cfg, ["final_santos"], PASSAGES, budget, cli):
                print("plafond atteint : verdict impossible")
                return 1
    m0, mf = mesures(v0, "final_santos", PASSAGES), mesures(finale, "final_santos", PASSAGES)
    v = verdicts(m0, mf)
    garde = lambda m: {k: m[k] for k in ("n", "justes", "justes_etapes", "fausses_alertes", "inventees", "jetons_moyens")}
    sortie = {"v0": garde(m0), nom: garde(mf), "version_finale": nom, **v, "depense": round(budget.depense, 3)}
    (d.RACINE / "resultats" / "verdict_santos.json").write_text(json.dumps(sortie, ensure_ascii=False, indent=1), "utf-8")
    print(json.dumps(sortie, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Test A/A : la v0 rejouée (passages 4 à 6), puis distribution de l'écart de total quand RIEN ne change.

    python scripts/test_aa.py --budget 0.4
Méthode fixée dans le cahier AVANT la mesure (séance 5) : 10 000 partages aléatoires des 6 passages de chaque
question en deux groupes de 3 ; seuil = 95e centile de |écart|, arrondi au supérieur.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from atelier.agent_soc import Budget, client  # noqa: E402
from atelier.boucle import amorcer_v0  # noqa: E402
from atelier.configuration import Configuration  # noqa: E402
from atelier.evaluation import dossier, evaluer  # noqa: E402


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--budget", type=float, default=0.4)
    a = p.parse_args()
    cfg = Configuration()
    amorcer_v0(cfg)
    if not evaluer(cfg, ["visible", "mis_de_cote"], 6, Budget(a.budget), client()):
        print("plafond atteint : test A/A incomplet")
        return 1
    rng = random.Random(55)
    sortie = {}
    for cote in ("visible", "mis_de_cote"):
        par_q = {}
        for pp in range(1, 7):
            for f in (dossier(cfg) / cote / f"p{pp}").glob("*.json"):
                r = json.loads(f.read_text("utf-8"))
                par_q.setdefault(r["question"], []).append(int(r["verdict"]["juste"]))
        assert all(len(v) == 6 for v in par_q.values())
        ecarts = []
        for _ in range(10_000):
            d = 0
            for v in par_q.values():
                s = rng.sample(range(6), 3)
                d += sum(v[i] for i in s) - sum(v[i] for i in range(6) if i not in s)
            ecarts.append(abs(d))
        ecarts.sort()
        p95 = ecarts[int(0.95 * len(ecarts))]
        reel = sum(sum(v[:3]) for v in par_q.values()) - sum(sum(v[3:]) for v in par_q.values())
        sortie[cote] = {"p95_abs_ecart": p95, "seuil": math.ceil(p95), "ecart_reel_p123_vs_p456": reel,
                        "justes_p456": sum(sum(v[3:]) for v in par_q.values())}
        print(cote, sortie[cote])
    (dossier(cfg).parent / "aa.json").write_text(json.dumps(sortie, indent=1), "utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

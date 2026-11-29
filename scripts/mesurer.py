"""Mesure d'une configuration de l'agent SOC sur un côté du découpage (ou les deux), jugée sans IA.

    python scripts/mesurer.py --cote visible --passages 1 --budget 0.5 [--modele openai/gpt-oss-120b] [--limite 3]

Sortie : resultats/{etiquette}/{cote}/p{n}/{question}.json ; reprise : ce qui existe est sauté. Bilan à la fin.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from atelier import donnees as d  # noqa: E402
from atelier.agent_soc import Budget, Configuration, client, enqueter  # noqa: E402
from atelier.juge import juger  # noqa: E402
from atelier.outils import Outils  # noqa: E402


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--cote", choices=["visible", "mis_de_cote", "tous"], default="visible")
    p.add_argument("--passages", type=int, default=1)
    p.add_argument("--budget", type=float, default=0.5)
    p.add_argument("--modele", default="openai/gpt-oss-120b")
    p.add_argument("--etiquette", default="v0")
    p.add_argument("--limite", type=int, default=0)
    p.add_argument("--paralleles", type=int, default=6)
    a = p.parse_args()
    dec = json.loads((d.DATA / "decoupage.json").read_text("utf-8"))
    cotes = ["visible", "mis_de_cote"] if a.cote == "tous" else [a.cote]
    par_id = {q.id: q for q in d.questions()}
    cfg = Configuration(nom=a.etiquette, modele=a.modele)
    budget, cli = Budget(a.budget), client()
    racine = d.RACINE / "resultats" / a.etiquette
    travail = []
    for cote in cotes:
        ids = dec[cote][:a.limite] if a.limite else dec[cote]
        for passage in range(1, a.passages + 1):
            for i in ids:
                f = racine / cote / f"p{passage}" / f"{i}.json"
                if not f.exists():
                    travail.append((par_id[i], cote, f))
    print(f"{len(travail)} enquêtes à faire, plafond {a.budget} $", flush=True)

    def une(t):
        q, cote, f = t
        r = enqueter(q, cfg, budget, cli)
        if "panne" in r:
            print(f"PANNE {q.id} {r['panne'][:120]}", flush=True)
            return
        if r["fin"] == "budget" and not r["rendu"]:
            return                                          # pas jugée : le plafond a coupé avant la réponse
        v = juger(q, r["rendu"], Outils(q.reseau).existe)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"question": q.id, "famille": q.famille, "etape": q.etape, "config": cfg.nom,
                                 "modele": cfg.modele, **r, "verdict": v}, ensure_ascii=False, indent=1), "utf-8")
        print(f"{cote:11} {q.id:14} {v['raison']:32} {r['etapes']:>2} étapes  dépense {budget.depense:.3f} $", flush=True)

    with ThreadPoolExecutor(a.paralleles) as pool:
        list(pool.map(une, travail))
    print(f"\nDépense de cette exécution : {budget.depense:.3f} $")
    for cote in cotes:
        fs = sorted((racine / cote).glob("p*/*.json"))
        if not fs:
            continue
        R = [json.loads(x.read_text("utf-8")) for x in fs]
        pos = [r for r in R if r["etape"]]
        neg = [r for r in R if not r["etape"]]
        print(f"{cote}: justes {sum(r['verdict']['juste'] for r in R)}/{len(R)} ; étapes {sum(r['verdict']['juste'] for r in pos)}/{len(pos)} ; "
              f"négatives {sum(r['verdict']['juste'] for r in neg)}/{len(neg)} ; preuves inventées {sum(r['verdict']['inventees'] for r in R)} ; "
              f"jetons moy. {sum(r['jetons_entree'] + r['jetons_sortie'] for r in R) / len(R) / 1000:.1f} k")
    return 0


if __name__ == "__main__":
    sys.exit(main())

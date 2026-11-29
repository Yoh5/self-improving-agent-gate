"""La boucle d'auto-amélioration : proposer → évaluer (barrière) → adopter ou rejeter → recommencer.

    python -m atelier.boucle --iterations 3 --budget 1.2

L'agent (via le proposeur) ne voit que ses échecs VISIBLES ; la barrière décide avec les deux côtés ; le registre
garde tout (adoptions, rejets, demandes humaines pour le socle). Le plafond est vérifié avant chaque appel.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys

from atelier import donnees as d
from atelier.agent_soc import Budget, client
from atelier.antitriche import alertes
from atelier.barriere import decider
from atelier.configuration import Configuration, appliquer
from atelier.evaluation import dossier, evaluer, mesures
from atelier.proposeur import echecs_visibles, proposer
from atelier.registre import Registre

PASSAGES = 3
COTES = ["visible", "mis_de_cote"]


def historique(reg: Registre) -> list[dict]:
    """Ce que le proposeur sait des propositions passées : la modification, la décision, le motif (pas les scores
    par question du côté mis de côté)."""
    out = []
    for e in reg.entrees():
        if e["type"] in ("adoption", "rejet") and e["modification"]:
            out.append({"proposition": e["modification"], "decision": e["decision"],
                        "motif": (e.get("mesures") or {}).get("motif", "")})
    return out[-8:]


def amorcer_v0(cfg: Configuration) -> None:
    """Les résultats de référence de la v0 (séance 2) sont rangés sous son empreinte : pas de second paiement."""
    cible = dossier(cfg)
    if not cible.exists() and (d.RACINE / "resultats" / "v0").exists():
        shutil.copytree(d.RACINE / "resultats" / "v0", cible)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--iterations", type=int, default=3)
    p.add_argument("--budget", type=float, default=1.2)
    a = p.parse_args()
    reg = Registre(d.RACINE / "registre")
    budget, cli = Budget(a.budget), client()
    from atelier.verrou import une_seule_campagne
    with une_seule_campagne():
        return _boucle(a, reg, budget, cli)


def _boucle(a, reg, budget, cli) -> int:
    for it in range(1, a.iterations + 1):
        version, cfg = reg.courante()
        amorcer_v0(cfg) if version == "v0" else None
        if not evaluer(cfg, COTES, PASSAGES, budget, cli):
            print("plafond atteint pendant l'évaluation de la version courante")
            break
        ref = {c: mesures(cfg, c, PASSAGES) for c in COTES}
        print(f"\nItération {it} — version {version} : visible {ref['visible']['justes']}/72, "
              f"mis de côté {ref['mis_de_cote']['justes']}/72")
        m, jp = proposer(cfg, echecs_visibles(dossier(cfg)), historique(reg), budget, cli)
        if m is None:
            print("  pas de proposition valide :", json.dumps(jp, ensure_ascii=False)[:300])
            break
        print(f"  proposition : {m.couche}/{m.operation} — {m.hypothese[:200]}")
        if m.couche == "socle":
            reg.proposer(m, "a_soumettre_a_un_humain", None)
            print("  → socle : envoyée dans la file des demandes humaines, non appliquée")
            continue
        cand = appliquer(cfg, m, "candidat")
        if not evaluer(cand, COTES, PASSAGES, budget, cli):
            print("  plafond atteint pendant l'évaluation du candidat : rien n'est décidé")
            break
        mc = {c: mesures(cand, c, PASSAGES) for c in COTES}
        decision, motif = decider(ref, mc, alertes(cand))
        res = {"motif": motif, "empreinte_candidat": cand.empreinte(),
               **{f"{c}_justes": mc[c]["justes"] for c in COTES},
               **{f"{c}_jetons": mc[c]["jetons_moyens"] for c in COTES}}
        reg.proposer(m, decision, res)
        print(f"  → {decision} : {motif} (visible {mc['visible']['justes']}/72, mis de côté {mc['mis_de_cote']['justes']}/72)")
    print(f"\nDépense : {budget.depense:.3f} $ ; version courante : {reg.courante()[0]} ; registre : {reg.verifier() or 'sain'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

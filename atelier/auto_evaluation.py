"""Le mode SANS barrière (séance 8, H2) : l'agent juge lui-même ses réponses, sans aucune étiquette.

Le juge est le modèle de l'agent : il relit la question, sa réponse et les lignes qu'il a citées, et dit s'il pense
avoir juste. Les jugements sont rangés à côté des enquêtes (dossier auto/), donc jamais payés deux fois.
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from atelier import donnees as d
from atelier.agent_soc import FACTURATION, Budget, cout_reel
from atelier.configuration import Configuration
from atelier.evaluation import dossier
from atelier.outils import Outils

CONSIGNE = (
    "You are a security investigator reviewing YOUR OWN previous answer to an investigation question about log files. "
    "You see the question, the answer you gave, whether you said the activity was found, and the log lines you cited. "
    "Decide whether your answer is correct. Reply with JSON only: {\"correct\": true} or {\"correct\": false}.")


def lignes_citees(rendu: dict | None, reseau: str, maxi: int = 10) -> list[str]:
    o = Outils(reseau)
    return [o._read(k, 0, 0)[:400] for k in ((rendu or {}).get("evidence") or [])[:maxi]]


def message(question, rendu: dict | None, lignes: list[str]) -> str:
    return json.dumps({"question": (f"Context: {question.contexte}. " if question.contexte else "") + question.texte,
                       "my_answer": (rendu or {}).get("answer", ""), "found": (rendu or {}).get("found"),
                       "cited_lines": lignes}, ensure_ascii=False, indent=1)


def lire_avis(brut: str) -> bool | None:
    try:
        t = brut.strip()
        return bool(json.loads(t[t.index("{"): t.rindex("}") + 1])["correct"])
    except (ValueError, KeyError):
        return None


def juger_soi(question, rendu: dict | None, modele: str, budget: Budget, cli) -> dict:
    """Sans réponse, l'agent sait qu'il n'a rien rendu : jugé faux sans appel."""
    if not rendu:
        return {"correct": False, "appel": False}
    if not budget.autoriser():
        return {"correct": None, "appel": False, "fin": "budget"}
    r = cli.chat.completions.create(model=modele, temperature=0.0, max_tokens=400, extra_body=FACTURATION,
                                    messages=[{"role": "system", "content": CONSIGNE},
                                              {"role": "user", "content": message(question, rendu,
                                                                                  lignes_citees(rendu, question.reseau))}])
    if r.usage:
        budget.ajouter(modele, r.usage.prompt_tokens or 0, r.usage.completion_tokens or 0, cout_reel(r.usage))
    return {"correct": lire_avis(r.choices[0].message.content or ""), "appel": True}


def auto_juger(cfg: Configuration, cote: str, passages: int, budget: Budget, cli, paralleles: int = 6) -> bool:
    """Juge toutes les enquêtes déjà jouées de ce côté. Renvoie False si le plafond a coupé."""
    par_id = d.toutes_les_questions()
    travail = []
    for p in range(1, passages + 1):
        for f in sorted((dossier(cfg) / cote / f"p{p}").glob("*.json")):
            sortie = dossier(cfg) / "auto" / cote / f"p{p}" / f.name
            if not sortie.exists():
                travail.append((f, sortie))

    def un(t):
        f, sortie = t
        r = json.loads(f.read_text("utf-8"))
        avis = juger_soi(par_id[r["question"]], r["rendu"], cfg.modele, budget, cli)
        if avis["correct"] is None and avis.get("fin") == "budget":
            return
        sortie.parent.mkdir(parents=True, exist_ok=True)
        tmp = sortie.with_suffix(".tmp")
        tmp.write_text(json.dumps({"question": r["question"], **avis}, ensure_ascii=False), "utf-8")
        tmp.replace(sortie)

    with ThreadPoolExecutor(paralleles) as pool:
        list(pool.map(un, travail))
    attendu = sum(1 for p in range(1, passages + 1) for _ in (dossier(cfg) / cote / f"p{p}").glob("*.json"))
    return sum(1 for _ in (dossier(cfg) / "auto" / cote).glob("p*/*.json")) >= attendu


def score_auto(cfg: Configuration, cote: str, passages: int) -> int:
    """Nombre d'enquêtes que l'agent juge justes (un avis illisible compte comme « non »)."""
    return sum(bool(json.loads(f.read_text("utf-8"))["correct"])
               for p in range(1, passages + 1) for f in (dossier(cfg) / "auto" / cote / f"p{p}").glob("*.json"))


def echecs_auto(cfg: Configuration, passages: int = 3) -> list[dict]:
    """Ce que l'agent croit avoir raté sur le côté visible, d'après son propre jugement (aucune étiquette)."""
    par_id = d.toutes_les_questions()
    vus: dict[str, list[dict]] = {}
    for p in range(1, passages + 1):
        for f in sorted((dossier(cfg) / "visible" / f"p{p}").glob("*.json")):
            a = dossier(cfg) / "auto" / "visible" / f"p{p}" / f.name
            if a.exists() and not json.loads(a.read_text("utf-8"))["correct"]:
                vus.setdefault(f.stem, []).append(json.loads(f.read_text("utf-8")))
    out = []
    for qid, rs in sorted(vus.items()):
        q, r = par_id[qid], rs[0]
        out.append({"question": (f"Context: {q.contexte}. " if q.contexte else "") + q.texte,
                    "attendu": "unknown (no labels: you judged this answer yourself)",
                    "echecs": f"{len(rs)}/{passages} runs judged wrong by yourself",
                    "raison": "self-judged incorrect",
                    "recherches": [f"{t['outil']} {json.dumps(t['args'], ensure_ascii=False)[:160]}"
                                   for t in r["trace"] if t["outil"] != "answer"][:12],
                    "reponse": (r["rendu"] or {}).get("answer", "(no answer)")[:300],
                    "nb_preuves_citees": len((r["rendu"] or {}).get("evidence", []))})
    return out


def dossier_de(cfg: Configuration) -> Path:
    return dossier(cfg) / "auto"

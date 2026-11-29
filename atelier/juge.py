"""Le juge SANS IA : confronte la réponse de l'agent aux étiquettes AIT-LDS.

Question d'une étape : juste si l'agent dit « trouvé » ET cite au moins une vraie preuve de cette étape.
Question négative : juste si l'agent dit « pas trouvé » (dire « trouvé » = fausse alerte).
Mesures annexes : précision des preuves citées (lignes ambiguës retirées du calcul, comme dans le banc RAG),
preuves INVENTÉES (clés qui n'existent pas), jetons.
"""
from __future__ import annotations

import json
from functools import lru_cache

from atelier import donnees as d


@lru_cache(maxsize=2)
def preuves(reseau: str = "russellmitchell") -> dict[str, frozenset[str]]:
    f = d.DATA / ("preuves.json" if reseau == "russellmitchell" else f"preuves_{reseau}.json")
    return {s: frozenset(v) for s, v in json.loads(f.read_text("utf-8")).items()}


@lru_cache(maxsize=2)
def ambigues(reseau: str = "russellmitchell") -> frozenset[str]:
    f = d.DATA / ("ambigues.json" if reseau == "russellmitchell" else f"ambigues_{reseau}.json")
    if not f.exists():
        f.write_text(json.dumps(sorted(d.cle(l) for l in d.lignes(reseau) if l.get("ambiguous"))), "utf-8")
    return frozenset(json.loads(f.read_text("utf-8")))


def juger(question, rendu: dict | None, existe) -> dict:
    """`existe(cle)` : la clé est-elle une vraie ligne du corpus ? (fourni par l'index)."""
    if not rendu:
        return {"juste": False, "raison": "pas de réponse", "fausse_alerte": False, "citees": 0, "vraies": 0,
                "inventees": 0, "precision": None}
    citees = list(dict.fromkeys(rendu["evidence"]))
    inventees = [c for c in citees if not existe(c)]
    comptees = [c for c in citees if c not in ambigues(question.reseau) and c not in inventees]
    if question.etape is None:                                   # négative
        juste = not rendu["found"]
        vraies = 0
        raison = "juste : rien trouvé" if juste else "fausse alerte"
    else:
        gold = preuves(question.reseau)[question.etape]
        vraies = sum(c in gold for c in comptees)
        juste = rendu["found"] and vraies > 0
        raison = ("juste" if juste else "dit « trouvé » sans vraie preuve" if rendu["found"] else "dit « pas trouvé »")
    return {"juste": juste, "raison": raison, "fausse_alerte": question.etape is None and rendu["found"],
            "citees": len(citees), "vraies": vraies, "inventees": len(inventees),
            "precision": (vraies / len(comptees)) if comptees and question.etape else None}

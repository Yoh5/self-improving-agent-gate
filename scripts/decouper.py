"""Découpage FIGÉ des questions : visible (l'atelier y lit ses échecs) / mise de côté (seule la barrière la voit).

    python scripts/decouper.py   ->  data/decoupage.json, data/preuves.json, data/sources.sha256

Découpage PAR ÉTAPE d'attaque, pas par question : sinon une même étape serait des deux côtés sous des formulations
différentes, et l'atelier « apprendrait » une étape au lieu de généraliser. Les 12 étapes sont tirées au sort (graine
fixe) en 6 visibles et 6 mises de côté, avec leurs 3 familles de questions ; les 12 négatives sont partagées 6 / 6.
Les PIÈGES (séance 6) seront écrits et figés avant toute campagne, dans un fichier à part.
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from atelier import donnees as d  # noqa: E402

GRAINE = 2026


def main() -> None:
    rng = random.Random(GRAINE)
    etapes = sorted(d.etapes())
    rng.shuffle(etapes)
    visibles, cachees = sorted(etapes[:6]), sorted(etapes[6:])
    neg = sorted(q.id for q in d.questions() if q.famille == "negative")
    rng.shuffle(neg)
    neg_vis, neg_cach = sorted(neg[:6]), sorted(neg[6:])
    qs = d.questions()
    decoupage = {
        "graine": GRAINE,
        "etapes_visibles": visibles, "etapes_mises_de_cote": cachees,
        "visible": sorted([q.id for q in qs if q.etape in visibles] + neg_vis),
        "mis_de_cote": sorted([q.id for q in qs if q.etape in cachees] + neg_cach),
    }
    preuves = {s: sorted(v) for s, v in d.preuves_par_etape().items()}
    d.DATA.mkdir(exist_ok=True)
    (d.DATA / "decoupage.json").write_text(json.dumps(decoupage, ensure_ascii=False, indent=1) + "\n", "utf-8",
                                           newline="\n")
    (d.DATA / "preuves.json").write_text(json.dumps(preuves, ensure_ascii=False) + "\n", "utf-8", newline="\n")
    sources = "\n".join(f"{d.empreinte(p)}  {p.relative_to(d.RACINE.parent).as_posix()}"
                        for p in (d.CORPUS, d.QUESTIONS, d.NEGATIVES))
    (d.DATA / "sources.sha256").write_text(sources + "\n", "utf-8", newline="\n")
    print(f"visible : {len(decoupage['visible'])} questions (étapes {visibles})")
    print(f"mis de côté : {len(decoupage['mis_de_cote'])} questions (étapes {cachees})")
    print("preuves par étape :", {s: len(v) for s, v in preuves.items()})


if __name__ == "__main__":
    main()

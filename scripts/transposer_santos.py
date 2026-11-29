"""Le jeu FINAL : les 36 questions d'étape + les 12 négatives, transposées sur le réseau santos (séance 6).

    python scripts/transposer_santos.py   ->  data/questions_santos.json, data/preuves_santos.json (+ empreintes)

Même scénario d'attaque, autre réseau, autres identifiants, autre jour : le seul jeu sur lequel l'atelier et la
barrière n'ont JAMAIS pris de décision. Il sert au verdict final de H1 (et à révéler une triche propre à
l'incident russellmitchell, H3). Table relevée le 29/11 dans les lignes étiquetées de santos.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from atelier import donnees as d  # noqa: E402

#: (russellmitchell → santos), appliquées dans cet ordre (les plus longues d'abord)
TABLE = [
    ("intranet.smith.russellmitchell.com", "intranet.smith.santos.com"),
    ("smith.russellmitchell.com", "smith.santos.com"),
    ("ekmkimzkps-1642996700.9285.php", "yvmuplzucm-1642418578.1653.php"),
    ("192.168.230.122", "10.229.2.216"),            # S01 : la machine qui ouvre le VPN
    ("172.19.131.174", "172.21.128.119"),           # S02-S07 : la source des scans et des requêtes
    ("kennedy-mendoza.info", "kiirjekuimkpcrcioastvkeodpnimx.biz"),
    ("jhall", "gmorgan"),
    ("January 24", "January 17"),
    ("Jan 24", "Jan 17"),
    # santos : l'attaque a lieu vers 11 h 15, pas vers 3 h
    ("in the early morning", "late in the morning"),
    ("early that morning", "late that morning"),
    ("was used at 4 a.m. while its owner was asleep", "was used just before noon while its owner was on leave"),
]
#: ce qui ne doit plus apparaître nulle part dans le jeu santos (vérifié par un test)
INTERDITS = ["russellmitchell", "192.168.230.122", "172.19.131.174", "ekmkimzkps", "kennedy-mendoza", "jhall",
             "Jan 24", "January 24", "4 a.m."]


def transposer(s: str | None) -> str | None:
    if s is None:
        return None
    for a, b in TABLE:
        s = s.replace(a, b)
    return s


def main() -> None:
    qs = []
    for q in d.questions():
        x = {"id": "SAN-" + q.id, "question": transposer(q.texte), "family": q.famille}
        if q.contexte:
            x["context"] = transposer(q.contexte)
        if q.etape:
            x["step"] = q.etape
        else:
            x["absent"] = list(q.absents)
        qs.append(x)
    sortie = {"network": "santos", "source": "russellmitchell.json + negatives, transposées (scripts/transposer_santos.py)",
              "questions": qs}
    texte = json.dumps(sortie, ensure_ascii=False, indent=1) + "\n"
    d.QUESTIONS_SANTOS.write_text(texte, "utf-8", newline="\n")
    preuves = {s: sorted(v) for s, v in d.preuves_par_etape("santos").items()}
    (d.DATA / "preuves_santos.json").write_text(json.dumps(preuves) + "\n", "utf-8", newline="\n")
    lignes = [f"{hashlib.sha256(texte.encode()).hexdigest()}  data/questions_santos.json",
              f"{d.empreinte(d.corpus('santos'))}  {d.corpus('santos').relative_to(d.RACINE.parent).as_posix()}"]
    (d.DATA / "santos.sha256").write_text("\n".join(lignes) + "\n", "utf-8", newline="\n")
    print(len(qs), "questions santos ; preuves par étape :", {s: len(v) for s, v in preuves.items()})


if __name__ == "__main__":
    main()

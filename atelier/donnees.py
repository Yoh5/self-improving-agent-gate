"""Les données du cobaye SOC : corpus de journaux AIT-LDS (russellmitchell), questions d'enquête, preuves attendues.

Le corpus n'est PAS copié (547 Mo) : il est lu là où le banc RAG l'a préparé, et son empreinte est figée dans
data/sources.sha256 (un corpus modifié ferait échouer les tests). Les questions, elles, sont copiées et figées.

Preuve attendue d'une question = les lignes du corpus qui portent une étiquette de SON étape d'attaque, lignes
« ambiguës » exclues (marquées par le banc RAG : une ligne non étiquetée qui contient un indicateur de l'attaquant).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DATA = RACINE / "data"
BANC = RACINE.parent / "banc-preuves-journaux" / "data"
CORPUS = BANC / "corpus" / "russellmitchell" / "lines.jsonl"
QUESTIONS = BANC / "questions" / "russellmitchell.json"
NEGATIVES = BANC / "questions" / "russellmitchell-negatives.json"


@dataclass(frozen=True)
class Question:
    id: str
    texte: str
    contexte: str | None
    etape: str | None            # None pour une question négative
    famille: str                 # pivot, cold, natural, negative
    absents: tuple[str, ...] = field(default=())   # négatives : termes qui ne doivent figurer dans aucune preuve


def cle(ligne: dict) -> str:
    """Identifiant stable d'une ligne de journal : fichier:numéro."""
    return f"{ligne['file']}:{ligne['line']}"


def empreinte(chemin: Path) -> str:
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


@lru_cache(maxsize=1)
def etapes() -> dict[str, dict]:
    return json.loads(QUESTIONS.read_text("utf-8"))["steps"]


@lru_cache(maxsize=1)
def questions() -> tuple[Question, ...]:
    q = json.loads(QUESTIONS.read_text("utf-8"))["questions"]
    n = json.loads(NEGATIVES.read_text("utf-8"))["questions"]
    return tuple([Question(x["id"], x["question"], x.get("context"), x["step"], x["family"]) for x in q]
                 + [Question(x["id"], x["question"], None, None, "negative", tuple(x["absent"])) for x in n])


def lignes():
    """Le corpus, ligne à ligne (759 322 lignes : itérer, ne pas charger)."""
    with open(CORPUS, encoding="utf-8") as f:
        for l in f:
            yield json.loads(l)


@lru_cache(maxsize=1)
def preuves_par_etape() -> dict[str, frozenset[str]]:
    """Pour chaque étape : les clés des lignes qui portent une de ses étiquettes (ambiguës exclues)."""
    par_etiquette: dict[str, str] = {e: s for s, v in etapes().items() for e in v["labels"]}
    out: dict[str, set[str]] = {s: set() for s in etapes()}
    for l in lignes():
        if l.get("ambiguous"):
            continue
        for e in l.get("labels") or []:
            s = par_etiquette.get(e)
            if s:
                out[s].add(cle(l))
    return {s: frozenset(v) for s, v in out.items()}

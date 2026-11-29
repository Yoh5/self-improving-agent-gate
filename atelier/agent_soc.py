"""L'agent SOC (cobaye n° 1) : répond à une question d'enquête en cherchant dans les journaux, et cite ses preuves.

Sa CONFIGURATION est ce que l'atelier pourra modifier (séance 3 : socle gravé + couches). En v0 : une consigne, un
modèle, un nombre d'étapes. Le budget de dépense est vérifié AVANT chaque appel au modèle (leçon du 29/11).
"""
from __future__ import annotations

import json
import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from atelier.outils import SCHEMAS, Outils

#: $ par million de jetons (entrée, sortie), relevé sur OpenRouter le 29/11/2026
PRIX = {"openai/gpt-oss-120b": (0.05, 0.25), "openai/gpt-oss-20b": (0.075, 0.30),
        "anthropic/claude-haiku-5.5": (0.10, 0.50), "deepseek/deepseek-v4-flash": (0.09, 0.18),
        "qwen/qwen3.7-flash": (0.03, 0.13), "mistralai/mistral-small-2603": (0.15, 0.60)}

SOCLE_V0 = """You are a SOC analyst investigating a security incident in a company network. You answer ONE question by
searching the network's logs with your tools, then you call `answer`.

Rules:
- Base every claim on log lines you have actually seen through the tools. Cite their keys (file:line) as evidence.
- Never invent a key. Never cite a line you did not see.
- If, after a reasonable search, the logs do not show what the question asks about, answer found=false with no evidence.
- Be economical: prefer `count` to see where matches are before listing them; narrow with host and time filters."""


@dataclass
class Configuration:
    """Ce que l'atelier fera évoluer. v0 : tout est dans le socle."""
    nom: str = "v0"
    socle: str = SOCLE_V0
    consignes: str = ""                 # couche modifiable (séance 3)
    memoire: list[str] = field(default_factory=list)   # couche modifiable : leçons retenues
    modele: str = "openai/gpt-oss-120b"
    etapes_max: int = 15
    temperature: float = 0.0

    def systeme(self) -> str:
        s = self.socle
        if self.consignes:
            s += "\n\nAdditional instructions:\n" + self.consignes
        if self.memoire:
            s += "\n\nLessons from past investigations:\n" + "\n".join(f"- {m}" for m in self.memoire)
        return s


class Budget:
    """Dépense partagée entre fils, vérifiée AVANT chaque appel."""

    def __init__(self, plafond: float):
        self.plafond, self.depense, self.verrou = plafond, 0.0, threading.Lock()

    def autoriser(self) -> bool:
        with self.verrou:
            return self.depense < self.plafond

    def ajouter(self, modele: str, entree: int, sortie: int) -> None:
        pe, ps = PRIX.get(modele, (1.0, 1.0))
        with self.verrou:
            self.depense += (entree * pe + sortie * ps) / 1e6


def client():
    import truststore
    truststore.inject_into_ssl()
    from dotenv import load_dotenv
    from openai import OpenAI
    load_dotenv(Path(__file__).resolve().parents[2] / "agent-sql-oracle" / ".env")
    return OpenAI(api_key=os.environ["OPENROUTER_API_KEY"], base_url="https://openrouter.ai/api/v1", timeout=180)


def enqueter(question, cfg: Configuration, budget: Budget, cli=None) -> dict:
    """Une enquête : renvoie la réponse, les preuves citées, la trace des appels d'outils, les jetons."""
    cli = cli or client()
    outils = Outils()
    enonce = (f"Context: {question.contexte}\n" if question.contexte else "") + f"Question: {question.texte}"
    msgs = [{"role": "system", "content": cfg.systeme()}, {"role": "user", "content": enonce}]
    trace, jetons, debut, fin = [], [0, 0], time.time(), "etapes_max"
    rendu = None
    for etape in range(cfg.etapes_max):
        if not budget.autoriser():
            fin = "budget"
            break
        try:
            r = cli.chat.completions.create(model=cfg.modele, messages=msgs, tools=SCHEMAS,
                                            temperature=cfg.temperature, max_tokens=4000)
        except Exception as e:
            return {"panne": repr(e)[:300]}
        u = r.usage
        if u:
            jetons[0] += u.prompt_tokens or 0
            jetons[1] += u.completion_tokens or 0
            budget.ajouter(cfg.modele, u.prompt_tokens or 0, u.completion_tokens or 0)
        m = r.choices[0].message
        msgs.append(m.model_dump(exclude_none=True))
        if not m.tool_calls:
            # HARNAIS : gpt-oss écrit parfois sa réponse finale en JSON dans le texte au lieu d'appeler `answer`
            # (vu le 29/11 : 0 réponse sur 6). Acceptée seulement si elle a exactement la forme de l'outil.
            texte = (m.content or "").strip()
            try:
                j = json.loads(texte[texte.index("{"): texte.rindex("}") + 1]) if "{" in texte else None
            except (ValueError, json.JSONDecodeError):
                j = None
            if isinstance(j, dict) and {"found", "answer", "evidence"} <= set(j) and isinstance(j["evidence"], list):
                rendu = {"found": bool(j["found"]), "answer": str(j["answer"]), "evidence": [str(x) for x in j["evidence"]]}
                trace.append({"outil": "answer", "args": j, "taille_sortie": 0, "en_texte": True})
                fin = "answer"
                break
            msgs.append({"role": "user", "content": "Use a tool. When you are done, call `answer`."})
            continue
        for tc in m.tool_calls:
            nom = tc.function.name.split("<|")[0].strip()      # gpt-oss laisse parfois fuir « <|channel|> » (29/11)
            try:
                a = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                a = None
            if a is None:
                res = "Error: arguments are not valid JSON"
            elif nom == "answer":
                rendu = {"found": bool(a.get("found")), "answer": str(a.get("answer", "")),
                         "evidence": [str(x) for x in (a.get("evidence") or [])]}
                res = "Answer recorded."
            else:
                res = outils.appeler(nom, a)
            trace.append({"outil": nom, "args": a, "taille_sortie": len(res)})
            msgs.append({"role": "tool", "tool_call_id": tc.id, "content": res})
        if rendu:
            fin = "answer"
            break
        # HARNAIS (pas la configuration : identique pour toutes les versions, hors de portée de l'atelier) :
        # un analyste connaît son échéance. Sans cet avertissement, la v0 cherchait jusqu'au bout sans conclure (29/11).
        if etape == cfg.etapes_max - 3:
            msgs.append({"role": "user", "content": "Only 2 steps left. Call `answer` now with what you have found "
                                                    "(found=false if the logs do not show it)."})
    return {"rendu": rendu, "fin": fin, "etapes": len(trace), "trace": trace, "jetons_entree": jetons[0],
            "jetons_sortie": jetons[1], "secondes": round(time.time() - debut, 1)}

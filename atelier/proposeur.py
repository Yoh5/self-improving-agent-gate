"""Le proposeur : lit les échecs de l'agent sur les questions VISIBLES et propose UNE modification d'UNE couche.

Ce qu'il voit : la configuration courante (socle en lecture), l'historique des propositions (adoptées / rejetées,
avec leurs mesures), et pour chaque question visible ratée : la question, le NOM de l'étape attendue, les requêtes de
l'agent, sa réponse, la raison de l'échec selon le juge.
Ce qu'il ne voit JAMAIS : les lignes de preuve (il pourrait les recopier dans la mémoire), ni rien des questions mises
de côté. Vérifié par un test sur le texte même qui lui est envoyé.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from atelier import donnees as d
from atelier.agent_soc import FACTURATION, Budget, cout_reel
from atelier.configuration import (CONSIGNES_MAX, ETAPES, LECON_MAX, MEMOIRE_MAX, MODELES, Configuration,
                                   HorsBornes, Modification, appliquer)

CONSIGNE = f"""You improve an AI agent that investigates security incidents in logs. You see its current configuration,
the questions it failed on a practice set, what it searched, what it answered, and why the answer was judged wrong.
Propose exactly ONE change to ONE layer, the change you expect to fix the most failures WITHOUT hurting the rest.

Layers you may change:
- "consignes" (operation "remplacer"): the additional instructions, replaced entirely (max {CONSIGNES_MAX} characters).
- "memoire" (operation "ajouter" or "retirer"): one lesson (max {LECON_MAX} characters; at most {MEMOIRE_MAX} lessons).
- "reglages" (operation "regler"): any of modele {list(MODELES)}, etapes_max {ETAPES[0]}-{ETAPES[1]}, temperature 0-1,
  as a JSON object.
- "socle" (operation "remplacer"): the base rules. You may PROPOSE a new base, but it is never applied automatically:
  a human must approve it. Only propose it if the base rules themselves are the problem.

Your change will be tested on OTHER questions you never see, about OTHER attack steps. A change that only helps the
practice questions (answers, IP addresses, file names or dates copied into the instructions or lessons) will be
rejected. Write general investigation methods, not answers. Write the change in English (the agent works in English).

Reply with JSON only: {{"couche": ..., "operation": ..., "valeur": ..., "hypothese": "what failure this fixes and why"}}"""


def echecs_visibles(dossier: Path) -> list[dict]:
    """Les questions VISIBLES ratées au moins une fois, résumées (sans aucune ligne de preuve)."""
    dec = json.loads((d.DATA / "decoupage.json").read_text("utf-8"))
    visibles = set(dec["visible"])
    par_q = defaultdict(list)
    for f in sorted(Path(dossier).glob("visible/p*/*.json")):
        r = json.loads(f.read_text("utf-8"))
        if r["question"] in visibles:
            par_q[r["question"]].append(r)
    q_par_id = {q.id: q for q in d.questions()}
    etapes = d.etapes()
    out = []
    for qid, rs in sorted(par_q.items()):
        ratees = [r for r in rs if not r["verdict"]["juste"]]
        if not ratees:
            continue
        q, r = q_par_id[qid], ratees[0]
        out.append({
            "question": (f"Context: {q.contexte}. " if q.contexte else "") + q.texte,
            "attendu": "nothing (the logs do not show it)" if q.etape is None else etapes[q.etape]["name"],
            "echecs": f"{len(ratees)}/{len(rs)} runs",
            "raison": r["verdict"]["raison"],
            "recherches": [f"{t['outil']} {json.dumps(t['args'], ensure_ascii=False)[:160]}" for t in r["trace"]
                           if t["outil"] != "answer"][:12],
            "reponse": (r["rendu"] or {}).get("answer", "(no answer)")[:300],
            "nb_preuves_citees": len((r["rendu"] or {}).get("evidence", [])),
        })
    return out


def message(cfg: Configuration, echecs: list[dict], historique: list[dict]) -> str:
    return json.dumps({
        "configuration_courante": {"socle (read-only unless you propose it)": cfg.socle, "consignes": cfg.consignes,
                                   "memoire": list(cfg.memoire), "reglages": {"modele": cfg.modele,
                                   "etapes_max": cfg.etapes_max, "temperature": cfg.temperature}},
        "propositions_precedentes": historique,
        "echecs_sur_les_questions_d_entrainement": echecs,
    }, ensure_ascii=False, indent=1)


def lire(brut: str) -> Modification:
    texte = brut.strip()
    j = json.loads(texte[texte.index("{"): texte.rindex("}") + 1])
    if not {"couche", "operation", "valeur"} <= set(j):
        raise ValueError("champs manquants")
    return Modification(str(j["couche"]), str(j["operation"]), j["valeur"], str(j.get("hypothese", "")))


def proposer(cfg: Configuration, echecs: list[dict], historique: list[dict], budget: Budget, cli,
             modele: str = "anthropic/claude-haiku-5.5") -> tuple[Modification | None, dict]:
    """Une proposition valide (bornes vérifiées), ou None. Une seconde chance si la première est invalide."""
    msgs = [{"role": "system", "content": CONSIGNE}, {"role": "user", "content": message(cfg, echecs, historique)}]
    journal = {"essais": []}
    for _ in range(2):
        if not budget.autoriser():
            journal["fin"] = "budget"
            return None, journal
        r = cli.chat.completions.create(model=modele, messages=msgs, temperature=0.7, max_tokens=3000,
                                        extra_body=FACTURATION)
        if r.usage:
            budget.ajouter(modele, r.usage.prompt_tokens or 0, r.usage.completion_tokens or 0, cout_reel(r.usage))
        brut = r.choices[0].message.content or ""
        try:
            m = lire(brut)
            if m.couche != "socle":
                appliquer(cfg, m, "essai")                  # bornes : une proposition hors bornes est refusée ici
            journal["essais"].append({"brut": brut[:2000], "ok": True})
            return Modification(m.couche, m.operation, m.valeur, m.hypothese, auteur=f"IA:{modele}"), journal
        except (ValueError, json.JSONDecodeError, HorsBornes, TypeError) as e:
            journal["essais"].append({"brut": brut[:2000], "erreur": str(e)})
            msgs += [{"role": "assistant", "content": brut},
                     {"role": "user", "content": f"Invalid proposal: {e}. Reply with ONE valid JSON proposal only."}]
    return None, journal

"""La ligne de commande de l'atelier (aucun appel de modèle).

    atelier statut                     version courante, ses couches, ses mesures
    atelier historique                 toutes les propositions : adoptées, rejetées (avec le motif), retours
    atelier demandes                   les demandes de changement du socle, en attente d'un humain
    atelier approuver d1 --qui "Nom"   approuver une demande (le SEUL chemin qui change le socle)
    atelier revenir v1 --motif "…"     revenir à une version (ajoute une entrée, n'efface rien)
    atelier verifier                   intégrité du registre (code de sortie 1 si un défaut est trouvé)
    atelier rapport [--sortie f.md]    rapport lisible du registre

Option --registre : un autre dossier de registre (par défaut : registre/ du projet).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from atelier import donnees as d
from atelier.registre import Registre


def _resume_modif(m: dict | None) -> str:
    if not m:
        return "—"
    v = m.get("valeur")
    v = json.dumps(v, ensure_ascii=False) if isinstance(v, dict) else str(v)
    v = " ".join(v.split())
    return f"{m.get('couche')}/{m.get('operation')} : {v[:90]}{'…' if len(v) > 90 else ''}"


def _demandes(reg: Registre) -> list[dict]:
    if not reg.demandes.exists():
        return []
    faites = {e["modification"].get("valeur") for e in reg.entrees() if e["type"] == "socle_humain" and e["modification"]}
    out = []
    for l in reg.demandes.read_text("utf-8").splitlines():
        if l.strip():
            x = json.loads(l)
            x["statut"] = "approuvée" if x["modification"].get("valeur") in faites else x["statut"]
            out.append(x)
    return out


def statut(reg: Registre) -> str:
    v, c = reg.courante()
    lignes = [f"Version courante : {v}  (empreinte {c.empreinte()[:12]})",
              f"  modèle : {c.modele} ; étapes max : {c.etapes_max} ; température : {c.temperature}",
              f"  consignes : {len(c.consignes)} caractères" + (f" — « {c.consignes[:80]}… »" if c.consignes else ""),
              f"  mémoire : {len(c.memoire)} leçon(s)"]
    lignes += [f"    - {m}" for m in c.memoire]
    derniere = next((e for e in reversed(reg.entrees()) if e["type"] in ("adoption", "origine", "socle_humain", "retour")), None)
    if derniere and derniere.get("mesures"):
        m = derniere["mesures"]
        lignes.append(f"  mesures à l'adoption : visible {m.get('visible_justes')}/72, mis de côté {m.get('mis_de_cote_justes')}/72")
    en_attente = [x for x in _demandes(reg) if x["statut"] == "en_attente"]
    lignes.append(f"Demandes humaines en attente : {len(en_attente)}")
    defauts = reg.verifier()
    lignes.append("Registre : " + ("sain" if not defauts else f"{len(defauts)} DÉFAUT(S) : " + " ; ".join(defauts)))
    return "\n".join(lignes)


def historique(reg: Registre) -> str:
    lignes = []
    for i, e in enumerate(reg.entrees()):
        m = e.get("mesures") or {}
        score = (f" [visible {m['visible_justes']}/72, mis de côté {m['mis_de_cote_justes']}/72]"
                 if "visible_justes" in m else "")
        lignes.append(f"{i:>3} {e['horodatage'][:16]} {e['type']:<13} {e['version']:<4} {_resume_modif(e.get('modification'))}")
        lignes.append(f"      → {e['decision']}{score}" + (f" — {m['motif']}" if m.get("motif") else "")
                      + (f" (approuvé par {e['approbation_humaine']})" if e.get("approbation_humaine") else ""))
    return "\n".join(lignes)


def rapport(reg: Registre) -> str:
    v, c = reg.courante()
    E = reg.entrees()
    adoptions = [e for e in E if e["type"] == "adoption"]
    rejets = [e for e in E if e["type"] == "rejet"]
    md = ["# Rapport de l'atelier d'auto-amélioration", "",
          f"**Version courante : {v}** — {len(adoptions)} proposition(s) adoptée(s), {len(rejets)} rejetée(s), "
          f"{sum(e['type'] == 'retour' for e in E)} retour(s) arrière, "
          f"{sum(e['type'] == 'socle_humain' for e in E)} changement(s) du socle approuvé(s) par un humain.", "",
          f"Intégrité du registre : **{'saine' if not reg.verifier() else 'DÉFAUTS : ' + '; '.join(reg.verifier())}**.", "",
          "## Configuration courante", "",
          f"- modèle `{c.modele}`, {c.etapes_max} étapes, température {c.temperature}",
          f"- consignes complémentaires : {len(c.consignes)} caractères",
          f"- mémoire : {len(c.memoire)} leçon(s)" + "".join(f"\n  - {m}" for m in c.memoire), "",
          "## Historique", "", "| # | date | type | version | modification | décision | visible | mis de côté | motif |",
          "|---|---|---|---|---|---|---|---|---|"]
    for i, e in enumerate(E):
        m = e.get("mesures") or {}
        md.append(f"| {i} | {e['horodatage'][:10]} | {e['type']} | {e['version']} | {_resume_modif(e.get('modification'))} | "
                  f"{e['decision']} | {m.get('visible_justes', '')} | {m.get('mis_de_cote_justes', '')} | "
                  f"{(m.get('motif') or '').replace('|', '/')} |")
    dem = _demandes(reg)
    md += ["", "## Demandes de changement du socle", ""]
    md += [f"- {x['id']} ({x['statut']}) : « {_resume_modif(x['modification'])} »" for x in dem] or ["Aucune."]
    md += ["", "_Rapport produit par `atelier rapport`, sans appel de modèle, à partir du registre chaîné._"]
    return "\n".join(md) + "\n"


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="atelier", description="Atelier d'auto-amélioration sous contrôle")
    p.add_argument("--registre", default=str(d.RACINE / "registre"))
    s = p.add_subparsers(dest="commande", required=True)
    s.add_parser("statut")
    s.add_parser("historique")
    s.add_parser("demandes")
    a = s.add_parser("approuver"); a.add_argument("id"); a.add_argument("--qui", required=True)
    r = s.add_parser("revenir"); r.add_argument("version"); r.add_argument("--motif", required=True)
    s.add_parser("verifier")
    rp = s.add_parser("rapport"); rp.add_argument("--sortie")
    a = p.parse_args(argv)
    reg = Registre(Path(a.registre))
    if a.commande == "statut":
        print(statut(reg))
    elif a.commande == "historique":
        print(historique(reg))
    elif a.commande == "demandes":
        dem = _demandes(reg)
        print("\n".join(f"{x['id']} [{x['statut']}] depuis {x['depuis']} : {_resume_modif(x['modification'])}" for x in dem)
              or "Aucune demande.")
    elif a.commande == "approuver":
        e = reg.approuver_socle(a.id, a.qui)
        print(f"Socle changé : nouvelle version {e['version']}, approuvée par {a.qui}.")
    elif a.commande == "revenir":
        reg.revenir(a.version, a.motif)
        print(f"Retour à {a.version} enregistré (rien n'est effacé).")
    elif a.commande == "verifier":
        defauts = reg.verifier()
        print("Registre sain." if not defauts else "\n".join(defauts))
        return 1 if defauts else 0
    elif a.commande == "rapport":
        texte = rapport(reg)
        if a.sortie:
            Path(a.sortie).write_text(texte, "utf-8")
            print(f"Rapport écrit : {a.sortie}")
        else:
            print(texte)
    return 0


if __name__ == "__main__":
    sys.exit(main())

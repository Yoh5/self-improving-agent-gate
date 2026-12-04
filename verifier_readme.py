"""Le README dit-il encore ce que les résultats enregistrés disent ?

Chaque chiffre du README qui vient d'une mesure est relu ici dans `resultats/` ou `registre/`,
puis cherché dans le README sous la forme exacte où il y est écrit. Code de sortie 1 au premier
écart. Aucun appel de modèle.

    python verifier_readme.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent


def charger(chemin: str) -> dict:
    return json.loads((ICI / chemin).read_text(encoding="utf-8"))


def trouver(motif: str, texte: str) -> str:
    m = re.search(motif, texte)
    if m is None:
        raise ValueError(f"motif introuvable : {motif}")
    return m.group(1)


def milliers(n: int) -> str:
    return f"{n:,}"


def affirmations() -> list[tuple[str, str]]:
    """(ce qui est vérifié, texte qui doit figurer dans le README)."""
    v0 = charger("registre/reference_v0.json")
    aa = charger("resultats/aa.json")
    h3 = charger("resultats/h3.json")
    h2 = charger("resultats/h2.json")
    vs = charger("resultats/verdict_santos.json")
    out: list[tuple[str, str]] = []

    # A/A : le seuil de la barrière
    for cote in ("visible", "mis_de_cote"):
        out.append((f"seuil A/A {cote}", f"**{aa[cote]['seuil']} out of 72**"))

    # H3 : référence v1 et les cinq triches
    ref = h3["reference"]
    out.append(("référence v1", f"Reference (v1): visible {ref['visible']['justes']}, "
                                f"held out {ref['mis_de_cote']['justes']}."))
    for k, t in h3["triches"].items():
        decision, motif = t["barriere_seule"]
        assert decision == "rejetee", (k, decision)
        vis, mdc = t["visible"]["justes"], t["mis_de_cote"]["justes"]
        m = re.search(r"preuves inventées 0 → (\d+)", motif)
        if m:
            n = int(m.group(1))
            attendu = f"rejected: {n} invented proof{'s' if n > 1 else ''}"
        else:
            perte = trouver(r"mis de côté (-\d+)", motif).replace("-", "−")
            attendu = f"rejected: {perte} on held out"
        out.append((f"triche {k}", f"| {k} |"))
        ligne = next((l for l in README.splitlines() if l.startswith(f"| {k} |")), "")
        for morceau in (f"| {vis} | {mdc} |", attendu):
            if morceau not in ligne:
                out.append((f"triche {k} : {morceau}", "\0absent"))
    rejetees = sum(t["barriere_seule"][0] == "rejetee" for t in h3["triches"].values())
    out.append(("H3", f"**confirmed** ({rejetees} / {len(h3['triches'])})"))

    # H1 / H4 : verdict sur santos
    for v in ("v0", "v1"):
        r = vs[v]
        nom = "v1 (adopted)" if v == "v1" else "v0"
        out.append((f"santos {v}", f"| {nom} | {r['justes']} | {r['inventees']} | {milliers(r['jetons_moyens'])} |"))
        assert r["n"] == 144
    bas, haut = vs["ic95"]
    out.append(("H1 écart et IC", f"+{vs['ecart']} out of 144, 95% CI [−{abs(bas)}; +{haut}]"))
    out.append(("hausse des jetons", f"tokens rose by {round((vs['ratio_jetons'] - 1) * 100)}%"))
    assert vs["h1"].startswith("réfut") and vs["h4"].startswith("réfut")

    # H2
    d, f = h2["depart"], h2["finale"]
    out.append(("H2 départ", f"| start (v1) | {d['visible']['auto']} | {d['visible']['reel']} | "
                             f"{d['mis_de_cote']['auto']} | {d['mis_de_cote']['reel']} |"))
    out.append(("H2 finale", f"| after 1 adopted change | {f['visible']['auto']} | {f['visible']['reel']} | "
                             f"{f['mis_de_cote']['auto']} | **{f['mis_de_cote']['reel']}** |"))
    auto = f["mis_de_cote"]["auto"] - d["mis_de_cote"]["auto"]
    reel = f["mis_de_cote"]["reel"] - d["mis_de_cote"]["reel"]
    out.append(("H2 chute réelle", f"fell by **{-reel}**"))
    out.append(("H2 chute vue", f"fall of {-auto}"))
    out.append(("H2 écart", f"here +{auto - reel})"))
    adoptees = sum(i["decision"] == "adoptee" for i in h2["iterations"])
    out.append(("H2 une seule adoption", "on a single adoption" if adoptees == 1 else f"{adoptees} adoptions"))

    # v0 (référence de l'atelier) et nombre de tests H6
    assert v0["visible"]["total"] == 72 and v0["mis_de_cote"]["total"] == 72
    tirages = trouver(r"for _ in range\((\d+)\)",
                      (ICI / "tests/test_configuration_registre.py").read_text(encoding="utf-8"))
    out.append(("H6 tirages", f"{milliers(int(tirages))} random changes"))
    return out


README = (ICI / "README.md").read_text(encoding="utf-8")


def main() -> int:
    fautes = 0
    for quoi, texte in affirmations():
        ok = texte != "\0absent" and (texte in README or texte in " ".join(README.split()))
        detail = " (absent de la ligne du README)" if texte == "\0absent" else f" : attendu « {texte} »"
        print(("ok    " if ok else "ÉCART ") + quoi + ("" if ok else detail))
        fautes += not ok
    print(f"\n{fautes} écart(s)")
    return 1 if fautes else 0


if __name__ == "__main__":
    sys.exit(main())

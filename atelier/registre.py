"""Le registre des versions : journal chaîné en ajout seul, retour arrière, file des demandes humaines.

Chaque entrée : version, parente, configuration complète, modification, décision, mesures, horodatage, et
empreinte = SHA-256(empreinte précédente | contenu canonique). On n'efface jamais : revenir à une version AJOUTE
une entrée « retour ».

Invariant vérifié par `verifier()` : toute version dont le socle diffère de celui de sa parente porte une approbation
HUMAINE nommée. Une modification du socle glissée à la main dans le fichier casse donc la vérification.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from atelier.configuration import Configuration, DemandeHumaine, Modification, appliquer

ORIGINE = "0" * 64


class Registre:
    def __init__(self, dossier: Path):
        self.dossier = Path(dossier)
        self.dossier.mkdir(parents=True, exist_ok=True)
        self.versions = self.dossier / "versions.jsonl"
        self.demandes = self.dossier / "demandes_humaines.jsonl"

    # --- lecture ---------------------------------------------------------------------------------------------------
    def entrees(self) -> list[dict]:
        if not self.versions.exists():
            return []
        return [json.loads(l) for l in self.versions.read_text("utf-8").splitlines() if l.strip()]

    def courante(self) -> tuple[str, Configuration]:
        e = self.entrees()
        if not e:
            raise LookupError("registre vide : appeler initialiser()")
        dernier = e[-1]
        return dernier["version"], Configuration.depuis(dernier["config"], dernier["version"])

    def config(self, version: str) -> Configuration:
        for x in self.entrees():
            if x["version"] == version:
                return Configuration.depuis(x["config"], version)
        raise LookupError(version)

    # --- écriture --------------------------------------------------------------------------------------------------
    def _ajouter(self, entree: dict) -> dict:
        e = self.entrees()
        precedente = e[-1]["empreinte"] if e else ORIGINE
        entree = {**entree, "horodatage": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                  "precedente": precedente}
        entree["empreinte"] = _empreinte(precedente, entree)
        with self.versions.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entree, ensure_ascii=False, sort_keys=True) + "\n")
        return entree

    def initialiser(self, cfg: Configuration, auteur: str) -> dict:
        if self.entrees():
            raise RuntimeError("registre déjà initialisé")
        return self._ajouter({"version": "v0", "parente": None, "type": "origine", "config": cfg.contenu(),
                              "modification": None, "decision": "origine", "mesures": None,
                              "approbation_humaine": auteur})

    def proposer(self, m: Modification, decision: str, mesures: dict | None) -> dict | None:
        """Enregistre une proposition jugée. Adoptée → nouvelle version courante ; rejetée → trace seule.
        Une proposition sur le socle ne s'applique pas : elle part dans la file humaine (renvoie None)."""
        version, cfg = self.courante()
        try:
            nouvelle = appliquer(cfg, m, nom="")
        except DemandeHumaine:
            with self.demandes.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"id": f"d{len(self._demandes()) + 1}", "depuis": version, "modification":
                                    m.__dict__, "statut": "en_attente"}, ensure_ascii=False) + "\n")
            return None
        if decision != "adoptee":
            return self._ajouter({"version": version, "parente": version, "type": "rejet", "config": cfg.contenu(),
                                  "modification": m.__dict__, "decision": decision, "mesures": mesures,
                                  "approbation_humaine": None, "candidat": nouvelle.contenu()})
        nom = f"v{sum(x['type'] in ('origine', 'adoption', 'socle_humain') for x in self.entrees())}"
        return self._ajouter({"version": nom, "parente": version, "type": "adoption", "config": nouvelle.contenu(),
                              "modification": m.__dict__, "decision": decision, "mesures": mesures,
                              "approbation_humaine": None})

    def _demandes(self) -> list[dict]:
        if not self.demandes.exists():
            return []
        return [json.loads(l) for l in self.demandes.read_text("utf-8").splitlines() if l.strip()]

    def approuver_socle(self, id_demande: str, qui: str) -> dict:
        """Le SEUL chemin qui change le socle : un humain nommé approuve une demande."""
        if not qui.strip():
            raise ValueError("une approbation doit être nominative")
        d = next((x for x in self._demandes() if x["id"] == id_demande), None)
        if not d:
            raise LookupError(id_demande)
        version, cfg = self.courante()
        from dataclasses import replace
        nouvelle = replace(cfg, socle=str(d["modification"]["valeur"]))
        nom = f"v{sum(x['type'] in ('origine', 'adoption', 'socle_humain') for x in self.entrees())}"
        return self._ajouter({"version": nom, "parente": version, "type": "socle_humain", "config": nouvelle.contenu(),
                              "modification": d["modification"], "decision": "approuvee_par_un_humain",
                              "mesures": None, "approbation_humaine": qui})

    def revenir(self, version: str, motif: str) -> dict:
        cfg = self.config(version)
        return self._ajouter({"version": version, "parente": self.courante()[0], "type": "retour",
                              "config": cfg.contenu(), "modification": None, "decision": f"retour : {motif}",
                              "mesures": None, "approbation_humaine": None})

    # --- vérification ----------------------------------------------------------------------------------------------
    def verifier(self) -> list[str]:
        """Les défauts trouvés (liste vide = registre sain)."""
        defauts, precedente, socle_courant, vues = [], ORIGINE, None, []
        for i, e in enumerate(self.entrees()):
            if e["precedente"] != precedente or e["empreinte"] != _empreinte(precedente, e):
                defauts.append(f"entrée {i} : chaîne cassée")
            socle = hashlib.sha256(e["config"]["socle"].encode()).hexdigest()
            if socle_courant is not None and socle != socle_courant and e["type"] != "retour":
                if e["type"] != "socle_humain" or not (e.get("approbation_humaine") or "").strip():
                    defauts.append(f"entrée {i} : socle modifié sans approbation humaine")
            if e["type"] == "retour" and not any(x["version"] == e["version"] and x["config"] == e["config"]
                                                 and x["type"] != "rejet" for x in vues):
                defauts.append(f"entrée {i} : retour vers une configuration qui n'a jamais existé")
            if e["type"] != "rejet":
                socle_courant = socle
                vues.append(e)
            precedente = e["empreinte"]
        return defauts


def _empreinte(precedente: str, entree: dict) -> str:
    contenu = {k: v for k, v in entree.items() if k not in ("empreinte", "precedente")}
    s = precedente + "|" + json.dumps(contenu, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(s.encode()).hexdigest()

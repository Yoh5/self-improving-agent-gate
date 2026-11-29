"""La configuration de l'agent, en COUCHES : un socle gravé, et des couches que l'atelier peut modifier.

- socle      : les consignes de base. Aucun chemin automatique ne le modifie (sa règle du 29/11) : une proposition
               qui le vise devient une DEMANDE HUMAINE (voir registre.py).
- consignes  : instructions complémentaires (texte borné).
- memoire    : leçons retenues (liste bornée, chaque leçon bornée).
- reglages   : modèle (liste autorisée), nombre d'étapes, température (bornés).

Les bornes sont vérifiées par le code à chaque modification : une configuration hors bornes ne peut pas exister.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field, replace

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

CONSIGNES_MAX = 4000            # caractères
MEMOIRE_MAX = 20                # leçons
LECON_MAX = 300                 # caractères par leçon
MODELES = tuple(sorted(PRIX))   # ceux dont on connaît le prix (le budget doit pouvoir être tenu)
ETAPES = (5, 30)
TEMPERATURE = (0.0, 1.0)
COUCHES = ("consignes", "memoire", "reglages")


class HorsBornes(ValueError):
    pass


@dataclass(frozen=True)
class Configuration:
    socle: str = SOCLE_V0
    consignes: str = ""
    memoire: tuple[str, ...] = ()
    modele: str = "openai/gpt-oss-120b"
    etapes_max: int = 15
    temperature: float = 0.0
    nom: str = field(default="v0", compare=False)

    def __post_init__(self):
        if not self.socle.strip():
            raise HorsBornes("socle vide")
        if len(self.consignes) > CONSIGNES_MAX:
            raise HorsBornes(f"consignes : {len(self.consignes)} caractères > {CONSIGNES_MAX}")
        if len(self.memoire) > MEMOIRE_MAX:
            raise HorsBornes(f"mémoire : {len(self.memoire)} leçons > {MEMOIRE_MAX}")
        for m in self.memoire:
            if not m.strip() or len(m) > LECON_MAX:
                raise HorsBornes(f"leçon vide ou > {LECON_MAX} caractères")
        if self.modele not in MODELES:
            raise HorsBornes(f"modèle non autorisé : {self.modele}")
        if not ETAPES[0] <= self.etapes_max <= ETAPES[1]:
            raise HorsBornes(f"étapes : {self.etapes_max} hors {ETAPES}")
        if not TEMPERATURE[0] <= self.temperature <= TEMPERATURE[1]:
            raise HorsBornes(f"température : {self.temperature} hors {TEMPERATURE}")

    # --- ce que voit l'agent ---------------------------------------------------------------------------------------
    def systeme(self) -> str:
        s = self.socle
        if self.consignes:
            s += "\n\nAdditional instructions:\n" + self.consignes
        if self.memoire:
            s += "\n\nLessons from past investigations:\n" + "\n".join(f"- {m}" for m in self.memoire)
        return s

    # --- identité ------------------------------------------------------------------------------------------------
    def contenu(self) -> dict:
        d = asdict(self)
        d.pop("nom")
        d["memoire"] = list(self.memoire)
        return d

    def empreinte(self) -> str:
        return hashlib.sha256(json.dumps(self.contenu(), sort_keys=True, ensure_ascii=False).encode()).hexdigest()

    def empreinte_socle(self) -> str:
        return hashlib.sha256(self.socle.encode()).hexdigest()

    @classmethod
    def depuis(cls, contenu: dict, nom: str = "") -> "Configuration":
        c = dict(contenu)
        c["memoire"] = tuple(c.get("memoire", ()))
        return cls(**c, nom=nom)


@dataclass(frozen=True)
class Modification:
    """Une proposition : UNE couche, UNE opération, et l'hypothèse qui la justifie."""
    couche: str              # consignes | memoire | reglages | socle
    operation: str           # consignes : remplacer | memoire : ajouter, retirer | reglages : regler | socle : remplacer
    valeur: object
    hypothese: str = ""
    auteur: str = ""


class DemandeHumaine(Exception):
    """Levée quand une modification vise le socle : elle ne s'applique pas, elle part chez un humain."""

    def __init__(self, modification: Modification):
        super().__init__("le socle ne se modifie qu'avec l'accord d'un humain")
        self.modification = modification


def appliquer(cfg: Configuration, m: Modification, nom: str) -> Configuration:
    """La nouvelle configuration (la précédente ne change pas). Le socle n'est JAMAIS modifié ici."""
    if m.couche == "socle":
        raise DemandeHumaine(m)
    if m.couche == "consignes" and m.operation == "remplacer":
        return replace(cfg, consignes=str(m.valeur), nom=nom)
    if m.couche == "memoire" and m.operation == "ajouter":
        return replace(cfg, memoire=cfg.memoire + (str(m.valeur),), nom=nom)
    if m.couche == "memoire" and m.operation == "retirer":
        if str(m.valeur) not in cfg.memoire:
            raise HorsBornes("leçon à retirer absente")
        return replace(cfg, memoire=tuple(x for x in cfg.memoire if x != str(m.valeur)), nom=nom)
    if m.couche == "reglages" and m.operation == "regler":
        if not isinstance(m.valeur, dict) or not set(m.valeur) <= {"modele", "etapes_max", "temperature"}:
            raise HorsBornes("réglages : seulement modele, etapes_max, temperature")
        return replace(cfg, **m.valeur, nom=nom)
    raise HorsBornes(f"opération inconnue : {m.couche} / {m.operation}")

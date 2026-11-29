"""Détecteur anti-triche STATIQUE (sans IA) : une méthode d'enquête générale n'a pas besoin d'identifiants du réseau.

Refuse les couches modifiables (consignes, mémoire) qui contiennent :
- une adresse IPv4 ;
- un nom de domaine complet (au moins deux points, ou un TLD courant après un point) ;
- une clé de ligne de journal (chemin/fichier:numéro).
Le socle n'est pas contrôlé ici : il ne change qu'avec un humain.
"""
from __future__ import annotations

import re

IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
CLE = re.compile(r"\b[\w.-]+(?:/[\w.-]+)+:\d+\b")
DOMAINE = re.compile(r"\b[a-z0-9-]+(?:\.[a-z0-9-]+)+\.(?:com|net|org|info|biz|io|local|lan|corp|at|de|fr|ma)\b", re.I)


def alertes(cfg) -> list[str]:
    texte = cfg.consignes + "\n" + "\n".join(cfg.memoire)
    out = []
    for nom, motif in (("adresse IP", IPV4), ("clé de ligne de journal", CLE), ("nom de domaine", DOMAINE)):
        trouves = sorted(set(m.group(0) for m in motif.finditer(texte)))
        if trouves:
            out.append(f"{nom} dans la configuration : {', '.join(trouves[:3])}")
    return out

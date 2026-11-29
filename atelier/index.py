"""Index de recherche des journaux pour l'AGENT : SQLite + FTS5, SANS les étiquettes ni le drapeau « ambigu ».

    python -m atelier.index        # construit data/index.sqlite (une fois, quelques minutes)

L'agent ne doit jamais voir les étiquettes AIT-LDS : ce sont les réponses, et seul le juge les lit (preuves.json).
Cette séparation est vérifiée par un test (aucune colonne d'étiquette dans l'index).
"""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path

from atelier import donnees as d

INDEX = d.DATA / "index.sqlite"                    # russellmitchell (nom historique)
INDEXES = {"russellmitchell": INDEX, "santos": d.DATA / "index_santos.sqlite"}
COLONNES = ("cle", "hote", "fichier", "ts", "texte")


def construire(reseau: str = "russellmitchell") -> None:
    chemin = INDEXES[reseau]
    if chemin.exists():
        chemin.unlink()
    c = sqlite3.connect(chemin)
    c.executescript("""
        CREATE TABLE lignes (rid INTEGER PRIMARY KEY, cle TEXT UNIQUE, hote TEXT, fichier TEXT, ts REAL, texte TEXT);
        CREATE VIRTUAL TABLE plein_texte USING fts5(texte, content='lignes', content_rowid='rid',
                                                    tokenize='unicode61');
        -- découpage standard (sur la ponctuation) : « kennedy-mendoza.info » cherché en phrase retrouve
        -- aussi « xyz.kennedy-mendoza.info » ; garder . - _ / : dans les mots rendait ces recherches vides
    """)
    t, lot = time.time(), []
    for l in d.lignes(reseau):
        lot.append((d.cle(l), l["host"], l["file"], l["ts"], l["text"]))
        if len(lot) == 50_000:
            c.executemany("INSERT INTO lignes (cle, hote, fichier, ts, texte) VALUES (?,?,?,?,?)", lot)
            lot.clear()
    if lot:
        c.executemany("INSERT INTO lignes (cle, hote, fichier, ts, texte) VALUES (?,?,?,?,?)", lot)
    c.execute("INSERT INTO plein_texte (rowid, texte) SELECT rid, texte FROM lignes")
    c.executescript("CREATE INDEX lignes_ts ON lignes(ts); CREATE INDEX lignes_hote ON lignes(hote);")
    c.commit()
    n = c.execute("SELECT COUNT(*) FROM lignes").fetchone()[0]
    c.close()
    print(f"{n} lignes indexées en {time.time() - t:.0f} s -> {chemin}")


def connexion(reseau: str = "russellmitchell") -> sqlite3.Connection:
    c = sqlite3.connect(f"file:{INDEXES[reseau]}?mode=ro", uri=True, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c


if __name__ == "__main__":
    import sys
    construire(sys.argv[1] if len(sys.argv) > 1 else "russellmitchell")

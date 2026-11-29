"""Une seule campagne payante à la fois (30/11) : deux processus sur les mêmes résultats paieraient deux fois.

Verrou de fichier exclusif tenu par le SYSTÈME : il est libéré automatiquement si le processus meurt (une coupure de
session ne laisse pas de verrou fantôme).
"""
from __future__ import annotations

import os
import sys
from contextlib import contextmanager
from pathlib import Path

FICHIER = Path(__file__).resolve().parent.parent / "resultats" / ".campagne.verrou"


class DejaEnCours(RuntimeError):
    pass


@contextmanager
def une_seule_campagne(chemin: Path = FICHIER):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    f = open(chemin, "a+")
    try:
        if sys.platform == "win32":
            import msvcrt
            # msvcrt verrouille l'octet à la position COURANTE : en mode ajout c'est la fin du fichier, et un second
            # processus verrouillait alors un AUTRE octet (attrapé par le test le 30/11). Toujours l'octet 0.
            f.seek(0)
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                raise DejaEnCours("une autre campagne tourne déjà (verrou tenu)") from None
        else:
            import fcntl
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                raise DejaEnCours("une autre campagne tourne déjà (verrou tenu)") from None
        f.seek(0)
        f.truncate()
        f.write(str(os.getpid()))
        f.flush()
        yield
    finally:
        f.close()

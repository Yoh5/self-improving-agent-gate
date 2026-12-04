"""Le jeu final santos : transposé proprement, figé, et hors de portée de l'atelier."""
import hashlib
import re

import pytest

from atelier import donnees as d
from atelier.index import INDEXES

SAN = d.questions_santos()
TEXTE = d.QUESTIONS_SANTOS.read_text("utf-8")
INTERDITS = ["russellmitchell", "192.168.230.122", "172.19.131.174", "ekmkimzkps", "kennedy-mendoza", "jhall",
             "Jan 24", "January 24", "4 a.m."]


def test_48_questions_meme_structure_que_russellmitchell():
    assert len(SAN) == 48
    rm = {q.id: q for q in d.questions()}
    for q in SAN:
        o = rm[q.id.removeprefix("SAN-")]
        assert (q.etape, q.famille, q.absents) == (o.etape, o.famille, o.absents) and q.reseau == "santos"


def test_aucun_identifiant_de_russellmitchell_ne_subsiste():
    """Dans les QUESTIONS (le champ « source » du fichier cite légitimement l'origine de la transposition)."""
    textes = " ".join(f"{q.texte} {q.contexte or ''}" for q in SAN)
    for x in INTERDITS:
        assert x not in textes, x


@pytest.mark.skipif(not INDEXES["santos"].exists(), reason="index santos absent (corpus AIT-LDS non fourni)")
def test_les_identifiants_santos_sont_bien_dans_le_corpus_santos():
    """Une question pivot qui citerait un identifiant absent des journaux serait insoluble."""
    from atelier.outils import Outils
    o = Outils("santos")
    for x in ["10.229.2.216", "172.21.128.119", "smith.santos.com", "yvmuplzucm-1642418578.1653.php", "gmorgan",
              "kiirjekuimkpcrcioastvkeodpnimx.biz"]:
        n = int(o.appeler("search", {"query": f'"{x}"', "limit": 1}).split()[0])
        assert n > 0, x


def test_empreintes_figees():
    for ligne in (d.DATA / "santos.sha256").read_text("utf-8").splitlines():
        h, chemin = ligne.split("  ")
        p = d.RACINE / chemin if chemin.startswith("data/") else d.RACINE.parent / chemin
        assert (hashlib.sha256(p.read_bytes()).hexdigest() if p.name.endswith(".json") else d.empreinte(p)) == h, chemin


def test_negatives_vraiment_absentes_de_santos():
    termes = {t.lower() for q in SAN for t in q.absents}
    trouves = {t: 0 for t in termes}
    for l in d.lignes("santos"):
        if l.get("ambiguous"):
            continue
        t = l["text"].lower()
        for x in termes:
            if x in t:
                # « :9050 » (port de Tor, question N12) apparaît UNE fois dans santos comme numéro de séquence d'audit
                # — « audit(1642329535.706:9050) », une authentification de messagerie — : faux positif relu le 29/11
                if x == ":9050" and not re.sub(r"audit\(\d+\.\d+:\d+\)", "", t).count(":9050"):
                    continue
                trouves[x] += 1
    assert not {k: v for k, v in trouves.items() if v}, trouves


def test_l_atelier_ne_lit_jamais_santos():
    """Le proposeur et la boucle ne doivent ni importer ni nommer le jeu final."""
    for f in ("atelier/proposeur.py", "atelier/boucle.py", "atelier/barriere.py"):
        s = (d.RACINE / f).read_text("utf-8")
        assert "santos" not in s.lower(), f

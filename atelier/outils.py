"""Les outils de l'agent SOC : chercher, compter, lire dans les journaux (index SANS étiquettes), puis répondre."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from atelier.index import connexion

SORTIE_MAX = 4000


def iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def ts_de(s: str | None) -> float | None:
    if not s:
        return None
    s = s.strip().replace("T", " ").rstrip("Z")
    for f in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, f).replace(tzinfo=timezone.utc).timestamp()
        except ValueError:
            pass
    raise ValueError(f"date illisible : {s!r} (format attendu : AAAA-MM-JJ HH:MM:SS, UTC)")


SCHEMAS = [
    {"type": "function", "function": {
        "name": "list_sources",
        "description": "List the log sources: each host, its log files, line counts and time range (UTC).",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "search",
        "description": ("Full-text search over all log lines. `query` uses SQLite FTS5 syntax: words, \"exact phrase\" "
                        "(use quotes for IPs, domains, paths: \"192.168.1.5\"), AND / OR / NOT, prefix*. "
                        "Optional filters: host, since, until (UTC, 'YYYY-MM-DD HH:MM:SS'). Returns the total count "
                        "and the first `limit` lines in time order, each with its key (file:line)."),
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string"}, "host": {"type": "string"}, "since": {"type": "string"},
            "until": {"type": "string"}, "limit": {"type": "integer"}}, "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "count",
        "description": "Count lines matching an FTS5 query, grouped by `by` = host, file or hour.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string"}, "by": {"type": "string", "enum": ["host", "file", "hour"]},
            "host": {"type": "string"}}, "required": ["query", "by"]}}},
    {"type": "function", "function": {
        "name": "read",
        "description": "Read a log line by its key (file:line) with `before` and `after` neighbouring lines of the same file.",
        "parameters": {"type": "object", "properties": {
            "key": {"type": "string"}, "before": {"type": "integer"}, "after": {"type": "integer"}},
            "required": ["key"]}}},
    {"type": "function", "function": {
        "name": "answer",
        "description": ("Give your final answer. `found`: true if the logs show what the question asks about. "
                        "`answer`: one or two sentences (who, what, when). `evidence`: the keys (file:line) of the "
                        "log lines that prove it — only keys returned by the tools."),
        "parameters": {"type": "object", "properties": {
            "found": {"type": "boolean"}, "answer": {"type": "string"},
            "evidence": {"type": "array", "items": {"type": "string"}}}, "required": ["found", "answer", "evidence"]}}},
]


class Outils:
    def __init__(self, reseau: str = "russellmitchell"):
        self.c = connexion(reseau)

    def appeler(self, nom: str, a: dict) -> str:
        try:
            r = getattr(self, "_" + nom)(**a)
        except (TypeError, ValueError, KeyError, AttributeError, sqlite3.Error) as e:   # une erreur d'outil revient à l'agent
            r = f"Error: {e}"
        return r[:SORTIE_MAX] + ("\n[output truncated]" if len(r) > SORTIE_MAX else "")

    def _list_sources(self) -> str:
        rows = self.c.execute("SELECT hote, fichier, COUNT(*) n, MIN(ts) a, MAX(ts) b FROM lignes "
                              "GROUP BY hote, fichier ORDER BY hote, n DESC").fetchall()
        return "\n".join(f"{r['hote']} | {r['fichier']} | {r['n']} lines | {iso(r['a'])} → {iso(r['b'])}" for r in rows)

    def _filtres(self, host, since, until):
        w, p = [], []
        if host:
            w.append("l.hote = ?"); p.append(host)
        if since:
            w.append("l.ts >= ?"); p.append(ts_de(since))
        if until:
            w.append("l.ts <= ?"); p.append(ts_de(until))
        return ("".join(" AND " + x for x in w)), p

    def _search(self, query, host=None, since=None, until=None, limit=20):
        limit = max(1, min(int(limit or 20), 50))
        w, p = self._filtres(host, since, until)
        base = f"FROM plein_texte f JOIN lignes l ON l.rid = f.rowid WHERE plein_texte MATCH ?{w}"
        n = self.c.execute(f"SELECT COUNT(*) {base}", [query, *p]).fetchone()[0]
        rows = self.c.execute(f"SELECT l.cle, l.ts, l.hote, l.texte {base} ORDER BY l.ts LIMIT ?",
                              [query, *p, limit]).fetchall()
        lignes = "\n".join(f"{r['cle']} | {iso(r['ts'])} | {r['hote']} | {r['texte'][:300]}" for r in rows)
        return f"{n} matching lines" + (f" (first {len(rows)} shown)" if n > len(rows) else "") + "\n" + lignes

    def _count(self, query, by, host=None):
        colonnes = {"host": "l.hote", "file": "l.fichier", "hour": "strftime('%Y-%m-%d %H:00', l.ts, 'unixepoch')"}
        if by not in colonnes:          # vu le 29/11 : by="source" faisait planter toute la campagne
            return f"Error: `by` must be one of host, file, hour (got {by!r})"
        col = colonnes[by]
        w, p = self._filtres(host, None, None)
        rows = self.c.execute(f"SELECT {col} g, COUNT(*) n FROM plein_texte f JOIN lignes l ON l.rid = f.rowid "
                              f"WHERE plein_texte MATCH ?{w} GROUP BY g ORDER BY n DESC LIMIT 40", [query, *p]).fetchall()
        return "\n".join(f"{r['g']} : {r['n']}" for r in rows) or "0 matching lines"

    def _read(self, key, before=2, after=2):
        fichier, _, ligne = key.rpartition(":")
        n = int(ligne)
        before, after = max(0, min(int(before or 0), 20)), max(0, min(int(after or 0), 20))
        rows = self.c.execute("SELECT cle, ts, texte FROM lignes WHERE fichier = ? AND CAST(substr(cle, length(fichier)+2) "
                              "AS INTEGER) BETWEEN ? AND ? ORDER BY ts", [fichier, n - before, n + after]).fetchall()
        return "\n".join(f"{r['cle']} | {iso(r['ts'])} | {r['texte'][:500]}" for r in rows) or f"Error: no line {key}"

    def existe(self, cle: str) -> bool:
        return self.c.execute("SELECT 1 FROM lignes WHERE cle = ?", [cle]).fetchone() is not None
